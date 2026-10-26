#!/usr/bin/env python3
"""Exercise the actual Windows adapter under CrossOver against owned fixtures.

The two game data files are fixture inputs (hard links on the same volume,
temporary copies across volumes). This is not a runnable game copy. Replacement
is atomic; neither the live installation nor any save is a test write target.
Fault/crash controls exist only in the undistributed test build of the same core.
"""
import hashlib
import errno
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timezone

ROOT=Path(__file__).resolve().parents[1]
WINE='/Applications/CrossOver.app/Contents/SharedSupport/CrossOver/bin/wine'
GAME=Path('/Users/antonkrutov/Library/Application Support/CrossOver/Bottles/Steam/drive_c/Program Files (x86)/Steam/steamapps/common/FTL Faster Than Light')
BUILD=json.loads((ROOT/'Windows/build-receipt.json').read_text())
BASE=Path(BUILD['deliveredStage'])
CORE=BASE/'Resources/FTLInstallerCore.exe'
FAULT=Path(BUILD['buildDirectory'])/'FTLInstallerCore-Tests.exe'
PACKAGE=json.loads((BASE/'Resources/ModPayload/manifest.json').read_text())
RUN=Path(tempfile.mkdtemp(prefix='windows-installer-tests-',dir=ROOT/'dist/validation'))
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
live_before={name:sha(GAME/name) for name in ['ftl.dat','FTLGame.exe']}
original={'ftl.dat':PACKAGE['sourceArchiveSha256'],'FTLGame.exe':PACKAGE['sourceExecutableSha256']}
fixture_sources={}
for name, expected_hash in original.items():
    source=GAME/name if live_before[name]==expected_hash else GAME/'.vnrevival-ftl-ru'/('original-'+name)
    assert source.is_file() and not source.is_symlink() and sha(source)==expected_hash, 'Verified original fixture input unavailable: '+name
    fixture_sources[name]=source
expected={'ftl.dat':PACKAGE['expectedInstalledArchiveSha256'],'FTLGame.exe':PACKAGE['expectedInstalledExecutableSha256']}
report={'at':datetime.now(timezone.utc).isoformat(),'runtime':'Actual Windows x64 binaries through CrossOver Steam bottle','build':BUILD['sha256'],'coreSha256':sha(CORE),'faultBinarySha256':sha(FAULT),'fixtureBoundary':'Exact supported archive/EXE in non-runnable fixtures; hard links when possible, temporary copies across volumes. Same replacement code; only fault injection uses a test-build flag. Not proof of game rendering or Windows hardware behavior.','tests':[]}

def win(p):return 'Z:'+str(p).replace('/','\\')
def fixture(name):
    case=RUN/name;case.mkdir();game=case/'Проверка FTL 中文';game.mkdir()
    (case/'fixture-owner.json').write_text(json.dumps({'run':str(RUN),'case':name}))
    for file in original:
        try:os.link(fixture_sources[file],game/file)
        except OSError as error:
            if error.errno!=errno.EXDEV:raise
            shutil.copyfile(fixture_sources[file],game/file)
    (case/'save-sentinel.sav').write_bytes(b'FTL QA SAVE SENTINEL\0\xff')
    return case,game
def invoke(core,base,case,game,*args):
    status=case/'status.txt';output=case/'game-path.txt'
    for p in [status,output]:
        if p.exists():p.unlink()
    command=[WINE,'--bottle','Steam',win(core),'--base',win(base),'--status',win(status),'--game-path-file',win(output),'--game',win(game),*args]
    result=subprocess.run(command,env={**os.environ,'WINEDEBUG':'-all'},capture_output=True,text=True,timeout=120)
    assert status.exists(),'Executable did not produce its native status file; a loader exit is not a passed test.'
    text=status.read_text(encoding='utf-8')
    return result.returncode,text
