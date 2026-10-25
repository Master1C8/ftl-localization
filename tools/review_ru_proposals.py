#!/usr/bin/env python3
"""Display immutable author proposals for explicit adjudication; generate no wording."""
import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUN = ROOT / 'localization/ru/audit/semantic-001'

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('start', type=int)
    parser.add_argument('end', type=int)
    args = parser.parse_args()
    proposals = json.loads((RUN / 'proposal-review.json').read_text())
    rows = {r['id']: r for r in map(json.loads, (RUN / 'rows.jsonl').read_text().splitlines())}
    for number in range(args.start, args.end):
        p = proposals[number]
        r = rows[p['id']]
        print(json.dumps([number, r['index'], r['alias'], r['source'], r['target'],
                          p['replacement'], p['reason']], ensure_ascii=False))

if __name__ == '__main__':
    main()
