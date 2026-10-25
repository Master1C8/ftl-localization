#!/usr/bin/env python3
"""Reconcile display IDs with full XML roots and explicit loads for static review.

This graph includes roots without display text. It is not native engine execution.
It does not change extraction, field alignment, reinsertion or translation wording.
"""
import argparse
import collections
import hashlib
import json
from pathlib import Path
import re
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
RUN = ROOT / 'localization/ru/audit/semantic-001'
SPECIES = {'human', 'engi', 'mantis', 'rock', 'slug', 'zoltan', 'crystal', 'anaerobic'}
DISPLAY_TAGS = {'text', 'title', 'short', 'desc', 'tooltip', 'class', 'name', 'unlock',
                'crewMember', 'shortname', 'power', 'flavorType', 'default', 'PC', 'IPAD'}

def sha(data):
    return hashlib.sha256(data).hexdigest()

def encode(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + '\n').encode()

def baseline_rows():
    baseline = json.loads((RUN / 'baseline.json').read_text())
    for name, pin in baseline['components'].items():
        assert sha((RUN / name).read_bytes()) == pin['sha256'], name
    return list(map(json.loads, (RUN / 'rows.jsonl').read_text().splitlines()))

def graph(rows):
    by_id = {r['id']: r for r in rows}
    aliases = {r['alias']: r['id'] for r in rows}
    order = {r['id']: r['index'] for r in rows}
    roots, trees, choices, files = {}, {}, [], {}
    for path in sorted((ROOT / 'resource-inspection/source-data/data').glob('*.xml')):
        if path.name.startswith(('text_', 'text-')):
            continue
        data = path.read_bytes()
        file = 'data/' + path.name
        files[file] = sha(data)
        root = ET.fromstring(data)
        counts = collections.Counter()
        for child in root:
            counts[child.tag] += 1
            locator = '/' + root.tag + '[1]/' + child.tag + '[' + str(counts[child.tag]) + ']'
            gid = file + '#' + locator
            record = {'file': file, 'locator': locator, 'tag': child.tag,
                      'attributes': child.attrib, 'units': [], 'loads': [],
                      'contextXml': ET.tostring(child, encoding='unicode')}
            roots[gid] = record
            trees[gid] = child

            def visit(node, here, active=None):
                local = active
                if node.tag == 'choice' and node.get('req') in SPECIES:
                    local = {'group': gid, 'locator': here, 'attributes': node.attrib,
                             'units': [], 'loads': []}
                    choices.append(local)
                selected = []
                text_id = file + '#' + here + '/text()'
                if text_id in by_id:
                    selected.append(text_id)
                for key, value in node.attrib.items():
                    sid = file + '#' + here + '/@' + key
                    if sid in by_id:
                        selected.append(sid)
                    if ((key == 'id' and node.tag in DISPLAY_TAGS) or
                        (key == 'short' and file == 'data/sector_data.xml')) and value in aliases:
                        selected.append(aliases[value])
                    if key == 'load':
                        edge = {'tag': node.tag, 'load': value, 'locator': here}
                        record['loads'].append(edge)
                        if local is not None:
                            local['loads'].append(edge)
                if node.tag == 'tip' and node.text in aliases:
                    selected.append(aliases[node.text])
                record['units'].extend(selected)
                if local is not None:
                    local['units'].extend(selected)
                counts = collections.Counter()
                for sub in node:
                    counts[sub.tag] += 1
                    visit(sub, here + '/' + sub.tag + '[' + str(counts[sub.tag]) + ']', local)

            visit(child, locator)
            record['units'] = sorted(set(record['units']), key=order.get)
    named = collections.defaultdict(list)
    for gid, record in roots.items():
        if record['attributes'].get('name'):
            named[record['attributes']['name']].append(gid)

    def resolve(edge):
        candidates = named.get(edge['load'], [])
        kinds = ({'blueprintList'} if edge['tag'] in {'weaponList', 'droneList'} else
                 {'textList'} if edge['tag'] == 'text' else {'ship'} if edge['tag'] == 'ship'
                 else {'event', 'eventList'})
        edge['targets'] = [g for g in candidates if roots[g]['tag'] in kinds]
        edge['status'] = 'resolved' if edge['targets'] else 'unresolved-static-reference'

    for record in list(roots.values()) + choices:
        for edge in record['loads']:
            resolve(edge)
    memberships = collections.defaultdict(list)
    for gid, record in roots.items():
        for sid in record['units']:
            memberships[sid].append(gid)
    return {'schemaVersion': 3, 'roots': roots, 'memberships': dict(memberships),
            'speciesChoices': choices, 'contextFileHashes': files,
            'limits': 'Full top-level XML roots including text-free load bridges; explicit named load edges only. No compiled/native/UI reachability claim.'}

def reachable(graph, starts):
    seen, pending = set(), list(starts)
    while pending:
        gid = pending.pop()
        if gid in seen:
            continue
        seen.add(gid)
        for edge in graph['roots'][gid]['loads']:
            pending.extend(edge['targets'])
    return seen

def crew_candidates(rows, data):
    bindings = collections.defaultdict(list)
    for choice in data['speciesChoices']:
        ids = set(choice['units'])
        starts = [g for e in choice['loads'] for g in e['targets']]
        for gid in reachable(data, starts):
            ids.update(data['roots'][gid]['units'])
        for sid in ids:
            bindings[sid].append({k: choice[k] for k in ('group', 'locator', 'attributes')})
    # Include bare pronouns in sibling/loaded outcomes whose crew antecedent is
    # introduced in another display field of the actual containing XML root.
    generic_ids = {r['id'] for r in rows if re.search(
        r'your\b.{0,60}\b(?:crew\w*|crew-member|companion|comrade|soldier)', r['source'], re.I)}
    starts = {gid for sid in generic_ids for gid in data['memberships'].get(sid, [])}
    context_ids = {sid for gid in reachable(data, starts) for sid in data['roots'][gid]['units']}
    candidates = []
    for row in rows:
        source = row['source']
        if not re.search(r'\b(?:he|him|his)\b', source, re.I):
            continue
        generic = re.search(r'your\b.{0,60}\b(?:crew\w*|crew-member|companion|comrade|soldier)', source, re.I)
        if row['id'] in bindings or generic or row['id'] in context_ids:
            candidates.append({'row': row, 'speciesBindings': bindings.get(row['id'], []),
                               'genericCrewSource': bool(generic),
                               'containingCrewContext': row['id'] in context_ids})
    return candidates

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['graph', 'crew'])
    parser.add_argument('--start', type=int, default=0)
    parser.add_argument('--end', type=int)
    args = parser.parse_args()
    rows = baseline_rows()
    data = graph(rows)
    if args.action == 'graph':
        out = RUN / 'topology-complete-v3.json'
        content = encode(data)
        if out.exists():
            assert out.read_bytes() == content, 'Immutable graph differs'
        else:
            out.write_bytes(content)
        print(json.dumps({'roots': len(data['roots']), 'withDisplay': sum(bool(v['units']) for v in data['roots'].values()),
                          'speciesChoices': len(data['speciesChoices']), 'sha256': sha(content)}))
    else:
        selected = crew_candidates(rows, data)
        for i, record in enumerate(selected[args.start:args.end], args.start):
            r = record['row']
            print(json.dumps([i, r['index'], r['alias'], r['source'], r['target'],
                              record['speciesBindings'], record['genericCrewSource']], ensure_ascii=False))
        print('Candidate count:', len(selected))

if __name__ == '__main__':
    main()