def hashes(game):return {file:sha(game/file) for file in original}
def record(name,**evidence):
    assert live_before=={file:sha(GAME/file) for file in original},'The actual game changed during fixture testing.'
    assert original=={file:sha(fixture_sources[file]) for file in original},'The original fixture inputs changed.'
    report['tests'].append({'name':name,'result':'pass',**evidence})
    (RUN/'results.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
    print('PASS',name,flush=True)
def cleanup(case):
    marker=json.loads((case/'fixture-owner.json').read_text());assert marker=={'run':str(RUN),'case':case.name}
    # Reject unexpected descendants instead of widening the temporary cleanup.
    allowed={'fixture-owner.json','status.txt','game-path.txt','save-sentinel.sav','ftl.dat','FTLGame.exe','owner.txt','receipt.bin','journal.bin','previous-receipt.bin','original-ftl.dat','original-FTLGame.exe','new-ftl.dat','new-FTLGame.exe','previous-ftl.dat','previous-FTLGame.exe'}
    all_files=[p for p in case.rglob('*') if p.is_file()]
    assert all(not p.is_symlink() and p.name in allowed for p in all_files)
    assert (case/'save-sentinel.sav').read_bytes()==b'FTL QA SAVE SENTINEL\0\xff'
    receipt={str(p.relative_to(case)):sha(p) for p in all_files}
    (RUN/(case.name+'-cleanup.json')).write_text(json.dumps({'exactOwnedCase':str(case),'filesVerifiedAtCleanup':receipt,'saveSentinelUnchanged':True},ensure_ascii=False,indent=2)+'\n')
    shutil.rmtree(case)

case,game=fixture('01-apply-repeat')
code,text=invoke(CORE,BASE,case,game);assert code==0 and text=='русский VN installed',(code,text)
assert hashes(game)==expected
back=game/'.vnrevival-ftl-ru'
assert sha(back/'original-ftl.dat')==original['ftl.dat'] and sha(back/'original-FTLGame.exe')==original['FTLGame.exe']
files=[game/file for file in original]+[back/'receipt.bin',back/'original-ftl.dat',back/'original-FTLGame.exe']
before={str(p):(sha(p),p.stat().st_mtime_ns) for p in files}
code,text=invoke(CORE,BASE,case,game);assert code==0 and before=={str(p):(sha(p),p.stat().st_mtime_ns) for p in files}
record('Actual apply, Unicode/spaced path, expected whole-file hashes, original backups and repeat without target/receipt rewrites',installedHashes=expected)
cleanup(case)

for phase in [1,2]:
    case,game=fixture(f'0{phase+1}-rollback')
    code,text=invoke(FAULT,BASE,case,game,'--test-fail-after',str(phase))
    assert code!=0 and f'Injected test failure after replacement {phase}' in text,(code,text)
    assert hashes(game)==original
    assert not (game/'.vnrevival-ftl-ru/receipt.bin').exists()
    assert not (game/'.vnrevival-ftl-ru/journal.bin').exists()
    code,text=invoke(CORE,BASE,case,game);assert code==0 and hashes(game)==expected
    record(f'Rollback after replacement {phase}; exact original pair restored before successful normal retry',faultStatus=f'Injected test failure after replacement {phase}',rollbackHashes=original)
    cleanup(case)

case,game=fixture('04-interrupted-continuation')
# A real process termination occurs after the first replacement. There is no
# Python finally recovery and no fresh fixture before the normal continuation.
try:
    invoke(FAULT,BASE,case,game,'--test-crash-after','1')
except AssertionError as error:
    assert 'native status file' in str(error)
assert hashes(game)=={'ftl.dat':expected['ftl.dat'],'FTLGame.exe':original['FTLGame.exe']}
assert (game/'.vnrevival-ftl-ru/journal.bin').exists()
code,text=invoke(CORE,BASE,case,game);assert code==0 and hashes(game)==expected
assert not (game/'.vnrevival-ftl-ru/journal.bin').exists()
record('Real interrupted mixed state recovers the previous pair and completes normal installation on the same fixture',partialState='patched archive + original EXE + prepared journal',continuation='verified rollback then restage/commit; not direct completion of old staged writes')
cleanup(case)

for file in original:
    case,game=fixture('05-unknown-'+file.replace('.','-'))
    # Replace the fixture hard link before intentional corruption.
    data=(game/file).read_bytes()+b'UNOWNED-MOD';(game/file).unlink();(game/file).write_bytes(data)
    before=hashes(game);code,text=invoke(CORE,BASE,case,game)
    assert code!=0 and 'Unsupported or modified FTL' in text and 'Other mods will not be overwritten' in text,(code,text)
    assert hashes(game)==before and not (game/'.vnrevival-ftl-ru').exists()
    record('Unknown '+file+' rejected at the supported-source boundary; bytes untouched',status=text)
    cleanup(case)

case,game=fixture('06-bad-payload')
damaged=RUN/'damaged-package';shutil.copytree(BASE/'Resources',damaged/'Resources')
file=damaged/'Resources/ModPayload'/PACKAGE['members'][0]['file'];file.write_bytes(file.read_bytes()+b'CORRUPT')
code,text=invoke(CORE,damaged,case,game)
assert code!=0 and 'Translation payload checksum failed' in text,(code,text)
assert hashes(game)==original and not (game/'.vnrevival-ftl-ru').exists()
record('Damaged payload fails before any game/backup writes',status=text)
cleanup(case)

case,game=fixture('07-unknown-after-interruption')
try:invoke(FAULT,BASE,case,game,'--test-crash-after','1')
except AssertionError as error:assert 'native status file' in str(error)
with (game/'ftl.dat').open('ab') as stream:stream.write(b'EXTERNAL-CHANGE')
before=hashes(game);code,text=invoke(CORE,BASE,case,game)
assert code!=0 and 'changed externally during an interrupted installation' in text,(code,text)
assert hashes(game)==before and (game/'.vnrevival-ftl-ru/journal.bin').exists()
assert sha(game/'.vnrevival-ftl-ru/previous-ftl.dat')==original['ftl.dat']
record('External edit after interruption blocks automatic rollback and preserves backups/journal',status=text)
cleanup(case)

case,game=fixture('08-release-no-fault-hooks')
code,text=invoke(CORE,BASE,case,game,'--test-fail-after','1')
assert code!=0 and text=='Unknown installer argument.' and hashes(game)==original
record('Distributed core rejects test-only fault controls before doing work',status=text)
cleanup(case)

report.update(result='pass',count=len(report['tests']),actualGameUnchanged=True,completedAt=datetime.now(timezone.utc).isoformat())
(RUN/'results.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
(ROOT/'Windows/test-receipt.json').write_text(json.dumps(report|{'evidenceDirectory':str(RUN)},ensure_ascii=False,indent=2)+'\n')
print(json.dumps({'result':'pass','tests':len(report['tests']),'evidenceDirectory':str(RUN)}),flush=True)
