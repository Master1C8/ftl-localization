#!/usr/bin/env python3
"""Prove selector distance windows omit no relevant IDs on the pinned corpus."""
import json
from pathlib import Path
import re

import review_context as context

def main():
    rows = context.baseline_rows()
    graph = context.graph(rows)
    current = {x['row']['id'] for x in context.crew_candidates(rows, graph)}
    wide = {r['id'] for r in rows if re.search(
        r'your\b.*\b(?:crew\w*|crew-member|companion|comrade|soldier)', r['source'], re.I | re.S)}
    starts = {gid for sid in wide for gid in graph['memberships'].get(sid, [])}
    contextual = {sid for gid in context.reachable(graph, starts) for sid in graph['roots'][gid]['units']}
    unbounded = {r['id'] for r in rows if re.search(r'\b(?:he|him|his)\b', r['source'], re.I)
                 and (r['id'] in contextual or r['id'] in wide)}
    assert not unbounded - current, 'Widen the canonical selector and regenerate closure'
    before = {r['id'] for r in rows if re.search(r'\bbefore\b.*\b(?:can|chance|time|able)\b', r['source'], re.I | re.S)}
    packet = context.RUN.parent / 'diff-001'
    closure = set((packet / 'closure-ids.txt').read_text().splitlines())
    assert before <= closure, 'Unbounded opportunity dependency missing from closure'
    order = {r['id']: r['index'] for r in rows}
    lines = lambda ids: ''.join(sid + '\n' for sid in sorted(ids, key=order.get)).encode()
    evidence = {'sourceUnits': len(rows), 'reviewedCrewCandidates': len(current),
                'extraCandidatesWithoutDistanceCap': len(unbounded - current),
                'allUnboundedBeforeOpportunityUnits': len(before), 'beforeUnitsOutsideClosure': len(before - closure),
                'unboundedCrewCandidateIdsSha256': context.sha(lines(unbounded)),
                'unboundedOpportunityIdsSha256': context.sha(lines(before)),
                'closureSha256': context.sha((packet / 'closure-ids.txt').read_bytes()),
                'sourceInventorySha256': context.sha((context.ROOT / 'localization-assets/english.jsonl').read_bytes()),
                'selectorSha256': context.sha((context.ROOT / 'tools/review_context.py').read_bytes()),
                'checkToolSha256': context.sha(Path(__file__).read_bytes()),
                'limits': 'Actual pinned-input set comparison, not a universal bound or a semantic review. New source inventory invalidates this evidence.'}
    out = context.RUN.parent / 'context-bound-check-001.json'
    content = context.encode(evidence)
    if out.exists():
        assert out.read_bytes() == content
    else:
        out.write_bytes(content)
    print(json.dumps(evidence))

if __name__ == '__main__':
    main()
