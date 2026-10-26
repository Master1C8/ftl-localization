#!/usr/bin/env python3
"""Save-only guard for the existing CrossOver FTL launcher; no UI synthesis.

Start before launching FTL in the Windows Steam library through CUA. A generic
CrossOver URL shortcut can also involve the host Steam handler; it is not proof
of Windows game identity. Never ends the bottle,
Steam or CrossOver. A bounded watchdog stops only its discovered exact game PID.
"""
import hashlib
import argparse
import json
import os
from pathlib import Path
import signal
import subprocess
import time
from datetime import datetime, timezone

ROOT=Path(__file__).resolve().parents[1]
RUN=ROOT/'dist/validation/windows-installed/runtime'
PROFILE=Path('/Users/antonkrutov/Documents/My Games/FasterThanLight')
PREFIX='c:\\program files (x86)\\steam\\steamapps\\common\\ftl faster than light\\ftlgame.exe'

def pids():
    result=[]
    for line in subprocess.check_output(['ps','-axo','pid,args'],text=True).splitlines():
        parts=line.strip().split(maxsplit=1)
        if len(parts)==2 and parts[1].lower().startswith(PREFIX) and (len(parts[1])==len(PREFIX) or parts[1][len(PREFIX)].isspace()):result.append(int(parts[0]))
    return result
def acl(p):return subprocess.check_output(['ls','-lde',str(p)],text=True).splitlines()[1:]
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def saves():return {p.name:digest(p) for p in PROFILE.glob('*.sav')}
def write(name,value):(RUN/name).write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n')
def main():
    global RUN
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run-id',default='runtime')
    args=parser.parse_args()
    assert args.run_id and all(c.isalnum() or c=='-' for c in args.run_id)
    RUN=RUN.parent/args.run_id
    assert not RUN.exists() and not pids()
    RUN.mkdir()
    paths=[PROFILE]+sorted(PROFILE.glob('*.sav'))
    assert all(not p.is_symlink() for p in paths)
    owner=subprocess.check_output(['id','-un'],text=True).strip()
    before=[dict(path=str(p),acl=acl(p),mode=p.stat().st_mode,
                 rule=f'user:{owner} deny '+('delete_child' if p.is_dir() else 'write,append,delete,writeattr,writeextattr,chown')) for p in paths]
    original=saves();write('before.json',dict(at=datetime.now(timezone.utc).isoformat(),saves=original,acl=before,toolSha256=digest(Path(__file__))))
    guarded=[];pid=None;outcome='awaiting task-owned game'
    try:
        for item in before:
            subprocess.run(['chmod','+a',item['rule'],item['path']],check=True);guarded.append(item)
        # Actual deny control: open-only, without writing any owner bytes.
        for p in PROFILE.glob('*.sav'):
            try:fd=os.open(p,os.O_WRONLY)
            except PermissionError:pass
            else:os.close(fd);raise RuntimeError('Save write-open not denied')
        write('ready.json',dict(saveWriteOpenNegativeControl='pass',savesProtected=True,profile=str(PROFILE),watchdogSeconds=600))
        print('READY: existing saves write-denied; launch FTL from Windows Steam through CUA.',flush=True)
        deadline=time.monotonic()+180
        while time.monotonic()<deadline:
            found=pids()
            if found:
                assert len(found)==1;pid=found[0];break
            time.sleep(.5)
        if pid is None:outcome='no game PID appeared; guard restored';return
        write('launch.json',dict(pid=pid,exactWindowsExecutable=PREFIX,at=datetime.now(timezone.utc).isoformat()))
        print('GAME PID',pid,flush=True)
        deadline=time.monotonic()+600
        while pid in pids():
            if time.monotonic()>deadline:
                os.kill(pid,signal.SIGTERM);outcome='deadline stopped only owned FTL PID';break
            time.sleep(1)
        else:outcome='game exited'
    finally:
        if pid is not None and pid in pids():
            os.kill(pid,signal.SIGTERM)
            deadline=time.monotonic()+8
            while pid in pids() and time.monotonic()<deadline:time.sleep(.2)
            if pid in pids():raise RuntimeError('Owned game did not stop; preserve save guard and inspect PID')
        for item in reversed(guarded):subprocess.run(['chmod','-a',item['rule'],item['path']],check=True)
        restored=all(acl(Path(v['path']))==v['acl'] and Path(v['path']).stat().st_mode==v['mode'] for v in before)
        after=saves()
        originals_preserved=all(after.get(name)==value for name,value in original.items())
        added={name:value for name,value in after.items() if name not in original}
        # FTL can write ae_prof.new.sav before a denied rename. New files do not
        # imply an old save changed. Preserve and inventory them for exact-path,
        # byte-verified reconciliation; never delete by a filename glob.
        write('restoration.json',dict(outcome=outcome,gameStopped=pid not in pids(),aclAndModesRestored=restored,savesBefore=original,savesAfter=after,originalSavesByteExact=originals_preserved,additionalSaveFiles=added,savesByteExact=original==after,at=datetime.now(timezone.utc).isoformat()))
        assert restored and originals_preserved
        print('Original saves, ACLs and modes preserved; additional save files:',sorted(added),flush=True)
if __name__=='__main__':main()
