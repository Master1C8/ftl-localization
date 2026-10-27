#!/usr/bin/env python3
"""Prepare an explicit native locale overlay without touching the installed game.

The accepted Russian product supplies the already verified inline lookup IDs.
Every official member and Russian entry is retained. A pilot is explicitly
scoped and never presented as an all-locale build.
"""
import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import localize_locale as text
from build_ru_probe import pkg_entries, replace_members, GAME

SHA = lambda data: hashlib.sha256(data).hexdigest()
ENCODE = lambda value: (json.dumps(value, ensure_ascii=False, indent=2) + '\n').encode()


def reviewed_manifest_hash(review, locale):
    """Recognize the three saved review schemas; ambiguity fails closed."""
    candidates = [review[key] for key in ['artifactManifestSha256', 'generatedManifestSha256']
                  if review.get(key)]
    path = 'localization/' + locale + '/generated/manifest.json'
    value = review.get('sourceGlossaryArtifactClosureHashes', {}).get(path)
    if value:
        candidates.append(value)
    assert candidates and len(set(candidates)) == 1, (locale, 'Missing or conflicting review artifact binding')
    return candidates[0]


def prepare(locales, destination, base_archive=None):
    configuration = json.loads((ROOT / 'App/multilingual-native.json').read_bytes())
    assert locales and len(locales) == len(set(locales))
    assert set(locales) <= set(configuration['locales']), 'Unknown native locale'
    assert not destination.exists(), 'Preserve immutable prior build; reconcile before retry'
    source_archive = base_archive or GAME / 'Contents/Resources/ftl.dat'
    product = source_archive.read_bytes()
    russian = json.loads((ROOT / 'Sources/FTLTranslationInstaller/Resources/ModPayload/manifest.json').read_bytes())
    assert SHA(product) == russian['expectedInstalledArchiveSha256'], 'Installed base is not the supported owned Russian product'
    entries = pkg_entries(product)
    misc = entries['data/text_misc.xml']['data']
    names = entries['data/names.xml']['data']
    existing = ET.fromstring(misc)
    text_keys = [(n.get('name'), n.get('language', '')) for n in existing.findall('text')]
    assert len(text_keys) == len(set(text_keys)), 'Ambiguous existing text keys'
    additions, new_pools, evidence = [], [], {}
    for locale in locales:
        runtime = configuration['locales'][locale]['runtimeCode']
        assert not any(language == runtime for _, language in text_keys)
        cfg, selected, folder, rows, _, targets, batches = text.load(locale)
        assert len(rows) == len(targets) == 5496, (locale, 'Incomplete authored corpus')
        decisions = text.decisions_check(folder, rows, targets, True)
        binding = text.binding(cfg, selected, locale, rows, targets, batches, decisions)
        text.legacy.verify_exports(folder / 'generated', binding)
        review = json.loads((folder / 'review-result.json').read_bytes())
        assert review['status'] == 'clean', (locale, 'Independent text review incomplete')
        assert reviewed_manifest_hash(review, locale) == SHA((folder / 'generated/manifest.json').read_bytes()), (locale, 'Reviewed artifact changed')
        named = 0
        for row in rows:
            if row['file'].startswith('data/text_'):
                value = ET.Element('text', {'name': row['alias'], 'language': runtime})
                value.text = (configuration['locales'][locale]['nativeDisplayName']
                              if row['alias'] == 'language_name' else targets[row['id']])
                additions.append(value)
                named += 1
        inline = 0
        for original in russian['nativeInlineIdBindings']:
            value = ET.Element('text', {'name': original['key'], 'language': runtime})
            value.text = targets[original['id']]
            additions.append(value)
            inline += 1
        generated_names = ET.fromstring((folder / 'generated/source-field-replacements/data/names.xml').read_bytes())
        pools = defaultdict(list)
        for pool in generated_names.findall('nameList'):
            if not pool.get('language'):
                pools[(pool.get('race'), pool.get('sex'))].extend(pool.findall('name'))
        name_fields = 0
        for (race, sex), values in pools.items():
            pool = ET.Element('nameList', {'race': race, 'sex': sex, 'language': runtime})
            pool.extend(values)
            new_pools.append(pool)
            name_fields += sum(1 + ('short' in value.attrib) for value in values)
        assert (named, inline, name_fields) == (5176, 138, 179)
        evidence[locale] = {'runtimeCode': runtime, 'namedFields': named, 'inlineFields': inline,
                            'nameFields': name_fields, 'nativeArchiveFields': named + inline + name_fields,
                            'staticPlatformStartupFieldsNotRebound': 3,
                            'generatedManifestSha256': SHA((folder / 'generated/manifest.json').read_bytes()),
                            'reviewResultSha256': SHA((folder / 'review-result.json').read_bytes()),
                            'inputBinding': binding}
    def append(raw, elements):
        closing = raw.rfind(b'</FTL>')
        assert closing >= 0
        result = raw[:closing] + b'\n' + b'\n'.join(ET.tostring(n, encoding='utf-8') for n in elements) + b'\n' + raw[closing:]
        ET.fromstring(result)
        return result
    replacements = {'data/text_misc.xml': append(misc, additions), 'data/names.xml': append(names, new_pools)}
    built = replace_members(product, replacements)
    actual = pkg_entries(built)
    assert set(actual) == set(entries) and len(actual) == 3218
    for filename, original in entries.items():
        assert actual[filename]['data'] == replacements.get(filename, original['data']), filename
    # Full-field readback after archive packing, including exact locale gating.
    table = ET.fromstring(actual['data/text_misc.xml']['data'])
    lookup = {}
    for node in table.findall('text'):
        key = (node.get('name'), node.get('language', ''))
        assert key not in lookup, ('Duplicate native lookup', key)
        lookup[key] = node.text or ''
    for node in additions:
        assert lookup[(node.get('name'), node.get('language'))] == (node.text or '')
    packed_names = ET.fromstring(actual['data/names.xml']['data'])
    for expected in new_pools:
        matches = [n for n in packed_names.findall('nameList') if n.attrib == expected.attrib]
        # The appended pool gains a separator tail in its containing document.
        # Compare all actual name fields/attributes rather than that outer tail.
        assert len(matches) == 1
        assert [(n.attrib, n.text) for n in matches[0]] == [(n.attrib, n.text) for n in expected]
    destination.mkdir(parents=True)
    (destination / 'ftl.dat').write_bytes(built)
    (destination / 'multilingual-native.json').write_bytes((ROOT / 'App/multilingual-native.json').read_bytes())
    manifest = {'schemaVersion': 1, 'kind': 'native-multilingual-archive-candidate', 'locales': locales,
                'all21Locales': set(locales) == set(configuration['locales']),
                'baseArchiveSha256': SHA(product), 'archiveSha256': SHA(built),
                'sourceBaseArchive': str(source_archive.resolve()),
                'memberCount': len(actual), 'changedMembers': list(replacements),
                'officialAndRussianEntriesPreserved': True, 'localeEvidence': evidence,
                'nativeExecutable': 'separate prepared patch required', 'runtime': 'not-run',
                'visual': 'not-run', 'installed': False}
    (destination / 'manifest.json').write_bytes(ENCODE(manifest))
    print(json.dumps({k: manifest[k] for k in ['locales', 'all21Locales', 'archiveSha256', 'memberCount', 'runtime', 'installed']}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--locales', nargs='+', required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--base-archive', type=Path, help='Explicit immutable Russian product backup; exact supported base hash still required')
    args = parser.parse_args()
    destination = args.output.resolve()
    assert destination.is_relative_to(ROOT / 'dist'), 'Keep project artifacts under canonical dist'
    prepare(args.locales, destination, args.base_archive.resolve() if args.base_archive else None)
