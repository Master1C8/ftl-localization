#!/usr/bin/env python3
"""One six-slot dispatcher, adopting live workers without restarting them.

Handoff stops only the verified old Python dispatchers, never locale workers.
Adopted CLI exit codes are unavailable: successful terminal events and process
exit are recorded separately instead of inventing an operating-system code.
"""
import argparse
import copy
import fcntl
import json
import os
from pathlib import Path
import subprocess
import time

import recover_locale_queue as q

ROOT = q.ROOT
LIMIT = 6


def process_info(pid):
    value = subprocess.run(['ps', '-p', str(pid), '-o', 'stat=,lstart=,command='],
                           capture_output=True, text=True, check=True).stdout.strip()
    if not value:
        return None
    parts = value.split(None, 6)
    assert len(parts) == 7, 'Unrecognized process identity'
    return {'stat': parts[0], 'started': ' '.join(parts[1:6]), 'command': parts[6]}


def inspect_process(pid):
    try:
        return process_info(pid)
    except subprocess.CalledProcessError as error:
        if error.returncode == 1:
            return None
        raise


def alive(info):
    return info is not None and not info['stat'].startswith('Z')


def matches_worker(info, job):
    if not alive(info):
        return False
    expected = job['processIdentity']
    assert info['started'] == expected['started'], 'Worker PID reused; reconcile before dispatch'
    assert info['command'] == expected['command'], 'Worker command changed; reconcile before dispatch'
    return True


def cli_inventory():
    output = subprocess.run(['ps', '-axo', 'pid=,stat=,command='], capture_output=True,
                            text=True, check=True).stdout
    rows = {}
    for line in output.splitlines():
        parts = line.strip().split(None, 2)
        if len(parts) != 3 or parts[1].startswith('Z'):
            continue
        pid, _, command = parts
        if (' -C ' + str(ROOT) + ' ') in command and ' --json ' in command and ' exec ' in command:
            rows[int(pid)] = command
    return rows


def launch_allowed(live, actual):
    tracked = {item['job']['pid'] for item in live.values()}
    assert set(actual) <= tracked, 'Unowned FTL CLI process; no new model request'
    assert len(live) <= LIMIT and len(actual) <= LIMIT, 'Six-slot invariant violated'
    return len(live) < LIMIT


def completed_cli(path):
    """A completed model turn is distinct from the adopted OS exit status."""
    terminal = None
    for line in path.read_text().splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if event.get('type') in {'turn.completed', 'turn.failed', 'error'}:
            terminal = event['type']
    return terminal == 'turn.completed'


def accepted(locale):
    folder = ROOT / 'localization' / locale
    result = q.read_json(folder / 'review-result.json', {})
    manifest = folder / 'generated/manifest.json'
    if result.get('status') != 'clean' or not manifest.exists():
        return False
    # Historical workers used both canonical hash field names and a keyed
    # source/glossary/artifact map. Reuse the verified binding, not its spelling.
    bindings = [result.get('artifactManifestSha256'), result.get('generatedManifestSha256'),
                result.get('sourceGlossaryArtifactClosureHashes', {}).get(
                    str(manifest.relative_to(ROOT)))]
    hashes = [value for value in bindings if value is not None]
    return bool(hashes) and all(value == q.sha(manifest.read_bytes()) for value in hashes)


def initial_pending(config, active, priorities):
    assert len(active) == len(set(active)), 'Two active workers own one locale'
    assert set(priorities) <= set(config['locales']) and len(priorities) == len(set(priorities))
    order = priorities + [locale for locale in config['locales'] if locale not in priorities]
    pending = []
    for locale in order:
        if locale in active or accepted(locale):
            continue
        result = q.read_json(ROOT / 'localization' / locale / 'review-result.json', {})
        role = ('repair' if result.get('status') == 'corrections-required'
                else 'review' if q.author_complete(locale) else 'author')
        pending.append((locale, role))
    return pending


