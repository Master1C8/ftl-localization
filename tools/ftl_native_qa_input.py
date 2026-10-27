#!/usr/bin/env python3
"""Finite native QA commands, exact isolated process only; never sends OS input."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import uuid

ROOT=Path('/Users/antonkrutov/Desktop/FTL')
D=ROOT/'dist/validation/multilingual-integration-20261026'

def load(path):
    assert path.is_file() and not path.is_symlink(),f'Missing regular evidence: {path}'
    return json.loads(path.read_bytes())

def main(args):
    run=args.run.resolve()
    assert run.is_relative_to(D) and not args.run.is_symlink()
    assert args.authorization==D/'coregraphics-owner-authorization.json'
    authorization=load(args.authorization)
    assert authorization['ownerApproved'] is True and authorization['task']=='FTL multilingual native QA' and authorization['allowedRunRoot']==str(D)
    fixture=load(run/'fixture.json')
    assert fixture['inputBackend']=='native-bridge','Explicit native-bridge fixture required'
    gate=subprocess.run([sys.executable,'-B',str(run/'frozen/check_multilingual_session.py'),'--run',str(run/'native')],capture_output=True,text=True,check=True)
    live=json.loads(gate.stdout);assert live['state']=='guarded-live';pid=live['pid']
    native=run/'native';ready=load(native/'input-command.json.ready.json')
    assert ready['pid']==pid and ready['backend']=='native-game-thread-bridge'
    isolation=load(native/'input-isolation.json')
    assert isolation['pid']==pid and isolation['active'] is True and isolation['disabled'] is False
    assert 0<=time.time()-isolation['timestamp']<2,'Exact-PID mouse isolation heartbeat is stale'
    assert isolation['tag']==0x46544c000000|pid
    os.kill(isolation['filterPid'],0)
    if args.action in ['activate','focus']:
        print(json.dumps({'pid':pid,'backend':ready['backend'],'status':'ready-no-OS-focus-needed'}));return
    scene=load(native/'scene-state.json')
    assert scene['pid']==pid and 0<=time.time()-scene['timestamp']<3
    assert args.action in ['click','hover','escape','1','i','space']
    if args.action in ['click','hover']:
        assert len(args.coordinates)==2 and all(type(x) is int for x in args.coordinates)
        x,y=args.coordinates;assert 0<=x<1280 and 0<=y<720
    else:
        assert not args.coordinates;x=y=0
    path=native/'input-command.json';ack_path=native/'input-command.json.ack.json'
    if path.exists():
        previous=load(path);ack=load(ack_path)
        assert previous['pid']==ack['pid']==pid and previous['sequence']==ack['sequence'],'Previous command outcome unknown; reconcile it'
    request={'pid':pid,'sequence':uuid.uuid4().hex,'action':args.action,'x':x,'y':y,'scene':scene['scene'],'notAfter':time.time()+5}
    temporary=path.with_name(path.name+'.tmp-'+request['sequence'])
    with temporary.open('x') as f:json.dump(request,f)
    os.replace(temporary,path)
    deadline=time.monotonic()+6
    while time.monotonic()<deadline:
        if ack_path.exists():
            ack=load(ack_path)
            if ack.get('sequence')==request['sequence']:
                assert ack.get('pid')==pid and ack.get('status')=='delivered',f'Native command rejected: {ack}'
                print(json.dumps(ack));return
        time.sleep(.05)
    raise RuntimeError('Native command outcome unknown; inspect exact command/ack, never replay blindly')

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--authorization',type=Path,required=True)
    parser.add_argument('--run',type=Path,required=True)
    parser.add_argument('action');parser.add_argument('coordinates',type=int,nargs='*')
    try:main(parser.parse_args())
    except Exception as error:print(str(error),file=sys.stderr);sys.exit(2)
