#!/usr/bin/env python3
"""Preflight and apply directly authored, adjudicated Russian corrections.

Per-file replacements are atomic. A caught failure rolls back completed writes;
an abrupt process interruption can leave a mixed set, recorded by the journal.
No global filesystem transaction or native game validation is claimed.
"""
import argparse
import collections
import copy
import json
import os
from pathlib import Path
import re
import shutil
import tempfile

import localize_text as text
import review_context as context

ROOT = text.ROOT
AUDIT = ROOT / 'localization/ru/audit'
RUN = AUDIT / 'semantic-001'
PLAN = AUDIT / 'correction-001'
encode = context.encode
sha = context.sha

def selected_corrections():
    decisions = []
    for path in sorted((RUN / 'adjudication').glob('[0-9]*.json')):
        decisions.extend(json.loads(path.read_text())['decisions'])
    assert len(decisions) == 331
    assert {d['proposal'] for d in decisions} == set(range(331))
    selected = {d['id']: d for d in decisions if d['decision'] != 'reject'}
    delta = json.loads((RUN / 'adjudication/context-delta-080.json').read_text())
    assert delta['id'] in selected
    selected[delta['id']] = delta
    supplement = json.loads((RUN / 'supplementary-findings/variable-crew-and-moon-context.json').read_text())
    for finding in supplement['findings']:
        row = finding['reviewedRow']
        assert row['id'] not in selected
        selected[row['id']] = {'id': row['id'], 'alias': row['alias'],
                               'replacement': finding['replacement'], 'reason': finding['reason']}
    assert len(selected) == 318
    return selected

