#!/usr/bin/env python3
"""Run the installed FTL with a verified write guard.

No game copies, translation edits, save restoration, or UI synthesis.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[1]
RUN = ROOT / 'dist/validation/ru-owner-review-002'
GAME = Path('/Users/antonkrutov/Library/Application Support/Steam/steamapps/common/FTL Faster Than Light/FTL.app')
REAL = Path('/Users/antonkrutov/Library/Application Support/FasterThanLight')
STEAM = Path('/Users/antonkrutov/Library/Application Support/Steam/userdata')
QA_HOME = RUN / 'profile-home'
PROFILE = QA_HOME / 'Library/Application Support/FasterThanLight'

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def snapshot(directory):
    return {str(p.relative_to(directory)): {'bytes': p.stat().st_size, 'sha256': sha(p)}
            for p in sorted(directory.rglob('*')) if p.is_file()}

def write(name, data):
    (RUN / name).write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n')

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['prepare', 'start', 'finish'])
    parser.add_argument('--profile-mode', choices=['isolated', 'readonly'], default='isolated')
    args = parser.parse_args()
    action = args.action
    if action == 'prepare':
        assert not RUN.exists(), 'Preserve existing run; do not overwrite it.'
        PROFILE.mkdir(parents=True)
        (RUN / 'screenshots').mkdir()
        settings = (REAL / 'settings.ini').read_text()
        settings = settings.replace('music=100', 'music=0').replace('sound=100', 'sound=0')
        assert 'language=ru-vnrevival' in settings
        (PROFILE / 'settings.ini').write_text(settings)
        protected = [REAL, STEAM, GAME]
        rules = ['(version 1)', '(allow default)', '(deny network-outbound)']
        for path in protected:
            literal = json.dumps(str(path))
            rules.append(f'(deny file-write* (literal {literal}) (subpath {literal}))')
        (RUN / 'guard.sb').write_text('\n'.join(rules) + '\n')
        control = '''import os, pathlib, sys
good, bad = map(pathlib.Path, sys.argv[1:])
good.write_text("guard-positive-control\\n")
try:
    fd = os.open(str(bad), os.O_WRONLY)
except PermissionError as error:
    print("positive-write-pass; protected-write-denied", error.errno)
else:
    os.close(fd)
    raise SystemExit("Protection failed: write-open succeeded")
'''
        before = snapshot(REAL)
        result = subprocess.run(['/usr/bin/sandbox-exec', '-f', str(RUN / 'guard.sb'),
                                 sys.executable, '-c', control,
                                 str(PROFILE / 'guard-control.txt'), str(REAL / 'settings.ini')],
                                text=True, capture_output=True)
        assert result.returncode == 0, result.stderr + result.stdout
        assert before == snapshot(REAL)
        write('preflight.json', dict(at=datetime.now(timezone.utc).isoformat(),
            game=str(GAME), runtimeLocale='ru-vnrevival', publishingLocale='ru',
            executableSha256=sha(GAME / 'Contents/MacOS/FTL'),
            archiveSha256=sha(GAME / 'Contents/Resources/ftl.dat'),
            realProfileBefore=before, guardControl=result.stdout.strip(),
            guardSha256=sha(RUN / 'guard.sb'),
            ui='CUA only; Oculix/Sikuli route previously incompatible with this native Retina window.',
            profile=str(PROFILE), normalProfileNeverRestored=True))
        print(result.stdout.strip())
    elif action == 'start':
        assert not (RUN / 'launch.json').exists()
        preflight = json.loads((RUN / 'preflight.json').read_text())
        assert preflight['realProfileBefore'] == snapshot(REAL), 'Real profile changed since guard test.'
        processes = subprocess.check_output(['ps', '-axo', 'pid,args'], text=True)
        assert not any(line.strip().split(maxsplit=1)[-1] == str(GAME / 'Contents/MacOS/FTL')
                       for line in processes.splitlines()), 'FTL already running.'
        assert sha(RUN / 'guard.sb') == preflight['guardSha256']
        assert sha(GAME / 'Contents/MacOS/FTL') == preflight['executableSha256']
        assert sha(GAME / 'Contents/Resources/ftl.dat') == preflight['archiveSha256']
        env = os.environ.copy()
        if args.profile_mode == 'isolated':
            env['HOME'] = str(QA_HOME)
        # Cocoa's fixed-home override hides this app from the workstation's
        # LaunchServices inventory. FTL's verified getenv("HOME") path is enough;
        # the sandbox still denies every write to the real profile.
        env.pop('CFFIXED_USER_HOME', None)
        log = (RUN / 'stdout-stderr.log').open('wb')
        cmd = ['/usr/bin/sandbox-exec', '-f', str(RUN / 'guard.sb'), str(GAME / 'Contents/MacOS/FTL')]
        process = subprocess.Popen(cmd, cwd=GAME / 'Contents/Resources', env=env,
                                   stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
        write('launch.json', dict(pid=process.pid, command=cmd, at=datetime.now(timezone.utc).isoformat(),
                                 toolSha256=sha(Path(__file__)), profileMode=args.profile_mode,
                                 profileEnvironment={'HOME': env.get('HOME')}))
        print(json.dumps({'pid': process.pid, 'profileMode': args.profile_mode}))
    else:
        launch = json.loads((RUN / 'launch.json').read_text())
        result = subprocess.run(['ps', '-p', str(launch['pid']), '-o', 'args='], text=True, capture_output=True)
        assert result.returncode != 0, 'Test process still exists; quit through the game before finishing.'
        before = json.loads((RUN / 'preflight.json').read_text())['realProfileBefore']
        after = snapshot(REAL)
        write('restoration.json', dict(at=datetime.now(timezone.utc).isoformat(), gameStopped=True,
            realProfileBefore=before, realProfileAfter=after, realProfileByteExact=before == after,
            disposableProfile=snapshot(PROFILE), noOriginalProfileRestorationPerformed=True))
        assert before == after, 'Protected profile unexpectedly changed.'
        print('Game stopped; original profile byte-exact; disposable profile retained as evidence.')

if __name__ == '__main__':
    main()
