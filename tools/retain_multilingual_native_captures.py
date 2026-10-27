#!/usr/bin/env python3
"""Copy exact native captures and honest source receipts into a new final set."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil

from native_capture_compatibility import artifacts,capture_artifacts,load_proof,verify_retained_capture

SHA=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()

def retain(source,batch,locales,compatibility=None,scenes=None):
    old=json.loads((source/'manifest.json').read_bytes());new=json.loads((batch/'manifest.json').read_bytes())
    output=Path(new['screenshotsDirectory']);assert output.is_dir()
    reference={'path':str(compatibility),'sha256':SHA(compatibility)} if compatibility else None
    cache={}
    if reference:load_proof(reference,cache)
    expected_scenes={s['nativeScene'] for s in new['scenes']}
    selected_scenes=expected_scenes if scenes is None else set(scenes)
    assert selected_scenes and selected_scenes<=expected_scenes
    for locale in locales:
        records=[]
        for path in (source/'runs').glob('*/capture-records/*.json'):
            value=json.loads(path.read_bytes())
            if value['locale']==locale and value['requestedScene'] in selected_scenes and Path(value['path']).parent==Path(old['screenshotsDirectory']):records.append((path,value))
        assert len(records)==len(selected_scenes) and {value['requestedScene'] for path,value in records}==selected_scenes
        runs={path.parent.parent for path,value in records};assert len(runs)==1
        suffix='' if scenes is None else '-'+ '-'.join(sorted(selected_scenes))
        original=runs.pop();target=batch/'runs'/('retained-'+locale+suffix);assert not target.exists();target.mkdir(parents=True)
        for name in ['fixture.json','archive-restoration.json','native/launch.json','native/restoration.json','native/scene-state.json.crew-shortening.json']:
            src=original/name;dst=target/name;assert src.is_file() and not src.is_symlink();dst.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(src,dst)
        for name,keys in [('archive-restoration.json',['productArchiveRestored','productExecutableRestored','temporaryRuntimeRemoved','gameStopped']),('native/restoration.json',['gameStopped','aclAndModesRestored','realProfileByteExact'])]:
            value=json.loads((original/name).read_bytes());assert all(value[key] is True for key in keys)
        folder=target/'capture-records';folder.mkdir()
        for path,record in records:
            src=Path(record['path']);dst=output/src.name
            assert src.is_file() and not src.is_symlink() and SHA(src)==record['sha256'] and not dst.exists()
            retained={'sourceRecord':{'path':str(path),'sha256':SHA(path)}}
            if capture_artifacts(record)!=artifacts(new):assert reference is not None;retained['compatibility']=reference
            value={**record,'path':str(dst),'retainedCapture':retained}
            verify_retained_capture(value,new,cache)
            shutil.copy2(src,dst);assert SHA(dst)==record['sha256']
            (folder/path.name).write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n')
        (target/'retained-run.json').write_text(json.dumps({'sourceRun':str(original),'sourceBatch':str(source),'kind':'Historical actual capture/restoration metadata, not a new launch or resumable process','frames':len(selected_scenes),'imageBytesExact':True,'compatibility':reference},indent=2)+'\n')
    return {'retainedLocales':locales,'frames':len(selected_scenes)*len(locales),'imageChanges':False}

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--source',type=Path,required=True);parser.add_argument('--batch',type=Path,required=True);parser.add_argument('--locales',nargs='+',required=True);parser.add_argument('--compatibility',type=Path)
    parser.add_argument('--scenes',nargs='+',choices=['settings','hangar','event','equipment'])
    args=parser.parse_args();print(json.dumps(retain(args.source.resolve(),args.batch.resolve(),args.locales,args.compatibility.resolve() if args.compatibility else None,args.scenes)))
