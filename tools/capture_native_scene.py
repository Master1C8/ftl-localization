#!/usr/bin/env python3
"""Capture only a verified owned native scene, retaining failed attempts outside final output."""
import argparse,hashlib,json,os,subprocess,time
from pathlib import Path
from read_native_scene import read_scene

ROOT=Path(__file__).resolve().parents[1]
J=lambda v:(json.dumps(v,ensure_ascii=False,indent=2)+'\n').encode()
H=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()

def input_isolation(run,pid):
    path=run/'native/input-isolation.json'
    if not path.exists():return None
    state=json.loads(path.read_bytes())
    assert state['pid']==pid and state['active'] is True and state['disabled'] is False
    assert 0<=time.time()-state['timestamp']<2,'QA input isolation heartbeat is stale'
    return state

def capture(run,scene,output,tooltip,binary):
    run=run.resolve();output=output.resolve();binary=binary.resolve()
    assert run.is_relative_to(ROOT/'dist') and output.is_relative_to(ROOT/'dist')
    assert output.suffix=='.png' and not output.exists() and binary.is_file()
    before=read_scene(run,[scene],tooltip)
    pid=before['scene']['pid']
    isolation_before=input_isolation(run,pid)
    pending=run/'capture-attempts'/str(time.time_ns());pending.mkdir(parents=True)
    image=pending/output.name
    subprocess.run([str(binary),str(pid),str(image)],check=True,capture_output=True,text=True)
    after=read_scene(run,[scene],tooltip)
    isolation_after=input_isolation(run,pid)
    assert after['scene']['pid']==pid and after['scene']['frame']>=before['scene']['frame']
    metadata=json.loads(Path(str(image)+'.json').read_bytes())
    assert metadata['pid']==pid and metadata['width']==1280 and metadata['height']==720 and metadata['savedFrameResized'] is False
    fixture=json.loads((run/'fixture.json').read_bytes())
    receipt={'kind':'verified-native-scene-capture','path':str(output),'sha256':H(image),'bytes':image.stat().st_size,
        'locale':fixture['locale'],'runtimeLocale':fixture['runtimeCode'],'requestedScene':scene,'weaponTooltipRequired':tooltip,
        'before':before,'after':after,'capture':metadata,'fixtureSha256':H(run/'fixture.json'),
        'archiveSha256':fixture['candidateArchiveSha256'],'executableSha256':fixture['candidateExecutableSha256'],
        'runtimeFiles':fixture['runtimeFiles'],'captureToolSha256':H(binary),
        'imageAssets':'preserved byte-for-byte by owner instruction; no screenshot retouching',
        'visual':'pending-independent-original-image-review'}
    if isolation_before is not None:receipt['inputIsolation']={'before':isolation_before,'after':isolation_after}
    # Commit only a frame whose scene remained verified through capture. Failed
    # attempts stay in the owned run and never populate the final PNG directory.
    output.parent.mkdir(parents=True,exist_ok=True)
    os.link(image,output)  # Atomic no-overwrite publication on this project volume.
    image.unlink()
    metadata_dir=run/'capture-records';metadata_dir.mkdir(exist_ok=True)
    record=metadata_dir/(output.stem+'.json');assert not record.exists();record.write_bytes(J(receipt))
    print(json.dumps({'path':str(output),'scene':scene,'width':1280,'height':720,'sha256':receipt['sha256'],'record':str(record),'visual':'pending'}))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--run',type=Path,required=True);p.add_argument('--scene',required=True,choices=['settings','hangar','event','gameplay','equipment','menu']);p.add_argument('--output',type=Path,required=True);p.add_argument('--weapon-tooltip',action='store_true');p.add_argument('--capture-tool',type=Path,default=ROOT/'dist/validation/multilingual-integration-20261026/capture-ftl-nominal');a=p.parse_args();capture(a.run,a.scene,a.output,a.weapon_tooltip,a.capture_tool)
