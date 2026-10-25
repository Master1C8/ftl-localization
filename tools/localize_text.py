#!/usr/bin/env python3
"""Store direct-authored translations by exact source identity; never generate wording."""
import argparse
import collections
import csv
import hashlib
import json
from pathlib import Path
import re
import sys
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


def build(rows, translations):
    verify_scene_bindings(translations)
    generated = OUT / 'generated'
    generated.mkdir(parents=True, exist_ok=True)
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
        path = generated / 'source-field-replacements' / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(result)
    tree = ET.Element('FTL')
    for row in rows:
        if row['file'].startswith('data/text_') and row['id'] in translations:
            ET.SubElement(tree, 'text', {'name': row['alias'], 'language': 'ru'}).text = translations[row['id']]
    (generated / 'text-ru.vnrevival.xml').write_bytes(ET.tostring(tree, encoding='utf-8', xml_declaration=True))
    with (generated / 'corpus.jsonl').open('w') as stream:
        for row in rows:
            if row['id'] in translations:
                stream.write(json.dumps({'id': row['id'], 'alias': row['alias'], 'file': row['file'], 'source': row['source'], 'translation': translations[row['id']]}, ensure_ascii=False) + '\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['show', 'validate', 'build'])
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
    if args.action == 'build':
        build(rows, translated)
    else:
        verify_scene_bindings(translated)
    status = {'locale': 'ru', 'sourceInventorySha256': sha(SOURCE.read_bytes()),
              'glossaryManifestSha256': sha((ROOT / 'localization/glossary/manifest.json').read_bytes()),
              'translatedAndAuthorEdited': len(translated), 'total': len(rows), 'batches': batches,
              'fullSemanticAudit': 'not-run', 'independentDiffAudit': 'not-run', 'runtime': 'not-run: owner accepted text-only scope'}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / 'status.json').write_text(json.dumps(status, ensure_ascii=False, indent=2) + '\n')
    checkpoint = ROOT / 'localization/checkpoint.json'
    state = json.loads(checkpoint.read_text())
    state['locales']['ru']['translatedAndEdited'] = len(translated)
    state['locales']['ru']['phase'] = 'special-scene-preparation' if not (OUT / 'special-scene-decisions.json').exists() else 'translate-edit'
    checkpoint.write_text(json.dumps(state, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps({k:v for k,v in status.items() if k != 'batches'}, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
