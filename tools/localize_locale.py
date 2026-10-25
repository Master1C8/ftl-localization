#!/usr/bin/env python3
"""Explicit-locale adapter for the shared FTL text process; never generates wording."""
import argparse
import collections
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile
import xml.etree.ElementTree as ET

import localize_text as legacy
from extract_assets import fields_for, candidates_match, TOKENS

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / 'localization/multilingual.json'
sha = lambda data: hashlib.sha256(data).hexdigest()
encode = lambda value: (json.dumps(value, ensure_ascii=False, indent=2) + '\n').encode()


def atomic_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    pending = path.with_name('.' + path.name + '.next')
    assert not pending.exists(), 'Reconcile pending write: ' + str(pending)
    pending.write_bytes(encode(value))
    os.replace(pending, path)


def load(locale):
    config = json.loads(CONFIG.read_bytes())
    assert locale in config['locales'], 'Unknown or unconfigured locale: ' + locale
    selected = config['locales'][locale]
    for name, expected in {**config['pins'], **selected['pins']}.items():
        assert sha((ROOT / name).read_bytes()) == expected, 'Pinned input changed: ' + name
    rows = [json.loads(line) for line in (ROOT / config['source']['inventory']).read_text().splitlines()]
    rows += [json.loads(line) for line in (ROOT / 'localization-assets/platform-macos.jsonl').read_text().splitlines()
             if json.loads(line)['locale'] == 'en']
    assert len(rows) == config['source']['units']
    aliases, ids = {}, set()
    for number, row in enumerate(rows, 1):
        row['alias'] = row.get('attributes', {}).get('name') if row['file'].startswith('data/text_') else row.get('key', 'u' + str(number).zfill(5))
        assert row['id'] not in ids and row['alias'] not in aliases
        aliases[row['alias']] = row
        ids.add(row['id'])
    out = ROOT / 'localization' / locale
    targets, batches = {}, []
    for path in sorted((out / 'batches').glob('*.json')):
        pairs = json.loads(path.read_bytes())
        assert isinstance(pairs, list), str(path)
        for pair in pairs:
            assert isinstance(pair, list) and len(pair) == 2, (path, pair)
            alias, target = pair
            assert alias in aliases and isinstance(target, str) and target.strip(), (path, alias)
            row = aliases[alias]
            assert row['id'] not in targets, 'Duplicate authored ID: ' + alias
            tokens = re.findall(r'%[a-zA-Z]', target) if 'key' in row else TOKENS.findall(target)
            assert collections.Counter(tokens) == collections.Counter(row['protectedTokens']), ('Protected tokens', alias, row['protectedTokens'], tokens)
            targets[row['id']] = target
        batches.append({'path': str(path.relative_to(ROOT)), 'sha256': sha(path.read_bytes()), 'entries': len(pairs)})
    return config, selected, out, rows, aliases, targets, batches


def decisions_check(out, rows, targets, require_all=False):
    registry = json.loads((ROOT / 'localization-assets/special-scenes.json').read_bytes())
    all_special = {item['id'] for case in registry['cases'] for item in case['occurrences']}
    path = out / 'special-scene-decisions.json'
    ordinary = set(targets) - all_special
    if not path.exists():
        assert not ordinary and not require_all, 'Complete all special-scene decisions before ordinary translation'
        return None
    doc = json.loads(path.read_bytes())
    assert doc['locale'] == out.name
    assert doc['registrySha256'] == sha((ROOT / 'localization-assets/special-scenes.json').read_bytes())
    assert doc['glossarySha256'] == sha((ROOT / 'localization/glossary/locales' / (out.name + '.json')).read_bytes())
    assert doc['status'] == 'reviewed', 'Scene decisions are pending'
    cases = {case['id']: case for case in doc['cases']}
    assert len(cases) == len(doc['cases']) and set(cases) == {case['id'] for case in registry['cases']}
    by_id = {row['id']: row for row in rows}
    for source_case in registry['cases']:
        case = cases[source_case['id']]
        assert case['reviewed'] is True
        for key in ['understandingAndEffect', 'identityAndAdapterContract', 'positiveAcceptance', 'negativeAcceptance', 'runtimeStatus']:
            assert case.get(key), (case['id'], 'Missing decision field', key)
        accepted = {row['id']: row['target'] for row in case['targetRows']}
        assert len(accepted) == len(case['targetRows'])
        assert set(accepted) == {row['id'] for row in source_case['occurrences']}, ('Scene coverage', case['id'])
        for source_id, target in accepted.items():
            assert source_id in by_id and targets.get(source_id) == target, ('Scene target mismatch', source_id)
    return sha(path.read_bytes())


def exports(rows, targets, staging, locale, fail_after=None):
    # The tested legacy writer accepts an explicit destination and never writes OUT.
    # Its ru-labelled intermediate files exist only inside this private staging dir.
    legacy.write_exports(rows, targets, staging, fail_after=fail_after)
    old = staging / 'text-ru.vnrevival.xml'
    tree = ET.fromstring(old.read_bytes())
    for node in tree:
        node.set('language', locale)
    new = staging / ('text-' + locale + '.vnrevival.xml')
    new.write_bytes(ET.tostring(tree, encoding='utf-8', xml_declaration=True))
    old.unlink()
    (staging / 'platform-macos-ru.json').rename(staging / ('platform-macos-' + locale + '.json'))


