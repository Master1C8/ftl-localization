#!/usr/bin/env python3
"""Read-only FTL 1.6.13 PKG extraction and exact localization-field validation."""
import argparse
import collections
import hashlib
import json
import plistlib
from pathlib import Path, PurePosixPath
import re
import struct
import sys
import xml.parsers.expat as expat
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_ARCHIVE = Path('/Users/antonkrutov/Library/Application Support/Steam/steamapps/common/FTL Faster Than Light/FTL.app/Contents/Resources/ftl.dat')
ARCHIVE_SHA = '2f2d7107ced7498af188016fc2944e29572d9065119482803e094fc80b306b1d'
RAW = ROOT / 'resource-inspection/source-data'
OUT = ROOT / 'localization-assets'
TAG = re.compile(rb'<(?:"[^"]*"|\x27[^\x27]*\x27|[^\x27">])*>')
ATTR = re.compile(rb'([A-Za-z_:][\w:.-]*)\s*=\s*([\x27"])(.*?)\2', re.S)
TOKENS = re.compile(r'\\[1-9][0-9]*|%[A-Za-z][A-Za-z0-9_]*|\\[nr]')
DISPLAY = {'title', 'desc', 'short', 'tooltip', 'class', 'name'}
LOCALES = {'de': 'de', 'es': 'es', 'fr': 'fr', 'it': 'it', 'ja': 'ja',
           'pl': 'pl', 'pt': 'pt-BR', 'ru': 'ru', 'zh-Hans': 'zh'}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def json_bytes(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + '\n').encode()


def jsonl(rows):
    return ''.join(json.dumps(r, ensure_ascii=False, separators=(',', ':')) + '\n' for r in rows).encode()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def load_archive(path):
    data = path.read_bytes()
    require(sha(data) == ARCHIVE_SHA, 'Archive changed: review the new build before extraction.')
    magic, head, entry_size, count, names_size = struct.unpack_from('>4sHHII', data)
    require((magic, head, entry_size) == (b'PKG\n', 16, 20), 'Unsupported PKG layout')
    names_start = head + count * entry_size
    names = data[names_start:names_start + names_size]
    files, inventory, seen = {}, [], set()
    for index in range(count):
        path_hash, path_flags, offset, size, unpacked = struct.unpack_from('>IIIII', data, head + index * entry_size)
        name_offset, flags = path_flags & 0xffffff, path_flags >> 24
        require(name_offset < len(names), 'Invalid pathname offset')
        name = names[name_offset:names.index(b'\0', name_offset)].decode('utf-8')
        pp = PurePosixPath(name)
        require(not pp.is_absolute() and '..' not in pp.parts and name not in seen, 'Unsafe/duplicate path: ' + name)
        seen.add(name)
        require(flags == 0 and size == unpacked, 'Unsupported compressed/flagged entry: ' + name)
        require(offset >= names_start + names_size and offset + size <= len(data), 'Invalid data bounds: ' + name)
        content = data[offset:offset + size]
        selected = name.startswith(('data/', 'fonts/'))
        inventory.append({'index': index, 'path': name, 'pathHash': path_hash, 'flags': flags,
                          'offset': offset, 'bytes': size, 'sha256': sha(content), 'extracted': selected,
                          'role': 'font-resource' if name.startswith('fonts/') else 'data' if name.startswith('data/') else 'excluded-texture' if name.startswith('img/') else 'excluded-audio'})
        if selected:
            files[name] = content
    return files, inventory


