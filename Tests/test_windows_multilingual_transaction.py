#!/usr/bin/env python3
"""Exercise the real three-file core on Windows with small non-runnable inputs.

These fixtures replace game/payload contents, never Windows file APIs, process
termination, manifest parsing, archive staging, durable receipts or recovery.
Full delivered-game installation and rendering remain separate required gates.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from build_ru_probe import replace_members
from native_fixture_files import clone_copy

VM = '{644305f7-c0d4-4141-a570-856194c314a2}'
NAMES = ['ftl.dat', 'FTLGame.exe', 'FTLMultilingual.dll']


def digest(value):
    return hashlib.sha256(value).digest()


def file_hash(path):
    return digest(path.read_bytes()).hex() if path.exists() else None


def guest(path):
    return 'C:\\Mac\\Home\\Desktop\\FTL\\' + str(path.relative_to(ROOT)).replace('/', '\\')


def package_archive():
    members = [('data/test.xml', b'<FTL>original fixture</FTL>'), ('img/untouched.png', b'opaque image sentinel')]
    names = b''.join(name.encode() + b'\0' for name, _ in members)
    data = bytearray(struct.pack('>4sHHII', b'PKG\n', 16, 20, len(members), len(names)) + bytes(20 * len(members)) + names)
    offset = 0
    for index, (name, value) in enumerate(members):
        data.extend(bytes(-len(data) % 4))
        start = len(data)
        data.extend(value)
        struct.pack_into('>5I', data, 16 + 20 * index, 0, offset, start, len(value), len(value))
        offset += len(name.encode()) + 1
    return bytes(data)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', type=Path, required=True)
    parser.add_argument('--native-timeout', type=int, default=180,
                        help='Bound each guest command, including shared-folder evidence copies')
    args = parser.parse_args()
    assert 60 <= args.native_timeout <= 300
    run = args.run.resolve()
    assert run.parent == ROOT / 'dist/validation/installer-site-update-20261027' and not run.exists()
    vm_state = subprocess.run(['/usr/local/bin/prlctl', 'status', VM], capture_output=True, text=True, check=True).stdout
    assert vm_state.strip().endswith('running'), vm_state
    run.mkdir()
    clone_copy(Path(__file__), run / 'test-driver.py')
    clone_copy(ROOT / 'tools/windows_qa_hidden.c', run / 'windows_qa_hidden.c')
    subprocess.run(['x86_64-w64-mingw32-gcc', '-std=c11', '-O2', '-Wall', '-Wextra', '-Werror',
                    '-static', '-municode', '-mwindows', str(run / 'windows_qa_hidden.c'),
                    '-o', str(run / 'hidden.exe')], check=True)
    invocation = 0
    def native(*arguments):
        nonlocal invocation
        prefix = run / ('guest-command-' + str(invocation))
        invocation += 1
        command = ['/usr/local/bin/prlctl', 'exec', VM, '--current-user', guest(run / 'hidden.exe'), guest(prefix), *arguments]
        deadline = time.monotonic() + args.native_timeout
        try:
            observed = subprocess.run(command, capture_output=True, text=True, timeout=args.native_timeout)
            assert observed.returncode == 0, ('GUI dispatch rejected; reconcile any child receipt', observed.returncode)
            while not prefix.with_suffix('.result.json').exists():
                if time.monotonic() >= deadline:
                    raise subprocess.TimeoutExpired(command, args.native_timeout)
                time.sleep(.2)
            receipt = json.loads(prefix.with_suffix('.result.json').read_bytes())
            assert receipt['hidden'] and receipt['createError'] == 0
            return subprocess.CompletedProcess(command, receipt['exitCode'],
                prefix.with_suffix('.stdout').read_text(errors='replace'),
                prefix.with_suffix('.stderr').read_text(errors='replace'))
        except subprocess.TimeoutExpired:
            # A lost observer does not establish that the guest command exited.
            # Preserve its identity before stopping; reconcile it before a new run.
            receipt = run / ('observer-timeout-' + str(len(list(run.glob('observer-timeout-*.json')))) + '.json')
            receipt.write_text(json.dumps({'command': command, 'timeoutSeconds': args.native_timeout,
                                          'guestOutcome': 'unknown; reconcile guest process and output before retry'}, indent=2) + '\n')
            raise
    clone_copy(ROOT / 'tools/windows_filesystem_probe.c', run / 'windows_filesystem_probe.c')
    subprocess.run(['x86_64-w64-mingw32-gcc', '-std=c11', '-O2', '-static', str(run / 'windows_filesystem_probe.c'), '-o', str(run / 'filesystem-probe.exe')], check=True)
    volume = native(guest(run / 'filesystem-probe.exe'))
    assert volume.returncode == 0, (volume.stdout, volume.stderr)
    volume_info = json.loads(volume.stdout)
    guest_temp = volume_info['temporary'].rstrip('\\')
    assert guest_temp.lower().startswith('c:\\users\\') and guest_temp.lower().endswith('\\appdata\\local\\temp'), guest_temp
    assert volume_info['filesystem'] == 'NTFS', volume_info
    (run / 'filesystem.json').write_text(json.dumps({'targetRoot': guest_temp, 'volume': volume_info, 'replacedMechanism': 'Small contents only; actual NTFS ReplaceFileW/MoveFileExW APIs and durable metadata remain real.'}, indent=2) + '\n')
    local_games = {}
    def copy_native(source, destination):
        copied = native('xcopy.exe', source, destination, '/E', '/H', '/I', '/K', '/Y')
        assert copied.returncode == 0, (copied.returncode, copied.stdout, copied.stderr)
        return copied.stdout
    package = run / 'package'
    payload = package / 'Resources/ModPayload'
    payload.mkdir(parents=True)
    original = [package_archive(), b'FTL NON-RUNNABLE EXE FIXTURE'.ljust(256, b'\0'), None]
    replacement = b'<FTL>multilingual fixture</FTL>'
    runtime = b'MZ NON-RUNNABLE RUNTIME FIXTURE'.ljust(1024, b'\0')
    patched = bytearray(original[1])
    before_patch = bytes(patched[32:36])
    patched[32:36] = b'NEXT'
    target = [replace_members(original[0], {'data/test.xml': replacement}), bytes(patched), runtime]
    binary = bytearray(b'FTLVNW3\0' + struct.pack('<8I', 3, 1, 1, 2, len(original[0]), len(original[1]), len(target[0]), len(target[1])))
    binary += b''.join(digest(value) for value in original[:2] + target[:2])
    name = b'FTLMultilingual.dll'
    binary += struct.pack('<I', len(runtime)) + digest(runtime) + struct.pack('<I', len(name)) + name
    path, filename = b'data/test.xml', b'text.xml'
    binary += struct.pack('<4I', 0, len(replacement), len(path), len(filename)) + digest(b'<FTL>original fixture</FTL>') + digest(replacement) + path + filename
    binary += struct.pack('<2I', 32, 4) + before_patch + b'NEXT'
    (payload / 'manifest.bin').write_bytes(binary)
    (payload / 'text.xml').write_bytes(replacement)
    (payload / NAMES[2]).write_bytes(runtime)
    source = run / 'source'
    source.mkdir()
    clone_copy(ROOT / 'Windows/FTLInstallerCore.c', source / 'FTLInstallerCore.c')
    (source / 'payload-identity.h').write_text('static const unsigned char expected_manifest_sha[32]={' + ','.join(str(b) for b in digest(binary)) + '};\n')
    for test in [False, True]:
        command = ['x86_64-w64-mingw32-gcc', '-std=c11', '-O2', '-static', '-municode']
        if test:
            command.append('-DFTL_FAULT_TESTING')
        command += [str(source / 'FTLInstallerCore.c'), '-o', str(run / ('core-test.exe' if test else 'core.exe')), '-ladvapi32']
        subprocess.run(command, check=True)
    profile_roots = [Path('/Users/antonkrutov/Documents/My Games/FasterThanLight'), Path('/Users/antonkrutov/Library/Application Support/FasterThanLight')]
    def profiles():
        return {str(p): file_hash(p) for root in profile_roots for p in root.rglob('*') if p.is_file()}
    saved_profiles = profiles()
    (run / 'owner-profiles-before.json').write_text(json.dumps(saved_profiles, indent=2) + '\n')
    report = {'scope': __doc__, 'runtime': 'Actual local Windows11 VM, native x64 core, local C: NTFS targets; no mocks of Windows file/process APIs',
              'coreSourceSha256': file_hash(source / 'FTLInstallerCore.c'), 'coreSha256': file_hash(run / 'core.exe'),
              'testCoreSha256': file_hash(run / 'core-test.exe'), 'manifestSha256': digest(binary).hex(), 'tests': []}
    def save():
        (run / 'results.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
    def fixture(name, legacy=False):
        case = run / name
        game = case / 'FTL Проверка 中文'
        game.mkdir(parents=True)
        for index in [0, 1]:
            (game / NAMES[index]).write_bytes(original[index])
        (game / 'save-sentinel.sav').write_bytes(b'UNCHANGED SAVE SENTINEL\0\xff')
        if legacy:
            backup = game / '.vnrevival-ftl-ru'
            backup.mkdir()
            (backup / 'owner.txt').write_bytes(b'VNRevival.FTL.Russian.Windows/2\n')
            for index in [0, 1]:
                (backup / ('original-' + NAMES[index])).write_bytes(original[index])
                (game / NAMES[index]).write_bytes(original[index] + b'LEGACY RUSSIAN')
            old = b'FTLRNW2\0' + b''.join(digest(v) for v in original[:2]) + b''.join(digest((game / name).read_bytes()) for name in NAMES[:2]) + digest(b'old owned manifest')
            assert len(old) == 168
            (backup / 'receipt.bin').write_bytes(old)
        local = guest_temp + '\\VNRevival-FTL-QA\\' + run.name + '\\' + name + '\\Game'
        # Each case is new. No retry recreates or recopies this local fixture.
        probe = native('cmd.exe', '/d', '/c', 'if', 'exist', local, 'exit', '/b', '79')
        assert probe.returncode == 0, 'Existing native fixture must be reconciled, never overwritten'
        copy_native(guest(game), local)
        # Host-created shared files report READONLY through Parallels. Only
        # these newly created, non-runnable QA inputs are normalized; never
        # change attributes on the shared source or any owner installation.
        writable = native('attrib.exe', '-R', local + '\\*', '/S', '/D')
        assert writable.returncode == 0, (writable.stdout, writable.stderr)
        local_games[str(game)] = local
        return case, game
    def states(game):
        return [file_hash(game / name) for name in NAMES]
    original_hashes = [digest(v).hex() if v is not None else None for v in original]
    target_hashes = [digest(v).hex() for v in target]
    def invoke(case, game, test=False, extra=(), base=None):
        status = case / 'status.txt'
        if status.exists():
            status.unlink()
        command = ['/usr/local/bin/prlctl', 'exec', VM, '--current-user', guest(run / 'hidden.exe'), guest(run / ('core-test.exe' if test else 'core.exe')),
                   '--base', guest(base or package), '--game', local_games[str(game)], '--status', guest(status)] + list(extra)
        result = native(*command[5:])
        command = result.args
        number = len(list(case.glob('invoke-*.json')))
        (case / ('invoke-' + str(number) + '.json')).write_text(json.dumps({'command': command, 'exitCode': result.returncode, 'stdout': result.stdout, 'stderr': result.stderr}, ensure_ascii=False, indent=2) + '\n')
        snapshot = case / ('native-snapshot-' + str(number))
        copy_native(local_games[str(game)], guest(snapshot))
        # Keep every observer snapshot. Native state continues in its original
        # NTFS directory; these copies are evidence and never retry inputs.
        game.rename(case / ('host-before-observation-' + str(number)))
        snapshot.rename(game)
        assert status.exists(), 'Loader/process failure is not a valid test rejection'
        return result.returncode, status.read_text()
    def record(name, game, **evidence):
        assert (game / 'save-sentinel.sav').read_bytes() == b'UNCHANGED SAVE SENTINEL\0\xff'
        assert profiles() == saved_profiles
        report['tests'].append({'name': name, 'result': 'passed', **evidence})
        save()
        print('PASS', name, flush=True)
    for legacy in [False, True]:
        case, game = fixture('apply-legacy' if legacy else 'apply-fresh', legacy)
        old_receipt = (game / '.vnrevival-ftl-ru/receipt.bin').read_bytes() if legacy else None
        code, message = invoke(case, game)
        assert code == 0 and states(game) == target_hashes, (code, message)
        receipt = game / '.vnrevival-ftl-ru/receipt.bin'
        assert receipt.read_bytes()[:8] == b'FTLRNW3\0' and len(receipt.read_bytes()) == 200
        paths = [game / name for name in NAMES] + [receipt]
        before = [(file_hash(p), p.stat().st_mtime_ns) for p in paths]
        code, message = invoke(case, game)
        assert code == 0 and before == [(file_hash(p), p.stat().st_mtime_ns) for p in paths]
        record('LegacyV2 migration and exact no-op repeat' if legacy else 'Fresh install, exact targets and no-op repeat', game)
        for phase in range(1, 5):
            for crash in [False, True]:
                case, game = fixture(('legacy-' if legacy else 'fresh-') + ('crash-' if crash else 'failure-') + str(phase), legacy)
                initial = states(game)
                receipt = game / '.vnrevival-ftl-ru/receipt.bin'
                initial_receipt = receipt.read_bytes() if receipt.exists() else None
                option = '--test-crash-after' if crash else '--test-fail-after'
                code, message = invoke(case, game, True, [option, str(phase)])
                assert code != 0
                if crash:
                    partial = target_hashes.copy()
                    for index in [1, 0, 2][:max(0, 3 - phase)]:
                        partial[index] = initial[index]
                    assert states(game) == partial, (phase, states(game), partial)
                    assert (game / '.vnrevival-ftl-ru/journal.bin').exists()
                else:
                    assert ('Injected failure after durable receipt' if phase == 4 else 'Injected test failure after replacement ' + str(phase)) in message
                    assert states(game) == initial
                    assert (receipt.read_bytes() if receipt.exists() else None) == initial_receipt
                    assert not (game / '.vnrevival-ftl-ru/journal.bin').exists()
                code, message = invoke(case, game)
                assert code == 0 and states(game) == target_hashes, (code, message)
                assert not (game / '.vnrevival-ftl-ru/journal.bin').exists()
                record(('Legacy ' if legacy else 'Fresh ') + ('real crash continuation ' if crash else 'rollback then retry ') + str(phase), game, verifiedPartialOrRollback=True)
    case, game = fixture('unknown-runtime')
    (game / NAMES[2]).write_bytes(b'FOREIGN RUNTIME')
    copied = native('xcopy.exe', guest(game / NAMES[2]), local_games[str(game)] + '\\', '/K', '/Y')
    assert copied.returncode == 0
    before = states(game)
    code, message = invoke(case, game)
    assert code != 0 and 'unowned multilingual runtime' in message and states(game) == before
    assert not (game / '.vnrevival-ftl-ru').exists()
    record('Foreign DLL refused before backup creation', game, reason=message)
    case, game = fixture('external-runtime-after-crash')
    code, _ = invoke(case, game, True, ['--test-crash-after', '1'])
    assert code != 0 and states(game) == [original_hashes[0], original_hashes[1], target_hashes[2]]
    external = case / 'external-edit.dll'
    external.write_bytes(b'EXTERNAL EDIT AFTER CRASH')
    copied = native('xcopy.exe', guest(external), local_games[str(game)] + '\\' + NAMES[2], '/K', '/Y')
    assert copied.returncode == 0
    before = states(game)
    before[2] = digest(external.read_bytes()).hex()
    code, message = invoke(case, game)
    assert code != 0 and 'changed externally during an interrupted installation' in message and states(game) == before
    assert (game / '.vnrevival-ftl-ru/journal.bin').exists()
    record('External edit after actual crash blocks every rollback write', game, reason=message)
    case, game = fixture('release-rejects-fault-control')
    code, message = invoke(case, game, extra=['--test-fail-after', '1'])
    assert code != 0 and message == 'Unknown installer argument.' and states(game) == original_hashes
    record('Release excludes test-only controls', game)
    report.update(result='passed', count=len(report['tests']), ownerProfilesExact=True, completedAt=datetime.now(timezone.utc).isoformat())
    save()


if __name__ == '__main__':
    main()
