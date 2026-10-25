#!/usr/bin/env python3
"""Focused continuation guards; synthetic fixtures, never launch Codex."""
import json
import os
from pathlib import Path
from types import SimpleNamespace
import tempfile
from unittest.mock import patch

import continue_locale_queue as queue


def main():
    with tempfile.TemporaryDirectory() as temporary:
        root = Path(temporary)
        original = root / 'original'
        original.mkdir()
        state = {'state': 'needs-attention', 'supervisorPid': os.getpid(),
                 'jobs': [{'state': 'queued'}]}
        (original / 'state.json').write_text(json.dumps(state))
        ready, reason = queue.original_ready(original)
        assert not ready and 'active or queued' in reason
        state['jobs'][0]['state'] = 'needs-attention'
        (original / 'state.json').write_text(json.dumps(state))
        with patch.object(queue.subprocess, 'run', return_value=SimpleNamespace(stdout='python tools/run_locale_queue.py ' + str(original))):
            ready, reason = queue.original_ready(original)
            assert not ready and 'not exited' in reason
        # Only the observer-liveness condition differs from the preceding negative control.
        with patch.object(queue.subprocess, 'run', return_value=SimpleNamespace(stdout='')):
            ready, reason = queue.original_ready(original)
            assert ready and 'every child exit' in reason
        state['state'] = 'stopped-by-owner'
        (original / 'state.json').write_text(json.dumps(state))
        with patch.object(queue.subprocess, 'run', return_value=SimpleNamespace(stdout='')):
            assert not queue.original_ready(original)[0], 'Old stop is not automatic resume authority'
            assert queue.original_ready(original, allow_owner_stopped=True)[0], 'Explicit new owner resume must permit a quiescent stopped run'
        with patch.object(queue, 'ROOT', root):
            folder = root / 'localization/test'
            (folder / 'batches').mkdir(parents=True)
            (folder / 'audit').mkdir()
            pairs = folder / 'batches/001.json'
            pairs.write_text(json.dumps([['test-alias', 'Target fixture']]))
            before = queue.progress('test')
            (folder / 'checkpoint.json').write_text(json.dumps({'updatedAt': 'new timestamp'}))
            (folder / 'audit/manifest.json').write_text(json.dumps({'updatedAt': 'new timestamp'}))
            assert queue.progress('test') == before, 'Status-only writes must not justify retry'
            pairs.write_text(json.dumps([['test-alias', 'Changed target fixture']]))
            assert queue.progress('test') != before
            before_supplement = queue.progress('test')
            (folder / 'special-scene-supplement-001.json').write_text(json.dumps({'cases':[{'id':'test-case','reviewed':True,'targetRows':[{'id':'test-id','target':'Target fixture'}]}]}))
            assert queue.progress('test') != before_supplement, 'Actual supplemental decision evidence must survive continuation scheduling'
            assert not queue.author_complete('test'), 'Missing author result must not pass'
            (folder / 'author-result.json').write_text(json.dumps({'status': 'author-complete', 'authoredUnits': 5496, 'fullSemanticReviewedUnits': 5496}))
            assert not queue.author_complete('test'), 'Counters without required artifacts must not pass'
    print(json.dumps({'status': 'pass', 'checks': [
        'Original queued work blocks takeover', 'Terminal state with live original observer blocks takeover',
        'Quiescent positive control enables takeover', 'Checkpoint/manifest timestamps are not material progress',
        'Changed authored target is material scheduling progress', 'Missing result or artifacts cannot pass author gate'],
        'boundary': 'Synthetic local state/files and mocked process inventory only; no CLI jobs, model calls, game execution or editorial acceptance.'}, indent=2))


if __name__ == '__main__':
    main()
