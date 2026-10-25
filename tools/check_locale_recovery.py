#!/usr/bin/env python3
"""Recovery scope, stop ownership and model guards; zero model requests."""
import json
import os
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
from unittest.mock import patch

import recover_locale_queue as queue


def main():
    config = {'locales': {'vi': {'pins': {}}, 'hu': {'pins': {}}}, 'pins': {}, 'referencePins': {}}
    assert queue.selected_locale_order(config, {'onlyLocales': ['hu']}) == ['hu']
    assert queue.selected_locale_order(config, {}) == ['vi', 'hu']
    for only in [[], ['unknown'], ['hu', 'hu']]:
        try:
            queue.selected_locale_order(config, {'onlyLocales': only})
        except AssertionError:
            pass
        else:
            raise AssertionError('Invalid recovery scope accepted')
    with tempfile.TemporaryDirectory() as temporary:
        root = Path(temporary)
        prior = root / 'prior'
        prior.mkdir()
        (prior / 'state.json').write_text(json.dumps({'state': 'needs-attention', 'supervisorPid': os.getpid(), 'jobs': []}))
        with patch.object(queue.subprocess, 'run', return_value=SimpleNamespace(stdout='python tools/continue_locale_queue.py ' + str(prior))):
            ready, reason = queue.original_ready(prior)
            assert not ready and 'not exited' in reason
        with patch.object(queue.subprocess, 'run', return_value=SimpleNamespace(stdout='')):
            assert queue.original_ready(prior)[0]
        # An intervening owner stop cancels this waiting recovery without requests.
        (prior / 'state.json').write_text(json.dumps({'state': 'stopped-by-owner', 'supervisorPid': os.getpid(), 'jobs': []}))
        (root / 'localization').mkdir()
        (root / 'localization/multilingual.json').write_text(json.dumps(config))
        run = root / 'recovery'
        run.mkdir()
        manifest = {'originalRun': 'prior', 'model': 'gpt-6.1-sol', 'reasoningEffort': 'high',
                    'ownerAuthorizedResume': False, 'pins': {}, 'onlyLocales': ['hu']}
        (run / 'manifest.json').write_text(json.dumps(manifest))
        with patch.object(queue, 'ROOT', root), patch.object(sys, 'argv', ['recover_locale_queue.py', str(run)]), patch.object(queue.subprocess, 'run', return_value=SimpleNamespace(stdout='')), patch('subprocess.Popen') as launch:
            queue.main()
            launch.assert_not_called()
        assert json.loads((run / 'state.json').read_bytes())['state'] == 'cancelled-by-owner-stop'
        bad = root / 'prohibited'
        bad.mkdir()
        (bad / 'manifest.json').write_text(json.dumps({**manifest, 'model': 'gpt-6-astra'}))
        with patch.object(queue, 'ROOT', root), patch.object(sys, 'argv', ['recover_locale_queue.py', str(bad)]), patch.object(queue.subprocess, 'run', return_value=SimpleNamespace(stdout='')), patch('subprocess.Popen') as launch:
            try:
                queue.main()
            except ValueError as error:
                assert 'NEVER use Astra' in str(error)
            else:
                raise AssertionError('Astra recovery was accepted')
            launch.assert_not_called()
        assert not (bad / 'state.json').exists()
    print(json.dumps({'status': 'pass', 'checks': ['Canonical catalog retained; recovery selects only hu',
                      'Unknown, empty and duplicate scope rejected', 'Live continuation observer blocks recovery; quiescent control permits it',
                      'Intervening owner stop cancels recovery with zero launches', 'Astra rejected before process creation/state writes'],
                      'boundary': 'Synthetic local state and mocked process inventory/creation only; no CLI model requests or translation acceptance.'}, indent=2))


if __name__ == '__main__':
    main()
