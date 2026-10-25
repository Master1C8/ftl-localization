#!/usr/bin/env python3
"""Recover selected failed locales only after the live queue is fully quiescent.

This is a new immutable observer, not an edit to a running supervisor or helper.
No game, site, Git, server lifecycle or original-queue state is modified.
"""
import argparse
import datetime
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time

from prepare_locale_run import COMMON, AUTHOR, REVIEW
from run_locale_queue import telemetry
from localization_model_policy import require_localization_model

ROOT = Path(__file__).resolve().parents[1]
sha = lambda value: hashlib.sha256(value).hexdigest()


def now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def read_json(path, default=None):
    try:
        return json.loads(path.read_bytes())
    except (OSError, ValueError):
        return default


def save(path, value):
    pending = path.with_suffix('.next')
    pending.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n')
    os.replace(pending, path)


def original_ready(original, allow_owner_stopped=False):
    state = read_json(original / 'state.json')
    if not state:
        return False, 'Original queue state unavailable; reconcile instead of guessing'
    if state['state'] == 'running' or any(j['state'] in {'running', 'queued'} for j in state['jobs']):
        return False, 'Original queue still owns active or queued work'
    command = subprocess.run(['ps', '-p', str(state['supervisorPid']), '-o', 'command='], capture_output=True, text=True).stdout
    if any(name in command for name in ('run_locale_queue.py', 'continue_locale_queue.py', 'recover_locale_queue.py')) and str(original) in command:
        return False, 'Original observer has not exited yet'
    allowed = {'needs-attention', 'text-review-finished-integration-pending', 'review-finished-integration-pending'}
    if allow_owner_stopped:
        allowed.add('stopped-by-owner')
    if state['state'] not in allowed:
        return False, 'Original queue has a shared-input or unknown blocker'
    # Reconcile worker identity even if a stop receipt already marked the queue terminal.
    for job in state['jobs']:
        if not job.get('pid'):
            continue
        command = subprocess.run(['ps', '-p', str(job['pid']), '-o', 'command='], capture_output=True, text=True).stdout
        if 'codex' in command and str(original / 'last-messages' / (job['id'] + '.txt')) in command:
            return False, 'Original worker is still live; reconcile its actual exit before takeover'
    return True, 'Original supervisor observed every child exit and is no longer live'


def pins_check(manifest, config):
    for name, expected in {**manifest['pins'], **config['pins'], **config['referencePins']}.items():
        assert sha((ROOT / name).read_bytes()) == expected, 'Frozen input changed: ' + name
    for selected in config['locales'].values():
        for name, expected in selected['pins'].items():
            assert sha((ROOT / name).read_bytes()) == expected, 'Locale input changed: ' + name


def progress(locale):
    """Detect material stored work, not elapsed time, exit code or status rewrites.

    This is a continuation scheduling signal, never editorial acceptance.
    """
    folder = ROOT / 'localization' / locale
    targets = []
    for path in sorted((folder / 'batches').glob('*.json')):
        value = read_json(path)
        if isinstance(value, list):
            targets.extend(value)
    normalized = sorted(targets, key=lambda value: str(value[0]) if isinstance(value, list) and value else str(value))
    cp = read_json(folder / 'checkpoint.json', {})
    result = read_json(folder / 'author-result.json', {})
    reviewed = cp.get('fullSemanticReviewedUnits', result.get('fullSemanticReviewedUnits', 0))
    if not isinstance(reviewed, int):
        reviewed = 0
    evidence = {}
    for parent in ['audit', 'evidence', 'resume']:
        for path in sorted((folder / parent).rglob('*')):
            if not path.is_file() or path.suffix not in {'.json', '.jsonl', '.txt'}:
                continue
            # A changed status/manifest timestamp alone must not trigger another model call.
            if any(word in path.name.lower() for word in ['manifest', 'checkpoint', 'status', 'resume-point']):
                continue
            evidence[str(path.relative_to(folder))] = sha(path.read_bytes())
    decisions = {}
    for name in ['special-scene-decisions.json', 'special-scene-supplement-001.json']:
        path = folder / name
        if path.exists():
            decisions[name] = sha(path.read_bytes())
    return {'authoredPairs': len(targets), 'authoredContentSha256': sha(json.dumps(normalized, ensure_ascii=False, sort_keys=True).encode()),
            'reportedSemanticReadUnits': reviewed, 'storedEvidence': evidence, 'specialSceneEvidence': decisions,
            'boundary': 'Scheduling evidence only; counts and file hashes do not establish semantic reads or acceptance'}


def author_complete(locale):
    folder = ROOT / 'localization' / locale
    result = read_json(folder / 'author-result.json', {})
    if result.get('status') != 'author-complete' or result.get('authoredUnits') != 5496 or result.get('fullSemanticReviewedUnits') != 5496:
        return False
    if result.get('unresolvedFindings'):
        return False
    for key in ['semanticEvidence', 'diffPacket', 'changedIds', 'closureIds', 'generatedManifest']:
        name = result.get(key)
        if not isinstance(name, str):
            return False
        candidates = [(ROOT / name).resolve(), (folder / name).resolve()]
        if not any(path.exists() and (path == folder.resolve() or folder.resolve() in path.parents) for path in candidates):
            return False
    return True


