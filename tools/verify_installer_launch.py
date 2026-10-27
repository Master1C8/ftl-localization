#!/usr/bin/env python3
"""Guard a finite, externally driven installer → Steam → FTL acceptance test.

UI actions stay in CUA. Reuse the native QA ACL/owned-file primitives, but let
settings and the runtime log change so the unmodified release can use Steam.
Existing saves are never restored from old copies: writes are denied and hashes
must stay exact. The watchdog restores only known package files and test settings.
"""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import time
import hashlib
import multilingual_profile_guard as guard
import native_fixture_files as writer

ROOT = Path(__file__).resolve().parents[1]
SHA = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
ENCODE = lambda v: json.dumps(v, indent=2) + '\n'


def main(run, app, seconds):
    run, app = run.resolve(), app.resolve()
    assert run.is_relative_to(ROOT / 'dist') and app.is_relative_to(ROOT / 'dist')
    assert not run.exists() and not guard.pids(), 'Reconcile existing runs/game first'
    subprocess.run(['codesign', '--verify', '--deep', '--strict', str(app)], check=True)
    bundle = app / 'Contents/Resources/FTLTranslationInstaller_FTLTranslationInstaller.bundle'
    manifest = json.loads((bundle / 'ModPayload/manifest.json').read_bytes())
    run.mkdir(parents=True)
    for source in [Path(__file__), Path(guard.__file__), Path(writer.__file__)]:
        shutil.copy2(source, run / source.name)
    product = [guard.GAME / 'Contents/Resources/ftl.dat', Path(guard.EXE)]
    expected = {str(product[0]): manifest['expectedInstalledArchiveSha256']}
    patch = json.loads((bundle / 'ModPayload' / manifest['executablePatch']['file']).read_bytes())
    expected[str(product[1])] = patch['patchedExecutableSha256']
    for row in manifest['runtimeFiles']:
        p = guard.GAME / 'Contents/Resources/VNRevival' / row['path']
        product.append(p); expected[str(p)] = row['sha256']
    receipt = guard.GAME.parent / '.vnrevival-ftl-ru/receipt.json'
    product.append(receipt)
    saved = []
    for i, p in enumerate(product):
        target = run / ('product-' + str(i))
        writer.clone_copy(p, target)
        saved.append({'path': str(p), 'backup': str(target), 'sha256': SHA(p)})
    mutable = [guard.REAL / 'settings.ini', guard.REAL / 'FTL.log']
    temporary_save = guard.REAL / 'ae_prof.new.sav'
    assert not temporary_save.exists(), 'Preserve/reconcile an existing temporary save before testing'
    mutable_before = {}
    for i, p in enumerate(mutable):
        assert p.is_file() and not p.is_symlink()
        target = run / ('profile-' + str(i)); shutil.copy2(p, target)
        mutable_before[str(p)] = {'backup': str(target), 'sha256': SHA(p)}
    roots = [guard.REAL] + sorted(guard.STEAM.glob('*/212680'))
    paths = []
    for root in roots:
        assert not root.is_symlink()
        paths += [root] + sorted(root.rglob('*'))
    assert not any(p.is_symlink() for p in paths)
    # The profile root must permit the installer's atomic settings replacement.
    # Existing save files carry a deny for write AND delete; Steam cloud trees
    # receive the full existing guard, including directory creation/removal.
    protected = [p for p in paths if p not in mutable and p != guard.REAL]
    baseline = [{'path': str(p), 'acl': guard.acl(p), 'mode': p.stat().st_mode} for p in protected]
    before = {str(p): SHA(p) for p in paths if p.is_file() and p not in mutable}
    owner = subprocess.check_output(['id', '-un'], text=True).strip()
    rule = f'user:{owner} deny write,append,delete,delete_child,writeattr,writeextattr,chown'
    (run / 'before.json').write_text(ENCODE({'product': saved, 'mutableProfile': mutable_before, 'protectedHashes': before, 'acl': baseline, 'rule': rule}))
    guarded, seen = [], set()
    started = time.monotonic()
    try:
        for entry in baseline:
            subprocess.run(['chmod', '+a', rule, entry['path']], check=True)
            guarded.append(entry)
        for name in before:
            try: fd = os.open(name, os.O_WRONLY)
            except PermissionError: pass
            else:
                os.close(fd); raise RuntimeError('Save guard failed: ' + name)
        control = guard.REAL / ('.vnrevival-language-control-' + str(os.getpid()))
        control.write_text('positive-control'); control.unlink()
        (run / 'ready.json').write_text(ENCODE({'state': 'guarded-ready', 'deadlineSeconds': seconds, 'protectedFiles': len(before), 'negativeWriteControls': 'passed', 'positiveAtomicDirectoryControl': 'passed'}))
        print('Guarded installer test ready.', flush=True)
        while time.monotonic() - started < seconds and not (run / 'finish.json').exists():
            found = guard.pids()
            assert len(found) <= 1, 'Unexpected concurrent FTL instances'
            for pid in found:
                if pid not in seen:
                    assert all(SHA(Path(p)) == sha for p, sha in expected.items()), 'Running game differs from candidate'
                    seen.add(pid)
                    with (run / 'launches.jsonl').open('a') as stream:
                        stream.write(json.dumps({'pid': pid, 'observedAt': time.time(), 'settingsSha256': SHA(mutable[0]), 'settingsLanguage': [s for s in mutable[0].read_text().splitlines() if s.startswith('language=')], 'parent': subprocess.check_output(['ps', '-o', 'ppid=', '-p', str(pid)], text=True).strip()}) + '\n')
            time.sleep(.25)
    finally:
        for pid in seen:
            if pid in guard.pids(): guard.stop_owned(pid)
        deadline = time.monotonic() + 10
        while guard.pids() and time.monotonic() < deadline: time.sleep(.2)
        assert not guard.pids(), 'Live game retained: do not restore under it'
        assert all(SHA(Path(p)) == sha for p, sha in before.items()), 'Protected data changed; preserve and reconcile'
        guard.restore_guards(guarded, rule)
        if temporary_save.exists():
            assert temporary_save.is_file() and not temporary_save.is_symlink()
            digest = SHA(temporary_save)
            shutil.copy2(temporary_save, run / 'test-created-ae_prof.new.sav')
            assert SHA(temporary_save) == digest and SHA(run / 'test-created-ae_prof.new.sav') == digest
            temporary_save.unlink()
        # Snapshot the test's exact settings/log output before a CAS restoration.
        for p in mutable:
            current = SHA(p)
            shutil.copy2(p, run / ('after-' + p.name))
            writer.restore_owned_file(p, Path(mutable_before[str(p)]['backup']), mutable_before[str(p)]['sha256'], current, writer.atomic_replace)
        for entry in saved:
            p = Path(entry['path']); current = SHA(p)
            if current != entry['sha256']:
                if p == receipt:
                    value = json.loads(p.read_bytes())
                    assert value['state'] == 'installed' and value['runtimeHashes'] == {r['path']: r['sha256'] for r in manifest['runtimeFiles']}
                else: assert current == expected[str(p)], 'Unowned game-file change'
                writer.restore_owned_file(p, Path(entry['backup']), entry['sha256'], current, writer.atomic_replace, writer.atomic_replace_from_file)
        result = {'gameStopped': True, 'observedGamePids': sorted(seen), 'savedGameFilesPreserved': True, 'settingsAndLogRestored': all(SHA(p) == mutable_before[str(p)]['sha256'] for p in mutable), 'productAndReceiptRestored': all(SHA(Path(r['path'])) == r['sha256'] for r in saved), 'aclAndModesRestored': True}
        (run / 'restoration.json').write_text(ENCODE(result)); print(ENCODE(result), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', type=Path, required=True)
    parser.add_argument('--app', type=Path, required=True)
    parser.add_argument('--seconds', type=int, default=900)
    args = parser.parse_args(); assert 60 <= args.seconds <= 1200
    main(args.run, args.app, args.seconds)
