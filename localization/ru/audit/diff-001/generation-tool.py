#!/usr/bin/env python3
"""Build deterministic immutable correction-closure evidence; translate no wording."""
import collections
import json
from pathlib import Path
import re
import unicodedata

import localize_text as text
import review_context as context

ROOT = text.ROOT
AUDIT = ROOT / 'localization/ru/audit'
RUN = AUDIT / 'semantic-001'
DEST = AUDIT / 'diff-001'

def normalize(value):
    return unicodedata.normalize('NFC', value).casefold().translate(str.maketrans({'’': "'", '‘': "'", '–': '-', '—': '-', '‑': '-'}))

def main():
    original = context.baseline_rows()
    rows, aliases, translations, batches = text.load()
    text.verify_scene_bindings(translations)
    binding = text.export_binding(rows, translations, batches)
    export = text.verify_exports(text.OUT / 'generated', binding)
    plan = json.loads((AUDIT / 'correction-001/plan.json').read_text())
    assert binding == plan['candidateBinding']
    by_id = {r['id']: r for r in original}
    order = {r['id']: i for i, r in enumerate(rows)}
    changed = {r['id'] for r in original if r['target'] != translations[r['id']]}
    assert changed == {r['id'] for r in plan['changes']} and len(changed) == 318
    assert all(translations[x['id']] == x['after'] for x in plan['changes'])
    spec_path = AUDIT / 'closure-spec-001.json'
    spec = json.loads(spec_path.read_text())
    graph = context.graph(original)
    pinned_graph = json.loads((RUN / 'topology-complete-v3.json').read_text())
    assert graph == pinned_graph
    assert all(edge['targets'] for root in graph['roots'].values() for edge in root['loads'])
    direct = {gid for sid in changed for gid in graph['memberships'].get(sid, [])}
    reverse = collections.defaultdict(set)
    for gid, root in graph['roots'].items():
        for edge in root['loads']:
            for target in edge['targets']:
                reverse[target].add(gid)
    groups = set(direct)
    for direction in ['forward', 'backward']:
        visited, pending = set(), list(direct)
        while pending:
            gid = pending.pop()
            if gid in visited:
                continue
            visited.add(gid)
            neighbors = (set(t for e in graph['roots'][gid]['loads'] for t in e['targets'])
                         if direction == 'forward' else reverse[gid])
            groups.update(neighbors)
            pending.extend(n for n in neighbors if not graph['roots'][n]['units'])
    contextual = {sid for gid in groups for sid in graph['roots'][gid]['units']}
    source_repeats = {normalize(by_id[sid]['source']) for sid in changed}
    target_repeats = {normalize(value) for sid in changed for value in [by_id[sid]['target'], translations[sid]]}
    repetitions = {r['id'] for r in original if normalize(r['source']) in source_repeats or
                   normalize(r['target']) in target_repeats or normalize(translations[r['id']]) in target_repeats}
    concepts = set()
    for r in original:
        if (any(re.search(p, r['source'], re.I | re.S) for p in spec['sourceConceptPatterns']) or
            any(re.search(p, r['target'] + '\n' + translations[r['id']], re.I) for p in spec['targetConceptPatterns']) or
            any(re.search(p, r['alias'], re.I) for p in spec['aliasConceptPatterns'])):
            concepts.add(r['id'])
    crew = {x['row']['id'] for x in context.crew_candidates(original, graph)}
    assert len(crew) == 115
    concepts.update(crew)
    runtime = {aliases[a]['id'] for a in spec['runtimeAliases']}
    runtime.update(r['id'] for r in original if r['file'] == 'data/names.xml')
    scenes = json.loads((text.OUT / 'special-scene-decisions.json').read_text())
    affected_scenes = {x['id'] for x in plan['affectedScenes']}
    for case in scenes['cases']:
        if case['id'] in affected_scenes:
            runtime.update(x['id'] for x in case['targetRows'])
    regression_groups = json.loads((RUN / 'regression-ids.json').read_text())
    regressions = set().union(*(set(v) for v in regression_groups.values()))
    regressions.update(aliases[a]['id'] for a in spec['mandatoryPositiveControls'])
    components = {'changed': changed, 'context': contextual, 'repetitions': repetitions,
                  'concepts-referents-grammar': concepts, 'runtime-bindings': runtime,
                  'mandatory-regressions': regressions}
    closure = set().union(*components.values())
    assert closure <= set(order) and changed <= closure
    components['closure'] = closure
    content = {}
    for name, ids in components.items():
        content[name + '-ids.txt'] = ''.join(sid + '\n' for sid in sorted(ids, key=order.get)).encode()
    review = [{'index': r['index'], 'id': r['id'], 'alias': r['alias'], 'file': r['file'],
               'source': r['source'], 'before': r['target'], 'target': translations[r['id']],
               'changed': r['id'] in changed, 'components': [name for name, ids in components.items() if name != 'closure' and r['id'] in ids],
               'consumers': graph['memberships'].get(r['id'], []), 'protectedTokens': r['protectedTokens']}
              for r in original if r['id'] in closure]
    content['review-rows.jsonl'] = ''.join(json.dumps(r, ensure_ascii=False) + '\n' for r in review).encode()
    content['context-roots.json'] = context.encode({gid: graph['roots'][gid] for gid in sorted(groups)})
    content['context-file-hashes.json'] = context.encode(graph['contextFileHashes'])
    content['regression-groups.json'] = context.encode(regression_groups)
    content['closure-spec.json'] = spec_path.read_bytes()
    content['generation-tool.py'] = Path(__file__).read_bytes()
    content['context-tool.py'] = (ROOT / 'tools/review_context.py').read_bytes()
    # Static named-field substitutions only; no native C++ consumer claim.
    fixtures = []
    system_aliases = spec['runtimeAliases'][3:20]
    assert len(system_aliases) == 17
    for template in ['upgrade_success', 'upgrade_fail_max', 'upgrade_fail_missing']:
        for system in system_aliases:
            value = translations[aliases[template]['id']].replace(r'\1', translations[aliases[system]['id']]).replace(r'\2', '1')
            fixtures.append({'template': template, 'valueAlias': system, 'assembled': value})
    names = [translations[r['id']] for r in original if r['file'] == 'data/names.xml']
    for name in names + ['X-7', 'A B', '123']:
        fixtures.append({'template': 'dead_crew', 'value': name,
                         'assembled': translations[aliases['dead_crew']['id']].replace(r'\1', name)})
    for value in [translations[aliases['screen_changed_1_second']['id']], translations[aliases['screen_changed_seconds']['id']].replace(r'\1', '2')]:
        fixtures.append({'template': 'screen_changed', 'assembled': translations[aliases['screen_changed']['id']].replace(r'\1', value)})
    content['static-template-fixtures.json'] = context.encode({'boundary': 'Source named-field contracts and exact current wording; native assembly path unavailable/unverified. Fixtures are not translation units.', 'fixtures': fixtures})
    pins = ['localization-assets/english.jsonl', 'localization-assets/platform-macos.jsonl',
            'localization-assets/special-scenes.json', 'localization/glossary/manifest.json',
            'localization/glossary/en.json', 'localization/glossary/ru.json',
            'localization/source-findings.json', 'localization/ru/special-scene-decisions.json',
            'localization/ru/audit/semantic-001/baseline.json', 'localization/ru/audit/correction-001/plan.json']
    baseline = json.loads((RUN / 'baseline.json').read_text())
    for manual, digest in baseline['manuals'].items():
        assert context.sha(Path(manual).read_bytes()) == digest, manual
    manifest = {'schemaVersion': 1, 'cycle': 'diff-001', 'locale': 'ru',
                'counts': {name: len(ids) for name, ids in components.items()},
                'fullSemanticRead': {'units': len(original), 'receiptCount': len(list((RUN / 'reads').glob('*.json'))),
                                     'changedReAdjudicated': len(changed), 'unchangedRetained': len(rows) - len(changed),
                                     'independence': 'Author only; independent reviewer pending'},
                'inputs': binding, 'derivedSnapshot': export['snapshot'],
                'exportManifestSha256': context.sha((text.OUT / 'generated/manifest.json').read_bytes()),
                'pinnedFiles': {name: context.sha((ROOT / name).read_bytes()) for name in pins},
                'manuals': baseline['manuals'], 'imageTextPlans': [], 'images': 'Excluded by owner',
                'components': {name: {'sha256': context.sha(data), 'bytes': len(data)} for name, data in content.items()},
                'newline': 'UTF-8 LF, final LF', 'previousClosure': None,
                'independentReview': 'not-run; no independent reviewer authorized or assigned',
                'runtime': 'not-run; owner accepted unverified text-only scope',
                'nontranslatableContext': {'roots': len(groups), 'textFreeRoots': sum(not graph['roots'][g]['units'] for g in groups),
                                          'allExplicitLoadsResolved': True},
                'limits': spec['coverageLimits'],
                'usage': {'input': None, 'cachedInput': None, 'output': None, 'reasoning': None,
                          'note': 'Per-phase request telemetry unavailable; no estimated usage substituted.'}}
    content['manifest.json'] = context.encode(manifest)
    if DEST.exists():
        assert {str(p.relative_to(DEST)) for p in DEST.rglob('*') if p.is_file()} == set(content)
        assert all((DEST / name).read_bytes() == data for name, data in content.items()), 'Immutable packet differs'
    else:
        DEST.mkdir()
        for name, data in content.items():
            (DEST / name).write_bytes(data)
    print(json.dumps({'cycle': 'diff-001', 'counts': manifest['counts'], 'contextRoots': len(groups),
                      'independentReview': manifest['independentReview']}))

if __name__ == '__main__':
    main()
