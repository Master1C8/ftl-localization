#!/usr/bin/env python3
"""Integrate an actual independent caption delta without stale snapshot pointers."""
import argparse
import hashlib
import json
from pathlib import Path
from build_multilingual_payload import reviewed_manifest_hash

ROOT=Path(__file__).resolve().parents[1]
SHA=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
WRITE=lambda p,x:p.write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n')

def accept(locale):
    folder=ROOT/'localization'/locale
    audit=folder/'audit/native-caption-diff-001'
    packet=json.loads((audit/'manifest.json').read_bytes())
    result=json.loads((audit/'independent-result.json').read_bytes())
    generated=json.loads((folder/'generated/manifest.json').read_bytes())
    assert result['status']=='clean' and not result.get('unresolvedFindings',[]) and not result.get('findings',[])
    assert result['packetManifestSha256']==SHA(audit/'manifest.json')
    assert reviewed_manifest_hash(result,locale)==SHA(folder/'generated/manifest.json')==packet['generatedManifestSha256']
    assert result['generatedSnapshot']==generated['snapshot']==packet['generatedSnapshot']
    for component in packet['components'].values():assert SHA(Path(component['path']))==component['sha256']
    snapshot=folder/'generated-runs'/generated['snapshot']/'manifest.json'
    assert SHA(snapshot)==SHA(folder/'generated/manifest.json')
    author=json.loads((folder/'author-result.json').read_bytes())
    correction={**author['nativeCaptionCorrection'],'independent':'clean',
        'review':str((audit/'independent-result.json').relative_to(ROOT)),
        'reviewSha256':SHA(audit/'independent-result.json'),
        'newSourceTargetPairsRead':packet['closureUnits'],'retainedExactUnchangedUnits':5495}
    author.update(status='author-complete',independentReview='clean; actual caption delta plus exact retained prior acceptance',
        generatedSnapshot=generated['snapshot'],generatedManifest=str(snapshot.relative_to(ROOT)),
        generatedManifestSha256=SHA(snapshot),nativeCaptionCorrection=correction)
    checkpoint=json.loads((folder/'checkpoint.json').read_bytes())
    checkpoint.update(status='independent-review-clean',independentReview='clean',
        generatedSnapshot=str(snapshot.parent.relative_to(ROOT)),generatedManifest=str(snapshot.relative_to(ROOT)),
        generatedManifestSha256=SHA(snapshot),nativeCaptionCorrection=correction)
    # These metadata writes are independently repeatable. They are not a
    # transaction; no target, snapshot, source or actual reviewer file changes.
    WRITE(folder/'author-result.json',author)
    WRITE(folder/'review-result.json',result)
    WRITE(folder/'checkpoint.json',checkpoint)
    return {'locale':locale,'status':'clean','snapshot':generated['snapshot']}

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('locale');a=p.parse_args()
    print(json.dumps(accept(a.locale)))
