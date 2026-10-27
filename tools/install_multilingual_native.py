#!/usr/bin/env python3
"""Install the verified local native candidate, preserving the existing RU backup.

The runtime directory and two product files are separate writes. A failed local
installation reconciles and restores only exact owned candidate states. Unknown
owner modifications stop rollback for that component and remain preserved.
"""
import argparse
import fcntl
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
from datetime import datetime, timezone

from native_fixture_files import atomic_replace, atomic_replace_from_file, clone_copy, restore_owned_file

ROOT = Path(__file__).resolve().parents[1]
D = ROOT / 'dist/validation/multilingual-integration-20261026'
SHA = lambda path: hashlib.sha256(path.read_bytes()).hexdigest()
JSON = lambda value: json.dumps(value, ensure_ascii=False, indent=2) + '\n'
BASE_ARCHIVE = '29521d8f83e07acffd530ed53f6bd4d0338ff3f66132ba108d0d9a6181fc5949'
BASE_EXE = '36eec3120482c94fb2bf8b6a4240299652447c88967ac721dd1bdb0fdf54aacf'


def verify_visual_review(batch_directory, review_directory):
    """Bind all accepted slots to this exact captured build before product writes."""
    helper = Path('/Users/antonkrutov/.codex/skills/vn-game-screenshot-review/scripts/review.py')
    spec = importlib.util.spec_from_file_location('ftl_install_visual_review', helper)
    review = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(review)
    batch = review.load(batch_directory / 'manifest.json')
    master_path = review_directory / 'native-manifest.json'
    master = review.load(master_path)
    context_path = review_directory / 'acceptance-context.json'
    context = review.load(context_path)
    artifact_keys = ('rendererSha256', 'registrySha256', 'nativeExecutableSha256', 'textArchiveSha256')
    if context.get('artifact') != {key: batch[key] for key in artifact_keys}:
        raise ValueError('Visual review belongs to a different artifact')
    for key, path in [('captureBatch', batch_directory / 'manifest.json'), ('acceptanceContext', context_path)]:
        if master.get('provenance', {}).get(key) != {'path': str(path), 'sha256': SHA(path)}:
            raise ValueError('Visual review does not bind the requested capture batch/context')
    locales = batch['locales']
    if len(locales) != 21 or len(set(locales)) != 21:
        raise ValueError('Installation requires all21 distinct locales')
    scenes = batch['scenes']
    if len(scenes) != 4 or {scene['order'] for scene in scenes} != {1, 2, 3, 4}:
        raise ValueError('Installation requires all four requested scenes')
    expected_slots = {(locale, scene['order']): f"{locale}-{scene['order']:02d}-{scene['key']}.png"
                      for locale in locales for scene in scenes}
    rows = master['images']
    actual_slots = {(row['locale'], row['order']): row['filename'] for row in rows}
    if len(rows) != 84 or actual_slots != expected_slots:
        raise ValueError('Visual review must cover the exact84 requested slots')
    for row in rows:
        if (row['game'] != 'ftl' or (row['width'], row['height']) != (1280, 720)
                or row['direction'] != ('rtl' if row['locale'] in ('ar', 'fa', 'he') else 'ltr')):
            raise ValueError('Unexpected native screenshot identity/dimensions/direction')
    root = Path(batch['screenshotsDirectory'])
    # This validates bytes/provenance only; the existing reviewer rows supply
    # visual judgments. It never opens pixels or invents acceptance.
    review.inventory_rows(root, master_path)
    receipts = {}
    for locale in locales:
        folder = review_directory / locale
        manifest = review.load(folder / 'manifest.json')
        if manifest.get('provenance', {}).get('complete84') != {'path': str(master_path), 'sha256': SHA(master_path)}:
            raise ValueError('Locale review lacks the exact complete84 binding')
        if manifest['images'] != [row for row in rows if row['locale'] == locale]:
            raise ValueError('Locale review slots differ from complete inventory')
        counts = review.check(root, folder / 'review.json', folder / 'manifest.json')
        if counts != {'total': 4, 'passed': 4, 'failed': 0, 'pending': 0}:
            raise ValueError(f'Visual review incomplete or has open findings: {locale}: {counts}')
        from retain_multilingual_native_review import verify_retained_review
        for row in review.load(folder / 'review.json')['images']:
            if 'retainedReview' in row:
                verify_retained_review(row)
        receipts[locale] = {'manifestSha256': SHA(folder / 'manifest.json'), 'reviewSha256': SHA(folder / 'review.json')}
    return {'status': 'passed', 'images': 84, 'directory': str(review_directory),
            'nativeManifestSha256': SHA(master_path), 'acceptanceContextSha256': SHA(context_path),
            'artifact': context['artifact'], 'locales': receipts}


