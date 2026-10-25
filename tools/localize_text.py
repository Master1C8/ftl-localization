#!/usr/bin/env python3
"""Store direct-authored translations by exact source identity; never generate wording."""
import argparse
import collections
import csv
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import tempfile
from xml.sax.saxutils import escape, quoteattr
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from extract_assets import fields_for, candidates_match, TOKENS

sha = lambda b: hashlib.sha256(b).hexdigest()
OUT = ROOT / 'localization/ru'
SOURCE = ROOT / 'localization-assets/english.jsonl'


def require_hash(path, expected):
    actual = sha(path.read_bytes())
    assert actual == expected, 'Pinned input changed: ' + str(path.relative_to(ROOT))


def verify_inputs():
    state = json.loads((ROOT / 'localization/checkpoint.json').read_text())
    source, locale = state['source'], state['locales']['ru']
    require_hash(SOURCE, source['inventorySha256'])
    require_hash(ROOT / 'localization-assets/platform-macos.jsonl', source['platformInventorySha256'])
    require_hash(ROOT / 'localization-assets/special-scenes.json', source['specialScenesSha256'])
    glossary = ROOT / 'localization/glossary'
    require_hash(glossary / 'en.json', locale['glossary']['sourceSnapshotSha256'])
    require_hash(glossary / 'ru.json', locale['glossary']['ruSnapshotSha256'])
    decisions = locale['specialSceneLocaleDecisions']
    require_hash(ROOT / decisions['file'], decisions['sha256'])
    return state


def load():
    state = verify_inputs()
    rows = [json.loads(line) for line in SOURCE.read_text().splitlines()]
    platform = [json.loads(line) for line in (ROOT / 'localization-assets/platform-macos.jsonl').read_text().splitlines()]
    rows += [r for r in platform if r['locale'] == 'en']
    assert len(rows) == state['source']['units']
    aliases, by_id = {}, {}
    for number, row in enumerate(rows, 1):
        row['alias'] = row.get('attributes', {}).get('name') if row.get('file', '').startswith('data/text_') else row.get('key', 'u' + str(number).zfill(5))
        assert row['alias'] not in aliases
        aliases[row['alias']] = row
        by_id[row['id']] = row
    translated, batches, token_errors = {}, [], []
    for path in sorted((OUT / 'batches').glob('*.json')):
        pairs = json.loads(path.read_text())
        assert isinstance(pairs, list), str(path)
        for alias, target in pairs:
            assert alias in aliases and isinstance(target, str) and target.strip(), (path, alias)
            row = aliases[alias]
            assert row['id'] not in translated, 'Duplicate authored source ID: ' + alias
            tokens = row.get('protectedTokens', [])
            actual = re.findall(r'%[a-zA-Z]', target) if 'key' in row else TOKENS.findall(target)
            if collections.Counter(tokens) != collections.Counter(actual):
                token_errors.append((alias, tokens, actual))
            translated[row['id']] = target
        batches.append({'path': str(path.relative_to(ROOT)), 'sha256': sha(path.read_bytes()), 'entries': len(pairs)})
    assert not token_errors, ('Protected token findings', token_errors)
    return rows, aliases, translated, batches


def verify_scene_bindings(translations):
    decisions = json.loads((OUT / 'special-scene-decisions.json').read_text())
    registry_path = ROOT / 'localization-assets/special-scenes.json'
    require_hash(registry_path, decisions['registrySha256'])
    registry = json.loads(registry_path.read_text())
    cases = {c['id']: c for c in decisions['cases']}
    assert set(cases) == {c['id'] for c in registry['cases']}
    for case in registry['cases']:
        targets = {r['id']: r['target'] for r in cases[case['id']]['targetRows']}
        assert set(targets) == {r['id'] for r in case['occurrences']}, 'Special-scene coverage changed: ' + case['id']
        for source_id, target in targets.items():
            assert translations.get(source_id) == target, 'Special-scene target changed; review delta: ' + source_id


