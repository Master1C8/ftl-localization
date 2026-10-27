#!/usr/bin/env python3
"""One coordinator imports saved judgments; never views pixels or invents them."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
from retain_multilingual_native_review import verify_retained_review

SHA=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()

def advance(batch):
    base=batch/'review-001'
    settings=json.loads((batch/'manifest.json').read_bytes())
    root=Path(settings['screenshotsDirectory'])
    spec=importlib.util.spec_from_file_location('ftl_bounded_review','/Users/antonkrutov/.codex/skills/vn-game-screenshot-review/scripts/review.py')
    helper=importlib.util.module_from_spec(spec);spec.loader.exec_module(helper)
    dispatch_path=base/'dispatches.json'
    dispatches=json.loads(dispatch_path.read_bytes()) if dispatch_path.exists() else {}
    totals={'total':0,'reviewed':0,'passed':0,'failed':0,'needsReview':0,'unread':0}
    per_locale={};ready=[];imports=[]
    for locale in settings['locales']:
        folder=base/locale;ledger=folder/'review.json';manifest=folder/'manifest.json'
        for packet in sorted(folder.glob('packet-*.json')):
            number=packet.stem.split('-')[-1];result=folder/f'result-{number}.json'
            if not result.exists():continue
            data=helper.load(result);assignment=helper.load(packet)
            if data['packetSha256']!=SHA(packet):raise ValueError('Changed packet/result binding')
            report=helper.load(ledger)
            committed=[report['images'][row['index']] for row in assignment['images']]
            if committed!=data['images']:
                helper.apply_packet(root,ledger,packet,result,manifest)
                imports.append(f'{locale}/{number}')
            # A repeat can reconcile an already committed exact result, but
            # never overwrites a different judgment or bypasses helper checks.
            helper.check(root,ledger,manifest)
        report=helper.load(ledger);counts=helper.check(root,ledger,manifest)
        for row in report['images']:
            if 'retainedReview' in row:
                verify_retained_review(row)
        reviewed=sum('pending' not in row['checks'].values() for row in report['images'])
        uncertain=sum('needs-review' in row['checks'].values() for row in report['images'])
        value={**counts,'reviewed':reviewed,'needsReview':uncertain,'unread':len(report['images'])-reviewed}
        per_locale[locale]=value
        for key in totals:totals[key]+=value[key]
        packets=sorted(folder.glob('packet-*.json'))
        pending=[]
        for packet in packets:
            number=packet.stem.split('-')[-1]
            if not (folder/f'result-{number}.json').exists():pending.append(packet)
        if not pending and value['unread']:
            number=int(packets[-1].stem.split('-')[-1])+1 if packets else 1
            packet=folder/f'packet-{number:03d}.json'
            helper.next_packet(root,ledger,packet,manifest,max_images=1 if locale in ['ar','fa','he','hi','th','ko'] else 2)
            pending.append(packet)
        for packet in pending:
            number=packet.stem.split('-')[-1];key=f'{locale}/{number}'
            if key not in dispatches:
                item=helper.load(packet)
                ready.append({'key':key,'locale':locale,'packet':str(packet),'result':str(folder/f'result-{number}.json'),
                              'orders':[row['review']['order'] for row in item['images']],
                              'encodedBytes':item['encodedBytesEstimate']})
    output={'status':'passed' if totals['passed']==settings['expectedImages'] and totals['total']==settings['expectedImages'] else 'review-in-progress',
            'counts':totals,'perLocale':per_locale,'readyPackets':ready,'importedThisRun':imports,
            'scope':'Every final native slot; judgments come only from bound actual reviewer results.'}
    (base/'review-progress.json').write_text(json.dumps(output,ensure_ascii=False,indent=2)+'\n')
    return output

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--batch',type=Path,required=True)
    value=advance(parser.parse_args().batch.resolve())
    print(json.dumps({**{k:value[k] for k in ['status','counts','importedThisRun']},
                      'ready':[{'key':row['key'],'orders':row['orders'],'encodedBytes':row['encodedBytes']} for row in value['readyPackets']]}))
