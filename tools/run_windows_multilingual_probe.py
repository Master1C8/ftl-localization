#!/usr/bin/env python3
"""Bounded owned Windows FTL probe, with exact file/profile restoration evidence."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import time
from native_fixture_files import clone_copy, atomic_replace_from_file

ROOT = Path(__file__).resolve().parents[1]
GAME = Path('/Users/antonkrutov/Library/Application Support/CrossOver/Bottles/Steam/drive_c/Program Files (x86)/Steam/steamapps/common/FTL Faster Than Light')
OWNER = Path('/Users/antonkrutov/Documents/My Games/FasterThanLight')
MAC_OWNER = Path('/Users/antonkrutov/Library/Application Support/FasterThanLight')
WINE = '/Applications/CrossOver.app/Contents/SharedSupport/CrossOver/bin/wine'
PREFIX = 'c:\\program files (x86)\\steam\\steamapps\\common\\ftl faster than light\\ftlgame.exe'
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
now = lambda: datetime.now(timezone.utc).isoformat()

def pids():
    found = []
    for line in subprocess.check_output(['ps', '-axo', 'pid,args'], text=True).splitlines():
        parts = line.strip().split(maxsplit=1)
        if len(parts) == 2 and parts[1].lower().startswith(PREFIX) and (len(parts[1]) == len(PREFIX) or parts[1][len(PREFIX)].isspace()): found.append(int(parts[0]))
    return found

def inventory(path):
    return {str(p.relative_to(path)): sha(p) for p in sorted(path.rglob('*')) if p.is_file()}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--build', type=Path, required=True)
    parser.add_argument('--run', type=Path, required=True)
    parser.add_argument('--locale', required=True)
    parser.add_argument('--seconds', type=int, default=80)
    args = parser.parse_args(); build, run = args.build.resolve(), args.run.resolve()
    assert build.is_relative_to(ROOT/'dist') and run.is_relative_to(ROOT/'dist') and not run.exists() and 20 <= args.seconds <= 180
    assert not pids(), 'Do not touch a running game'
    manifest = json.loads((build/'build.json').read_bytes())
    expected = {'ftl.dat': manifest['archiveSha256'], 'FTLGame.exe': manifest['patchedExecutableSha256'], 'FTLMultilingual.dll': manifest['dllSha256']}
    assert all(sha(build/name) == digest for name,digest in expected.items())
    assert not (GAME/'FTLMultilingual.dll').exists(), 'Preserve unowned runtime files'
    before = {name:sha(GAME/name) for name in ['ftl.dat','FTLGame.exe']}
    receipt = (GAME/'.vnrevival-ftl-ru/receipt.bin').read_bytes()
    assert len(receipt)==168 and receipt[:8]==b'FTLRNW2\0'
    assert [receipt[8:40].hex(),receipt[40:72].hex()]==[manifest['sourceArchiveSha256'],manifest['sourceExecutableSha256']]
    for i,name in enumerate(['ftl.dat','FTLGame.exe']):
        assert before[name] in [receipt[8+i*32:40+i*32].hex(),receipt[72+i*32:104+i*32].hex()], 'Current bytes are not the recorded owned installation'
        assert sha(GAME/'.vnrevival-ftl-ru'/('original-'+name))==receipt[8+i*32:40+i*32].hex()
    run.mkdir(parents=True); backup = run/'before'; backup.mkdir()
    for name in before: clone_copy(GAME/name, backup/name)
    owner, mac_owner = inventory(OWNER), inventory(MAC_OWNER)
    personal = run/'native/profile-home'; profile = personal/'My Games/FasterThanLight'; profile.mkdir(parents=True)
    settings = (MAC_OWNER/'settings.ini').read_text().replace('language=ru-vnrevival', 'language='+args.locale+'-vnrevival').replace('music=100','music=0').replace('sound=100','sound=0')
    (profile/'settings.ini').write_text(settings)
    # Copy a save only into our disposable QA profile; never write the owner's.
    if (OWNER/'ae_prof.sav').exists(): clone_copy(OWNER/'ae_prof.sav',profile/'ae_prof.sav')
    record = {'startedAt':now(),'supervisorPid':os.getpid(),'build':str(build),'buildSha256':sha(build/'build.json'),'before':before,'candidate':expected,'ownerProfile':owner,'macOwnerProfile':mac_owner,'locale':args.locale,'profile':str(profile)}
    (run/'before.json').write_text(json.dumps(record,indent=2)+'\n')
    env = os.environ.copy(); env.update(FTL_QA_PERSONAL='Z:'+str(personal).replace('/','\\'),FTL_QA_LOG='Z:'+str(run/'native/renderer.log').replace('/','\\'),FTL_QA_LOCALE=args.locale+'-vnrevival')
    changed = []; process = None; game_pid = None
    try:
        for name in before:
            atomic_replace_from_file(build/name,GAME/name,before[name]); changed.append(name)
        clone_copy(build/'FTLMultilingual.dll',GAME/'FTLMultilingual.dll'); changed.append('FTLMultilingual.dll')
        assert all(sha(GAME/name)==digest for name,digest in expected.items())
        with (run/'wine.log').open('xb') as log:
            process = subprocess.Popen([WINE,'--bottle','Steam',str(GAME/'FTLGame.exe')],cwd=GAME,env=env,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
            (run/'launch.json').write_text(json.dumps({'launcherPid':process.pid,'at':now(),'executable':str(GAME/'FTLGame.exe')},indent=2)+'\n')
            deadline=time.monotonic()+args.seconds
            while time.monotonic()<deadline:
                found=pids()
                if found:
                    assert len(found)==1
                    game_pid=found[0]
                    if not (run/'game-pid.json').exists(): (run/'game-pid.json').write_text(json.dumps({'pid':game_pid,'at':now()})+'\n')
                if process.poll() is not None and not found: break
                if inventory(OWNER)!=owner or inventory(MAC_OWNER)!=mac_owner: raise RuntimeError('Owner profile changed; stop owned probe and reconcile')
                time.sleep(.5)
    finally:
        if game_pid in pids():
            os.kill(game_pid,signal.SIGTERM)
            deadline=time.monotonic()+10
            while game_pid in pids() and time.monotonic()<deadline: time.sleep(.2)
            if game_pid in pids(): raise RuntimeError('Owned game still running; preserve candidates and reconcile')
        if process and process.poll() is None:
            process.terminate()
            try:process.wait(timeout=8)
            except subprocess.TimeoutExpired:raise RuntimeError('Probe launcher still running; preserve files')
        for name in reversed(changed):
            assert sha(GAME/name)==expected[name], 'Foreign game modification; automatic restoration withheld'
            if name in before: atomic_replace_from_file(backup/name,GAME/name,expected[name])
            else:(GAME/name).unlink()
        restored = {name:sha(GAME/name) for name in before}==before and not (GAME/'FTLMultilingual.dll').exists()
        preserved = inventory(OWNER)==owner and inventory(MAC_OWNER)==mac_owner
        (run/'restoration.json').write_text(json.dumps({'at':now(),'gamePid':game_pid,'gameStopped':game_pid not in pids(),'gameFilesRestored':restored,'ownerProfilesExact':preserved,'launcherExit':process.poll() if process else None,'qaProfileFiles':inventory(personal)},indent=2)+'\n')
        assert restored and preserved
    print(json.dumps({'run':str(run),'gamePid':game_pid,'restored':True}))

if __name__=='__main__':main()
