#!/usr/bin/env python3
"""Prepare, but never launch, an isolated Russian renderer probe from English text."""
import hashlib
import json
from pathlib import Path
import plistlib
import shutil
import struct
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
GAME = Path('/Users/antonkrutov/Library/Application Support/Steam/steamapps/common/FTL Faster Than Light/FTL.app')
OUT = ROOT / 'dist/probes/ru'
SHA = '2f2d7107ced7498af188016fc2944e29572d9065119482803e094fc80b306b1d'
hash_bytes = lambda b: hashlib.sha256(b).hexdigest()


def pkg_entries(data):
    magic, head, size, count, names_size = struct.unpack_from('>4sHHII', data)
    assert (magic, head, size) == (b'PKG\n', 16, 20)
    names = data[head + count * size:head + count * size + names_size]
    entries = {}
    for index in range(count):
        key_hash, flags, start, length, plain = struct.unpack_from('>IIIII', data, head + index * size)
        name_pos = flags & 0xffffff
        name = names[name_pos:names.index(b'\0', name_pos)].decode()
        assert flags >> 24 == 0 and length == plain and start + length <= len(data)
        assert name not in entries
        entries[name] = {'index': index, 'data': data[start:start + length]}
    return entries


def replace_members(original, replacements):
    entries = pkg_entries(original)
    assert set(replacements).issubset(entries)
    result = bytearray(original)
    for name, content in replacements.items():
        if content == entries[name]['data']:
            continue
        result.extend(b'\0' * (-len(result) % 4))
        start = len(result)
        result.extend(content)
        struct.pack_into('>III', result, 16 + entries[name]['index'] * 20 + 8, start, len(content), len(content))
    rebuilt = bytes(result)
    actual = pkg_entries(rebuilt)
    assert list(actual) == list(entries)
    for name, entry in entries.items():
        assert actual[name]['data'] == replacements.get(name, entry['data']), name
    return rebuilt


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    original = (GAME / 'Contents/Resources/ftl.dat').read_bytes()
    assert hash_bytes(original) == SHA
    assert replace_members(original, {}) == original
    rows = [json.loads(line) for line in (ROOT / 'localization-assets/english.jsonl').read_text().splitlines()]
    english = {r['attributes']['name']: r['source'] for r in rows if r['file'].startswith('data/text_')}
    assert len(english) == 5176
    samples = {
        'language_name': 'RU PROBE: Ёё Йй 0123',
        'mainmenu_options': 'RU-PROBE Ёё Йй',
        'mainmenu_quit': 'RU-PROBE Ъъ Ыы Ьь',
        'welcome': 'RU-PROBE\nЁё Йй Ъъ Ыы Ьь Ээ Юю Яя\nе́ й «АБВ» — 0123456789\n\nАБВ ГДЕ ЁЖЗ ИЙК ЛМН ОПР СТУ ФХЦ ЧШЩ ЪЫЬ ЭЮЯ.\n\n' + ('АБВГДЕ ЁЖЗИЙК ЛМНОПР СТУФХЦ ЧШЩЪЫЬ ЭЮЯ. ' * 8),
        'button_close': 'RU-PROBE Ёё Йй',
        'tutorial_SHIP_INTRO_1': 'RU-PROBE\nЁё Йй е́ й — 0123.\n' + ('АБВ ГДЕ ЁЖЗ ИЙК ЛМН ОПР СТУ ФХЦ ЧШЩ ЪЫЬ ЭЮЯ. ' * 5),
        'version': 'RU-PROBE \\1 Ёё Йй',
    }
    assert samples.keys() <= english.keys()
    tree = ET.Element('FTL')
    for key, source in english.items():
        ET.SubElement(tree, 'text', {'name': key, 'language': 'ru'}).text = samples.get(key, source)
    overlay = ET.tostring(tree, encoding='utf-8', xml_declaration=True)
    actual = {e.attrib['name']: e.text or '' for e in ET.fromstring(overlay)}
    assert list(actual) == list(english)
    assert all(actual[k] == samples.get(k, v) for k, v in english.items())
    archive = replace_members(original, {'data/text-ru.xml': overlay})
    app = OUT / 'FTL-RU-Probe.app'
    contents = app / 'Contents'
    (contents / 'MacOS').mkdir(parents=True, exist_ok=True)
    (contents / 'Resources').mkdir(exist_ok=True)
    copied = {}
    for relative in ['MacOS/FTL', 'MacOS/libsteam_api.dylib', 'Resources/en.lproj/SIL.strings', 'Resources/ja.lproj/SIL.strings']:
        target = contents / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(GAME / 'Contents' / relative, target)
        copied[relative] = hash_bytes(target.read_bytes())
    info = plistlib.loads((GAME / 'Contents/Info.plist').read_bytes())
    info['CFBundleIdentifier'] = 'fun.vnrevival.ftl.ru-probe'
    info['CFBundleName'] = 'FTL RU Probe'
    info.pop('CFBundleIconFile', None)
    (contents / 'Info.plist').write_bytes(plistlib.dumps(info))
    (contents / 'Resources/ftl.dat').write_bytes(archive)
    (OUT / 'text-ru-probe.xml').write_bytes(overlay)
    (OUT / 'isolated-home/Library/Application Support/FasterThanLight').mkdir(parents=True, exist_ok=True)
    receipt = {'schemaVersion': 1, 'sourceArchiveSha256': SHA, 'probeArchiveSha256': hash_bytes(archive),
               'probeOverlaySha256': hash_bytes(overlay), 'allArchiveMembersReadBack': 3218,
               'changedMembers': ['data/text-ru.xml'], 'noOpArchiveByteExact': True,
               'textProvenance': 'All 5176 base values authored in English source; seven replacements are synthetic script diagnostics. No official Russian wording copied.',
               'samples': samples, 'copiedFileHashes': copied, 'app': str(app),
               'proposedHome': str(OUT / 'isolated-home'),
               'runtime': 'not-run', 'saveIsolation': 'not-yet-verified; real profile must be denied writes before a launch',
               'nextAction': 'Obtain current owner authorization for isolated launch/visual check, or explicit decision to proceed with text-only work before runtime feasibility.'}
    (OUT / 'probe.json').write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps({k: v for k, v in receipt.items() if k not in {'samples', 'copiedFileHashes'}}, indent=2))


if __name__ == '__main__':
    main()
