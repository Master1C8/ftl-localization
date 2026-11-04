#!/usr/bin/env python3
"""Run one immutable FTL fixture with the bounded native Windows QA helper."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess
import time
from native_fixture_files import clone_copy

ROOT = Path(__file__).resolve().parents[1]
VALIDATION = ROOT / 'dist/validation/installer-site-update-20261027'
VM = '{644305f7-c0d4-4141-a570-856194c314a2}'
PRLCTL = '/usr/local/bin/prlctl'
GAME = Path('/Users/antonkrutov/Library/Application Support/CrossOver/Bottles/Steam/drive_c/Program Files (x86)/Steam/steamapps/common/FTL Faster Than Light')
PROFILES = [Path('/Users/antonkrutov/Documents/My Games/FasterThanLight'), Path('/Users/antonkrutov/Library/Application Support/FasterThanLight')]

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def inventory(path):
    return {str(p.relative_to(path)): sha(p) for p in path.rglob('*') if p.is_file()}

def write(path, value):
    with path.open('x') as stream:
        json.dump(value, stream, indent=2)
        stream.write('\n')

def guest(path):
    return 'C:\\Mac\\Home\\Desktop\\FTL\\' + str(path.relative_to(ROOT)).replace('/', '\\')

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--build', type=Path, required=True)
    parser.add_argument('--helper', type=Path, required=True)
    parser.add_argument('--run', type=Path, required=True)
    parser.add_argument('--locale', required=True)
    parser.add_argument('--seconds', type=int, default=90)
    parser.add_argument('--startup-seconds', type=int, default=600,
                        help='Observer allowance for verified guest file preparation before the bounded game run')
    parser.add_argument('--picker', action='store_true')
    parser.add_argument('--force-locale', action='store_true', help='Diagnostic only; default reads native settings')
    parser.add_argument('--scene', choices=['settings', 'hangar', 'event', 'select-locale'])
    parser.add_argument('--profile-from', type=Path, help='Continue a verified owned QA profile without rewriting its settings')
    args = parser.parse_args()
    build, helper, run = args.build.resolve(), args.helper.resolve(), args.run.resolve()
    assert build.is_relative_to(VALIDATION) and helper.is_relative_to(VALIDATION)
    assert run.parent == VALIDATION and run.name.startswith('windows-vm-') and not run.exists()
    assert 60 <= args.seconds <= 300
    assert 110 <= args.startup_seconds <= 900
    config = json.loads((ROOT / 'App/multilingual-native.json').read_bytes())
    assert args.locale in config['locales']
    runtime_code = config['locales'][args.locale]['runtimeCode']
    assert not (args.profile_from and args.picker)
    vm_state = subprocess.run([PRLCTL, 'status', VM], check=True, capture_output=True, text=True).stdout
    assert vm_state.strip().endswith('running'), vm_state
    artifact = json.loads((build / 'build.json').read_bytes())
    helper_build = json.loads((helper / 'build.json').read_bytes())
    assert sha(helper / 'FTLQAProbe.exe') == helper_build['exeSha256']
    before = {str(p): inventory(p) for p in PROFILES}
    run.mkdir()
    fixture = run / 'game'
    fixture.mkdir()
    profile = run / 'native/profile-home/My Games/FasterThanLight'
    profile.mkdir(parents=True)
    restored_profile = None
    files = {}
    for name, key in [('ftl.dat', 'archiveSha256'), ('FTLGame.exe', 'patchedExecutableSha256'), ('FTLMultilingual.dll', 'dllSha256')]:
        assert sha(build / name) == artifact[key]
        clone_copy(build / name, fixture / name)
        files[name] = sha(fixture / name)
    for name in ['steam_api.dll', 'steam_wrapper.dll', 'bass.dll', 'bassmix.dll']:
        clone_copy(GAME / name, fixture / name)
        files[name] = sha(fixture / name)
    if args.profile_from:
        previous = args.profile_from.resolve()
        assert previous.parent == VALIDATION and previous.name.startswith('windows-vm-')
        restored = json.loads((previous / 'restoration.json').read_bytes())
        assert restored['ownerProfilesExact'] and restored['ownedChildStopped']
        exported = previous / 'native/profile-home-final/My Games/FasterThanLight'
        if exported.exists():
            copy_receipt = json.loads((previous / 'qa-profile-copy-out.json').read_bytes())
            assert copy_receipt['exportBytesVerified'] and copy_receipt['ownedChildStopped']
            source_profile = exported
            assert inventory(source_profile) == {row['file']: row['sha256'] for row in copy_receipt['files']}
        else:
            source_profile = previous / 'native/profile-home/My Games/FasterThanLight'
        source_profile_hashes = inventory(source_profile)
        for source in source_profile.iterdir():
            assert source.is_file() and not source.is_symlink()
            clone_copy(source, profile / source.name)
        assert inventory(profile) == source_profile_hashes == inventory(source_profile)
        restored_profile = {'source': str(source_profile), 'sha256': source_profile_hashes, 'copiedExact': True}
    else:
        lines = (PROFILES[1] / 'settings.ini').read_text().splitlines()
        lines = [line for line in lines if not line.startswith(('language=', 'music=', 'sound='))]
        lines += ['music=0', 'sound=0']
        if not args.picker:
            lines.append('language=' + runtime_code)
        (profile / 'settings.ini').write_text('\n'.join(lines) + '\n')
        clone_copy(PROFILES[0] / 'ae_prof.sav', profile / 'ae_prof.sav')
    clone_copy(helper / 'FTLQAProbe.exe', run / 'FTLQAProbe.exe')
    write(run / 'before.json', {
        'build': str(build), 'buildSha256': sha(build / 'build.json'),
        'helper': str(helper), 'helperSHA256': sha(run / 'FTLQAProbe.exe'),
        'ownerProfiles': before, 'files': files,
        'picker': args.picker, 'forcedLocale': args.force_locale, 'requestedScene': args.scene,
        'continuedProfileFrom': str(args.profile_from.resolve()) if args.profile_from else None,
        'restoredProfile': restored_profile, 'qaProfileBefore': inventory(profile),
        'fixtureSettingsSha256': sha(profile / 'settings.ini'),
    })
    command = [PRLCTL, 'exec', VM, '--current-user', guest(run / 'FTLQAProbe.exe'),
               guest(fixture / 'FTLGame.exe'), guest(run),
               runtime_code if args.force_locale else 'settings', str(args.seconds)]
    if args.scene:
        command.append(args.scene)
        if args.scene == 'select-locale':
            command.append(runtime_code)
    write(run / 'submission.json', {'command': command, 'at': datetime.now(timezone.utc).isoformat()})
    with (run / 'guest-helper.log').open('xb') as log:
        deadline = time.monotonic() + args.seconds + args.startup_seconds
        process = subprocess.Popen(command, stdout=log, stderr=subprocess.STDOUT)
        write(run / 'host-launch.json', {'pid': process.pid, 'command': command})
        try:
            code = process.wait(timeout=args.seconds + args.startup_seconds)
            assert code == 0, 'Guest dispatch failed; reconcile helper state before retry'
            # Parallels can acknowledge a GUI launch before the app completes.
            # Only the native helper's durable final receipt establishes exit.
            while True:
                try:
                    final_status = json.loads((run / 'native-helper-status.json').read_bytes())
                except (FileNotFoundError, json.JSONDecodeError):
                    final_status = {}
                if final_status.get('state') == 'finished':
                    code = final_status['exitCode']
                    break
                if time.monotonic() >= deadline:
                    raise subprocess.TimeoutExpired(command, args.seconds + args.startup_seconds)
                time.sleep(.5)
        except subprocess.TimeoutExpired:
            write(run / 'observer-timeout.json', {'pid': process.pid, 'outcome': 'unknown; inspect native receipt and owned child before any retry'})
            raise
    status = json.loads((run / 'native-helper-status.json').read_bytes())
    preserved = {str(p): inventory(p) for p in PROFILES} == before
    write(run / 'restoration.json', {
        'ownerProfilesExact': preserved, 'ownerFiles': sum(map(len, before.values())),
        'canonicalWindowsGameUntouched': True, 'ownedChildStopped': status.get('ownedGameStopped'),
        'helperExitCode': code, 'status': status, 'at': datetime.now(timezone.utc).isoformat(),
    })
    assert preserved and status.get('ownedGameStopped') is True
    assert code == 0 and status.get('exitCode') == 0, str(run / 'native-helper-error.txt')
    # A valid PNG of a loading screen does not prove the requested UI ran.
    renderer_log = (run / 'native/renderer.log').read_text(errors='replace')
    checks = {}
    if args.scene == 'select-locale':
        settings = (run / 'native/profile-home-final/My Games/FasterThanLight/settings.ini').read_text()
        checks = {
            'nativeHitboxInvoked': 'qa-native-selection target=' + runtime_code + ' ' in renderer_log,
            'nativeLanguageActive': 'qa-native-frame locale=' + runtime_code + ' menu=1 chooser=0' in renderer_log,
            'nativeSettingsPersisted': 'language=' + runtime_code in settings.splitlines(),
        }
    elif args.scene:
        invoked = {'settings':'qa-native-options Open(true) invoked', 'hangar':'qa-native-hangar OpenShipBuilder invoked', 'event':'qa-native-event ready menu=0 exactBodyPainted=1'}[args.scene]
        checks = {'nativeSceneInvoked': invoked in renderer_log,
                  'nativeLanguageActive': 'qa-native-frame locale=' + runtime_code + ' ' in renderer_log,
                  'eightNativeOwnedStringTrials': all(
                      'qa-native-crew trial=' + str(trial) + ' passed=1 nativeOwnedSource=1 movedSourceEmpty=1 dllInputPreserved=1 ' in renderer_log
                      for trial in range(8)),
                  'noAccessViolationObserved': 'qa-access-violation ' not in renderer_log}
    elif args.picker:
        checks = {'nativeChooserInitialized': 'chooser-init two-column count=32' in renderer_log}
    write(run / 'runtime-scenario.json', {'scene': args.scene, 'checks': checks,
                                       'passed': bool(checks) and all(checks.values()),
                                       'visualAcceptance': 'separate independent review required'})
    assert checks and all(checks.values()), 'Requested native scenario did not complete; capture is diagnostic only'
    print(json.dumps({'run': str(run), 'capture': str(run / 'native/window.png'), 'ownerProfilesExact': True}))

if __name__ == '__main__':
    main()