def classification(file, node, field):
    tag, parent = node['tag'], node['parent']
    if field.startswith('@'):
        if file == 'data/names.xml' and tag == 'name' and parent == 'nameList' and field == '@short':
            return ('reference-only', 'official localized crew-name abbreviation') if node['locale'] != 'en' else ('translate', 'displayed crew-name abbreviation')
        return 'preserve-exactly', 'XML identifier, lookup, locale selector, condition, numeric or resource attribute'
    if file.startswith('data/text-'):
        return 'reference-only', 'official translation overlay; not an English semantic source'
    if file == 'data/names.xml' and tag == 'name' and parent == 'nameList':
        return ('reference-only', 'official localized crew-name list') if node['locale'] != 'en' else ('translate', 'default English crew-name pool')
    if node['owner'] == 'CHARACTER_TEST':
        return 'preserve-exactly', 'developer glyph diagnostic; character sequence is the test input'
    if tag == 'text':
        return 'translate', 'named localized string or inline displayed event/tutorial text'
    if parent.endswith('Blueprint') and tag in DISPLAY:
        return 'translate', 'inline blueprint display field; retain NOLOC/test reachability context'
    return 'preserve-exactly', 'non-display FTL data grammar: lookup, enum, command, layout, numeric or resource value'


def fields_for(file, data):
    """Expat supplies grammar and decoded values; byte spans preserve original XML."""
    if not file.endswith('.xml'):
        return [{'id': file + '#bytes', 'file': file, 'locator': '#bytes', 'field': 'bytes',
                 'role': 'preserve-exactly', 'reason': 'credit names, ship layout or native font binary',
                 'bytes': len(data), 'sha256': sha(data)}]
    parser = expat.ParserCreate()
    stack, rows = [], []

    def start(tag, attrs):
        pos = parser.CurrentByteIndex
        match = TAG.match(data, pos)
        require(match is not None, file + ': cannot locate start tag')
        if stack:
            par = stack[-1]
            par['children'] += 1
            par['counts'][tag] += 1
            ordinal = par['counts'][tag]
            path = par['path'] + '/' + tag + '[' + str(ordinal) + ']'
        else:
            path = '/' + tag + '[1]'
        node = {'tag': tag, 'parent': stack[-1]['tag'] if stack else '', 'path': path,
                'attrs': attrs, 'start': match.end(), 'children': 0, 'counts': collections.Counter(), 'text': [], 'segments': [],
                'locale': attrs.get('language', stack[-1]['locale'] if stack else 'en'),
                'owner': attrs.get('name', stack[-1]['owner'] if stack else ''),
                'context': [{'tag': n['tag'], 'attributes': n['attrs']} for n in stack if n['attrs']]}
        stack.append(node)
        for a in ATTR.finditer(match.group()):
            key = a.group(1).decode()
            emit(node, '@' + key, attrs[key], pos + a.start(3), pos + a.end(3))

    def emit(node, field, value, begin, end):
        role, reason = classification(file, node, field)
        loc = node['path'] + '/' + field
        row = {'id': file + '#' + loc, 'file': file, 'locator': loc, 'field': field,
               'tag': node['tag'], 'parent': node['parent'], 'attributes': node['attrs'],
               'context': node['context'], 'locale': node['locale'], 'owner': node['owner'],
               'role': role, 'reason': reason, 'source': value, 'raw': data[begin:end].decode('utf-8'),
               'byteStart': begin, 'byteEnd': end}
        if role == 'translate':
            row['protectedTokens'] = TOKENS.findall(value)
        rows.append(row)

    def end(tag):
        node = stack.pop()
        value = ''.join(node['text'])
        if node['children']:
            segments = [(pos, val) for pos, val in node['segments'] if val.strip()]
            for ordinal, (pos, val) in enumerate(segments, 1):
                # Two shipped XML anomalies: punctuation after a child element.
                # These are outside displayed <text>, not prose to translate.
                require((file, node['tag'], val.strip()) in {
                    ('data/events_pirate.xml', 'eventList', '-'),
                    ('data/events_zoltan.xml', 'choice', '.')},
                    file + ': unreviewed mixed content requires an adapter')
                finish = data.find(b'<', pos)
                emit(node, 'text()[' + str(ordinal) + ']', val, pos, finish)
        elif value.strip() or (node['tag'] == 'text' and 'name' in node['attrs']):
            emit(node, 'text()', value, node['start'], parser.CurrentByteIndex)

    def chars(value):
        if stack:
            stack[-1]['text'].append(value)
            stack[-1]['segments'].append((parser.CurrentByteIndex, value))

    parser.StartElementHandler = start
    parser.EndElementHandler = end
    parser.CharacterDataHandler = chars
    parser.ExternalEntityRefHandler = lambda *args: 0
    parser.Parse(data, True)
    require(len({r['id'] for r in rows}) == len(rows), file + ': duplicate field ID')
    for row in rows:
        require(row['raw'] == data[row['byteStart']:row['byteEnd']].decode(), 'Raw-span mismatch')
    return rows