def write_exports(rows, translations, generated, fail_after=None):
    writes = 0

    def put(relative, data):
        nonlocal writes
        path = generated / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        writes += 1
        if writes == fail_after:
            raise RuntimeError('Injected export failure after write ' + str(writes))

    by_file = collections.defaultdict(list)
    for row in rows:
        if row['id'] in translations and row['file'].startswith('data/'):
            by_file[row['file']].append(row)
    for name, selected in by_file.items():
        original = (ROOT / 'resource-inspection/source-data' / name).read_bytes()
        result = original
        for row in sorted(selected, key=lambda r: r['byteStart'], reverse=True):
            value = translations[row['id']]
            encoded = escape(value).encode()
            if row['field'].startswith('@'):
                quote = chr(original[row['byteStart'] - 1])
                encoded = escape(value, {'"': '&quot;'} if quote == '"' else {"'": '&apos;'}).encode()
            result = result[:row['byteStart']] + encoded + result[row['byteEnd']:]
        candidates_match(name, original, result)
        put(Path('source-field-replacements') / name, result)
    tree = ET.Element('FTL')
    for row in rows:
        if row['file'].startswith('data/text_') and row['id'] in translations:
            ET.SubElement(tree, 'text', {'name': row['alias'], 'language': 'ru'}).text = translations[row['id']]
    put('text-ru.vnrevival.xml', ET.tostring(tree, encoding='utf-8', xml_declaration=True))
    corpus = [{'id': r['id'], 'alias': r['alias'], 'file': r['file'], 'source': r['source'],
               'translation': translations[r['id']]} for r in rows if r['id'] in translations]
    put('corpus.jsonl', ''.join(json.dumps(r, ensure_ascii=False) + '\n' for r in corpus).encode())
    platform = {r['key']: translations[r['id']] for r in rows if 'key' in r and r['id'] in translations}
    put('platform-macos-ru.json', (json.dumps(platform, ensure_ascii=False, indent=2) + '\n').encode())


def export_binding(rows, translations, batches):
    return {'locale': 'ru', 'totalUnits': len(rows), 'translatedUnits': len(translations),
            'complete': len(rows) == len(translations), 'batches': batches,
            'sourceInventorySha256': sha(SOURCE.read_bytes()),
            'platformInventorySha256': sha((ROOT / 'localization-assets/platform-macos.jsonl').read_bytes()),
            'glossaryManifestSha256': sha((ROOT / 'localization/glossary/manifest.json').read_bytes()),
            'specialRegistrySha256': sha((ROOT / 'localization-assets/special-scenes.json').read_bytes()),
            'specialDecisionsSha256': sha((OUT / 'special-scene-decisions.json').read_bytes()),
            'builderSha256': sha(Path(__file__).read_bytes()),
            'extractorSha256': sha((ROOT / 'tools/extract_assets.py').read_bytes())}


def verify_exports(path, expected_binding=None):
    manifest = json.loads((path / 'manifest.json').read_text())
    binding = manifest['inputs']
    if expected_binding is not None:
        assert binding == expected_binding, 'Export inputs do not match current authored inputs'
    assert manifest['snapshot'] == sha(json.dumps(binding, sort_keys=True, ensure_ascii=False).encode())
    actual_paths = {str(p.relative_to(path)) for p in path.rglob('*') if p.is_file() and p.name != 'manifest.json'}
    assert actual_paths == set(manifest['outputs']), 'Export file set changed'
    for name, expected in manifest['outputs'].items():
        data = (path / name).read_bytes()
        assert sha(data) == expected['sha256'] and len(data) == expected['bytes'], 'Export content changed: ' + name
    corpus = [json.loads(line) for line in (path / 'corpus.jsonl').read_text().splitlines()]
    assert len(corpus) == binding['translatedUnits'] == len({r['id'] for r in corpus})
    return manifest


def select_export_snapshot(current, destination):
    pending = current.parent / '.generated-link-next'
    assert not pending.exists() and not pending.is_symlink(), 'Unreconciled pending export link'
    assert not current.exists() or current.is_dir() or current.is_symlink(), 'Unexpected export selector file'
    legacy = None
    if current.is_dir() and not current.is_symlink():
        legacy = destination.parent / ('legacy-' + sha((current / 'corpus.jsonl').read_bytes()))
        assert not legacy.exists(), 'Legacy export destination already exists'
        os.replace(current, legacy)
    created_pending = False
    try:
        pending.symlink_to(destination.relative_to(current.parent), target_is_directory=True)
        created_pending = True
        os.replace(pending, current)
    except BaseException:
        if created_pending and pending.is_symlink():
            pending.unlink()
        if legacy is not None and not current.exists() and not current.is_symlink():
            os.replace(legacy, current)
        raise