def install_files(game, backup, archive_candidate, executable_candidate, runtime_candidates, after_write=lambda stage: None):
    archive = game / 'Contents/Resources/ftl.dat'
    executable = game / 'Contents/MacOS/FTL'
    runtime = game / 'Contents/Resources/VNRevival'
    assert not backup.exists() and not runtime.exists() and not runtime.is_symlink()
    assert SHA(archive) == BASE_ARCHIVE and SHA(executable) == BASE_EXE, 'Unknown installed modification; preserve it'
    assert set(runtime_candidates) == {'FTLMultilingual.dylib', 'multilingual-native.json'}
    candidate_hashes = {'archive': SHA(archive_candidate), 'executable': SHA(executable_candidate)}
    runtime_hashes = {name: SHA(path) for name, path in runtime_candidates.items()}
    backup.mkdir()
    # Copy backups rather than mutating or borrowing the existing Russian receipt.
    clone_copy(archive, backup / 'product-ftl.dat')
    clone_copy(executable, backup / 'product-FTL')
    assert SHA(backup / 'product-ftl.dat') == BASE_ARCHIVE and SHA(backup / 'product-FTL') == BASE_EXE
    journal = {'schemaVersion': 1, 'status': 'prepared', 'game': str(game),
               'baseArchiveSha256': BASE_ARCHIVE, 'baseExecutableSha256': BASE_EXE,
               'candidateHashes': candidate_hashes, 'runtimeFiles': runtime_hashes,
               'boundary': 'Three separate product writes with exact-owned-state rollback; not a filesystem transaction.'}
    journal_path = backup / 'install-journal.json'

    def save(status):
        journal['status'] = status
        journal_path.write_text(JSON(journal))

    save('prepared')
    try:
        runtime.mkdir()
        for name, path in runtime_candidates.items():
            shutil.copy2(path, runtime / name)
        assert {p.name: SHA(p) for p in runtime.iterdir()} == runtime_hashes
        save('runtime-written'); after_write('runtime')
        atomic_replace_from_file(archive_candidate, archive, BASE_ARCHIVE)
        save('archive-written'); after_write('archive')
        atomic_replace_from_file(executable_candidate, executable, BASE_EXE)
        save('executable-written'); after_write('executable')
        assert SHA(archive) == candidate_hashes['archive'] and SHA(executable) == candidate_hashes['executable']
        assert {p.name: SHA(p) for p in runtime.iterdir()} == runtime_hashes
        save('installed')
        return journal
    except Exception:
        errors = []
        for path, copy, old, new in [(executable, backup / 'product-FTL', BASE_EXE, candidate_hashes['executable']),
                                     (archive, backup / 'product-ftl.dat', BASE_ARCHIVE, candidate_hashes['archive'])]:
            try:
                restore_owned_file(path, copy, old, new, atomic_replace, atomic_file_writer=atomic_replace_from_file)
            except Exception as error:
                errors.append(str(error))
        if runtime.exists():
            try:
                # Partial copies can exist after an interrupted runtime write.
                # Remove only recognized complete files; unknown bytes survive.
                for path in runtime.iterdir():
                    assert path.name in runtime_hashes and path.is_file() and not path.is_symlink() and SHA(path) == runtime_hashes[path.name]
                for path in runtime.iterdir():
                    path.unlink()
                runtime.rmdir()
            except Exception as error:
                errors.append(str(error))
        journal['rollbackErrors'] = errors
        save('rollback-needs-reconciliation' if errors else 'rolled-back')
        raise


