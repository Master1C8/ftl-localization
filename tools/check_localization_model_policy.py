#!/usr/bin/env python3
"""Verify model rejection before requests; never call a model or provider."""
import json
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch

import continue_locale_queue
import prepare_locale_run
import run_locale_queue
from localization_model_policy import require_localization_model


def main():
    assert require_localization_model('gpt-6.1-sol', 'high') == ('gpt-6.1-sol', 'high')
    for bad in ['gpt-6-astra', 'GPT-6-ASTRA', 'provider/Astra-latest', 'gpt-6-astra-2026-10-25', 'unknown-alias', None, '']:
        try:
            require_localization_model(bad, 'high')
        except ValueError as error:
            assert 'Astra' in str(error) if bad and 'astra' in bad.casefold() else 'model' in str(error)
        else:
            raise AssertionError('Prohibited/unverified model accepted: ' + str(bad))
    with tempfile.TemporaryDirectory() as temporary:
        run = Path(temporary)
        (run / 'manifest.json').write_text(json.dumps({'model':'gpt-6-astra', 'reasoningEffort':'high', 'originalRun':'missing-original'}))
        calls = [
            (prepare_locale_run.main, ['prepare_locale_run.py','--model','gpt-6-astra','--reasoning','high']),
            (run_locale_queue.main, ['run_locale_queue.py',str(run)]),
            (continue_locale_queue.main, ['continue_locale_queue.py',str(run)]),
        ]
        for function, argv in calls:
            with patch.object(sys, 'argv', argv), patch('subprocess.Popen') as launch:
                try:
                    function()
                except ValueError as error:
                    assert 'NEVER use Astra' in str(error), (argv, str(error))
                else:
                    raise AssertionError('Launcher did not reject Astra: ' + argv[0])
                launch.assert_not_called()
            assert not (run / 'state.json').exists(), 'Astra rejection must precede queue writes'
    print(json.dumps({'status':'pass', 'positiveControl':'Explicit gpt-6.1-sol/high accepted',
                      'negativeControls':'Astra case/version/provider variants, unverified aliases and missing selection rejected',
                      'launchBoundaries':['prompt preparation','initial six-slot supervisor','checkpoint continuation supervisor'],
                      'proof':'All three reject Astra for the intended model-policy reason before Popen or queue-state writes',
                      'boundary':'Local guards and mocked process creation only. Zero model/provider requests.'}, indent=2))


if __name__ == '__main__':
    main()