def prepare():
    assert not PLAN.exists(), 'Immutable correction plan already exists'
    rows, aliases, translations, batches = text.load()
    text.verify_scene_bindings(translations)
    baseline = context.baseline_rows()
    assert [(r['id'], translations[r['id']]) for r in rows] == [(r['id'], r['target']) for r in baseline]
    selected = selected_corrections()
    candidate = dict(translations)
    for row in rows:
        if row['id'] not in selected:
            continue
        correction = selected[row['id']]
        assert correction['alias'] == row['alias']
        replacement = correction['replacement']
        tokens = re.findall(r'%[a-zA-Z]', replacement) if 'key' in row else text.TOKENS.findall(replacement)
        assert collections.Counter(tokens) == collections.Counter(row.get('protectedTokens', [])), row['alias']
        assert replacement != translations[row['id']] and replacement.strip()
        assert '\n' not in replacement and '\r' not in replacement, 'Unexpected physical line break: ' + row['alias']
        candidate[row['id']] = replacement
    assert {sid for sid in candidate if candidate[sid] != translations[sid]} == set(selected)
    planned = {}
    virtual_batches = []
    for batch in batches:
        path = ROOT / batch['path']
        original = json.loads(path.read_text())
        changed = [[alias, candidate[aliases[alias]['id']]] for alias, target in original]
        content = encode(changed) if original != changed else path.read_bytes()
        if original != changed:
            planned[batch['path']] = content
        virtual_batches.append({**batch, 'sha256': sha(content)})
    scenes = json.loads((text.OUT / 'special-scene-decisions.json').read_text())
    affected_scenes = []
    for case in scenes['cases']:
        changed_ids = []
        for entry in case['targetRows']:
            if entry['id'] in selected:
                entry['target'] = candidate[entry['id']]
                changed_ids.append(entry['id'])
        if changed_ids:
            affected_scenes.append({'id': case['id'], 'changedIds': changed_ids})
            case['review'] = 'Author full semantic read and consolidated correction adjudication; independent diff audit pending.'
    scenes['targetBatches'] = virtual_batches
    scenes_bytes = encode(scenes)
    planned['localization/ru/special-scene-decisions.json'] = scenes_bytes
    checkpoint = json.loads((ROOT / 'localization/checkpoint.json').read_text())
    locale = checkpoint['locales']['ru']
    locale['specialSceneLocaleDecisions']['sha256'] = sha(scenes_bytes)
    locale['editorial'].update(read=5496, proposals=342, status='Author corrections applied; dependency closure and independent review pending')
    locale['nextAction'] = 'Rebuild the exact corrected static payload, generate the dependency closure and prepare independent review. Runtime remains excluded by owner.'
    planned['localization/checkpoint.json'] = encode(checkpoint)
    binding = text.export_binding(rows, candidate, virtual_batches)
    binding['specialDecisionsSha256'] = sha(scenes_bytes)
    with tempfile.TemporaryDirectory(prefix='.correction-001-prepare-', dir=AUDIT) as tmp:
        staging = Path(tmp)
        for name, content in planned.items():
            for stage, data in [('inputs-before', (ROOT / name).read_bytes()), ('inputs-after', content)]:
                path = staging / stage / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(data)
        exports = staging / 'preflight-export'
        exports.mkdir()
        text.write_exports(rows, candidate, exports)
        outputs = {str(p.relative_to(exports)): {'sha256': sha(p.read_bytes()), 'bytes': p.stat().st_size}
                   for p in sorted(exports.rglob('*')) if p.is_file()}
        manifest = {'schemaVersion': 1, 'snapshot': sha(json.dumps(binding, sort_keys=True, ensure_ascii=False).encode()),
                    'inputs': binding, 'outputs': outputs, 'boundary': 'Private static preflight; not selected as current export.'}
        (exports / 'manifest.json').write_bytes(encode(manifest))
        text.verify_exports(exports, binding)
        rebuilt = {}
        for file in sorted({r['file'] for r in rows if r['file'].startswith('data/')}):
            for field in text.fields_for(file, (exports / 'source-field-replacements' / file).read_bytes()):
                if field['role'] == 'translate':
                    rebuilt[field['id']] = field['source']
        platform = json.loads((exports / 'platform-macos-ru.json').read_text())
        for row in rows:
            assert (platform[row['key']] if 'key' in row else rebuilt[row['id']]) == candidate[row['id']], row['alias']
        corpus = list(map(json.loads, (exports / 'corpus.jsonl').read_text().splitlines()))
        assert [(r['id'], r['translation']) for r in corpus] == [(r['id'], candidate[r['id']]) for r in rows]
        changes = [{**selected[r['id']], 'index': i, 'source': r['source'], 'before': translations[r['id']],
                    'after': candidate[r['id']]} for i, r in enumerate(rows) if r['id'] in selected]
        plan = {'schemaVersion': 1, 'changes': changes, 'affectedScenes': affected_scenes,
                'files': {name: {'before': sha((ROOT / name).read_bytes()), 'after': sha(content)}
                          for name, content in planned.items()},
                'preflight': {'status': 'passed', 'canonicalReadback': len(rows), 'changedUnits': len(changes),
                              'unchangedUnits': len(rows) - len(changes), 'protectedXml': 'all 16 replacements passed exact fields and skeleton',
                              'tokens': 'all corrected values passed exact token multiset', 'outputs': len(outputs),
                              'selectedExportUnchanged': str((text.OUT / 'generated').readlink())},
                'candidateBinding': binding, 'toolSha256': sha(Path(__file__).read_bytes()),
                'boundary': 'Text only; no native locale installation, rendering or visual acceptance.'}
        (staging / 'plan.json').write_bytes(encode(plan))
        os.replace(staging, PLAN)
    print(json.dumps({'changes': len(changes), 'files': len(planned), 'preflight': 'passed'}))

