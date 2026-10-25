#!/usr/bin/env python3
"""Record an owner-requested author closure review; never claim independence."""
import argparse
import json
from pathlib import Path

import review_context as context

ROOT = context.ROOT
PACKET = ROOT / 'localization/ru/audit/diff-001'
RUN = ROOT / 'localization/ru/audit/self-review-001'

def rows():
    pin = json.loads((RUN / 'baseline.json').read_text())
    path = PACKET / 'review-rows.jsonl'
    assert context.sha(path.read_bytes()) == pin['reviewRowsSha256']
    assert context.sha((PACKET / 'manifest.json').read_bytes()) == pin['packetManifestSha256']
    return list(map(json.loads, path.read_text().splitlines()))

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['init', 'show', 'record', 'status', 'finish'])
    parser.add_argument('--start', type=int, default=0)
    parser.add_argument('--end', type=int)
    parser.add_argument('--findings', type=Path)
    parser.add_argument('--notes', default='')
    args = parser.parse_args()
    if args.action == 'init':
        assert not RUN.exists()
        RUN.mkdir()
        (RUN / 'reads').mkdir()
        (RUN / 'proposals').mkdir()
        (RUN / 'baseline.json').write_bytes(context.encode({
            'ownerInstruction': 'Owner replied: perform the review yourself.',
            'reviewer': 'Same primary translation author; not independent',
            'scope': 'All 4648 IDs of the prepared correction closure plus its mandatory regression catalog and actual context.',
            'reviewRowsSha256': context.sha((PACKET / 'review-rows.jsonl').read_bytes()),
            'packetManifestSha256': context.sha((PACKET / 'manifest.json').read_bytes()),
            'independentReview': 'Not performed; owner requested self-review instead. Do not ask again or relabel this review.',
            'runtime': 'Not run under existing text-only decision',
            'usage': 'Per-phase request telemetry unavailable; do not estimate from text.'}))
        print('Pinned owner-requested author review; 4648 rows')
        return
    review = rows()
    if args.action == 'show':
        assert args.end is not None
        for i in range(args.start, args.end):
            r = review[i]
            print(json.dumps([i, r['index'], r['alias'], r['source'], r['target'], r['changed']], ensure_ascii=False))
        return
    receipts = [json.loads(p.read_text()) for p in sorted((RUN / 'reads').glob('*.json'))]
    seen = {i for r in receipts for i in range(r['start'], r['end'])}
    if args.action == 'finish':
        import localize_text as text
        source, aliases, translated, batches = text.load()
        binding = text.export_binding(source, translated, batches)
        packet = json.loads((PACKET / 'manifest.json').read_text())
        assert packet['inputs'] == binding
        assert all(r['target'] == translated[r['id']] for r in review)
        assert seen == set(range(len(review)))
        assert sum(r['end'] - r['start'] for r in receipts) == len(review)
        for receipt in receipts:
            selected = review[receipt['start']:receipt['end']]
            assert receipt['ids'] == [r['id'] for r in selected]
            assert receipt['reviewRowsSha256'] == context.sha(context.encode(selected))
        findings = [f for r in receipts for f in r['findings']]
        decisions = json.loads((RUN / 'adjudication.json').read_text())
        assert sorted(f['alias'] for f in findings) == sorted(d['alias'] for d in decisions)
        assert all(d['decision'] == 'reject' and d['reason'] for d in decisions)
        summary = {
            'ownerInstruction': 'Perform the review yourself; no independent agent requested',
            'reviewer': 'Same primary translation author; not independent',
            'reviewedUnits': len(review), 'closureUnits': len(review),
            'readReceipts': len(receipts), 'proposals': len(findings),
            'rejected': len(decisions), 'acceptedCorrections': 0,
            'result': 'Complete author closure reread; no new confirmed defects',
            'independentDiffAudit': 'Not performed; owner chose self-review instead; criterion remains unfulfilled',
            'runtime': 'Not run under owner text-only decision',
            'resourceSnapshot': text.verify_exports(text.OUT / 'generated', binding)['snapshot'],
            'evidence': {str(p.relative_to(ROOT)): context.sha(p.read_bytes())
                         for p in sorted(RUN.rglob('*')) if p.is_file() and p.name != 'result.json'},
            'toolSha256': context.sha(Path(__file__).read_bytes()),
            'usage': 'Per-phase request telemetry unavailable; no estimates'}
        path = RUN / 'result.json'
        encoded = context.encode(summary)
        if path.exists():
            assert path.read_bytes() == encoded
        else:
            path.write_bytes(encoded)
        print(json.dumps({k: v for k, v in summary.items() if k != 'evidence'}))
        return
    if args.action == 'record':
        assert args.end is not None and 0 <= args.start < args.end <= len(review)
        assert not seen.intersection(range(args.start, args.end))
        selected = review[args.start:args.end]
        findings = json.loads(args.findings.read_text()) if args.findings else []
        by_alias = {r['alias']: r for r in selected}
        for f in findings:
            assert f['alias'] in by_alias and f['reason'] and f['replacement']
            f['id'] = by_alias[f['alias']]['id']
        receipt = {'start': args.start, 'end': args.end, 'ids': [r['id'] for r in selected],
                   'reviewRowsSha256': context.sha(context.encode(selected)),
                   'reviewer': 'Same primary author; owner-requested self-review',
                   'notes': args.notes, 'findings': findings}
        (RUN / 'reads' / (str(args.start).zfill(4) + '-' + str(args.end).zfill(4) + '.json')).write_bytes(context.encode(receipt))
        print(json.dumps({'recorded': len(selected), 'findings': len(findings), 'covered': len(seen) + len(selected)}))
    else:
        print(json.dumps({'read': len(seen), 'total': len(review), 'firstUnread': next((i for i in range(len(review)) if i not in seen), None),
                          'findings': sum(len(x['findings']) for x in receipts), 'independence': 'Author self-review only'}))

if __name__ == '__main__':
    main()