def brief(locale, role, attempt):
    common = COMMON.format(locale=locale)
    body = (REVIEW if role == 'review' else AUTHOR).format(locale=locale)
    supplement = f'''
CONTINUATION JOB: {role}-{locale}-{attempt:03d}, a fresh session with no inherited history.
The first CLI queue is fully finished; no other worker owns this locale folder.
Read the CURRENT checkpoint and current author/review result before doing work. Keep
all valid authored batches, immutable snapshots, actual read receipts and decisions.
Do not restart completed special preparation or reread unchanged audited rows. Resume
the existing full semantic pass at its first UNREAD unit on the same frozen input;
verify receipts and hashes first. Follow the universal full-restart boundary only if
its actual conditions apply. Record evidence of interrupted-pass continuation.
Earlier workers stopped at execution limits. A saved partial tranche is valid work,
but not author completion. Continue as far as execution allows, then save exact hashes,
actual read IDs and the next action honestly. Do not claim a new full pass from a
partial count or model memory. The dispatcher starts a further fresh continuation
only when actual authored text or stored audit evidence has materially changed.
Never create another model call, agent or CLI task yourself. The dispatcher owns all
six slots. Unresolved source findings remain visible for coordinator adjudication.
All previous findings and accepted corrections need their reasons preserved; collect
objective fixes together. No new external translation system or model selection.
'''
    if role == 'repair':
        supplement += '''
This job is a CONSOLIDATED REPAIR after independent review, not a new full audit.
Read review-result.json and the complete independent proposals, adjudicate all against
source/context, preflight all accepted replacements together, apply to authored inputs,
and generate a NEW immutable diff/delta packet. Retain the old closure. The next set is
corrected IDs + new closure IDs - previous closure IDs + explicitly invalidated rows,
plus mandatory regressions under the existing protocol. Include dismissed findings with
their reasons. Update author-result.json with the current packet/artifact bindings only
after validating/rebuilding; do not erase the earlier full semantic coverage evidence.
The next independent job will review that exact delta and required regressions.
'''
    elif role == 'review':
        supplement += '''
If this is a resumed independent pass, keep its verified read receipts and continue
only unread assigned rows on unchanged hashes. If the packet represents a correction
delta, use the exact delta specified by the universal protocol and preserved prior
closure evidence, rather than automatically rereading the old full closure. Include
the mandatory regressions. Your author session is different from this reviewer session.
'''
    return common + body + supplement


