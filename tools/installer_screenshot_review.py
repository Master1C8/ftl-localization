#!/usr/bin/env python3
"""Prepare/import bounded hosted-image judgments; never author visual acceptance."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
RUN=ROOT/'dist/validation/installer-site-update-20261027'
EXPORT=RUN/'hosted-draft-003'
HELPER=Path('/Users/antonkrutov/.codex/skills/vn-game-screenshot-review/scripts/review.py')
HELPER_SHA='3804be2adfbf26a693d6955fc02d379cf03df1cd842bd600af87f85d89b09ecd'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['next','apply','status','new-cycle'])
    parser.add_argument('--number',type=int)
    parser.add_argument('--max-images',type=int,choices=[1,2],default=1)
    parser.add_argument('--review',type=Path,default=RUN/'hosted-review-001.json')
    parser.add_argument('--previous',type=Path)
    args=parser.parse_args();review=args.review.resolve()
    assert review.is_relative_to(RUN) and sha(HELPER)==HELPER_SHA
    if args.action=='new-cycle':
        previous=args.previous.resolve()
        assert previous.is_relative_to(RUN) and previous!=review and not review.exists()
        before=previous.read_bytes()
        spec=importlib.util.spec_from_file_location('ftl_hosted_cycle_review',HELPER)
        helper=importlib.util.module_from_spec(spec);spec.loader.exec_module(helper)
        expected=helper.inventory_rows(EXPORT);report=json.loads(before)
        helper.check_report(expected,report)
        assert all('pending' not in row['checks'].values() for row in report['images']), 'Finish the existing cycle before opening another'
        selected=[]
        for row in report['images']:
            if 'needs-review' not in row['checks'].values():continue
            selected.append({key:row[key] for key in ['game','locale','order','sha256']})
            row.update(reviewer=None,reviewedAt=None,observations='',findings=[],
                       checks={key:'pending' for key in row['checks']})
        assert selected, 'No unresolved uncertainty to review'
        report['cycleSource']={'path':str(previous),'sha256':hashlib.sha256(before).hexdigest(),
                              'selected':selected,'boundary':'Only prior needs-review slots reopen. Exact completed judgments for all other unchanged bytes are retained; hard failures remain failures. The immutable source cycle preserves every earlier observation and finding.'}
        helper.check_report(expected,report)
        assert previous.read_bytes()==before and helper.inventory_rows(EXPORT)==expected
        with review.open('x')as stream:json.dump(report,stream,ensure_ascii=False,indent=2);stream.write('\n')
    elif args.action!='status':
        assert args.number and args.number>0
        suffix=f'{args.number:03d}';packet=RUN/f'hosted-review-packet-{suffix}.json'
        command=[sys.executable,'-B',str(HELPER),args.action,str(EXPORT),'--review',str(review),'--packet',str(packet)]
        if args.action=='next':command+=['--max-images',str(args.max_images)]
        else:command+=['--result',str(RUN/f'hosted-review-result-{suffix}.json')]
        subprocess.run(command,check=True)
        if args.action=='next':
            data=json.loads(packet.read_bytes());assert data['images']
            keys={(r['review']['locale'],r['review']['order'])for r in data['images']}
            context=json.loads((RUN/'hosted-review-context/acceptance-context.json').read_bytes())
            context['sourceBindings']=[r for r in context['sourceBindings']if(r['locale'],r['order'])in keys]
            locale=data['images'][0]['review']['locale']
            context['expectedUI']=json.loads((ROOT/'dist/validation/multilingual-integration-20261026/final-batch-010/review-001'/locale/'expected-ui.json').read_bytes())
            target=RUN/f'hosted-review-context/packet-{suffix}-context.json'
            with target.open('x')as stream:json.dump(context,stream,ensure_ascii=False,indent=2);stream.write('\n')
            print(json.dumps({'packet':str(packet),'locale':locale,'orders':[r['review']['order']for r in data['images']],'context':str(target)}))
    report=json.loads(review.read_bytes());rows=report['images']
    progress={'scope':'Actual latest-draft Media originals, not public-page visibility or native/Windows acceptance','review':str(review),'reviewSha256':sha(review),'export':str(EXPORT),'total':len(rows),'reviewed':sum('pending'not in r['checks'].values()for r in rows),'passed':sum(all(v in ['passed','not-applicable']for v in r['checks'].values())for r in rows),'failed':sum('failed'in r['checks'].values()for r in rows),'needsReview':[{'locale':r['locale'],'order':r['order'],'sha256':r['sha256'],'findings':r['findings']}for r in rows if'needs-review'in r['checks'].values()],'helperSha256':HELPER_SHA}
    (RUN/'hosted-review-progress.json').write_text(json.dumps(progress,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps({k:v for k,v in progress.items()if k not in ['needsReview']}))

if __name__=='__main__':main()
