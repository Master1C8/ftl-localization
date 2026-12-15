#!/usr/bin/env python3
"""Prepare a verified three-component Windows installer candidate; never install."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import subprocess
from build_ru_probe import pkg_entries, replace_members
from native_fixture_files import clone_copy

ROOT = Path(__file__).resolve().parents[1]
GAME = Path('/Users/antonkrutov/Library/Application Support/CrossOver/Bottles/Steam/drive_c/Program Files (x86)/Steam/steamapps/common/FTL Faster Than Light')


def sha(value):
    return hashlib.sha256(value).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--build', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    build, output = args.build.resolve(), args.output.resolve()
    assert build.is_relative_to(ROOT / 'dist') and output.is_relative_to(ROOT / 'dist') and not output.exists()
    plan = json.loads((build / 'build.json').read_bytes())
    assert not plan.get('qaBatch'), 'Temporary QA bridge DLLs must never enter the distributable'
    for name, key in [('ftl.dat', 'archiveSha256'), ('FTLGame.exe', 'patchedExecutableSha256'), ('FTLMultilingual.dll', 'dllSha256')]:
        assert sha((build / name).read_bytes()) == plan[key], name
    original = (GAME / '.vnrevival-ftl-ru/original-ftl.dat').read_bytes()
    executable = (GAME / '.vnrevival-ftl-ru/original-FTLGame.exe').read_bytes()
    assert sha(original) == plan['sourceArchiveSha256'] and sha(executable) == plan['sourceExecutableSha256']
    entries = pkg_entries(original)
    shared = ROOT / 'Sources/FTLTranslationInstaller/Resources/ModPayload'
    shared_manifest = json.loads((shared / 'manifest.json').read_bytes())
    replacements = {}
    files = {}
    for member in shared_manifest['members'] + shared_manifest['additionalMembers']:
        value = (shared / member['file']).read_bytes()
        assert sha(value) == member['sha256']
        replacements[member['path']] = value
        files[member['path']] = member['file']
    assert sha(replace_members(original, replacements)) == plan['archiveSha256']
    members = []
    payload = output / 'Resources/ModPayload'
    payload.mkdir(parents=True)
    # Preserve append order, which is part of the exact accepted archive hash.
    for name, value in replacements.items():
        entry = entries[name]
        if value == entry['data']:
            continue
        filename = files[name]
        assert filename not in [m['file'] for m in members]
        (payload / filename).write_bytes(value)
        members.append({'path': name, 'file': filename, 'index': entry['index'], 'bytes': len(value),
                        'originalSha256': sha(entry['data']), 'sha256': sha(value)})
    patches = plan['patches']
    binary = bytearray(b'FTLVNW3\0')
    binary += struct.pack('<8I', 3, len(members), len(patches), len(entries), len(original), len(executable),
                          (build / 'ftl.dat').stat().st_size, (build / 'FTLGame.exe').stat().st_size)
    for key in ['sourceArchiveSha256', 'sourceExecutableSha256', 'archiveSha256', 'patchedExecutableSha256']:
        binary += bytes.fromhex(plan[key])
    runtime_name = b'FTLMultilingual.dll'
    binary += struct.pack('<I', (build / 'FTLMultilingual.dll').stat().st_size)
    binary += bytes.fromhex(plan['dllSha256']) + struct.pack('<I', len(runtime_name)) + runtime_name
    for member in members:
        path, filename = member['path'].encode(), member['file'].encode()
        binary += struct.pack('<4I', member['index'], member['bytes'], len(path), len(filename))
        binary += bytes.fromhex(member['originalSha256']) + bytes.fromhex(member['sha256']) + path + filename
    patched = bytearray(executable)
    occupied = set()
    for patch in patches:
        offset = patch['offset']
        before, after = bytes.fromhex(patch['beforeHex']), bytes.fromhex(patch['afterHex'])
        assert len(before) == len(after) and patched[offset:offset + len(before)] == before
        assert not occupied.intersection(range(offset, offset + len(before)))
        occupied.update(range(offset, offset + len(before)))
        patched[offset:offset + len(before)] = after
        binary += struct.pack('<2I', offset, len(before)) + before + after
    assert sha(patched) == plan['patchedExecutableSha256'] and 0 < len(members) <= 32 and 0 < len(patches) <= 32
    (payload / 'manifest.bin').write_bytes(binary)
    clone_copy(build / 'FTLMultilingual.dll', payload / 'FTLMultilingual.dll')
    licenses = output / 'ThirdParty'
    licenses.mkdir()
    for name in ['OFL-Noto.txt', 'OFL-NotoCJK.txt', 'NOTICES.txt', 'manifest.json']:
        clone_copy(build / 'source/fonts' / name, licenses / name)
    source = output / 'source'
    source.mkdir()
    for name in ['FTLInstallerCore.c', 'InstallerCore.manifest', 'InstallerCore.rc']:
        clone_copy(ROOT / 'Windows' / name, source / name)
    header = '/* Immutable candidate manifest identity. */\nstatic const unsigned char expected_manifest_sha[32]={'
    header += ','.join('0x' + sha(binary)[i:i + 2] for i in range(0, 64, 2)) + '};\n'
    (source / 'payload-identity.h').write_text(header)
    core_resource = source / 'InstallerCoreResources.o'
    resource_command = ['x86_64-w64-mingw32-windres', 'InstallerCore.rc', '-O', 'coff', '-o', str(core_resource)]
    subprocess.run(resource_command, cwd=source, check=True)
    commands = [resource_command]
    for test in [False, True]:
        command = ['x86_64-w64-mingw32-gcc', '-std=c11', '-O2', '-Wall', '-Wextra', '-Werror', '-static', '-municode']
        if test:
            command.append('-DFTL_FAULT_TESTING')
        command += [str(source / 'FTLInstallerCore.c'), str(core_resource), '-o', str(output / ('FTLInstallerCore-test.exe' if test else 'FTLInstallerCore.exe')), '-ladvapi32']
        subprocess.run(command, check=True)
        commands.append(command)
    receipt = {'schemaVersion': 3, 'kind': 'Windows-multilingual-installer-candidate', 'releaseAccepted': False,
               'nativeBuild': str(build), 'nativeBuildSha256': sha((build / 'build.json').read_bytes()),
               'sharedManifestSha256': sha((shared / 'manifest.json').read_bytes()), 'manifestBinarySha256': sha(binary),
               'sourceArchiveSha256': plan['sourceArchiveSha256'], 'sourceExecutableSha256': plan['sourceExecutableSha256'],
               'targetArchiveSha256': plan['archiveSha256'], 'targetExecutableSha256': plan['patchedExecutableSha256'],
               'runtimeSha256': plan['dllSha256'], 'members': members, 'commands': commands,
               'coreSourceSha256': sha((source / 'FTLInstallerCore.c').read_bytes()),
               'coreManifestSha256': sha((source / 'InstallerCore.manifest').read_bytes()),
               'coreSha256': sha((output / 'FTLInstallerCore.exe').read_bytes()),
               'testCoreSha256': sha((output / 'FTLInstallerCore-test.exe').read_bytes()),
               'transaction': 'Runtime, archive, executable atomic replacements with durable journal and reverse rollback; no group filesystem transaction.'}
    (output / 'candidate.json').write_text(json.dumps(receipt, indent=2) + '\n')
    print(json.dumps({key: value for key, value in receipt.items() if key not in ['members', 'commands']}))


if __name__ == '__main__':
    main()
