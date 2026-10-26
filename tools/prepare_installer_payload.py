#!/usr/bin/env python3
"""Package the accepted Russian text for the existing native ru slot.

No translated wording is generated here. The sole branding override is the
owner's exact language_name. Original English tables and other locale overlays
are preserved; the game's language-neutral inline display fields are explicit.
"""
from collections import defaultdict
from pathlib import Path
import hashlib
import json
import re
import xml.etree.ElementTree as ET
from xml.sax.saxutils import escape

import localize_text as text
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
    replacements = {}
    for file in sorted((generated / 'source-field-replacements/data').glob('*.xml')):
        if file.name.startswith('text_') or file.name == 'names.xml':
            continue
        replacements['data/' + file.name] = file.read_bytes()
    overlay = ET.fromstring((generated / 'text-ru.vnrevival.xml').read_bytes())
    named = {node.attrib['name']: node for node in overlay}
    assert len(named) == 5176 and named['language_name'].text == 'Русский'
    named['language_name'].text = 'русский VN'
    replacements['data/text-ru.xml'] = ET.tostring(overlay, encoding='utf-8', xml_declaration=True)

    # Project authoring contains English-pool occurrences. Native ru selects the
    # two ru pools instead: transfer their corresponding authored values by sex
    # and stable list order, replacing only recorded ru display byte spans.
    authored_names = ET.fromstring((generated / 'source-field-replacements/data/names.xml').read_bytes())
    pools = defaultdict(list)
    for group in authored_names.findall('nameList'):
        if not group.get('language'):
            pools[(group.get('race'), group.get('sex'))].extend(group.findall('name'))
    source_names = source_entries['data/names.xml']['data']
    original_names = ET.fromstring(source_names)
    native_groups = {index: node for index, node in enumerate(original_names.findall('nameList'), 1)
                     if node.get('language') == 'ru'}
    for group in native_groups.values():
        assert len(group.findall('name')) == len(pools[(group.get('race'), group.get('sex'))])
    changes = []
    for line in (ROOT / 'localization-assets/fields.jsonl').open():
        field = json.loads(line)
        if field['file'] != 'data/names.xml' or field['locale'] != 'ru' or field['role'] != 'reference-only':
            continue
        match = re.fullmatch(r'/FTL\[1\]/nameList\[(\d+)\]/name\[(\d+)\]/(text\(\)|@short)', field['locator'])
        assert match, field['locator']
        group = native_groups[int(match[1])]
        node = pools[(group.get('race'), group.get('sex'))][int(match[2]) - 1]
        target = node.text if match[3] == 'text()' else node.get('short', node.text)
        encoded = escape(target, {'"': '&quot;', "'": '&apos;'} if match[3] == '@short' else {}).encode()
        changes.append((field['byteStart'], field['byteEnd'], encoded))
    names = source_names
    for start, end, value in sorted(changes, reverse=True):
        names = names[:start] + value + names[end:]
    assert len(changes) == 179
    replacements['data/names.xml'] = names
    verified_names = ET.fromstring(names)
    for before, after in zip(original_names.findall('nameList'), verified_names.findall('nameList')):
        assert before.attrib == after.attrib
        if before.get('language') != 'ru':
            assert ET.tostring(before) == ET.tostring(after)
    # The native Swift writer appends in canonical archive-index order. Pin the
    # same order so its complete archive digest is reproducible across writers.
    replacements = {name: replacements[name] for name in source_entries if name in replacements}
    rebuilt = replace_members(original, replacements)
    actual = pkg_entries(rebuilt)
    assert len(actual) == 3218
    for name, member in source_entries.items():
        assert actual[name]['data'] == replacements.get(name, member['data'])
    OUT.mkdir(parents=True, exist_ok=True)
    members = []
    for index, (name, value) in enumerate(sorted(replacements.items()), 1):
        filename = f'{index:02d}-{Path(name).name}'
        (OUT / filename).write_bytes(value)
        members.append({'path': name, 'file': filename, 'sha256': sha(value), 'bytes': len(value)})
    manifest = {'schemaVersion': 1, 'uniqueID': 'VNRevival.FTL.Russian', 'sourceArchiveSha256': SHA,
                'runtimeCode': 'ru', 'languageName': 'русский VN', 'translatedSourceUnits': 5496,
                'nativeArchiveSourceUnits': 5493, 'platformStartupUnits': '3 authored in the text delivery; native startup binding is not changed by this archive installer',
                'authoredSnapshot': binding, 'members': members,
                'expectedInstalledArchiveSha256': sha(rebuilt), 'archiveMembersReadBack': len(actual),
                'ownCrewNameFieldsAppliedToNativeRuPools': len(changes),
                'languageNeutralInlineBindings': sorted(name for name in replacements if name not in ['data/names.xml', 'data/text-ru.xml']),
                'preservation': 'Original English tables, other language overlays, foreign/English name pools, textures/fonts/audio and all other archive members byte-identical. Inline non-table display fields have no locale selector and use the authored Russian values in the installed mod.',
                'brandingOverride': {'key': 'language_name', 'before': 'Русский', 'after': 'русский VN', 'authority': 'Owner request, 2026-10-26'},
                'runtime': 'not-run', 'independentEditorial': 'Owner-approved author self-review; no independent Russian audit claim'}
    (OUT / 'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps({'members': len(members), 'payloadBytes': sum(x['bytes'] for x in members),
                      'expectedInstalledArchiveSha256': sha(rebuilt), 'archiveReadBack': len(actual)}, indent=2))


if __name__ == '__main__':
    prepare()