def candidates_match(file, original, candidate):
    expected, actual = fields_for(file, original), fields_for(file, candidate)
    require([r['id'] for r in expected] == [r['id'] for r in actual], file + ': field identity/order changed')
    for old, new in zip(expected, actual):
        if old['role'] != 'translate':
            require(old.get('raw', old.get('sha256')) == new.get('raw', new.get('sha256')), 'Protected field changed: ' + old['id'])
        else:
            require(collections.Counter(old['protectedTokens']) == collections.Counter(TOKENS.findall(new['source'])), 'Protected interpolation/escape token changed: ' + old['id'])

    def skeleton(content, rows):
        result, cursor = [], 0
        for row in sorted((r for r in rows if r['role'] == 'translate'), key=lambda r: r['byteStart']):
            result.extend([content[cursor:row['byteStart']], b'LOCALIZED_FIELD'])
            cursor = row['byteEnd']
        result.append(content[cursor:])
        return b''.join(result)
    require(skeleton(original, expected) == skeleton(candidate, actual), file + ': protected XML structure, comments or whitespace changed')


def build(files, inventory):
    all_fields = [r for name, content in sorted(files.items()) for r in fields_for(name, content)]
    english = [r for r in all_fields if r['role'] == 'translate']
    tables = [r for r in english if r['file'].startswith('data/text_')]
    table_names = [r['attributes']['name'] for r in tables]
    require(len(table_names) == len(set(table_names)), 'Duplicate English string keys')
    output = {'fields.jsonl': jsonl(all_fields), 'english.jsonl': jsonl(english), 'archive-inventory.json': json_bytes(inventory)}
    refs = [r for r in all_fields if r['field'] == '@id' and r['tag'] in {
        'text', 'title', 'short', 'desc', 'tooltip', 'class', 'name', 'unlock',
        'crewMember', 'shortname', 'power', 'flavorType', 'default', 'PC', 'IPAD'}]
    refs += [r for r in all_fields if r.get('tag') == 'tip' and r['field'] == 'text()']
    # sector name/@short holds a lookup key, unlike nameList/name/@short.
    refs += [r for r in all_fields if r['file'] == 'data/sector_data.xml' and r['tag'] == 'name' and r['field'] == '@short']
    missing_refs = [r['id'] for r in refs if r['source'] not in set(table_names)]
    require(not missing_refs, 'Unresolved display references: ' + str(missing_refs))
    reference_report = []
    for runtime, site in LOCALES.items():
        rows = [r for r in all_fields if r['file'] == 'data/text-' + runtime + '.xml' and r['field'] == 'text()']
        keys = [r['attributes']['name'] for r in rows]
        require(len(keys) == len(set(keys)), 'Duplicate official overlay key: ' + runtime)
        output['official/' + runtime + '.jsonl'] = jsonl(rows)
        reference_report.append({'runtimeLocale': runtime, 'siteLocale': site, 'file': 'data/text-' + runtime + '.xml',
                                 'entries': len(rows), 'missingEnglishKeys': sorted(set(table_names) - set(keys)),
                                 'extraKeys': sorted(set(keys) - set(table_names)),
                                 'emptyKeys': [r['attributes']['name'] for r in rows if not r['source'].strip()],
                                 'crewNameFields': sum(r['role'] == 'reference-only' and r['file'] == 'data/names.xml' and r['locale'] == runtime for r in all_fields)})
    output['official-localizations.json'] = json_bytes(reference_report)
    output['text-references.json'] = json_bytes({'references': [{'id': r['id'], 'key': r['source']} for r in refs], 'unresolved': missing_refs})
    summary = {'schemaVersion': 1, 'game': 'FTL: Faster Than Light', 'version': '1.6.13', 'steamBuildId': '4710954',
               'archiveSha256': ARCHIVE_SHA, 'archiveEntries': len(inventory), 'extractedFiles': len(files),
               'dataFiles': sum(n.startswith('data/') for n in files), 'fontFiles': sum(n.startswith('fonts/') for n in files),
               'extractedBytes': sum(map(len, files.values())), 'fieldCounts': dict(collections.Counter(r['role'] for r in all_fields)),
               'englishTranslationUnits': len(english), 'englishTableUnits': len(tables),
               'englishUnitsByFile': dict(sorted(collections.Counter(r['file'] for r in english).items())),
               'englishWordCount': sum(len(re.findall(r"\b[\w]+(?:['’-][\w]+)*\b", r['source'])) for r in english),
               'unresolvedDisplayReferences': len(missing_refs),
               'sourcePath': str(DEFAULT_ARCHIVE), 'originalRoot': str(RAW),
               'excluded': {'textures': sum(n['role'] == 'excluded-texture' for n in inventory), 'audio': sum(n['role'] == 'excluded-audio' for n in inventory), 'videos': 0},
               'outputs': {name: {'sha256': sha(value), 'bytes': len(value)} for name, value in output.items()}}
    output['manifest.json'] = json_bytes(summary)
    return output, summary, all_fields


