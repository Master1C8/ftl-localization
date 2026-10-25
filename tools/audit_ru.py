#!/usr/bin/env python3
"""Pin review inputs and record explicit author reads; never generate translations."""
import argparse
import collections
import hashlib
import json
from pathlib import Path
import re
import xml.etree.ElementTree as ET

import localize_text as text

ROOT = text.ROOT
AUDIT = ROOT / 'localization/ru/audit'
RUN = AUDIT / 'semantic-001'


def encode(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + '\n').encode()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def topology(rows):
    """Use real XML consumer roots, not adjacency in the flattened string tables."""
    aliases = {r['alias']: r['id'] for r in rows}
    inline = {r['id']: r['id'] for r in rows if not r['file'].startswith('data/text_')}
    groups, memberships, file_hashes = {}, collections.defaultdict(set), {}
    base = ROOT / 'resource-inspection/source-data/data'
    for path in sorted(base.glob('*.xml')):
        if path.name.startswith('text_') or path.name.startswith('text-'):
            continue
        data = path.read_bytes()
        file = 'data/' + path.name
        file_hashes[file] = digest(data)
        root = ET.fromstring(data)
        counts = collections.Counter()
        for child in root:
            counts[child.tag] += 1
            loc = '/' + root.tag + '[1]/' + child.tag + '[' + str(counts[child.tag]) + ']'
            group_id = file + '#' + loc
            group = {'file': file, 'locator': loc, 'tag': child.tag,
                     'attributes': child.attrib, 'units': [], 'references': [], 'loads': []}

            def visit(node, here):
                source_id = file + '#' + here + '/text()'
                if source_id in inline:
                    memberships[source_id].add(group_id)
                    group['units'].append(source_id)
                for key, value in node.attrib.items():
                    field_id = file + '#' + here + '/@' + key
                    if field_id in inline:
                        memberships[field_id].add(group_id)
                        group['units'].append(field_id)
                    if key == 'id' and node.tag in {'text', 'title', 'short', 'desc', 'tooltip', 'class', 'name', 'unlock', 'crewMember', 'shortname', 'power', 'flavorType', 'default', 'PC', 'IPAD'} and value in aliases or key == 'short' and file == 'data/sector_data.xml' and value in aliases:
                        sid = aliases[value]
                        memberships[sid].add(group_id)
                        group['units'].append(sid)
                        group['references'].append({'locator': here, 'attributes': node.attrib, 'alias': value})
                    if key == 'load':
                        group['loads'].append({'tag': node.tag, 'load': value, 'locator': here})
                if node.tag == 'tip' and node.text in aliases:
                    sid = aliases[node.text]
                    memberships[sid].add(group_id)
                    group['units'].append(sid)
                local_counts = collections.Counter()
                for sub in node:
                    local_counts[sub.tag] += 1
                    visit(sub, here + '/' + sub.tag + '[' + str(local_counts[sub.tag]) + ']')

            visit(child, loc)
            if group['units']:
                group['units'] = sorted(set(group['units']), key=lambda sid: next_index[sid])
                groups[group_id] = group
    return {'groups': groups, 'memberships': {k: sorted(v) for k, v in memberships.items()},
            'contextFileHashes': file_hashes,
            'limits': 'Direct actual consumer roots and explicit load edges. Inspect loaded roots when a finding depends on the next event. No compiled/native reachability claim.'}


def init():
    assert not RUN.exists(), 'Immutable semantic baseline already exists'
    rows, aliases, translations, batches = text.load()
    text.verify_scene_bindings(translations)
    binding = text.export_binding(rows, translations, batches)
    manifest = text.verify_exports(text.OUT / 'generated', binding)
    global next_index
    next_index = {r['id']: i for i, r in enumerate(rows)}
    graph = topology(rows)
    review = []
    for i, row in enumerate(rows):
        review.append({'index': i, 'id': row['id'], 'alias': row['alias'], 'file': row['file'],
                       'source': row['source'], 'target': translations[row['id']],
                       'sourceContext': row.get('context', []),
                       'consumers': graph['memberships'].get(row['id'], []),
                       'protectedTokens': row.get('protectedTokens', [])})
    catalog = json.loads((AUDIT / 'regressions.json').read_text())
    scene_ids = {o['id'] for c in json.loads((ROOT / 'localization-assets/special-scenes.json').read_text())['cases'] for o in c['occurrences']}
    evaluated = {}
    for case in catalog['cases']:
        selector = case['selector']
        selected = []
        for row in review:
            if ('files' in selector and row['file'] in selector['files'] or
                'aliasPattern' in selector and re.search(selector['aliasPattern'], row['alias'], re.I) or
                selector.get('protectedTokens') and row['protectedTokens'] or
                'sourcePattern' in selector and re.search(selector['sourcePattern'], row['source'], re.I) or
                selector.get('specialScenes') and row['id'] in scene_ids):
                selected.append(row['id'])
        assert selected or case.get('applicability') == 'excluded', case['id']
        evaluated[case['id']] = selected
    contents = {'rows.jsonl': ''.join(json.dumps(r, ensure_ascii=False) + '\n' for r in review).encode(),
                'all-ids.txt': ''.join(r['id'] + '\n' for r in review).encode(),
                'topology.json': encode(graph), 'regression-ids.json': encode(evaluated)}
    pins = ['localization/ru/audit/preflight-001.json', 'localization/ru/audit/regressions.json',
            'localization/source-findings.json', 'localization/glossary/working-reference.json',
            'localization/PROCESS.md', 'tools/audit_ru.py']
    manuals = ['/Users/antonkrutov/.codex/instructions/game-localization-prompt.md',
               '/Users/antonkrutov/.codex/instructions/game-localization-audit-workflow.md',
               '/Users/antonkrutov/.codex/instructions/sitefor-mods.md',
               '/Users/antonkrutov/.codex/skills/vn-game-localize/SKILL.md']
    baseline = {'schemaVersion': 1, 'game': 'FTL 1.6.13 / Steam 4710954', 'locale': 'ru',
                'inputs': binding, 'derivedSnapshot': manifest['snapshot'],
                'exportManifestSha256': digest((text.OUT / 'generated/manifest.json').read_bytes()),
                'previousAcceptedHashes': None, 'imageTextPlans': [],
                'imageScope': 'Excluded by owner text-only instruction; no texture/video translation plans.',
                'pinnedFiles': {p: digest((ROOT / p).read_bytes()) for p in pins},
                'manuals': {p: digest(Path(p).read_bytes()) for p in manuals},
                'components': {p: {'sha256': digest(b), 'bytes': len(b)} for p, b in contents.items()},
                'newline': 'UTF-8 LF, final LF', 'units': len(rows),
                'reviewer': 'Assigned primary assistant; author semantic review, not independent.',
                'usage': {'input': None, 'cachedInput': None, 'output': None, 'reasoning': None,
                          'note': 'Per-phase request telemetry not exposed; do not estimate from text.'}}
    RUN.mkdir()
    for p, data in contents.items():
        (RUN / p).write_bytes(data)
    (RUN / 'baseline.json').write_bytes(encode(baseline))
    (RUN / 'reads').mkdir()
    print(json.dumps({'units': len(rows), 'groups': len(graph['groups']),
                      'regressions': {k: len(v) for k, v in evaluated.items()}}, indent=2))