def selected_locale_order(config, manifest):
    """Select recovery scope from the unchanged canonical locale catalog."""
    order = manifest.get('localeOrder', list(config['locales']))
    assert len(order) == len(set(order)) and set(order) == set(config['locales']), 'Queue order must cover the canonical locale set exactly'
    only = manifest.get('onlyLocales')
    if only is not None:
        assert isinstance(only, list) and only and len(only) == len(set(only)), 'Invalid recovery selection'
        assert set(only) <= set(config['locales']), 'Unknown recovery locale'
        order = [locale for locale in order if locale in only]
    return order


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run', type=Path)
    parser.add_argument('--probe', action='store_true')
    args = parser.parse_args()
    run = args.run.resolve()
    manifest = read_json(run / 'manifest.json')
    original = ROOT / manifest['originalRun']
    authorization = manifest.get('ownerAuthorizedResume') is True
    if authorization:
        assert manifest.get('ownerInstruction'), 'Missing exact resume authority'
    ready, reason = original_ready(original, authorization)
    if args.probe:
        print(json.dumps({'ready': ready, 'reason': reason, 'boundary': 'Read-only prerequisite probe; no jobs launched'}))
        return
    require_localization_model(manifest.get('model'), manifest.get('reasoningEffort'))
    state_path = run / 'state.json'
    assert not state_path.exists(), 'Existing continuation run must be reconciled; do not duplicate'
    config = read_json(ROOT / 'localization/multilingual.json')
    pins_check(manifest, config)
    for name in ['events', 'stderr', 'last-messages', 'prompts', 'history']:
        (run / name).mkdir(exist_ok=True)
    state = {'state': 'waiting-original-queue', 'supervisorPid': os.getpid(), 'startedAt': now(),
             'parallelLimit': 6, 'originalRun': manifest['originalRun'], 'jobs': [],
             'model': manifest['model'], 'reasoningEffort': manifest['reasoningEffort'],
             'coordinatorUsage': 'Unknown isolated orchestration telemetry; preparation mixed with implementation', 'waitReason': reason}
    (run / 'supervisor.pid').write_text(str(os.getpid()) + '\n')
    save(state_path, state)
    while not ready:
        prior = read_json(original / 'state.json', {})
        if prior.get('state') == 'stopped-by-owner' and not authorization:
            state.update(state='cancelled-by-owner-stop', finishedAt=now())
            save(state_path, state)
            return
        time.sleep(20)
        ready, reason = original_ready(original, authorization)
        if reason != state['waitReason']:
            state['waitReason'] = reason
            save(state_path, state)
    pins_check(manifest, config)
    original_state = read_json(original / 'state.json')
    state['state'] = 'running'
    pending, live = [], {}
    order = selected_locale_order(config, manifest)
    for locale in order:
        previous = [j for j in original_state['jobs'] if j['locale'] == locale]
        if any(j['role'] == 'review' and j['state'] in {'finished', 'review-finished-integration-pending'} for j in previous):
            continue
        review = read_json(ROOT / 'localization' / locale / 'review-result.json', {})
        role = 'repair' if review.get('status') == 'corrections-required' else 'review' if author_complete(locale) else 'author'
        pending.append((locale, role))
    attempts = {}
    while live or pending:
        for identity, item in list(live.items()):
            process, handles, job = item
            code = process.poll()
            if code is None:
                continue
            for handle in handles:
                handle.close()
            job.update(exitCode=code, finishedAt=now())
            job['sessionId'], job['usage'] = telemetry(run / 'events' / (identity + '.jsonl'))
            after = progress(job['locale'])
            job['afterProgress'] = after
            result_name = 'review-result.json' if job['role'] == 'review' else 'author-result.json'
            result_path = ROOT / 'localization' / job['locale'] / result_name
            result = read_json(result_path, {})
            job['resultStatus'] = result.get('status')
            if result_path.exists():
                (run / 'history' / (identity + '-' + result_name)).write_bytes(result_path.read_bytes())
            job['state'] = 'needs-attention'
            if code == 0 and job['role'] == 'review' and result.get('status') == 'clean':
                job['state'] = 'review-finished-integration-pending'
            elif code == 0 and job['role'] in {'author', 'repair'} and author_complete(job['locale']):
                job['state'] = 'author-finished'
                pending.insert(0, (job['locale'], 'review'))
            elif code == 0 and after != job['beforeProgress']:
                if job['role'] == 'review' and result.get('status') == 'corrections-required':
                    pending.insert(0, (job['locale'], 'repair'))
                else:
                    pending.append((job['locale'], job['role']))
                job['state'] = 'partial-progress-saved'
            else:
                job['stopReason'] = 'No verified material stored progress or nonzero exit; diagnose before any retry'
            print(json.dumps({'event': 'job-exited', 'job': identity, 'state': job['state'], 'usage': job['usage']}), flush=True)
            del live[identity]
            save(state_path, state)
        while pending and len(live) < 6:
            require_localization_model(manifest.get('model'), manifest.get('reasoningEffort'))
            pins_check(manifest, config)
            locale, role = pending.pop(0)
            assert not any(item[2]['locale'] == locale for item in live.values())
            attempts[locale] = attempts.get(locale, 0) + 1
            identity = f'{role}-{locale}-{attempts[locale]:03d}'
            prompt_path = run / 'prompts' / (identity + '.txt')
            prompt_path.write_text(brief(locale, role, attempts[locale]))
            if manifest.get('resumeBrief'):
                with prompt_path.open('a') as stream:
                    stream.write('\n' + (ROOT / manifest['resumeBrief']).read_text())
            before = progress(locale)
            job = {'id': identity, 'locale': locale, 'role': role, 'beforeProgress': before,
                   'state': 'launching', 'startedAt': now(), 'promptSha256': sha(prompt_path.read_bytes())}
            state['jobs'].append(job)
            save(state_path, state)
            prompt = prompt_path.open('rb')
            events = (run / 'events' / (identity + '.jsonl')).open('xb')
            errors = (run / 'stderr' / (identity + '.log')).open('xb')
            command = [manifest['codexExecutable'], '--no-daemon', '-a', 'never', 'exec', '-s', 'danger-full-access',
                       '-C', str(ROOT), '-m', manifest['model'], '-c', 'model_reasoning_effort="' + manifest['reasoningEffort'] + '"',
                       '--json', '--color', 'never', '-o', str(run / 'last-messages' / (identity + '.txt')), '-']
            process = subprocess.Popen(command, cwd=ROOT, stdin=prompt, stdout=events, stderr=errors)
            job.update(pid=process.pid, command=command, state='running')
            live[identity] = (process, (prompt, events, errors), job)
            save(state_path, state)
            print(json.dumps({'event': 'job-started', 'job': identity, 'pid': process.pid}), flush=True)
        time.sleep(2)
    state['state'] = 'needs-attention' if any(j['state'] == 'needs-attention' for j in state['jobs']) else 'review-finished-integration-pending'
    state['finishedAt'] = now()
    save(state_path, state)


if __name__ == '__main__':
    main()