def build(rows, translations, batches, fail_after=None):
    verify_scene_bindings(translations)
    binding = export_binding(rows, translations, batches)
    snapshot = sha(json.dumps(binding, sort_keys=True, ensure_ascii=False).encode())
    runs = OUT / 'generated-runs'
    runs.mkdir(parents=True, exist_ok=True)
    destination = runs / snapshot
    with tempfile.TemporaryDirectory(prefix='.generated-staging-', dir=OUT) as temporary:
        staging = Path(temporary)
        write_exports(rows, translations, staging, fail_after)
        outputs = {str(p.relative_to(staging)): {'sha256': sha(p.read_bytes()), 'bytes': p.stat().st_size}
                   for p in sorted(staging.rglob('*')) if p.is_file()}
        manifest = {'schemaVersion': 1, 'snapshot': snapshot, 'inputs': binding, 'outputs': outputs,
                    'boundary': 'Static text exports only; native consumption, locale wiring and rendering not verified.'}
        (staging / 'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n')
        verify_exports(staging, binding)
        if destination.exists():
            assert verify_exports(destination, binding) == manifest, 'Rebuild is not byte-reproducible'
        else:
            os.replace(staging, destination)
    select_export_snapshot(OUT / 'generated', destination)
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['show', 'validate', 'build', 'verify-export'])
    parser.add_argument('--file')
    parser.add_argument('--start', type=int, default=0)
    parser.add_argument('--limit', type=int, default=60)
    parser.add_argument('--special')
    args = parser.parse_args()
    rows, aliases, translated, batches = load()
    if args.action == 'show':
        selected = [r for r in rows if r['id'] not in translated]
        if args.file:
            selected = [r for r in selected if r['file'].endswith(args.file)]
        if args.special:
            registry = json.loads((ROOT / 'localization-assets/special-scenes.json').read_text())
            group = next(c for c in registry['cases'] if c['id'] == args.special)
            ids = {r['id'] for r in group['occurrences']}
            selected = [r for r in selected if r['id'] in ids]
        for row in selected[args.start:args.start + args.limit]:
            print(json.dumps([row['alias'], row['source']], ensure_ascii=False))
        print('Remaining selected units:', len(selected), file=sys.stderr)
        return
    binding = export_binding(rows, translated, batches)
    if args.action == 'verify-export':
        verify_scene_bindings(translated)
        manifest = verify_exports(OUT / 'generated', binding)
        print(json.dumps({'snapshot': manifest['snapshot'], 'outputs': len(manifest['outputs']),
                          'translatedUnits': len(translated), 'complete': binding['complete']}, indent=2))
        return
    if args.action == 'build':
        build(rows, translated, batches)
    else:
        verify_scene_bindings(translated)
    status = {'locale': 'ru', 'sourceInventorySha256': sha(SOURCE.read_bytes()),
              'glossaryManifestSha256': sha((ROOT / 'localization/glossary/manifest.json').read_bytes()),
              'translatedAndAuthorEdited': len(translated), 'total': len(rows), 'batches': batches,
              'fullSemanticAudit': 'not-run', 'independentDiffAudit': 'not-run', 'runtime': 'not-run: owner accepted text-only scope'}
    receipt = OUT / 'audit/current.json'
    if receipt.exists():
        audit = json.loads(receipt.read_text())
        if audit['acceptedInputs'] == binding:
            status['fullSemanticAudit'] = audit['fullSemanticAudit']
            status['independentDiffAudit'] = audit['independentDiffAudit']
        else:
            status['fullSemanticAudit'] = 'needs-review: audit input binding changed; retain immutable evidence'
            status['independentDiffAudit'] = 'needs-review: audit input binding changed'
    status['exportInputFingerprint'] = sha(json.dumps(binding, sort_keys=True, ensure_ascii=False).encode())
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / 'status.json').write_text(json.dumps(status, ensure_ascii=False, indent=2) + '\n')
    checkpoint = ROOT / 'localization/checkpoint.json'
    state = json.loads(checkpoint.read_text())
    state['locales']['ru']['translatedAndEdited'] = len(translated)
    if state['locales']['ru']['phase'] not in {'editorial', 'package', 'delivery'}:
        state['locales']['ru']['phase'] = 'special-scene-preparation' if not (OUT / 'special-scene-decisions.json').exists() else 'translate-edit'
    checkpoint.write_text(json.dumps(state, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps({k:v for k,v in status.items() if k != 'batches'}, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
