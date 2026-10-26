#!/usr/bin/env python3
"""Dispatcher regression checks; no translation/model requests."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from unittest.mock import patch
from types import SimpleNamespace

import priority_locale_queue as queue


def rejected(action, message):
    try:
        action()
    except (AssertionError, ValueError) as error:
        assert message in str(error), str(error)
    else:
        raise AssertionError('Expected rejection: ' + message)


def main():
    # The five/six boundary uses the same launch guard as real process creation.
    live = {str(i): {'job': {'pid': i}} for i in range(1, 7)}
    assert not queue.launch_allowed(live, {i: 'CLI' for i in range(1, 7)})
    del live['6']
    assert queue.launch_allowed(live, {i: 'CLI' for i in range(1, 6)})
    rejected(lambda: queue.launch_allowed(live, {8: 'unowned'}), 'Unowned FTL CLI')
    assert queue.successor_pending([('hu', 'author'), ('fil', 'review')], 'ro', 'repair')[0] == ('hu', 'author')
    config = {'locales': dict.fromkeys(['ro', 'hu', 'id', 'bg'])}
    with patch.object(queue, 'accepted', return_value=False), patch.object(queue.q, 'author_complete', return_value=False):
        pending = queue.initial_pending(config, ['ro', 'bg'], ['hu'])
        assert pending == [('hu', 'author'), ('id', 'author')]
    rejected(lambda: queue.initial_pending(config, ['ro', 'ro'], ['hu']), 'Two active')
    info = {'stat': 'S', 'started': 'start1', 'command': 'expected CLI'}
    job = {'processIdentity': dict(info)}
    assert queue.matches_worker(info, job)
    assert not queue.matches_worker({**info, 'stat': 'Z'}, job)
    rejected(lambda: queue.matches_worker({**info, 'started': 'start2'}, job), 'PID reused')
    # Real OS probe: an unchanged ordinary child survives observation and is not relaunched.
    process = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(30)'])
    try:
        actual = queue.inspect_process(process.pid)
        assert queue.alive(actual)
        assert queue.matches_worker(actual, {'processIdentity': actual})
    finally:
        process.terminate()
        process.wait(timeout=5)
    assert queue.inspect_process(process.pid) is None
    with tempfile.TemporaryDirectory() as temporary:
        root = Path(temporary).resolve()
        folder = root / 'localization/accepted/generated'
        folder.mkdir(parents=True)
        (folder / 'manifest.json').write_text('accepted artifact')
        digest = queue.q.sha((folder / 'manifest.json').read_bytes())
        for binding in [{'artifactManifestSha256': digest}, {'generatedManifestSha256': digest},
                        {'sourceGlossaryArtifactClosureHashes': {'localization/accepted/generated/manifest.json': digest}}]:
            result = root / 'localization/accepted/review-result.json'
            result.write_text(json.dumps({'status': 'clean', **binding}))
            with patch.object(queue, 'ROOT', root):
                assert queue.accepted('accepted')
                (folder / 'manifest.json').write_text('changed artifact')
                assert not queue.accepted('accepted')
                (folder / 'manifest.json').write_text('accepted artifact')
        result.write_text(json.dumps({'status': 'clean', 'artifactManifestSha256': digest,
                                      'generatedManifestSha256': 'conflicting'}))
        with patch.object(queue, 'ROOT', root):
            assert not queue.accepted('accepted')
        events = root / 'events.jsonl'
        events.write_text('{"type":"turn.completed","usage":{}}\n')
        assert queue.completed_cli(events)
        events.write_text(events.read_text() + '{"type":"turn.failed"}\n')
        assert not queue.completed_cli(events)
        # Positive approved-model control reaches the normal prerequisites; Astra
        # and aliases fail at the model boundary before state/process creation.
        config = {'pins': {}, 'referencePins': {}, 'locales': {'hu': {'pins': {}}}}
        (root / 'localization').mkdir(exist_ok=True)
        (root / 'localization/multilingual.json').write_text(json.dumps(config))
        for model, expected in [('gpt-6-astra', 'NEVER use Astra'), ('provider/ASTRA-v2', 'NEVER use Astra'),
                                ('default', 'Unverified'), ('gpt-6.1-sol', 'Six-slot invariant')]:
            run = root / model.replace('/', '-')
            run.mkdir()
            manifest = {'model': model, 'reasoningEffort': 'high', 'parallelLimit': 6,
                        'priorityLocales': ['hu'], 'pins': {}, 'dispatchLock': 'lock'}
            (run / 'manifest.json').write_text(json.dumps(manifest))
            snapshot = b'{"jobs":[]}'
            (run / 'snapshot.json').write_bytes(snapshot)
            adoption = {'dispatchers': [], 'jobs': [], 'originalRun': 'prior',
                        'originalStateSnapshot': str((run / 'snapshot.json').relative_to(root)),
                        'originalStateSha256': queue.q.sha(snapshot)}
            (run / 'adoption.json').write_text(json.dumps(adoption))
            (run / 'control.json').write_text('{"dispatchEnabled":true}')
            with patch.object(queue, 'ROOT', root), patch.object(queue.q, 'ROOT', root), \
                 patch.object(sys, 'argv', ['priority_locale_queue.py', str(run)]), \
                 patch.object(queue, 'initial_pending', return_value=[('hu', 'author')]), \
                 patch.object(queue, 'launch_allowed', side_effect=AssertionError('Six-slot invariant')), \
                 patch.object(queue, 'cli_inventory', return_value={}), patch.object(queue.subprocess, 'Popen') as launch:
                rejected(queue.main, expected)
                launch.assert_not_called()
            assert (run / 'state.json').exists() == (model == 'gpt-6.1-sol')
        # Exercise the actual dispatch loop: six inherited workers, one exits,
        # and Hungarian is the only newly launched CLI, in that released slot.
        run = root / 'handoff'
        run.mkdir()
        (run / 'brief.txt').write_text('Keep existing Hungarian batches; Sol/high only.')
        manifest = {'model': 'gpt-6.1-sol', 'reasoningEffort': 'high', 'parallelLimit': 6,
                    'priorityLocales': ['hu'], 'pins': {}, 'dispatchLock': 'handoff.lock',
                    'codexExecutable': '/explicit/codex', 'resumeBrief': 'handoff/brief.txt'}
        (run / 'manifest.json').write_text(json.dumps(manifest))
        (run / 'control.json').write_text('{"dispatchEnabled":true}')
        jobs = [{'id': 'author-x' + str(i), 'locale': 'x' + str(i), 'role': 'author',
                 'pid': i, 'state': 'running', 'beforeProgress': {},
                 'processIdentity': {'started': 'original', 'command': 'worker ' + str(i)}}
                for i in range(1, 7)]
        snapshot = json.dumps({'jobs': jobs}).encode()
        (run / 'snapshot.json').write_bytes(snapshot)
        adoption = {'dispatchers': [], 'jobs': jobs, 'originalRun': 'prior',
                    'originalStateSnapshot': 'handoff/snapshot.json', 'originalStateSha256': queue.q.sha(snapshot)}
        (run / 'adoption.json').write_text(json.dumps(adoption))
        config['locales'] = dict.fromkeys(['hu', *[j['locale'] for j in jobs]], {'pins': {}})
        (root / 'localization/multilingual.json').write_text(json.dumps(config))
        checks = {i: 0 for i in range(1, 7)}
        def observe(pid):
            checks[pid] += 1
            if pid == 1 and checks[pid] > 1:
                return None
            return {'stat': 'S', 'started': 'original', 'command': 'worker ' + str(pid)}
        def finished(item, pending, run):
            item['job']['state'] = 'finished'
            item['job']['usage'] = None
            return pending
        class EndIteration(Exception):
            pass
        with patch.object(queue, 'ROOT', root), patch.object(queue.q, 'ROOT', root), \
             patch.object(sys, 'argv', ['priority_locale_queue.py', str(run)]), \
             patch.object(queue, 'inspect_process', side_effect=observe), \
             patch.object(queue, 'accepted', return_value=False), \
             patch.object(queue.q, 'author_complete', return_value=False), \
             patch.object(queue.q, 'progress', return_value={}), \
             patch.object(queue.q, 'brief', return_value='Fresh bounded worker prompt.'), \
             patch.object(queue, 'finish', side_effect=finished), \
             patch.object(queue, 'cli_inventory', return_value={i: 'worker' for i in range(2, 7)}), \
             patch.object(queue.time, 'sleep', side_effect=EndIteration), \
             patch.object(queue.subprocess, 'Popen', return_value=SimpleNamespace(pid=99)) as launch:
            try:
                queue.main()
            except EndIteration:
                pass
            assert launch.call_count == 1
            command = launch.call_args.args[0]
            assert command[command.index('-m') + 1] == 'gpt-6.1-sol'
            assert 'model_reasoning_effort="high"' in command
        state = json.loads((run / 'state.json').read_text())
        assert state['jobs'][-1]['locale'] == 'hu'
        assert sum(j['state'] == 'running' for j in state['jobs']) == 6
    print(json.dumps({'status': 'pass', 'checks': [
        'No seventh CLI; five permits exactly the next launch; unowned CLI fails closed',
        'Hungarian stays first while inherited jobs finish; active locales are not duplicated',
        'Actual dispatcher loop adopts six, observes one exit and launches only Hungarian as slot six',
        'All three saved artifact-binding formats reused; changed or conflicting bindings rejected',
        'Real local child identity and exit observed without terminating any game worker',
        'PID reuse is rejected; zombies free a slot; terminal failure is not success',
        'Astra/aliases rejected before Popen and state writes; Sol reaches scheduling guard'],
        'boundary': 'Scheduler functions, actual disposable local child and mocked model process creation; no model request or editorial acceptance.'}, indent=2))


if __name__ == '__main__':
    main()
