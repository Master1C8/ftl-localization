#!/usr/bin/env python3
"""Run one guarded native candidate and independently restore every product file.

Only an explicitly selected locale and immutable prepared candidates are accepted.
This is a temporary QA installation, not a delivered multilingual installer.
"""
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import sys

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
SHA = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
ENCODE = lambda value: (json.dumps(value, ensure_ascii=False, indent=2) + '\n').encode()


def localized_qa_settings(settings,runtime_code):
    assert re.fullmatch(r'[a-zA-Z0-9-]+',runtime_code), 'Invalid explicit QA runtime locale'
    matches=list(re.finditer(r'(?m)^language=[^\r\n]+',settings))
    assert len(matches)==1, 'QA settings require exactly one language entry'
    match=matches[0]
    return settings[:match.start()]+'language='+runtime_code+settings[match.end():]


def run(args):
    destination = args.run.resolve()
    assert destination.is_relative_to(ROOT / 'dist') and not destination.exists()
    renderer = args.renderer.resolve()
    renderer_manifest = json.loads((renderer.parent / 'build.json').read_bytes())
    config_path = renderer.parent / 'source/multilingual-native.json'
    assert SHA(renderer) == renderer_manifest['dylibSha256'], 'Renderer differs from its immutable build'
    assert SHA(config_path) == renderer_manifest['sourceHashes']['multilingual-native.json'], 'Renderer registry changed'
    config = json.loads(config_path.read_bytes())
    assert args.locale in config['locales'] and 120 <= args.seconds <= 3600
    settings_source = getattr(args, 'settings_from', None)
    settings_bytes = None
    if settings_source is not None:
        assert not settings_source.is_symlink(), 'Do not follow an unverified settings symlink'
        settings_source = settings_source.resolve()
        assert settings_source.is_relative_to(ROOT / 'dist'), 'Resume only task-owned QA settings'
        settings_bytes = settings_source.read_bytes()
        languages = re.findall(rb'^language=([^\r\n]+)$', settings_bytes, re.MULTILINE)
        assert languages == [config['locales'][args.locale]['runtimeCode'].encode('ascii')], 'Resume settings must select exactly the expected runtime locale'
    capacity=os.statvfs(ROOT)
    assert capacity.f_bavail*capacity.f_frsize>=1024**3,'Less than1GiB free; preserve current state before another native run'
    payload = args.payload.resolve()
    native = args.native.resolve()
    archive_manifest = json.loads((payload / 'manifest.json').read_bytes())
    native_manifest = json.loads((native / 'native-patch.json').read_bytes())
    assert args.locale in archive_manifest['locales'] and args.locale in native_manifest['locales']
    assert SHA(payload / 'ftl.dat') == archive_manifest['archiveSha256']
    assert SHA(native / 'FTL') == native_manifest['patchedExecutableSha256']
    assert renderer.is_file()
    helpers = getattr(args, 'helper_directory', None) or ROOT / 'tools'
    helpers = helpers.resolve()
    assert helpers == ROOT / 'tools' or helpers.is_relative_to(ROOT / 'dist')
    sys.path.insert(0, str(helpers))
    import multilingual_profile_guard as initial_guard
    assert not initial_guard.pids(), 'Preserve the existing owner game session'
    game = initial_guard.GAME
    executable = game / 'Contents/MacOS/FTL'
    archive = game / 'Contents/Resources/ftl.dat'
    old_native = json.loads((ROOT / 'App/native-locale-patch.json').read_bytes())
    runtime_directory = game / 'Contents/Resources/VNRevival'
    installed_runtime = None
    if runtime_directory.exists():
        # A configuration-only regression can reuse the exact installed binary
        # and text without temporarily removing a verified multilingual install.
        baseline = json.loads((ROOT / 'native/verification.json').read_bytes())['artifact']
        renderer_update=getattr(args,'renderer_update',False)
        assert renderer_manifest.get('runtimeConfigurationOnly') or renderer_update, 'Existing runtime requires an explicit bounded renderer/configuration candidate'
        assert not runtime_directory.is_symlink() and {p.name for p in runtime_directory.iterdir()} == {'FTLMultilingual.dylib', 'multilingual-native.json'}
        installed_runtime = {'FTLMultilingual.dylib': baseline['rendererSha256'],
                             'multilingual-native.json': baseline['registrySha256']}
        assert all(not (runtime_directory/name).is_symlink() and SHA(runtime_directory/name)==digest for name,digest in installed_runtime.items()), 'Preserve unknown installed runtime'
        assert SHA(executable)==baseline['nativeExecutableSha256']==native_manifest['patchedExecutableSha256']
        assert SHA(archive)==baseline['textArchiveSha256']==archive_manifest['archiveSha256']
        if renderer_update:
            prior=json.loads((ROOT/'dist/validation/multilingual-integration-20261026/renderer-046/build.json').read_bytes())
            allowed={'FTLMultilingual.mm','FTLNativeFontPlacement.hpp'}
            assert prior['dylibSha256']==baseline['rendererSha256']
            assert {k:v for k,v in renderer_manifest['sourceHashes'].items() if k not in allowed}=={k:v for k,v in prior['sourceHashes'].items() if k not in allowed}, 'RTL caption QA permits only the bounded caption source delta'
            assert SHA(config_path)==baseline['registrySha256'], 'Caption QA retains the shipped configuration'
        else:
            assert SHA(renderer)==installed_runtime['FTLMultilingual.dylib'], 'Configuration-only QA must retain the installed renderer bytes'
    else:
        assert not runtime_directory.is_symlink(), 'Preserve existing runtime resources'
        assert SHA(executable) == old_native['patchedExecutableSha256'], 'Unknown native modification'
        assert SHA(archive) == archive_manifest['baseArchiveSha256'], 'Unknown archive modification'
    lock = (game.parent / '.vnrevival-ftl-ru/install.lock').open('a')
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    # Recheck after acquiring the shared installer lock.
    assert not initial_guard.pids()
    if installed_runtime:
        assert SHA(executable)==baseline['nativeExecutableSha256'] and SHA(archive)==baseline['textArchiveSha256']
        assert all(SHA(runtime_directory/name)==digest for name,digest in installed_runtime.items())
    else:
        assert SHA(executable)==old_native['patchedExecutableSha256'] and SHA(archive)==archive_manifest['baseArchiveSha256']
    frozen = destination / 'frozen'
    frozen.mkdir(parents=True)
    for filename in ['multilingual_profile_guard.py', 'native_fixture_files.py', 'run_multilingual_native_qa.py', 'check_multilingual_session.py']:
        shutil.copyfile(helpers / filename, frozen / filename)
    for filename in ['FTLMultilingual.mm', 'FTLCoreTextLine.hpp', 'FTLCoreTextFit.hpp', 'FTLCaptionRule.hpp', 'FTLCoreTextLayout.hpp', 'FTLCoreTextParagraph.hpp', 'FTLLocaleGrid.hpp', 'FTLUTF8Tail.hpp', 'FTLUTF8TailThunk.hpp', 'FTLProfileIO.mm', 'FTLProfileRouting.hpp'] + [name for name in ['FTLTextContrast.hpp','FTLFontFit.hpp','FTLQAInput.hpp'] if name in renderer_manifest['sourceHashes']]:
        artifact_source = renderer.parent / 'source' / filename
        assert SHA(artifact_source) == renderer_manifest['sourceHashes'][filename], filename
        shutil.copyfile(artifact_source, frozen / filename)
    shutil.copyfile(renderer, frozen / 'FTLMultilingual.dylib')
    shutil.copyfile(config_path, frozen / 'multilingual-native.json')
    guard_path = frozen / 'multilingual_profile_guard.py'
    source = guard_path.read_text()
    before = "command = ['/usr/bin/open', '-n', '-g', '--env', 'HOME=' + str(QA_HOME),"
    after = "command = ['/usr/bin/open', '-n', '-g', '--env', 'FTL_QA_UTF8_CREW_REGRESSION=1', '--env', 'FTL_VN_RENDER_LOG=' + str(RUN.parent / 'renderer.log'), '--env', 'FTL_QA_STATE_FILE=' + str(RUN / 'scene-state.json'), '--env', 'FTL_QA_PROFILE=' + str(PROFILE), '--env', 'FTL_QA_REAL_PROFILE=' + str(REAL),"
    input_backend=getattr(args,'input_backend','coregraphics')
    assert input_backend in ['coregraphics','native-bridge']
    if input_backend=='native-bridge':
        assert 'FTLQAInput.hpp' in renderer_manifest['sourceHashes'],'Renderer lacks the explicit QA bridge'
        after=after.replace("'FTL_QA_UTF8_CREW_REGRESSION=1',", "'FTL_QA_UTF8_CREW_REGRESSION=1', '--env', 'FTL_QA_INPUT_FILE=' + str(RUN / 'input-command.json'),")
    assert source.count(before) == 1
    source = source.replace(before, after)
    owner_locale_assert="    assert 'language=ru-vnrevival' in settings"
    assert source.count(owner_locale_assert)==1
    source=source.replace(owner_locale_assert,"    from run_multilingual_native_qa import localized_qa_settings")
    before_settings = "(PROFILE / 'settings.ini').write_text(settings)"
    assert source.count(before_settings) == 1
    settings_write = ("(PROFILE / 'settings.ini').write_bytes(" + repr(settings_bytes) + ")" if settings_bytes is not None else
        "(PROFILE / 'settings.ini').write_text(localized_qa_settings(settings, '" + config['locales'][args.locale]['runtimeCode'] + "'))")
    source = source.replace(before_settings, settings_write + "\n    import shutil\n    if (REAL / 'ae_prof.sav').is_file(): shutil.copyfile(REAL / 'ae_prof.sav', PROFILE / 'ae_prof.sav')")
    assert source.count("'deadlineSeconds': 600") == 1 and source.count('time.monotonic() + 600') == 1
    source = source.replace("'deadlineSeconds': 600", "'deadlineSeconds': " + str(args.seconds))
    source = source.replace('time.monotonic() + 600', 'time.monotonic() + ' + str(args.seconds))
    source = source.replace("'runtimeLocale': 'ru-vnrevival'", "'runtimeLocale': '" + config['locales'][args.locale]['runtimeCode'] + "'")
    guard_path.write_text(source)
    del sys.modules['multilingual_profile_guard']
    sys.path.insert(0, str(frozen))
    import multilingual_profile_guard as guard
    import native_fixture_files as writer
    from native_fixture_files import restore_owned_file
    guard.ROOT = ROOT
    guard.RUN = destination / 'native'
    guard.QA_HOME = guard.RUN / 'profile-home'
    guard.PROFILE = guard.QA_HOME / 'Library/Application Support/FasterThanLight'
    old_archive, old_executable = SHA(archive), SHA(executable)
    for path, name in [(archive, 'product-ftl.dat'), (executable, 'product-FTL')]:
        writer.clone_copy(path, destination / name)
    if installed_runtime:
        writer.clone_copy(runtime_directory/'multilingual-native.json', destination/'product-registry.json')
        writer.clone_copy(runtime_directory/'FTLMultilingual.dylib', destination/'product-renderer.dylib')
    stage = game / 'Contents/Resources/.VNRevival-qa-stage'
    assert not stage.exists()
    stage.mkdir()
    runtime_hashes = {}
    for name in ['FTLMultilingual.dylib', 'multilingual-native.json']:
        shutil.copyfile(frozen / name, stage / name)
        runtime_hashes[name] = SHA(stage / name)
    receipt = {'locale': args.locale, 'runtimeCode': config['locales'][args.locale]['runtimeCode'],
               'inputBackend': input_backend,
               'baseArchiveSha256': old_archive, 'baseExecutableSha256': old_executable,
               'candidateArchiveSha256': archive_manifest['archiveSha256'],
               'candidateExecutableSha256': native_manifest['patchedExecutableSha256'],
               'runtimeDirectory': str(runtime_directory), 'runtimeFiles': runtime_hashes,
               'baselineRuntimeFiles': installed_runtime,
               'frozenFiles': {p.name: SHA(p) for p in frozen.iterdir() if p.is_file()},
               'resumedSettings': ({'path': str(settings_source), 'sha256': hashlib.sha256(settings_bytes).hexdigest(),
                                    'boundary': 'Exact saved QA settings copied before launch, not rewritten to force the requested locale'} if settings_bytes is not None else None),
               'boundary': 'Runtime resource directory, archive and executable are separate writes. This guarded QA operation rolls back owned states and is not one filesystem transaction.'}
    (destination / 'fixture.json').write_bytes(ENCODE(receipt))
    directory_added = archive_changed = executable_changed = False
    try:
        if installed_runtime:
            for name in ['FTLMultilingual.dylib','multilingual-native.json']:
                writer.atomic_replace_from_file(stage/name, runtime_directory/name, installed_runtime[name])
        else:
            os.replace(stage, runtime_directory)
            directory_added = True
            writer.atomic_replace_from_file(payload / 'ftl.dat', archive, old_archive)
            archive_changed = True
            writer.atomic_replace_from_file(native / 'FTL', executable, old_executable)
            executable.chmod(0o755)
            executable_changed = True
        guard.main()
    finally:
        assert not guard.pids(), 'Owned game remains live; retain the exact fixture and guards for reconciliation'
        # Reconcile actual hashes even if a writer committed before raising or
        # the observer was interrupted before updating its local success flag.
        errors = []
        for path, backup, old_hash, candidate_hash in [
            (executable, destination / 'product-FTL', old_executable, native_manifest['patchedExecutableSha256']),
            (archive, destination / 'product-ftl.dat', old_archive, archive_manifest['archiveSha256']),
        ]:
            try:
                restore_owned_file(path, backup, old_hash, candidate_hash, writer.atomic_replace,
                                   atomic_file_writer=writer.atomic_replace_from_file)
            except Exception as error:
                errors.append(str(error))
        assert not errors, 'Restoration requires reconciliation; runtime resources retained: ' + '; '.join(errors)
        if installed_runtime:
            for name,backup in [('FTLMultilingual.dylib','product-renderer.dylib'),('multilingual-native.json','product-registry.json')]:
                restore_owned_file(runtime_directory/name, destination/backup,
                                   installed_runtime[name], runtime_hashes[name],
                                   writer.atomic_replace, atomic_file_writer=writer.atomic_replace_from_file)
            assert {p.name for p in runtime_directory.iterdir()}==set(installed_runtime)
            assert all(SHA(runtime_directory/name)==digest for name,digest in installed_runtime.items()), 'Installed runtime restoration differs'
            assert {p.name for p in stage.iterdir()}==set(runtime_hashes)
            assert all(SHA(stage/name)==digest for name,digest in runtime_hashes.items()), 'Preserve externally modified QA stage'
            for name in runtime_hashes:(stage/name).unlink()
            stage.rmdir()
        if directory_added:
            assert {p.name for p in runtime_directory.iterdir()} == set(runtime_hashes)
            for name, digest in runtime_hashes.items():
                assert SHA(runtime_directory / name) == digest, 'Unowned runtime modification; preserve for reconciliation'
            for name in runtime_hashes:
                (runtime_directory / name).unlink()
            runtime_directory.rmdir()
        assert SHA(executable) == old_executable and SHA(archive) == old_archive
        (destination / 'archive-restoration.json').write_bytes(ENCODE({
            'productArchiveRestored': True, 'productExecutableRestored': True,
            'archiveSha256': old_archive, 'executableSha256': old_executable,
            'temporaryRuntimeRemoved': not runtime_directory.exists(), 'gameStopped': True,
            'baselineRuntimeFiles': installed_runtime,
            'installedRuntimeRestored': bool(installed_runtime),
            'runtimeFilesAfter': ({name:SHA(runtime_directory/name) for name in installed_runtime} if installed_runtime else None),
            'pilotNotDelivered': True}))
        print('Native candidate removed; exact original archive/executable restored.', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--locale', required=True)
    parser.add_argument('--payload', type=Path, required=True)
    parser.add_argument('--native', type=Path, required=True)
    parser.add_argument('--renderer', type=Path, required=True)
    parser.add_argument('--run', type=Path, required=True)
    parser.add_argument('--seconds', type=int, default=1800)
    parser.add_argument('--helper-directory', type=Path)
    parser.add_argument('--renderer-update', action='store_true', help='Bounded RTL-caption renderer delta on the verified installed baseline')
    parser.add_argument('--settings-from', type=Path, help='Resume exact settings from an existing task-owned QA profile')
    parser.add_argument('--input-backend',choices=['coregraphics','native-bridge'],default='coregraphics')
    run(parser.parse_args())
