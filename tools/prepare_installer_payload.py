#!/usr/bin/env python3
"""Package the accepted Russian text as a separate native locale.

No translated wording is generated here. All official overlays are retained.
Inline display fields get explicit native IDs with exact English fallback and
separately gated ru-vnrevival wording. A backup is not locale coexistence.
"""
from collections import defaultdict
from pathlib import Path
import hashlib
import json
import re
import xml.etree.ElementTree as ET
from xml.sax.saxutils import escape

import localize_text as text
from build_font_punctuation import replacements as font_replacements
from build_ru_probe import pkg_entries, replace_members, GAME, SHA

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'Sources/FTLTranslationInstaller/Resources/ModPayload'
sha = lambda b: hashlib.sha256(b).hexdigest()


def prepare():
    rows, aliases, translations, batches = text.load()
    assert len(translations) == len(rows) == 5496
    binding = text.export_binding(rows, translations, batches)
    generated = ROOT / 'localization/ru/generated'
    text.verify_exports(generated, binding)
    archive_path = GAME / 'Contents/Resources/ftl.dat'
    original = archive_path.read_bytes()
    if sha(original) != SHA:
        backup_dir = GAME.parent / '.vnrevival-ftl-ru'
        receipt = json.loads((backup_dir / 'receipt.json').read_text())
        assert receipt['uniqueID'] == 'VNRevival.FTL.Russian'
        assert receipt['gameArchivePath'] == str(archive_path)
        assert receipt['installedSha256'] == sha(original)
        assert receipt['originalSha256'] == SHA
        assert receipt['backupFile'] == f'original-{SHA}.dat'
        original = (backup_dir / receipt['backupFile']).read_bytes()
    assert sha(original) == SHA
    source_entries = pkg_entries(original)
    runtime = 'ru-vnrevival'
    replacements = {}
    patched_fonts, font_evidence = font_replacements()
    for filename, value in patched_fonts.items():
        original_font = (ROOT / 'resource-inspection/source-data' / filename).read_bytes()
        assert source_entries[filename]['data'] == original_font
        replacements[filename] = value
    named_nodes = []
    overlay = ET.fromstring((generated / 'text-ru.vnrevival.xml').read_bytes())
    for node in overlay:
        node.set('language', runtime)
        if node.get('name') == 'language_name':
            assert node.text == 'Русский'
            node.text = 'русский VN'
        named_nodes.append(node)
    assert len(named_nodes) == 5176
    bindings = []
    by_file = defaultdict(list)
    for row in rows:
        if row['file'].startswith('data/') and not row['file'].startswith('data/text_') and row['file'] != 'data/names.xml':
            by_file[row['file']].append(row)
    for filename, selected in by_file.items():
        content = source_entries[filename]['data']
        edits = []
        for row in selected:
            key = 'vnrevival_ftl_' + row['alias']
            assert key not in {n.get('name') for n in named_nodes}
            before = ET.Element('text', {'name': key}); before.text = row['source']
            target = ET.Element('text', {'name': key, 'language': runtime}); target.text = translations[row['id']]
            named_nodes.extend([before, target])
            start = content.rfind(b'<', 0, row['byteStart'])
            opening = content[start:row['byteStart']]
            assert re.fullmatch(rb'<' + row['tag'].encode() + rb'\s*>', opening), (row['id'], opening)
            changed = opening[:-1] + b' id="' + key.encode() + b'">'
            edits.append((start, row['byteStart'], changed))
            bindings.append({'id': row['id'], 'alias': row['alias'], 'key': key, 'file': filename,
                             'source': row['source'], 'target': translations[row['id']], 'contract': 'Native id lookup; exact English fallback retained; target entry gated by ru-vnrevival'})
        for start, end, value in sorted(edits, reverse=True):
            content = content[:start] + value + content[end:]
        ET.fromstring(content)
        replacements[filename] = content
    assert len(bindings) == 138
    # Add language-gated strings to an already loaded table, retaining every
    # original English field and all nine official overlay members unchanged.
    misc = source_entries['data/text_misc.xml']['data']
    closing = misc.rfind(b'</FTL>'); assert closing >= 0
    added = b'\n<!-- VN Revival: separate ru-vnrevival entries; original locales retained -->\n' + b'\n'.join(ET.tostring(n, encoding='utf-8') for n in named_nodes) + b'\n'
    replacements['data/text_misc.xml'] = misc[:closing] + added + misc[closing:]
    authored_names = ET.fromstring((generated / 'source-field-replacements/data/names.xml').read_bytes())
    pools = defaultdict(list)
    for group in authored_names.findall('nameList'):
        if not group.get('language'):
            pools[(group.get('race'), group.get('sex'))].extend(group.findall('name'))
    original_names = source_entries['data/names.xml']['data']
    new_pools = []
    for (race, sex), names in pools.items():
        node = ET.Element('nameList', {'race': race, 'sex': sex, 'language': runtime})
        node.extend(names); new_pools.append(node)
    closing = original_names.rfind(b'</FTL>'); assert closing >= 0
    replacements['data/names.xml'] = original_names[:closing] + b'\n' + b'\n'.join(ET.tostring(n, encoding='utf-8') for n in new_pools) + b'\n' + original_names[closing:]
    assert sum(len(node) + sum('short' in name.attrib for name in node) for node in new_pools) == 179
    for filename in replacements:
        if filename.startswith('data/'):
            ET.fromstring(replacements[filename])
    assert 'data/text-ru.xml' not in replacements
    assert source_entries['data/text-ru.xml']['data'] == pkg_entries(original)['data/text-ru.xml']['data']
    # The native Swift writer appends in canonical archive-index order. Pin the
    # same order so its complete archive digest is reproducible across writers.
    replacements = {name: replacements[name] for name in source_entries if name in replacements}
    rebuilt = replace_members(original, replacements)
    actual = pkg_entries(rebuilt)
    assert len(actual) == 3218
    for name, member in source_entries.items():
        assert actual[name]['data'] == replacements.get(name, member['data'])
        if re.fullmatch(r'data/text-[^/]+\.xml', name):
            assert actual[name]['data'] == member['data'], 'Official overlay changed: ' + name
    OUT.mkdir(parents=True, exist_ok=True)
    prior_path = OUT / 'manifest.json'
    if prior_path.exists():
        prior = json.loads(prior_path.read_text())
        allowed = {m['file']: m['sha256'] for m in prior['members']}
        if prior.get('executablePatch'): allowed[prior['executablePatch']['file']] = prior['executablePatch']['sha256']
        assert {p.name for p in OUT.iterdir() if p.is_file()} <= set(allowed) | {'manifest.json'}
        for filename, expected in allowed.items():
            path = OUT / filename
            assert sha(path.read_bytes()) == expected, filename
        for filename in allowed: (OUT / filename).unlink()
    members = []
    for index, (name, value) in enumerate(sorted(replacements.items()), 1):
        filename = f'{index:02d}-{Path(name).name}'.replace('&', '_and_')
        (OUT / filename).write_bytes(value)
        members.append({'path': name, 'file': filename, 'sha256': sha(value), 'bytes': len(value)})
    manifest = {'schemaVersion': 1, 'uniqueID': 'VNRevival.FTL.Russian', 'sourceArchiveSha256': SHA,
                'runtimeCode': runtime, 'languageName': 'русский VN', 'translatedSourceUnits': 5496,
                'nativeArchiveSourceUnits': 5493, 'platformStartupUnits': '3 authored in the text delivery; native startup binding is not changed by this archive installer',
                'authoredSnapshot': binding, 'members': members,
                'expectedInstalledArchiveSha256': sha(rebuilt), 'archiveMembersReadBack': len(actual),
                'ownCrewNameFieldsAppliedToSeparateNativePools': 179,
                'nativeInlineIdBindings': bindings,
                'preservation': 'Every official overlay including data/text-ru.xml is byte-identical. Original name pools and English strings are retained. New ru-vnrevival values are separately gated; formerly inline fields retain exact English fallback values through declared native id bindings.',
                'brandingOverride': {'key': 'language_name', 'before': 'Русский', 'after': 'русский VN', 'authority': 'Owner request, 2026-10-26'},
                'fontPunctuation': {'policy': 'App/font-patch-policy.json', 'policySha256': sha((ROOT / 'App/font-patch-policy.json').read_bytes()),
                                    'fonts': font_evidence, 'preservation': 'Existing glyph records, bitmaps, atlas dimensions and metrics unchanged. Missing native punctuation added; this additive common-font repair is shared by native locales.'},
                'runtime': 'not-run', 'independentEditorial': 'Owner-approved author self-review; no independent Russian audit claim'}
    native = (ROOT / 'App/native-locale-patch.json').read_bytes()
    native_plan = json.loads(native)
    assert native_plan['runtimeCode'] == runtime and runtime not in native_plan['nativeEntriesBefore']
    assert native_plan['nativeEntriesAfter'] == native_plan['nativeEntriesBefore'] + [runtime]
    (OUT / 'native-locale-patch.json').write_bytes(native)
    manifest['executablePatch'] = {'path': 'Contents/MacOS/FTL', 'file': 'native-locale-patch.json', 'sha256': sha(native), 'bytes': len(native)}
    (OUT / 'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps({'members': len(members), 'payloadBytes': sum(x['bytes'] for x in members),
                      'expectedInstalledArchiveSha256': sha(rebuilt), 'archiveReadBack': len(actual)}, indent=2))


if __name__ == '__main__':
    prepare()