def readback(path, rows, targets, locale):
    by_file = collections.defaultdict(list)
    for row in rows:
        if row['id'] in targets and row['file'].startswith('data/'):
            by_file[row['file']].append(row)
    for name, selected in by_file.items():
        original = (ROOT / 'resource-inspection/source-data' / name).read_bytes()
        actual = (path / 'source-field-replacements' / name).read_bytes()
        candidates_match(name, original, actual)
        parsed = {row['id']: row['source'] for row in fields_for(name, actual)}
        for row in selected:
            assert parsed[row['id']] == targets[row['id']], ('Actual exported field mismatch', row['id'])
    corpus = [json.loads(line) for line in (path / 'corpus.jsonl').read_text().splitlines()]
    expected = [{'id': r['id'], 'alias': r['alias'], 'file': r['file'], 'source': r['source'], 'translation': targets[r['id']]}
                for r in rows if r['id'] in targets]
    assert corpus == expected
    tree = ET.fromstring((path / ('text-' + locale + '.vnrevival.xml')).read_bytes())
    wanted = [(r['alias'], targets[r['id']]) for r in rows if r['file'].startswith('data/text_') and r['id'] in targets]
    assert [(n.get('name'), n.text or '') for n in tree] == wanted
    assert all(n.get('language') == locale for n in tree)
    platform = json.loads((path / ('platform-macos-' + locale + '.json')).read_bytes())
    assert platform == {r['key']: targets[r['id']] for r in rows if 'key' in r and r['id'] in targets}


def binding(config, selected, locale, rows, targets, batches, decisions):
    return {'locale': locale, 'totalUnits': len(rows), 'translatedUnits': len(targets), 'complete': len(rows) == len(targets),
            'batches': batches, 'pins': {**config['pins'], **selected['pins']},
            'configurationSha256': sha(CONFIG.read_bytes()), 'specialDecisionsSha256': decisions,
            'adapter': selected['adapter'], 'nativeRuntimeLocale': selected['nativeRuntimeLocale']}


def build(out, rows, targets, locale, inputs, fail_after=None):
    snapshot = sha(json.dumps(inputs, sort_keys=True, ensure_ascii=False).encode())
    runs = out / 'generated-runs'
    runs.mkdir(parents=True, exist_ok=True)
    destination = runs / snapshot
    with tempfile.TemporaryDirectory(prefix='.generated-staging-', dir=out) as temporary:
        staging = Path(temporary)
        exports(rows, targets, staging, locale, fail_after)
        readback(staging, rows, targets, locale)
        outputs = {str(p.relative_to(staging)): {'sha256': sha(p.read_bytes()), 'bytes': p.stat().st_size}
                   for p in sorted(staging.rglob('*')) if p.is_file()}
        manifest = {'schemaVersion': 1, 'snapshot': snapshot, 'inputs': inputs, 'outputs': outputs,
                    'boundary': 'Static text data only. Export locale is explicit; native locale wiring, font support, shaping and gameplay unverified.'}
        (staging / 'manifest.json').write_bytes(encode(manifest))
        legacy.verify_exports(staging, inputs)
        if destination.exists():
            assert legacy.verify_exports(destination, inputs) == manifest, 'Non-reproducible build'
        else:
            os.replace(staging, destination)
    legacy.select_export_snapshot(out / 'generated', destination)
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--locale', required=True)
    parser.add_argument('action', choices=['show', 'validate', 'decisions-check', 'build', 'verify-export'])
    parser.add_argument('--special')
    parser.add_argument('--file')
    parser.add_argument('--start', type=int, default=0)
    parser.add_argument('--limit', type=int, default=50)
    parser.add_argument('--include-translated', action='store_true')
    args = parser.parse_args()
    config, selected, out, rows, aliases, targets, batches = load(args.locale)
    if args.action == 'show':
        chosen = [r for r in rows if args.include_translated or r['id'] not in targets]
        if args.special:
            registry = json.loads((ROOT / 'localization-assets/special-scenes.json').read_bytes())
            case = next(c for c in registry['cases'] if c['id'] == args.special)
            ids = {item['id'] for item in case['occurrences']}
            chosen = [r for r in chosen if r['id'] in ids]
        if args.file:
            chosen = [r for r in chosen if r['file'].endswith(args.file)]
        for row in chosen[args.start:args.start + args.limit]:
            print(json.dumps({'id': row['id'], 'alias': row['alias'], 'file': row['file'], 'source': row['source'], 'target': targets.get(row['id'])}, ensure_ascii=False))
        print(json.dumps({'selected': len(chosen), 'translated': len(targets), 'total': len(rows)}))
        return
    decisions = decisions_check(out, rows, targets, require_all=args.action in {'decisions-check', 'build', 'verify-export'})
    inputs = binding(config, selected, args.locale, rows, targets, batches, decisions)
    if args.action == 'build':
        assert inputs['complete'], 'Full source inventory required for final exports'
        manifest = build(out, rows, targets, args.locale, inputs)
    elif args.action == 'verify-export':
        manifest = legacy.verify_exports(out / 'generated', inputs)
        readback(out / 'generated', rows, targets, args.locale)
    # No scripted success becomes editorial coverage. Worker owns editorial evidence.
    summary = {'locale': args.locale, 'phase': 'translate-edit', 'translatedAndAuthorEdited': len(targets), 'total': len(rows),
               'inputFingerprint': sha(json.dumps(inputs, sort_keys=True, ensure_ascii=False).encode()),
               'specialScenes': 'reviewed' if decisions else 'pending', 'technical': 'pass',
               'runtime': 'not-run: owner text-only risk decision', 'visual': 'not-run', 'release': 'not-run',
               'processBinding': config['processBinding'], 'editorial': 'See authored checkpoint and immutable audit evidence; not inferred by validator'}
    atomic_json(out / 'technical-status.json', summary)
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