def atomic_put(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    mode = path.stat().st_mode & 0o777 if path.exists() else 0o644
    with tempfile.NamedTemporaryFile(prefix='.' + path.name + '.', dir=path.parent, delete=False) as stream:
        temporary = Path(stream.name)
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    try:
        os.chmod(temporary, mode)
        os.replace(temporary, path)
    finally:
        if temporary.exists():
            temporary.unlink()

def apply_files(base, fail_after=None):
    plan = json.loads((PLAN / 'plan.json').read_text())
    assert plan['preflight']['status'] == 'passed'
    for name, pins in plan['files'].items():
        for stage, key in [('inputs-before', 'before'), ('inputs-after', 'after')]:
            assert sha((PLAN / stage / name).read_bytes()) == pins[key], name
    states = {name: sha((base / name).read_bytes()) for name in plan['files']}
    if all(states[name] == pins['after'] for name, pins in plan['files'].items()):
        return 'already-applied-verified'
    assert all(states[name] == pins['before'] for name, pins in plan['files'].items()), 'Mixed or unrelated input state; inspect journal before resuming'
    done = []
    try:
        for name, pins in plan['files'].items():
            atomic_put(base / name, (PLAN / 'inputs-after' / name).read_bytes())
            done.append(name)
            assert sha((base / name).read_bytes()) == pins['after']
            if len(done) == fail_after:
                raise RuntimeError('Injected failure after actual replacement ' + str(fail_after))
    except BaseException:
        for name in reversed(done):
            atomic_put(base / name, (PLAN / 'inputs-before' / name).read_bytes())
        assert all(sha((base / name).read_bytes()) == pins['before'] for name, pins in plan['files'].items())
        raise
    assert all(sha((base / name).read_bytes()) == pins['after'] for name, pins in plan['files'].items())
    return 'applied-and-verified'

def exercise_application():
    plan = json.loads((PLAN / 'plan.json').read_text())
    with tempfile.TemporaryDirectory(prefix='.correction-application-test-', dir=AUDIT) as tmp:
        base = Path(tmp)
        for name in plan['files']:
            path = base / name
            path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(PLAN / 'inputs-before' / name, path)
        # Exercise mode preservation using a non-default permission on one input.
        os.chmod(base / next(iter(plan['files'])), 0o640)
        modes = {name: (base / name).stat().st_mode & 0o777 for name in plan['files']}
        try:
            apply_files(base, fail_after=3)
            raise AssertionError('Expected injected boundary failure')
        except RuntimeError as error:
            assert str(error) == 'Injected failure after actual replacement 3'
        assert all(sha((base / name).read_bytes()) == pins['before'] for name, pins in plan['files'].items())
        assert all((base / name).stat().st_mode & 0o777 == modes[name] for name in plan['files'])
        assert apply_files(base) == 'applied-and-verified'
        assert all(sha((base / name).read_bytes()) == pins['after'] for name, pins in plan['files'].items())
        assert all((base / name).stat().st_mode & 0o777 == modes[name] for name in plan['files'])
        assert apply_files(base) == 'already-applied-verified'
    evidence = {'applicationToolSha256': sha(Path(__file__).read_bytes()),
                'preparationToolSha256': plan['toolSha256'],
                'permissionModes': 'Preserved through failure rollback and first complete application, including non-default 0640',
                'failure': 'After third real file replacement; all planned inputs restored and hashes verified',
                'positive': 'All planned after hashes verified after first complete application',
                'repeat': 'No-op only credited after first-application postcondition',
                'boundary': 'Real temporary filesystem; no native game mechanism replaced or exercised',
                'abruptInterruption': 'Not tested; mixed state is rejected and must be reconciled from journal before continuation'}
    out = PLAN / 'application-tests.json'
    assert not out.exists()
    out.write_bytes(encode(evidence))
    print(json.dumps(evidence))

def apply():
    tests = json.loads((PLAN / 'application-tests.json').read_text())
    assert tests['positive'] and tests['applicationToolSha256'] == sha(Path(__file__).read_bytes())
    lock = AUDIT / '.correction-001.lock'
    descriptor = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    os.write(descriptor, encode({'pid': os.getpid(), 'planSha256': sha((PLAN / 'plan.json').read_bytes())}))
    os.close(descriptor)
    journal = AUDIT / 'correction-001-application-state.json'
    atomic_put(journal, encode({'status': 'applying', 'pid': os.getpid(), 'plan': str(PLAN.relative_to(ROOT))}))
    try:
        result = apply_files(ROOT)
        atomic_put(journal, encode({'status': result, 'planSha256': sha((PLAN / 'plan.json').read_bytes())}))
    except BaseException:
        atomic_put(journal, encode({'status': 'failed; inspect exact file states and rollback outcome before retry'}))
        raise
    finally:
        lock.unlink()
    print(result)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['prepare', 'test-application', 'apply'])
    action = parser.parse_args().action
    {'prepare': prepare, 'test-application': exercise_application, 'apply': apply}[action]()

if __name__ == '__main__':
    main()
