#!/usr/bin/env python3
"""Reconcile a completed immutable Windows probe without launching a process."""
import argparse
import json
from pathlib import Path
from run_windows_vm_probe import ROOT, VALIDATION, PROFILES, inventory, sha, write


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', type=Path, required=True)
    args = parser.parse_args()
    run = args.run.resolve()
    assert run.parent == VALIDATION and run.name.startswith('windows-vm-')
    before = json.loads((run / 'before.json').read_bytes())
    status = json.loads((run / 'native-helper-status.json').read_bytes())
    assert status.get('state') == 'finished', 'Existing helper still owns this run; do not retry'
    assert status.get('ownedGameStopped') is True, 'Owned game exit remains unverified'
    assert sha(run / 'FTLQAProbe.exe') == before['helperSHA256']
    assert sha(Path(before['build']) / 'build.json') == before['buildSha256']
    preserved = {str(p): inventory(p) for p in PROFILES} == before['ownerProfiles']
    result = {'ownerProfilesExact': preserved, 'ownedChildStopped': True,
              'helperExitCode': status.get('exitCode'), 'status': status,
              'observerReconciled': True, 'newLaunchPerformed': False}
    write(run / 'restoration-reconciled.json', result)
    assert preserved, 'Owner-profile bytes changed; preserve all evidence'
    assert status.get('exitCode') == 0, 'Helper failed; inspect its exact error and receipts'
    settings = run / 'native/profile-home/My Games/FasterThanLight/settings.ini'
    assert sha(settings) == before['fixtureSettingsSha256']
    selection = [s.removeprefix('language=') for s in settings.read_text().splitlines()
                 if s.startswith('language=')]
    assert len(selection) == 1, 'This reconciliation requires an explicit configured locale'
    locale = selection[0]
    scene = before['requestedScene']
    marker = {'settings': 'qa-native-options Open(true) invoked',
              'hangar': 'qa-native-hangar OpenShipBuilder invoked',
              'event': 'qa-native-event ready menu=0 exactBodyPainted=1'}[scene]
    log = (run / 'native/renderer.log').read_text(errors='replace')
    checks = {'nativeSceneInvoked': marker in log,
              'nativeLanguageActive': 'qa-native-frame locale=' + locale + ' ' in log,
              'eightNativeOwnedStringTrials': all(
                  f'qa-native-crew trial={trial} passed=1 nativeOwnedSource=1 movedSourceEmpty=1 dllInputPreserved=1 ' in log
                  for trial in range(8)),
              'noAccessViolationObserved': 'qa-access-violation ' not in log}
    write(run / 'runtime-scenario-reconciled.json', {
        'scene': scene, 'checks': checks, 'passed': all(checks.values()),
        'visualAcceptance': 'separate independent review required'})
    assert all(checks.values()), 'Requested native scenario did not complete; diagnostic capture only'
    print(json.dumps({'run': str(run), 'locale': locale, 'checks': checks,
                      'ownerProfilesExact': True, 'newLaunchPerformed': False}))


if __name__ == '__main__':
    main()
