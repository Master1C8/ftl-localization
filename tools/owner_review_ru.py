#!/usr/bin/env python3
"""Immutable full-corpus author reread ledger. Never generates target wording."""
import argparse
import json
from pathlib import Path
import localize_text as text
import review_context as ctx

RUN = text.ROOT / 'localization/ru/audit/owner-review-002'
def encoded(x): return ctx.encode(x)
def main():
 p=argparse.ArgumentParser(description=__doc__)
 p.add_argument('action',choices=['init','show','record','status'])
 p.add_argument('--start',type=int,default=0);p.add_argument('--end',type=int)
 p.add_argument('--chars',type=int,default=26000)
 p.add_argument('--notes',default='');p.add_argument('--findings',type=Path)
 a=p.parse_args()
 if a.action=='init':
  assert not RUN.exists()
  rows,aliases,target,batches=text.load();text.verify_scene_bindings(target)
  binding=text.export_binding(rows,target,batches)
  exports=text.verify_exports(text.OUT/'generated',binding)
  graph=ctx.graph([dict(r,index=i) for i,r in enumerate(rows)])
  review=[dict(index=i,id=r['id'],alias=r['alias'],file=r['file'],source=r['source'],target=target[r['id']],sourceContext=r.get('context',[]),consumers=graph['memberships'].get(r['id'],[]),protectedTokens=r.get('protectedTokens',[])) for i,r in enumerate(rows)]
  RUN.mkdir();(RUN/'reads').mkdir();(RUN/'findings').mkdir()
  (RUN/'rows.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in review))
  (RUN/'topology.json').write_bytes(encoded(graph))
  baseline={'ownerInstruction':'Reread all 5496 units and check the game.','reviewer':'Primary author; not independent','model':'gpt-6.1-sol','reasoning':'high','inputs':binding,'exports':exports,'rows':len(review),'rowsSha256':ctx.sha((RUN/'rows.jsonl').read_bytes()),'topologySha256':ctx.sha((RUN/'topology.json').read_bytes()),'toolSha256':ctx.sha(Path(__file__).read_bytes())}
  (RUN/'baseline.json').write_bytes(encoded(baseline));print('Initialized',len(review));return
 pin=json.loads((RUN/'baseline.json').read_text());raw=(RUN/'rows.jsonl').read_bytes();assert ctx.sha(raw)==pin['rowsSha256']
 rows=[json.loads(l) for l in raw.splitlines()]
 receipts=[json.loads(p.read_text()) for p in sorted((RUN/'reads').glob('*.json'))]
 seen={i for r in receipts for i in range(r['start'],r['end'])}
 if a.action=='show':
  end=a.end or len(rows);size=0
  for r in rows[a.start:end]:
   line=json.dumps([r['index'],r['alias'],r['source'],r['target']],ensure_ascii=False)
   if size and size+len(line)>a.chars: end=r['index'];break
   print(line);size+=len(line)
  print(json.dumps({'start':a.start,'end':end,'characters':size,'completeRows':end-a.start}));return
 if a.action=='record':
  assert a.end is not None and 0<=a.start<a.end<=len(rows)
  assert not seen.intersection(range(a.start,a.end))
  selected=rows[a.start:a.end];findings=json.loads(a.findings.read_text()) if a.findings else []
  assert all(f['alias'] in {r['alias'] for r in selected} and f['reason'] for f in findings)
  receipt=dict(start=a.start,end=a.end,ids=[r['id'] for r in selected],selectedSha256=ctx.sha(encoded(selected)),reviewer='Primary author; actual source/target read',notes=a.notes,findings=findings)
  (RUN/'reads'/f'{a.start:04d}-{a.end:04d}.json').write_bytes(encoded(receipt));seen.update(range(a.start,a.end))
 print(json.dumps({'read':len(seen),'total':len(rows),'percent':round(100*len(seen)/len(rows),2),'next':next((i for i in range(len(rows)) if i not in seen),None),'findings':sum(len(r['findings']) for r in receipts)},ensure_ascii=False))
if __name__=='__main__':main()
