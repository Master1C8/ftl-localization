# Multilingual-native guard snapshot. Own workflow helper keeps the completed
# multilingual integration independent of the owner's unstaged Russian-guard
# changes; original tools/ru_acl_runtime_review.py remains byte-exact.
# Source snapshot SHA256: c663d416ccc2e65fd87e6dad5a9244efc22cf4de279fa410ae3c410d51fefed7
#!/usr/bin/env python3
"""Bounded native QA launch with temporary filesystem save guards.

The ordinary LaunchServices path remains available to CUA. Only game/profile
processes owned by this run may be stopped. ACL restoration runs independently
of model/tool availability. Never restore old save contents over the owner files.

HOME is only a request: FTL can still resolve its Cocoa profile to the real home.
Do not claim isolation from the launch arguments. Verify the actual file writes;
the independently verified ACL guard protects the real profile in either case.
"""
import hashlib
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import time
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[1]
RUN = ROOT / 'dist/validation/ru-owner-review-002/acl-launch'
GAME = Path('/Users/antonkrutov/Library/Application Support/Steam/steamapps/common/FTL Faster Than Light/FTL.app')
REAL = Path('/Users/antonkrutov/Library/Application Support/FasterThanLight')
STEAM = Path('/Users/antonkrutov/Library/Application Support/Steam/userdata')
QA_HOME = RUN / 'profile-home'
PROFILE = QA_HOME / 'Library/Application Support/FasterThanLight'
EXE = str(GAME / 'Contents/MacOS/FTL')

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def file_identity(path):
    """Bind an already hashed regular file to changes, including restored mtime."""
    assert path.is_file() and not path.is_symlink(), 'Native artifact path changed'
    value = path.stat()
    return {name: getattr(value, name) for name in
            ['st_dev', 'st_ino', 'st_size', 'st_mtime_ns', 'st_ctime_ns']}

def snapshot():
    return {str(p.relative_to(REAL)): {'bytes': p.stat().st_size, 'sha256': sha(p)}
            for p in sorted(REAL.rglob('*')) if p.is_file()}

def acl(path):
    text = subprocess.check_output(['ls', '-lde', str(path)], text=True)
    return text.splitlines()[1:]

def pids():
    result = subprocess.check_output(['ps', '-axo', 'pid,args'], text=True)
    return [int(parts[0]) for line in result.splitlines()
            if len(parts := line.strip().split(maxsplit=1)) == 2 and parts[1] == EXE]

def write(name, value):
    (RUN / name).write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n')

def stop_owned(pid):
    """Signal only the exact still-verified run PID; exit can race the check."""
    if pid not in pids():
        return False
    try:
        os.kill(pid, signal.SIGTERM)
    except ProcessLookupError:
        return False
    return True

def restore_guards(baseline, rule):
    """Remove only this run's extra deny and verify every original ACL/mode.

    Darwin prints write/append as add_file/add_subdirectory on directories,
    and omits delete_child on regular files. Compare those exact semantics;
    never remove an unrelated entry or normalize an owner's original ACL.
    """
    normalize = lambda lines: [re.sub(r'^\s*\d+:\s*', '', line) for line in lines]
    principal, rights = rule.split(' deny ', 1)
    for entry in reversed(baseline):
        path = Path(entry['path'])
        assert not path.is_symlink() and path.exists(), 'Protected path identity changed: ' + str(path)
        current = acl(path)
        if current != entry['acl']:
            expected = set(rights.split(','))
            if path.is_dir():
                expected = (expected - {'write', 'append'}) | {'add_file', 'add_subdirectory'}
            else:
                expected.discard('delete_child')
            prefix = principal + ' deny '
            matches = [line for line in normalize(current) if line.startswith(prefix)
                       and set(line[len(prefix):].split(',')) == expected]
            assert len(matches) == 1 and len(current) == len(entry['acl']) + 1, 'Unowned ACL change: ' + str(path)
            residual = normalize(current)
            residual.remove(matches[0])
            assert residual == normalize(entry['acl']), 'Original ACL changed: ' + str(path)
            subprocess.run(['chmod', '-a', rule, str(path)], check=True)
        assert acl(path) == entry['acl'] and path.stat().st_mode == entry['mode'], 'Original ACL/mode not restored: ' + str(path)
    return True

def require_live_session(run, reserve_seconds=60):
    """Read-only gate before CUA, whose state refresh can reopen an ended app."""
    for path in [run / 'restoration.json', run.parent / 'archive-restoration.json',
                 run.parent / 'manual-restoration.json']:
        assert not path.exists(), 'QA run already ended; do not refresh or reopen FTL through CUA'
    launch = json.loads((run / 'launch.json').read_text())
    remaining = launch['deadlineSeconds'] - (datetime.now(timezone.utc) - datetime.fromisoformat(launch['at'])).total_seconds()
    assert remaining > reserve_seconds, 'QA deadline too near or expired; do not call CUA'
    assert launch['pid'] in pids(), 'Owned QA process is no longer live; do not call CUA'
    for path, key in [(Path(EXE), 'executable'), (GAME / 'Contents/Resources/ftl.dat', 'archive')]:
        if key + 'Identity' in launch:
            assert file_identity(path) == launch[key + 'Identity'], 'QA ' + key + ' changed since its verified launch hash'
        else:
            assert sha(path) == launch[key + 'Sha256'], 'QA ' + key + ' changed'
    return dict(pid=launch['pid'], remainingSeconds=round(remaining, 1),
                minimumReserveSeconds=reserve_seconds, state='guarded-live',
                next='Perform one bounded CUA segment, then recheck this gate before further UI work')

