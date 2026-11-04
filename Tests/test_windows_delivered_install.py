#!/usr/bin/env python3
"""Install an extracted delivery ZIP into an owned full-game NTFS fixture.

Runs the delivered core and payload, not rebuilt test binaries. It does not
launch the automatic GUI installer or replace a player's game or saves.
"""
import argparse
import json
from pathlib import Path
import re
import subprocess
import sys
import time
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from native_fixture_files import clone_copy
from run_windows_vm_probe import GAME, PROFILES, PRLCTL, VM, VALIDATION, guest, inventory, sha, write


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--archive', type=Path, required=True)
    parser.add_argument('--build', type=Path, required=True)
    parser.add_argument('--run', type=Path, required=True)
    args = parser.parse_args()
    archive, build, run = [p.resolve() for p in [args.archive, args.build, args.run]]
    assert archive.is_relative_to(ROOT / 'dist') and build.is_relative_to(ROOT / 'dist')
    assert run.parent == VALIDATION and not run.exists()
    assert subprocess.check_output([PRLCTL, 'status', VM], text=True).strip().endswith('running')
    artifact = json.loads((build / 'build.json').read_bytes())
    assert not artifact.get('qaBatch')
    before = {str(p): inventory(p) for p in PROFILES}
    run.mkdir()
    clone_copy(Path(__file__), run / 'test-driver.py')
    source = run / 'windows_qa_hidden.c'
    clone_copy(ROOT / 'tools/windows_qa_hidden.c', source)
    subprocess.run(['x86_64-w64-mingw32-gcc', '-std=c11', '-O2', '-static', '-municode', '-mwindows', str(source), '-o', str(run / 'hidden.exe')], check=True)
    number = 0
    def native(*argv):
        nonlocal number
        number += 1
        prefix = run / ('command-' + str(number))
        command = [PRLCTL, 'exec', VM, '--current-user', guest(run / 'hidden.exe'), guest(prefix), *argv]
        write(prefix.with_suffix('.submission.json'), {'command': command})
        deadline = time.monotonic() + 300
        launched = subprocess.run(command, capture_output=True, text=True, timeout=300)
        assert launched.returncode == 0, 'Dispatch rejected; reconcile any native child'
        result_path = prefix.with_suffix('.result.json')
        while not result_path.exists():
            if time.monotonic() >= deadline:
                write(prefix.with_suffix('.unknown.json'), {'outcome': 'unknown; reconcile exact submitted child before retry'})
                raise TimeoutError(prefix)
            time.sleep(.2)
        result = json.loads(result_path.read_bytes())
        assert result['createError'] == 0 and result['exitCode'] == 0, (prefix, result)
        return prefix.with_suffix('.stdout').read_text(errors='replace')
    package = run / 'package'
    with zipfile.ZipFile(archive) as z:
        names = z.namelist()
        assert all(not n.startswith('/') and '..' not in Path(n).parts for n in names)
        z.extractall(package)
    folders = list(package.iterdir())
    assert len(folders) == 1 and folders[0].is_dir()
    package = folders[0]
    assert (package / 'Resources/FTLInstallerCore.exe').is_file()
    fixture = run / 'original-game'
    fixture.mkdir()
    for name in ['ftl.dat', 'FTLGame.exe']:
        clone_copy(GAME / '.vnrevival-ftl-ru' / ('original-' + name), fixture / name)
    (fixture / 'save-sentinel.sav').write_bytes(b'OWNER-SAVE-PROTECTION-SENTINEL\x00\xff')
    # The target is explicitly task-owned and absent before copying. Resolve
    # the actual guest temporary path through the existing native volume probe.
    probe_source = run / 'filesystem.c'
    clone_copy(ROOT / 'tools/windows_filesystem_probe.c', probe_source)
    subprocess.run(['x86_64-w64-mingw32-gcc', '-O2', '-static', str(probe_source), '-o', str(run / 'filesystem.exe')], check=True)
    volume = json.loads(native(guest(run / 'filesystem.exe')))
    assert volume['filesystem'] == 'NTFS' and volume['temporary'].lower().startswith('c:\\users\\')
    target = volume['temporary'].rstrip('\\') + '\\VNRevival-FTL-QA\\' + run.name + '\\Game'
    native('cmd.exe', '/d', '/c', 'if', 'exist', target, 'exit', '/b', '79')
    native('xcopy.exe', guest(fixture), target, '/E', '/H', '/I', '/K', '/Y')
    native('attrib.exe', '-R', target + '\\*', '/S', '/D')
    def digest(path):
        value = native('certutil.exe', '-hashfile', path, 'SHA256')
        matches = re.findall(r'(?m)^([0-9a-fA-F]{64})\s*$', value)
        assert len(matches) == 1, value
        return matches[0].lower()
    expected = {name: artifact[key] for name, key in [('ftl.dat', 'archiveSha256'), ('FTLGame.exe', 'patchedExecutableSha256'), ('FTLMultilingual.dll', 'dllSha256')]}
    write(run / 'before.json', {'archiveSha256': sha(archive), 'buildSha256': sha(build / 'build.json'), 'ownerProfiles': before, 'target': target, 'volume': volume, 'expected': expected})
    command = [guest(package / 'Resources/FTLInstallerCore.exe'), '--base', guest(package), '--game', target]
    receipts = []
    for i in range(2):
        status = run / ('install-' + str(i) + '.txt')
        native(*command, '--status', guest(status))
        hashes = {name: digest(target + '\\' + name) for name in expected}
        assert hashes == expected
        receipt = digest(target + '\\.vnrevival-ftl-ru\\receipt.bin')
        receipts.append(receipt)
        assert sha(fixture / 'save-sentinel.sav') == digest(target + '\\save-sentinel.sav')
        assert {str(p): inventory(p) for p in PROFILES} == before
        write(run / ('application-' + str(i) + '.json'), {'hashes': hashes, 'receiptSha256': receipt, 'message': status.read_text(), 'ownerProfilesExact': True})
    assert receipts[0] == receipts[1]
    for name, key in [('ftl.dat', 'sourceArchiveSha256'), ('FTLGame.exe', 'sourceExecutableSha256')]:
        assert digest(target + '\\.vnrevival-ftl-ru\\original-' + name) == artifact[key]
    write(run / 'result.json', {'passed': True, 'deliveredArchiveSha256': sha(archive), 'fullGameInputs': True, 'freshInstallAndRepeatExact': True, 'originalBackupsExact': True, 'ownerProfilesExact': True, 'saveSentinelExact': True, 'guiAndSteamLaunch': 'not exercised by this core test'})
    print(json.dumps({'passed': True, 'run': str(run)}))


if __name__ == '__main__':
    main()