def successor_pending(pending, locale, role):
    # Priority survives other workers finishing before the dispatcher sees an exit.
    result = list(pending)
    assert locale not in {entry[0] for entry in result}, 'Duplicate locale continuation'
    position = 1 if result and result[0][0] == 'hu' else 0
    result.insert(position, (locale, role))
    return result


def finish(item, pending, run):
    job = item['job']
    for handle in item.get('handles', ()):
        handle.close()
    events = ROOT / job['eventsPath']
    job['sessionId'], job['usage'] = q.telemetry(events)
    job['finishedAt'] = q.now()
    job['afterProgress'] = q.progress(job['locale'])
    success = job.get('exitCode') == 0
    if item.get('adopted'):
        success = completed_cli(events)
        job['exitCode'] = None
        job['exitEvidence'] = 'Original CLI process exited; terminal model event checked. OS exit code unavailable after adoption.'
    result_name = 'review-result.json' if job['role'] == 'review' else 'author-result.json'
    result_path = ROOT / 'localization' / job['locale'] / result_name
    result = q.read_json(result_path, {})
    job['resultStatus'] = result.get('status')
    if result_path.exists():
        (run / 'history' / (job['id'] + '-' + result_name)).write_bytes(result_path.read_bytes())
    job['state'] = 'needs-attention'
    if success and job['role'] == 'review' and accepted(job['locale']):
        job['state'] = 'review-finished-integration-pending'
    elif success and job['role'] in {'author', 'repair'} and q.author_complete(job['locale']):
        job['state'] = 'author-finished'
        pending = successor_pending(pending, job['locale'], 'review')
    elif success and job['afterProgress'] != job['beforeProgress']:
        role = 'repair' if job['role'] == 'review' and result.get('status') == 'corrections-required' else job['role']
        pending = successor_pending(pending, job['locale'], role)
        job['state'] = 'partial-progress-saved'
    else:
        job['stopReason'] = 'No verified material stored progress or unsuccessful CLI; diagnose before retry'
    return pending


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run', type=Path)
    args = parser.parse_args()
    run = args.run.resolve()
    manifest = q.read_json(run / 'manifest.json')
    q.require_localization_model(manifest.get('model'), manifest.get('reasoningEffort'))
    assert manifest['parallelLimit'] == LIMIT and manifest['priorityLocales'] == ['hu']
    assert not (run / 'state.json').exists(), 'Existing dispatcher must be reconciled, never duplicated'
    config = q.read_json(ROOT / 'localization/multilingual.json')
    q.pins_check(manifest, config)
    adoption = q.read_json(run / 'adoption.json')
    snapshot_bytes = (ROOT / adoption['originalStateSnapshot']).read_bytes()
    assert q.sha(snapshot_bytes) == adoption['originalStateSha256'], 'Handoff snapshot changed'
    original_jobs = {job['id']: job for job in json.loads(snapshot_bytes)['jobs']}
    for predecessor in adoption['dispatchers']:
        info = inspect_process(predecessor['pid'])
        assert not alive(info), 'Previous dispatcher still alive; takeover cannot launch'
    for name in ['events', 'stderr', 'last-messages', 'prompts', 'history']:
        (run / name).mkdir(exist_ok=True)
    lock = (ROOT / manifest['dispatchLock']).open('a')
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    state = {'state': 'running', 'supervisorPid': os.getpid(), 'startedAt': q.now(),
             'model': manifest['model'], 'reasoningEffort': manifest['reasoningEffort'],
             'parallelLimit': LIMIT, 'priorityLocales': ['hu'], 'jobs': [],
             'coordinatorUsage': 'Mixed implementation, handoff and orchestration; see coordinator accounting receipt.'}
    live = {}
    for original in adoption['jobs']:
        job = copy.deepcopy(original)
        job['beforeProgress'] = original_jobs[job['id']]['beforeProgress']
        matches_worker(inspect_process(job['pid']), job)
        job['adoptedFrom'] = adoption['originalRun']
        state['jobs'].append(job)
        live[job['id']] = {'job': job, 'adopted': True}
    pending = initial_pending(config, [j['locale'] for j in state['jobs']], manifest['priorityLocales'])
    attempts = {locale: 0 for locale in config['locales']}
    (run / 'supervisor.pid').write_text(str(os.getpid()) + '\n')
    state['pending'] = pending
    q.save(run / 'state.json', state)
    while live or pending:
        for identity, item in list(live.items()):
            job = item['job']
            if item.get('adopted'):
                if matches_worker(inspect_process(job['pid']), job):
                    continue
            else:
                code = item['process'].poll()
                if code is None:
                    continue
                job['exitCode'] = code
            pending = finish(item, pending, run)
            del live[identity]
            state['pending'] = pending
            q.save(run / 'state.json', state)
            print(json.dumps({'event': 'job-exited', 'job': identity, 'state': job['state'], 'usage': job['usage']}), flush=True)
        control = q.read_json(run / 'control.json', {})
        if control.get('dispatchEnabled') is not True:
            state['state'] = 'dispatch-paused'
            q.save(run / 'state.json', state)
            time.sleep(2)
            continue
        state['state'] = 'running'
        while pending and launch_allowed(live, cli_inventory()):
            q.require_localization_model(manifest.get('model'), manifest.get('reasoningEffort'))
            q.pins_check(manifest, config)
            locale, role = pending.pop(0)
            assert locale not in {item['job']['locale'] for item in live.values()}, 'Locale already owned'
            attempts[locale] += 1
            identity = f'{role}-{locale}-priority-{attempts[locale]:03d}'
            prompt_path = run / 'prompts' / (identity + '.txt')
            prompt = q.brief(locale, role, attempts[locale]).replace(
                'The first CLI queue is fully finished; no other worker owns this locale folder.',
                'A single replacement dispatcher owns the six slots. Other locales may still run; no other worker owns this locale folder.')
            prompt += '\n' + (ROOT / manifest['resumeBrief']).read_text()
            prompt_path.write_text(prompt)
            before = q.progress(locale)
            job = {'id': identity, 'locale': locale, 'role': role, 'beforeProgress': before,
                   'state': 'launching', 'startedAt': q.now(), 'promptSha256': q.sha(prompt_path.read_bytes()),
                   'eventsPath': str((run / 'events' / (identity + '.jsonl')).relative_to(ROOT))}
            state['jobs'].append(job)
            state['pending'] = pending
            q.save(run / 'state.json', state)
            stdin = prompt_path.open('rb')
            events = (ROOT / job['eventsPath']).open('xb')
            stderr = (run / 'stderr' / (identity + '.log')).open('xb')
            command = [manifest['codexExecutable'], '--no-daemon', '-a', 'never', 'exec', '-s', 'danger-full-access',
                       '-C', str(ROOT), '-m', manifest['model'], '-c', 'model_reasoning_effort="' + manifest['reasoningEffort'] + '"',
                       '--json', '--color', 'never', '-o', str(run / 'last-messages' / (identity + '.txt')), '-']
            process = subprocess.Popen(command, cwd=ROOT, stdin=stdin, stdout=events, stderr=stderr)
            job.update(pid=process.pid, command=command, state='running')
            live[identity] = {'job': job, 'process': process, 'handles': (stdin, events, stderr)}
            q.save(run / 'state.json', state)
            print(json.dumps({'event': 'job-started', 'job': identity, 'pid': process.pid, 'liveSlots': len(live)}), flush=True)
        time.sleep(2)
    state.update(state='needs-attention' if any(j['state'] == 'needs-attention' for j in state['jobs'])
                 else 'review-finished-integration-pending', finishedAt=q.now(), pending=[])
    q.save(run / 'state.json', state)


if __name__ == '__main__':
    main()