def main():
    assert RUN.name == 'native' and RUN.parent.is_relative_to(ROOT / 'dist'), 'Use the explicit multilingual candidate runner, not a default Russian QA run'
    assert not RUN.exists(), 'Existing run must be reconciled, never overwritten.'
    assert not pids(), 'FTL already running.'
    PROFILE.mkdir(parents=True)
    owner = subprocess.check_output(['id', '-un'], text=True).strip()
    rule = f'user:{owner} deny write,append,delete,delete_child,writeattr,writeextattr,chown'
    roots = [REAL] + sorted(STEAM.glob('*/212680'))
    paths = []
    for root in roots:
        assert not root.is_symlink()
        paths += [root] + sorted(root.rglob('*'))
    assert not any(p.is_symlink() for p in paths), 'Do not traverse unverified save symlinks.'
    baseline = [{'path': str(p), 'acl': acl(p), 'mode': p.stat().st_mode} for p in paths]
    before = snapshot()
    write('before.json', {'profile': before, 'acl': baseline, 'toolSha256': sha(Path(__file__)),
                          'rule': rule, 'at': datetime.now(timezone.utc).isoformat()})
    settings = (REAL / 'settings.ini').read_text().replace('music=100', 'music=0').replace('sound=100', 'sound=0')
    assert 'language=ru-vnrevival' in settings
    (PROFILE / 'settings.ini').write_text(settings)
    guarded = []
    pid = None
    outcome = 'preparing'
    try:
        for entry in baseline:
            subprocess.run(['chmod', '+a', rule, entry['path']], check=True)
            guarded.append(entry)
        positive = PROFILE / 'guard-control.txt'
        positive.write_text('qa-write-positive\n')
        for path in [REAL / 'settings.ini'] + [p for p in REAL.glob('*.sav')]:
            try:
                fd = os.open(path, os.O_WRONLY)
            except PermissionError:
                pass
            else:
                os.close(fd)
                raise RuntimeError('Real-profile write-open was not rejected: ' + str(path))
        assert snapshot() == before
        command = ['/usr/bin/open', '-n', '-g', '--env', 'HOME=' + str(QA_HOME),
                   '--stdout', str(RUN / 'game-stdout.log'), '--stderr', str(RUN / 'game-stderr.log'), str(GAME)]
        result = subprocess.run(command, capture_output=True, text=True)
        assert result.returncode == 0, result.stderr
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline:
            found = pids()
            if found:
                assert len(found) == 1
                pid = found[0]
                break
            time.sleep(.2)
        assert pid is not None, 'LaunchServices accepted launch but no game PID appeared.'
        write('launch.json', {'pid': pid, 'command': command, 'runtimeLocale': 'ru-vnrevival',
            'requestedProfile': str(PROFILE), 'profileIsolationVerified': False,
            'originalProfileWriteDenied': True, 'executableSha256': sha(Path(EXE)),
            'archiveSha256': sha(GAME / 'Contents/Resources/ftl.dat'),
            'executableIdentity': file_identity(Path(EXE)),
            'archiveIdentity': file_identity(GAME / 'Contents/Resources/ftl.dat'),
            'guardedPaths': len(guarded), 'profileWriteOpenNegativeControls': 'pass',
            'positiveControl': 'qa profile write succeeds', 'deadlineSeconds': 600,
            'at': datetime.now(timezone.utc).isoformat()})
        print(json.dumps({'pid': pid, 'profile': str(PROFILE), 'guardedPaths': len(guarded)}), flush=True)
        outcome = 'running'
        deadline = time.monotonic() + 600
        while pid in pids():
            if time.monotonic() > deadline:
                # Exact identity was rechecked by pids immediately above.
                stop_owned(pid)
                outcome = 'deadline-stopped-owned-game'
                break
            time.sleep(1)
        if outcome == 'running':
            outcome = 'game-exited'
    finally:
        if pid is not None and pid in pids():
            stop_owned(pid)
            deadline = time.monotonic() + 8
            while pid in pids() and time.monotonic() < deadline:
                time.sleep(.2)
            if pid in pids():
                raise RuntimeError('Owned game did not stop; ACL guard retained, inspect PID before restoration.')
        restored = restore_guards(guarded, rule)
        after = snapshot()
        write('restoration.json', {'outcome': outcome, 'pid': pid, 'gameStopped': pid not in pids(),
            'aclAndModesRestored': restored, 'realProfileByteExact': before == after,
            'realProfileAfter': after, 'at': datetime.now(timezone.utc).isoformat()})
        assert restored and before == after
        print('Game stopped, ACL/modes restored, real profile byte-exact.', flush=True)

if __name__ == '__main__':
    raise SystemExit('Use tools/run_multilingual_native_qa.py with explicit locale, candidates and new owned run path.')