def probe(files, all_fields):
    for name, content in files.items():
        candidates_match(name, content, content)
    file = 'data/text_misc.xml'
    original = files[file]
    field = next(r for r in all_fields if r.get('attributes', {}).get('name') == 'button_close' and r['field'] == 'text()' and r['file'] == file)
    replacement = 'A & B < C "D"'
    candidate = original[:field['byteStart']] + escape(replacement).encode() + original[field['byteEnd']:]
    candidates_match(file, original, candidate)
    require(next(r['source'] for r in fields_for(file, candidate) if r['id'] == field['id']) == replacement, 'Escaped substitution did not round-trip')
    attr = next(r for r in all_fields if r['file'] == file and r['field'] == '@name')
    bad = original[:attr['byteStart']] + b'changed_key' + original[attr['byteEnd']:]
    try:
        candidates_match(file, original, bad)
    except ValueError as error:
        require(str(error).startswith('Protected field changed:'), 'Negative test failed for an unrelated guard')
    else:
        raise ValueError('Changed lookup key was accepted')
    token_field = next(r for r in all_fields if r['file'] == file and r['role'] == 'translate' and '\\1' in r['source'])
    token_candidate = original[:token_field['byteStart']] + token_field['raw'].replace('\\1', '\\2').encode() + original[token_field['byteEnd']:]
    try:
        candidates_match(file, original, token_candidate)
    except ValueError as error:
        require(str(error).startswith('Protected interpolation/escape token changed:'), 'Token negative test failed at the wrong guard')
    else:
        raise ValueError('Changed interpolation token was accepted')
    sector = next(r for r in all_fields if r['file'] == 'data/sector_data.xml' and r['field'] == '@short')
    require(sector['role'] == 'preserve-exactly', 'Sector short-name lookup was misclassified as a displayed crew abbreviation')
    sector_source = files[sector['file']]
    sector_bad = sector_source[:sector['byteStart']] + b'changed_sector_lookup' + sector_source[sector['byteEnd']:]
    try:
        candidates_match(sector['file'], sector_source, sector_bad)
    except ValueError as error:
        require(str(error).startswith('Protected field changed:'), 'Sector lookup negative test failed at wrong guard')
    else:
        raise ValueError('Changed sector lookup was accepted')
    return {'noOpFiles': len(files), 'byteExact': True, 'escapedSubstitution': 'passed', 'protectedKeyNegativeControl': 'passed',
            'protectedTokenNegativeControl': 'passed', 'sectorLookupNegativeControl': 'passed', 'boundary': 'XML field extraction/replacement/read-back only; no archive repack or game runtime',
            'archiveRepack': 'not-run', 'runtime': 'not-run'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['extract', 'verify', 'validate-candidate'])
    parser.add_argument('--archive', type=Path, default=DEFAULT_ARCHIVE)
    parser.add_argument('--candidate-root', type=Path)
    args = parser.parse_args()
    files, inventory = load_archive(args.archive)
    output, summary, fields = build(files, inventory)
    platform_files = {}
    platform_rows = []
    for locale in ['en', 'ja']:
        name = 'platform/macos/' + locale + '.lproj/SIL.strings'
        value = (args.archive.parent / (locale + '.lproj/SIL.strings')).read_bytes()
        platform_files[name] = value
        for key, text in plistlib.loads(value).items():
            platform_rows.append({'id': name + '#' + key, 'file': name, 'key': key, 'source': text,
                                  'role': 'translate' if locale == 'en' else 'reference-only',
                                  'protectedTokens': re.findall(r'%[a-zA-Z]', text), 'locale': locale})
    output['platform-macos.jsonl'] = jsonl(platform_rows)
    output['platform-manifest.json'] = json_bytes({'files': {n: {'sha256': sha(v), 'bytes': len(v)} for n, v in platform_files.items()},
                                                  'englishUnits': 3, 'japaneseReferenceUnits': 3})
    if args.action == 'validate-candidate':
        require(args.candidate_root is not None, '--candidate-root is required')
        for name, original in files.items():
            candidates_match(name, original, (args.candidate_root / name).read_bytes())
        for name, original in platform_files.items():
            actual = plistlib.loads((args.candidate_root / name).read_bytes())
            expected = plistlib.loads(original)
            require(actual.keys() == expected.keys(), 'Platform string keys changed: ' + name)
            for key, value in expected.items():
                require(collections.Counter(re.findall(r'%[a-zA-Z]', value)) == collections.Counter(re.findall(r'%[a-zA-Z]', actual[key])), 'Platform printf tokens changed: ' + key)
                if '/ja.lproj/' in name:
                    require(actual[key] == value, 'Official Japanese reference changed: ' + key)
        print('All candidate files preserve exact control fields, references, structure and interpolation tokens.')
        return
    if args.action == 'extract':
        # Check all existing originals before the first write; never overwrite differing work.
        for name, value in {**files, **platform_files}.items():
            path = RAW / name
            require(not path.exists() or path.read_bytes() == value, 'Existing output differs: ' + str(path))
        for name, value in {**files, **platform_files}.items():
            path = RAW / name
            path.parent.mkdir(parents=True, exist_ok=True)
            if not path.exists():
                path.write_bytes(value)
        for name, value in output.items():
            path = OUT / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(value)
    for name, value in {**files, **platform_files}.items():
        require((RAW / name).read_bytes() == value, 'Extracted original differs: ' + name)
    for name, value in output.items():
        require((OUT / name).read_bytes() == value, 'Generated inventory differs: ' + name)
    result = probe(files, fields)
    result.update({'archiveSha256': ARCHIVE_SHA, 'englishTranslationUnits': summary['englishTranslationUnits'],
                   'manifestSha256': sha(output['manifest.json']), 'extractorSha256': sha(Path(__file__).read_bytes())})
    if args.action == 'extract':
        (OUT / 'validation.json').write_bytes(json_bytes(result))
    print(json.dumps({'files': len(files), 'englishUnits': summary['englishTranslationUnits'], 'roles': summary['fieldCounts'],
                      'unresolvedDisplayReferences': summary['unresolvedDisplayReferences'], 'verification': result}, indent=2))


if __name__ == '__main__':
    try:
        main()
    except (ValueError, OSError, expat.ExpatError) as error:
        sys.exit(str(error))
