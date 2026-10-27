#!/usr/bin/env python3
"""Exercise the delivered app CLI in non-runnable, task-owned game fixtures."""
from pathlib import Path
import hashlib
import json
import plistlib
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]
RUN = ROOT / 'dist/validation/installer-site-update-20261027/macos-delivered-121'
GAME = Path('/Users/antonkrutov/Library/Application Support/Steam/steamapps/common/FTL Faster Than Light')
PROFILE = Path('/Users/antonkrutov/Library/Application Support/FasterThanLight')
NEW = ROOT / 'dist/FTL VN Revival Installer 1.2.1.app/Contents/MacOS/FTL Translation Installer'
OLD = ROOT / 'dist/FTL русский VN Installer 1.1.4.app/Contents/MacOS/FTL Translation Installer'
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
sources = {
    'Contents/Resources/ftl.dat': GAME / '.vnrevival-ftl-ru/original-2f2d7107ced7498af188016fc2944e29572d9065119482803e094fc80b306b1d.dat',
    'Contents/MacOS/FTL': GAME / '.vnrevival-ftl-ru/original-executable-3bf3ea9dedc7a22b3ca3661cd7a6a2e4e218f5cadc96d23991517393f33b3003.bin',
}
expected = {
    'Contents/Resources/ftl.dat': 'b32eb3244190e771a73c1e8afd89944439898433a4c33cc5b3bd4cdd361310b3',
    'Contents/MacOS/FTL': '13b973b5134756047f1310c24cb3cfa520a192aae142b3803a5d6c1c92965ef4',
    'Contents/Resources/VNRevival/FTLMultilingual.dylib': 'a52636ca398e2713a24acd0f29aaeb396d20d91f8a26b2385e2db0d8cb857a95',
    'Contents/Resources/VNRevival/multilingual-native.json': '414b9f509e447b609d1eb5478a540e826618350f25995ee6e0311f8373243249',
}

def inventory(root):
    return {str(p.relative_to(root)): sha(p) for p in sorted(root.rglob('*')) if p.is_file()}

def call(app, *args):
    result = subprocess.run([str(app), *map(str, args)], text=True, capture_output=True)
    assert result.returncode == 0, (result.returncode, result.stderr, result.stdout)
    return json.loads(result.stdout)

def main():
    assert not RUN.exists()
    before = inventory(PROFILE)
    original_game = {name: sha(GAME / 'FTL.app' / name) for name in expected}
    RUN.mkdir()
    report = {'package': call(NEW, '--check-package'), 'scenarios': {}}
    for scenario in ['fresh', 'legacy-upgrade']:
        game = RUN / scenario / 'FTL.app'
        for target, source in sources.items():
            output = game / target
            output.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, output)
        (game / 'Contents/Info.plist').write_bytes(plistlib.dumps({'CFBundleExecutable': 'FTL', 'CFBundleShortVersionString': '1.6.13'}))
        sentinel = game.parent / 'owner-save.sav'
        sentinel.write_bytes(b'Task-owned sentinel: installer must never target saves.\n')
        sentinel_before = sha(sentinel)
        legacy = call(OLD, '--install', '--game', game) if scenario == 'legacy-upgrade' else None
        backups_before = inventory(game.parent / '.vnrevival-ftl-ru') if legacy else None
        installed = call(NEW, '--install', '--game', game)
        assert {name: sha(game / name) for name in expected} == expected
        after = {name: (sha(game / name), (game / name).stat().st_mtime_ns) for name in expected}
        repeat = call(NEW, '--install', '--game', game)
        assert {name: (sha(game / name), (game / name).stat().st_mtime_ns) for name in expected} == after
        assert sha(sentinel) == sentinel_before
        if legacy:
            # Receipt ownership changes on upgrade; original backup bytes do not.
            backups_after = inventory(game.parent / '.vnrevival-ftl-ru')
            for name, digest in backups_before.items():
                if name.startswith('original-'):
                    assert backups_after[name] == digest
        for source in sources.values():
            assert sha(game.parent / '.vnrevival-ftl-ru' / source.name) == sha(source)
        report['scenarios'][scenario] = {'legacy': legacy, 'installed': installed, 'repeat': repeat, 'fourDeliveredComponentsExact': True, 'repeatHashesAndMtimesExact': True, 'saveSentinelPreserved': True, 'originalBackupsVerified': True, 'legacyOriginalBackupsPreserved': True if legacy else 'not-applicable'}
    assert inventory(PROFILE) == before
    assert {name: sha(GAME / 'FTL.app' / name) for name in expected} == original_game
    report.update(ownerProfileFilesPreserved=len(before), installedGameUnchanged=True, runtime='No game process launched; fixture CLI verifies delivered installer, not rendering. Rendering acceptance is bound separately to the same four component hashes.')
    (RUN / 'verification.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps(report, ensure_ascii=False, indent=2))

if __name__ == '__main__':
    main()