def read_rows():
    baseline = json.loads((RUN / 'baseline.json').read_text())
    for p, expected in baseline['components'].items():
        assert digest((RUN / p).read_bytes()) == expected['sha256'], 'Audit baseline changed: ' + p
    return [json.loads(line) for line in (RUN / 'rows.jsonl').read_text().splitlines()]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['init', 'show', 'context', 'record', 'status'])
    parser.add_argument('--start', type=int, default=0)
    parser.add_argument('--end', type=int)
    parser.add_argument('--alias')
    parser.add_argument('--findings', type=Path)
    parser.add_argument('--notes', default='')
    args = parser.parse_args()
    if args.action == 'init':
        init()
        return
    rows = read_rows()
    if args.action == 'show':
        assert args.end is not None
        for r in rows[args.start:args.end]:
            print(json.dumps([r['index'], r['alias'], r['source'], r['target']], ensure_ascii=False))
    elif args.action == 'context':
        row = next(r for r in rows if r['alias'] == args.alias)
        graph = json.loads((RUN / 'topology.json').read_text())
        by_id = {r['id']: r for r in rows}
        print(json.dumps(row, ensure_ascii=False, indent=2))
        for gid in row['consumers']:
            group = graph['groups'][gid]
            print(json.dumps({'groupId': gid, **group}, ensure_ascii=False, indent=2))
            for sid in group['units']:
                r = by_id[sid]
                print(json.dumps([r['index'], r['alias'], r['source'], r['target']], ensure_ascii=False))
    elif args.action == 'record':
        assert args.end is not None and 0 <= args.start < args.end <= len(rows)
        path = RUN / 'reads' / (str(args.start).zfill(5) + '-' + str(args.end).zfill(5) + '.json')
        assert not path.exists(), 'Read receipt already exists'
        prior = [json.loads(p.read_text()) for p in sorted((RUN / 'reads').glob('*.json'))]
        covered = {i for x in prior for i in range(x['start'], x['end'])}
        assert not covered.intersection(range(args.start, args.end)), 'Overlapping read receipts'
        selected = rows[args.start:args.end]
        findings = json.loads(args.findings.read_text()) if args.findings else []
        by_alias = {r['alias']: r for r in selected}
        for f in findings:
            assert f['alias'] in by_alias and f['reason'] and isinstance(f['replacement'], str)
            f['id'] = by_alias[f['alias']]['id']
            assert f['replacement'] != by_alias[f['alias']]['target']
        receipt = {'start': args.start, 'end': args.end, 'units': len(selected),
                   'reviewRowsSha256': digest(encode(selected)),
                   'reviewer': 'Assigned primary assistant; full author semantic pass',
                   'notes': args.notes, 'findings': findings,
                   'status': 'findings-recorded' if findings else 'no-objective-findings-in-this-read'}
        path.write_bytes(encode(receipt))
        print(json.dumps({'recorded': len(selected), 'findings': len(findings), 'covered': len(covered) + len(selected)}))
    else:
        receipts = [json.loads(p.read_text()) for p in sorted((RUN / 'reads').glob('*.json'))]
        covered = {i for x in receipts for i in range(x['start'], x['end'])}
        print(json.dumps({'total': len(rows), 'read': len(covered), 'findings': sum(len(x['findings']) for x in receipts),
                          'firstUnread': next((r['index'] for r in rows if r['index'] not in covered), None),
                          'independentReview': 'not-run'}, indent=2))


if __name__ == '__main__':
    main()
