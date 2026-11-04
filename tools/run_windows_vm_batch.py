#!/usr/bin/env python3
"""Run one immutable, bounded Windows scene matrix with a temporary QA bridge."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import struct
import subprocess
import time
from native_fixture_files import clone_copy
from run_windows_vm_probe import ROOT, VALIDATION, VM, PRLCTL, GAME, PROFILES, guest, inventory, sha, write


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--build', type=Path, required=True)
    parser.add_argument('--helper', type=Path, required=True)
    parser.add_argument('--plan', type=Path, required=True)
    parser.add_argument('--run', type=Path, required=True)
    parser.add_argument('--seconds', type=int, default=300)
    args = parser.parse_args()
    build, helper, plan_path, run = [p.resolve() for p in [args.build, args.helper, args.plan, args.run]]
    assert all(p.is_relative_to(VALIDATION) for p in [build, helper, plan_path])
    assert run.parent == VALIDATION and run.name.startswith('windows-vm-') and not run.exists()
    assert 60 <= args.seconds <= 300
    config = json.loads((ROOT / 'App/multilingual-native.json').read_bytes())
    plan = json.loads(plan_path.read_bytes())
    assert plan['schemaVersion'] == 1 and 1 <= len(plan['entries']) <= 128
    filenames, lines = set(), []
    event_started = False
    event_locale = None
    for entry in plan['entries']:
        locale = entry['locale']
        assert locale in config['locales'] and entry['runtimeCode'] == config['locales'][locale]['runtimeCode']
        scene, filename = entry['scene'], entry['filename']
        assert scene in ['chooser', 'settings', 'hangar', 'tooltip', 'event', 'hud']
        assert filename.startswith(locale + '-') and filename.endswith('.png') and '/' not in filename and '\\' not in filename and '..' not in filename
        assert filename not in filenames
        filenames.add(filename)
        assert not event_started or (scene in ['event', 'hud'] and locale == event_locale), 'Cached native event requires a fresh game per locale'
        assert scene != 'hud' or (lines and plan['entries'][len(lines)-1]['scene'] == 'event')
        event_started |= scene == 'event'
        if scene == 'event':
            event_locale = locale
        line = entry['runtimeCode'] + ' ' + scene + ' ' + filename
        if scene == 'hud' and entry.get('nativeChoiceIndex') == 0:
            assert 'x' not in entry and 'y' not in entry
        elif scene in ['tooltip', 'hud']:
            assert isinstance(entry['x'], int) and isinstance(entry['y'], int)
            assert 0 <= entry['x'] < 1280 and 0 <= entry['y'] < 720
            line += ' ' + str(entry['x']) + ' ' + str(entry['y'])
        lines.append(line)
    state = subprocess.run([PRLCTL, 'status', VM], check=True, capture_output=True, text=True).stdout
    assert state.strip().endswith('running'), state
    artifact = json.loads((build / 'build.json').read_bytes())
    helper_build = json.loads((helper / 'build.json').read_bytes())
    assert artifact.get('qaBatch') is True and helper_build.get('batch') is True
    assert sha(helper / 'FTLQABatch.exe') == helper_build['exeSha256']
    before = {str(p): inventory(p) for p in PROFILES}
    run.mkdir()
    (run / 'host-driver.py').write_bytes(Path(__file__).read_bytes())
    (run / 'plan.json').write_bytes(plan_path.read_bytes())
    (run / 'batch-plan.txt').write_text('\n'.join(lines) + '\n')
    fixture = run / 'game'
    fixture.mkdir()
    files = {}
    for name, key in [('ftl.dat', 'archiveSha256'), ('FTLGame.exe', 'patchedExecutableSha256'), ('FTLMultilingual.dll', 'dllSha256')]:
        assert sha(build / name) == artifact[key]
        clone_copy(build / name, fixture / name)
        files[name] = sha(fixture / name)
    for name in ['steam_api.dll', 'steam_wrapper.dll', 'bass.dll', 'bassmix.dll']:
        clone_copy(GAME / name, fixture / name)
        files[name] = sha(fixture / name)
    profile = run / 'native/profile-home/My Games/FasterThanLight'
    profile.mkdir(parents=True)
    settings = (PROFILES[1] / 'settings.ini').read_text().splitlines()
    settings = [s for s in settings if not s.startswith(('language=', 'music=', 'sound='))]
    settings += ['music=0', 'sound=0', 'language=' + plan['entries'][0]['runtimeCode']]
    (profile / 'settings.ini').write_text('\n'.join(settings) + '\n')
    clone_copy(PROFILES[0] / 'ae_prof.sav', profile / 'ae_prof.sav')
    clone_copy(helper / 'FTLQABatch.exe', run / 'FTLQABatch.exe')
    write(run / 'before.json', {'ownerProfiles': before, 'files': files,
        'build': str(build), 'buildSha256': sha(build / 'build.json'),
        'helper': str(helper), 'helperSHA256': sha(run / 'FTLQABatch.exe'),
        'planSha256': sha(run / 'plan.json'), 'commandPlanSha256': sha(run / 'batch-plan.txt'),
        'expectedFrames': len(lines), 'fixtureSettingsSha256': sha(profile / 'settings.ini'),
        'qaBridge': 'Temporary compile-time diagnostic command channel; product renderer/text/resources are not replaced by mocks; this DLL is rejected by packaging'})
    command = [PRLCTL, 'exec', VM, '--current-user', guest(run / 'FTLQABatch.exe'),
               guest(fixture / 'FTLGame.exe'), guest(run), 'settings', str(args.seconds)]
    write(run / 'submission.json', {'command': command, 'at': datetime.now(timezone.utc).isoformat()})
    allowance = 600 + args.seconds + len(lines) * 70
    deadline = time.monotonic() + allowance
    with (run / 'guest-helper.log').open('xb') as log:
        process = subprocess.Popen(command, stdout=log, stderr=subprocess.STDOUT)
        write(run / 'host-launch.json', {'pid': process.pid, 'command': command, 'allowanceSeconds': allowance})
        try:
            assert process.wait(timeout=allowance) == 0, 'GUI dispatch failed; reconcile native receipt'
            while True:
                try:
                    status = json.loads((run / 'native-helper-status.json').read_bytes())
                except (FileNotFoundError, json.JSONDecodeError):
                    status = {}
                if status.get('state') == 'finished':
                    break
                if time.monotonic() >= deadline:
                    raise subprocess.TimeoutExpired(command, allowance)
                time.sleep(.5)
        except subprocess.TimeoutExpired:
            write(run / 'observer-timeout.json', {'pid': process.pid, 'outcome': 'unknown; reconcile existing native helper, child and partial frames before any retry'})
            raise
    preserved = {str(p): inventory(p) for p in PROFILES} == before
    write(run / 'restoration.json', {'ownerProfilesExact': preserved, 'ownerFiles': sum(map(len, before.values())),
        'canonicalWindowsGameUntouched': True, 'ownedChildStopped': status.get('ownedGameStopped'),
        'helperExitCode': status.get('exitCode'), 'status': status})
    assert preserved and status.get('ownedGameStopped') is True
    assert status.get('exitCode') == 0 and status.get('completed') == len(lines), str(run / 'native-helper-error.txt')
    receipt = json.loads((run / 'batch-plan-native.json').read_bytes())
    assert receipt['sha256'] == sha(run / 'batch-plan.txt') and receipt['commands'] == len(lines)
    log = (run / 'native/renderer.log').read_text(errors='replace')
    assert 'qa-access-violation ' not in log
    frames = []
    for serial, entry in enumerate(plan['entries'], 1):
        marker = f"qa-batch-ready serial={serial} locale={entry['runtimeCode']} scene={entry['scene']} nativeState=1 sourceTextPainted=1"
        assert marker in log
        image = run / 'native' / entry['filename']
        data = image.read_bytes()
        assert data[:8] == b'\x89PNG\r\n\x1a\n'
        width, height = struct.unpack('>II', data[16:24])
        assert (width, height) == (1280, 720)
        frames.append({**entry, 'sha256': sha(image), 'width': width, 'height': height})
    write(run / 'runtime-scenario.json', {'passed': True, 'frames': frames,
        'sourceLocaleSelectionAndNativeState': 'verified separately for every command',
        'visualAcceptance': 'pending fresh per-frame review'})
    print(json.dumps({'run': str(run), 'frames': len(frames), 'ownerProfilesExact': True,
                      'visualAcceptance': 'pending'}))


if __name__ == '__main__':
    main()
