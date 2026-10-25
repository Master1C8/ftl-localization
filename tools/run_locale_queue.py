#!/usr/bin/env python3
"""Durable six-slot fresh Codex CLI queue. No game, website or Git mutations."""
import argparse
import datetime
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time
from localization_model_policy import require_localization_model

ROOT = Path(__file__).resolve().parents[1]
sha = lambda data: hashlib.sha256(data).hexdigest()


def save(path, value):
    pending = path.with_suffix('.next')
    pending.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n')
    os.replace(pending, path)


def now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def telemetry(path):
    records, identity = [], None
    if path.exists():
        with path.open() as source:
            for line in source:
                try:
                    event = json.loads(line)
                except ValueError:
                    continue  # A running writer may not have completed its last line.
                if event.get('type') == 'thread.started':
                    identity = event.get('thread_id')
                if event.get('type') == 'turn.completed' and isinstance(event.get('usage'), dict):
                    records.append(event['usage'])
    usage = None
    if records:
        usage = {key: sum(r[key] for r in records) if all(isinstance(r.get(key), int) for r in records) else None
                 for key in ['input_tokens', 'cached_input_tokens', 'output_tokens']}
        usage['total_tokens'] = usage['input_tokens'] + usage['output_tokens'] if usage['input_tokens'] is not None and usage['output_tokens'] is not None else None
        usage['completedTurnRecords'] = len(records)
        usage['boundary'] = 'Measured completed CLI turns only; active turn and platform overhead unavailable. Cached input is a subset of input.'
    return identity, usage


def check_pins(config, manifest):
    for name, expected in manifest['pins'].items():
        assert sha((ROOT / name).read_bytes()) == expected, 'Frozen execution dependency changed: ' + name
    for name, expected in config['pins'].items():
        assert sha((ROOT / name).read_bytes()) == expected, 'Shared input changed: ' + name
    for name, expected in config['referencePins'].items():
        assert sha(Path(name).read_bytes()) == expected, 'Reference changed: ' + name


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run', type=Path)
    parser.add_argument('--status', action='store_true')
    args = parser.parse_args()
    run = args.run.resolve()
    manifest = json.loads((run / 'manifest.json').read_bytes())
    state_path = run / 'state.json'
    if args.status:
        state = json.loads(state_path.read_bytes())
        for job in state['jobs']:
            if job['state'] == 'running':
                job['sessionId'], job['usage'] = telemetry(run / 'events' / (job['id'] + '.jsonl'))
        print(json.dumps(state, ensure_ascii=False, indent=2))
        return
    require_localization_model(manifest.get('model'), manifest.get('reasoningEffort'))
    assert not state_path.exists(), 'Existing queue outcome must be reconciled before launch; never duplicate it'
    config = json.loads((ROOT / 'localization/multilingual.json').read_bytes())
    check_pins(config, manifest)
    for name in ['events', 'stderr', 'last-messages']:
        (run / name).mkdir(exist_ok=True)
    state = {'run': str(run.relative_to(ROOT)), 'startedAt': now(), 'supervisorPid': os.getpid(),
             'parallelLimit': manifest['parallelLimit'], 'state': 'running',
             'model': manifest['model'], 'reasoningEffort': manifest['reasoningEffort'],
             'coordinatorUsage': 'unknown: no isolated orchestration token telemetry exposed; preparation also included shared implementation work',
             'jobs': [{'id': 'author-' + code + '-001', 'locale': code, 'role': 'author', 'state': 'queued', 'attempt': 1}
                      for code in manifest['locales']]}
    (run / 'supervisor.pid').write_text(str(os.getpid()) + '\n')
    save(state_path, state)
    live = {}
    while True:
        # Complete each actual process once. A lost observer never triggers relaunch.
        for job_id, item in list(live.items()):
            process, handles, job = item
            code = process.poll()
            if code is None:
                continue
            for handle in handles:
                handle.close()
            job['exitCode'], job['finishedAt'] = code, now()
            job['sessionId'], job['usage'] = telemetry(run / 'events' / (job_id + '.jsonl'))
            result_path = ROOT / 'localization' / job['locale'] / ('author-result.json' if job['role'] == 'author' else 'review-result.json')
            try:
                result = json.loads(result_path.read_bytes()) if result_path.exists() else None
            except (ValueError, OSError) as error:
                result = {'status': 'invalid-result', 'error': str(error)}
            complete = code == 0 and result and result.get('status') == ('author-complete' if job['role'] == 'author' else 'clean')
            job['state'] = 'finished' if complete else 'needs-attention'
            job['result'] = result
            if job['role'] == 'author' and complete:
                state['jobs'].append({'id': 'review-' + job['locale'] + '-001', 'locale': job['locale'], 'role': 'review', 'state': 'queued', 'attempt': 1})
            del live[job_id]
            print(json.dumps({'at': now(), 'event': 'job-exited', 'id': job_id, 'state': job['state'], 'usage': job['usage']}), flush=True)
            save(state_path, state)
        pending = [job for job in state['jobs'] if job['state'] == 'queued'] if state['state'] == 'running' else []
        for job in pending[:max(0, manifest['parallelLimit'] - len(live))]:
            require_localization_model(manifest.get('model'), manifest.get('reasoningEffort'))
            try:
                check_pins(config, manifest)
                selected = config['locales'][job['locale']]
                for name, expected in selected['pins'].items():
                    assert sha((ROOT / name).read_bytes()) == expected
            except AssertionError as error:
                state['state'], state['blocker'] = 'shared-input-changed', str(error)
                save(state_path, state)
                # Preserve live readers; do not kill task-owned jobs to repair shared code.
                pending = []
                break
            prompt_path = run / 'prompts' / (job['role'] + '-' + job['locale'] + '.txt')
            prompt = prompt_path.open('rb')
            events = (run / 'events' / (job['id'] + '.jsonl')).open('xb')
            errors = (run / 'stderr' / (job['id'] + '.log')).open('xb')
            command = [manifest['codexExecutable'], '--no-daemon', '-a', 'never', 'exec', '-s', 'danger-full-access',
                       '-C', str(ROOT), '-m', manifest['model'], '-c', 'model_reasoning_effort="' + manifest['reasoningEffort'] + '"',
                       '--json', '--color', 'never', '-o', str(run / 'last-messages' / (job['id'] + '.txt')), '-']
            process = subprocess.Popen(command, cwd=ROOT, stdin=prompt, stdout=events, stderr=errors)
            job.update(state='running', pid=process.pid, startedAt=now(), command=command,
                       promptSha256=sha(prompt_path.read_bytes()), sessionId=None, usage=None)
            live[job['id']] = (process, (prompt, events, errors), job)
            print(json.dumps({'at': now(), 'event': 'job-started', 'id': job['id'], 'pid': process.pid}), flush=True)
            save(state_path, state)
        if not live:
            if state['state'] != 'shared-input-changed':
                state['state'] = 'needs-attention' if any(j['state'] != 'finished' for j in state['jobs']) else 'text-review-finished-integration-pending'
            state['finishedAt'] = now()
            save(state_path, state)
            break
        if state['state'] == 'shared-input-changed':
            # A shared mismatch blocks new launches, but existing jobs retain their identities.
            for job in state['jobs']:
                if job['state'] == 'queued':
                    job['state'] = 'blocked-shared-input'
        time.sleep(2)


if __name__ == '__main__':
    main()