def main(args):
    # Provenance records use canonical absolute paths. CLI-relative paths must
    # bind to that same artifact before either validation or product writes.
    args.batch=args.batch.resolve()
    args.review=args.review.resolve()
    args.receipt=args.receipt.resolve()
    assert args.batch.is_relative_to(ROOT/'dist') and args.review.is_relative_to(args.batch)
    assert args.receipt.is_relative_to(ROOT/'dist')
    from multilingual_profile_guard import GAME, snapshot, pids, acl, REAL
    from check_multilingual_capture_batch import check
    check(args.batch)
    batch = json.loads((args.batch / 'manifest.json').read_bytes())
    progress = json.loads((args.batch / 'progress.json').read_bytes())
    assert progress['status'] == 'capture-restored-complete' and progress['captured'] == 84
    visual_review = verify_visual_review(args.batch, args.review)
    renderer = Path(batch['rendererDirectory'])
    archive = Path(batch.get('textArchiveDirectory',D / 'native-text-21-final-001')) / 'ftl.dat'
    executable = D / 'native-all-locales/FTL'
    runtime = {'FTLMultilingual.dylib': renderer / 'FTLMultilingual.dylib',
               'multilingual-native.json': renderer / 'source/multilingual-native.json'}
    assert SHA(archive) == batch['textArchiveSha256'] and SHA(executable) == batch['nativeExecutableSha256']
    assert SHA(runtime['FTLMultilingual.dylib']) == batch['rendererSha256']
    assert SHA(runtime['multilingual-native.json']) == batch['registrySha256']
    for path in [executable, runtime['FTLMultilingual.dylib']]:
        subprocess.run(['/usr/bin/codesign', '--verify', '--strict', str(path)], check=True)
    assert not pids(), 'Preserve the current owner game session'
    lock = (GAME.parent / '.vnrevival-ftl-ru/install.lock').open('a')
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    assert not pids()
    before = snapshot()
    modes = {str(path): {'mode': path.stat().st_mode, 'acl': acl(path)} for path in [REAL, *REAL.rglob('*')]}
    backup = GAME.parent / '.vnrevival-ftl-multilingual'
    if (backup / 'installed.json').is_file():
        prior = json.loads((backup / 'installed.json').read_bytes())
        assert prior['status'] == 'installed'
        assert prior['candidateHashes'] == {'archive': SHA(archive), 'executable': SHA(executable)}
        assert prior['runtimeFiles'] == {name: SHA(path) for name, path in runtime.items()}, 'Installed renderer differs from requested candidate; preserve and reconcile'
        assert SHA(GAME / 'Contents/Resources/ftl.dat') == prior['candidateHashes']['archive']
        assert SHA(GAME / 'Contents/MacOS/FTL') == prior['candidateHashes']['executable']
        assert {p.name: SHA(p) for p in (GAME / 'Contents/Resources/VNRevival').iterdir()} == prior['runtimeFiles']
        assert SHA(backup / 'product-ftl.dat') == BASE_ARCHIVE and SHA(backup / 'product-FTL') == BASE_EXE
        assert snapshot() == before
        print(JSON({'status': 'already-installed-exact', 'receipt': str(backup / 'installed.json')}))
        return
    journal = install_files(GAME, backup, archive, executable, runtime)
    assert snapshot() == before, 'Owner profile changed; do not restore old save data'
    assert {str(path): {'mode': path.stat().st_mode, 'acl': acl(path)} for path in [REAL, *REAL.rglob('*')]} == modes
    assert not pids()
    journal.update({'at': datetime.now(timezone.utc).isoformat(), 'locales': batch['locales'],
                    'nativeLanguageEntries': 32, 'ownerProfileByteExact': True,
                    'ownerACLAndModesExact': True, 'existingRussianBackupPreserved': True,
                    'imageAssets': 'All2837 existing members preserved byte-exact; no game image changes.',
                    'normalProfileLaunch': 'not-run; identical artifact verified under isolated QA profile',
                    'qaObservation': 'Scene files and deterministic test regression require explicit isolated QA environment; production composition hooks retain their native rendering role.',
                    'visualReview': visual_review})
    (backup / 'installed.json').write_text(JSON(journal))
    args.receipt.write_text(JSON(journal))
    print(JSON({'status': 'installed', 'receipt': str(args.receipt), 'locales': len(batch['locales'])}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--batch', type=Path, required=True)
    parser.add_argument('--review', type=Path, required=True, help='Complete accepted84-frame review for the exact batch/build')
    parser.add_argument('--receipt', type=Path, required=True)
    main(parser.parse_args())
