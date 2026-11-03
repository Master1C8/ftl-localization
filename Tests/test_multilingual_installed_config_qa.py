#!/usr/bin/env python3
"""Exercise installed-runtime JSON rollback with real file writes.

Game execution, profile ACL guards and compiled artifact contents are replaced.
These checks establish the configuration transaction boundary only, never native
rendering, game launch or profile isolation.
"""
import builtins
import hashlib
import json
from pathlib import Path
import shutil
import sys
import tempfile
from types import SimpleNamespace
from unittest.mock import patch

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT / 'tools'))
import run_multilingual_native_qa as runner


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def scenario(kind):
    with tempfile.TemporaryDirectory(prefix='installed-config-test-', dir=PROJECT / 'dist') as temporary:
        root = Path(temporary)
        for name in ['tools', 'native', 'App', '.vnrevival-ftl-ru', 'dist/payload', 'dist/executable', 'dist/renderer/source']:
            (root / name).mkdir(parents=True)
        for name in ['multilingual_profile_guard.py', 'native_fixture_files.py', 'run_multilingual_native_qa.py', 'check_multilingual_session.py']:
            shutil.copyfile(PROJECT / 'tools' / name, root / 'tools' / name)
        source = PROJECT / 'dist/validation/multilingual-integration-20261026/renderer-047/source'
        for path in source.iterdir():
            shutil.copyfile(path, root / 'dist/renderer/source' / path.name)
        renderer = root / 'dist/renderer/FTLMultilingual.dylib'
        renderer.write_bytes(b'NON-RUNNABLE DYLIB FIXTURE')
        build = {'dylibSha256': digest(renderer), 'runtimeConfigurationOnly': True,
                 'sourceHashes': {p.name: digest(p) for p in (root / 'dist/renderer/source').iterdir()}}
        (renderer.parent / 'build.json').write_text(json.dumps(build))
        game = root / 'FTL.app'
        resources = game / 'Contents/Resources'
        runtime = resources / 'VNRevival'
        runtime.mkdir(parents=True)
        (game / 'Contents/MacOS').mkdir()
        executable = game / 'Contents/MacOS/FTL'
        executable.write_bytes(b'NON-RUNNABLE GAME FIXTURE')
        archive = resources / 'ftl.dat'
        archive.write_bytes(b'ARCHIVE CONTENT FIXTURE')
        shutil.copyfile(renderer, runtime / renderer.name)
        registry = runtime / 'multilingual-native.json'
        registry.write_bytes(b'EXACT PRIOR REGISTRY FIXTURE')
        baseline = {'rendererSha256': digest(renderer), 'registrySha256': digest(registry),
                    'nativeExecutableSha256': digest(executable), 'textArchiveSha256': digest(archive)}
        (root / 'native/verification.json').write_text(json.dumps({'artifact': baseline}))
        (root / 'App/native-locale-patch.json').write_text(json.dumps({'patchedExecutableSha256': 'different legacy baseline'}))
        shutil.copyfile(executable, root / 'dist/executable/FTL')
        (root / 'dist/executable/native-patch.json').write_text(json.dumps({'locales': ['nl'], 'patchedExecutableSha256': digest(executable)}))
        shutil.copyfile(archive, root / 'dist/payload/ftl.dat')
        (root / 'dist/payload/manifest.json').write_text(json.dumps({'locales': ['nl'], 'archiveSha256': digest(archive), 'baseArchiveSha256': 'different legacy archive'}))
        before = {p: p.read_bytes() for p in [executable, archive, registry, runtime / renderer.name]}
        observed = []

        def fake_guard_main():
            observed.append(digest(registry))
            assert registry.read_bytes() == (renderer.parent / 'source/multilingual-native.json').read_bytes()
            assert executable.read_bytes() == before[executable] and archive.read_bytes() == before[archive]
            if kind == 'external-edit':
                registry.write_bytes(b'SIMULATED EXTERNAL OWNER EDIT')
            if kind != 'success':
                raise RuntimeError('Injected failure after real configuration replacement')

        guard = SimpleNamespace(GAME=game, ROOT=root, pids=lambda: [], main=fake_guard_main)
        original_import = builtins.__import__

        def guarded_import(name, *args, **kwargs):
            if name == 'multilingual_profile_guard':
                sys.modules[name] = guard
                return guard
            return original_import(name, *args, **kwargs)

        args = SimpleNamespace(locale='nl', payload=root / 'dist/payload', native=root / 'dist/executable',
                               renderer=renderer, run=root / 'dist/run', seconds=120,
                               helper_directory=root / 'tools', input_backend='native-bridge')
        old_path = list(sys.path)
        prior_guard = sys.modules.get('multilingual_profile_guard')
        try:
            with patch.object(runner, 'ROOT', root), patch('builtins.__import__', guarded_import):
                try:
                    runner.run(args)
                except (RuntimeError, AssertionError) as error:
                    assert kind != 'success'
                    if kind == 'external-edit':
                        assert str(error) == 'Unowned installed modification; preserve and reconcile', str(error)
                    else:
                        assert str(error) == 'Injected failure after real configuration replacement'
                else:
                    assert kind == 'success'
        finally:
            sys.path[:] = old_path
            if prior_guard is None:
                sys.modules.pop('multilingual_profile_guard', None)
            else:
                sys.modules['multilingual_profile_guard'] = prior_guard
        assert len(observed) == 1
        for path, value in before.items():
            assert path.read_bytes() == (b'SIMULATED EXTERNAL OWNER EDIT' if kind == 'external-edit' and path == registry else value)
        if kind != 'external-edit':
            restored = json.loads((args.run / 'archive-restoration.json').read_bytes())
            assert restored['installedRuntimeRestored'] and restored['runtimeFilesAfter'] == restored['baselineRuntimeFiles']
            assert not restored['temporaryRuntimeRemoved']
        print('PASS:', kind, '(real JSON replacement/rollback; game and profile guards replaced)')


for case in ['success', 'failure', 'external-edit']:
    scenario(case)
