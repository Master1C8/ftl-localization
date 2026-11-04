#!/usr/bin/env python3
"""Build a fail-closed Windows native adapter probe; never install or launch."""
from pathlib import Path
import argparse
import hashlib
import json
import shutil
import struct
import subprocess
from build_ru_probe import pkg_entries, replace_members
from windows_native_metadata import prepare

ROOT = Path(__file__).resolve().parents[1]
GAME = Path('/Users/antonkrutov/Library/Application Support/CrossOver/Bottles/Steam/drive_c/Program Files (x86)/Steam/steamapps/common/FTL Faster Than Light')
EXE_SHA = '216ab7ec04af5c9c5d09c9c449d409a4cf0501e6c09c8cf252f650d5674d634c'
ARCHIVE_SHA = 'd7c4744f91f96303c0342b30c2dcb63843050e0f489426200c683d02fb8abc7d'
sha = lambda b: hashlib.sha256(b).hexdigest()

def patch_executable(original):
    assert sha(original) == EXE_SHA
    pe = struct.unpack_from('<I', original, 60)[0]
    count, optional_size = struct.unpack_from('<H', original, pe + 6)[0], struct.unpack_from('<H', original, pe + 20)[0]
    opt = pe + 24
    assert struct.unpack_from('<H', original, opt)[0] == 0x10b
    base = struct.unpack_from('<I', original, opt + 28)[0]
    sections = []
    for i in range(count):
        p = opt + optional_size + i * 40
        name, vs, va, rs, rp = struct.unpack_from('<8sIIII', original, p)
        sections.append(dict(header=p, name=name.rstrip(b'\0'), vs=vs, va=va, rs=rs, rp=rp))
    def offset(va):
        return next(s['rp'] + va - base - s['va'] for s in sections if base + s['va'] <= va < base + s['va'] + s['rs'])
    result = bytearray(original)
    ops = []
    def put(at, value):
        assert len(value) and result[at:at+len(value)] == original[at:at+len(value)]
        before = original[at:at+len(value)]
        result[at:at+len(value)] = value
        ops.append(dict(offset=at, beforeHex=before.hex(), afterHex=value.hex()))
    # Copy the existing descriptors unchanged into verified zero padding, then add
    # one DLL. All ILT/IAT/name RVAs remain relative to the executable image.
    idata = next(s for s in sections if s['name'] == b'.idata')
    import_rva, _ = struct.unpack_from('<II', original, opt + 96 + 8)
    start = offset(base + import_rva)
    end = start
    while any(original[end:end+20]): end += 20
    descriptors = original[start:end]
    location = (idata['rp'] + idata['vs'] + 3) & ~3
    rva = idata['va'] + location - idata['rp']
    blob = bytearray(descriptors + bytes(40))
    name_rva = rva + len(blob); blob += b'FTLMultilingual.dll\0'
    blob += bytes(-len(blob) % 4)
    symbol_rva = rva + len(blob); blob += b'\0\0FTLAppendLocales\0'
    blob += bytes(-len(blob) % 4)
    ilt_rva = rva + len(blob); blob += struct.pack('<II', symbol_rva, 0)
    iat_rva = rva + len(blob); blob += struct.pack('<II', symbol_rva, 0)
    struct.pack_into('<IIIII', blob, len(descriptors), ilt_rva, 0, 0, name_rva, iat_rva)
    assert location + len(blob) <= idata['rp'] + idata['rs'] and not any(original[location:location+len(blob)])
    put(location, blob)
    put(opt + 96 + 8, struct.pack('<II', rva, len(descriptors) + 40))
    put(idata['header'] + 8, struct.pack('<I', location + len(blob) - idata['rp']))
    text = next(s for s in sections if s['name'] == b'.text')
    cave = (text['rp'] + text['vs'] + 15) & ~15
    cave_va = base + text['va'] + cave - text['rp']
    # Preserve all machine state. The game string constructor handles both SSO
    # and the 16-byte es-419 code; no allocator is borrowed from the DLL CRT.
    body = bytearray.fromhex('9c6053e80000000058')
    pc = cave_va + 8
    body += b'\x05' + struct.pack('<i', base + iat_rva - pc) + b'\xff\x10\x83\xc4\x04\x61\x9d\xc3'
    assert cave + len(body) <= text['rp'] + text['rs'] and not any(original[cave:cave+len(body)])
    hook = 0x869fe0
    assert original[offset(hook):offset(hook)+6] == bytes.fromhex('891d44689100')
    for address, prefix in [(0x869f01, 3), (0x869f1e, 2)]:
        at = offset(address) + prefix
        assert struct.unpack_from('<I', original, at)[0] == 240
        put(at, struct.pack('<I', 32 * 24))
    put(offset(hook), b'\xe8' + struct.pack('<i', cave_va - hook - 5) + b'\x90')
    put(cave, body)
    put(text['header'] + 8, struct.pack('<I', cave + len(body) - text['rp']))
    reloc_rva, reloc_size = struct.unpack_from('<II', original, opt + 96 + 5 * 8)
    pos = offset(base + reloc_rva); end = pos + reloc_size; removed = 0
    while pos < end:
        page, length = struct.unpack_from('<II', original, pos)
        assert length >= 8 and length % 2 == 0
        for at in range(pos+8, pos+length, 2):
            entry = struct.unpack_from('<H', original, at)[0]
            if (entry >> 12, page + (entry & 4095)) == (3, hook-base+2):
                put(at, struct.pack('<H', entry & 4095)); removed += 1
        pos += length
    assert pos == end and removed == 1 and len(result) == len(original)
    return bytes(result), {'sourceExecutableSha256': EXE_SHA, 'patchedExecutableSha256': sha(result), 'patches': ops, 'iatRVA': hex(iat_rva), 'nativeEntries': 32, 'runtime': 'not-run'}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--qa-batch', action='store_true', help='Temporary native QA command bridge; never package this DLL')
    args = parser.parse_args(); out = args.output.resolve()
    assert out.is_relative_to(ROOT / 'dist') and not out.exists()
    source = out / 'source'; source.mkdir(parents=True)
    for name in ['FTLWindowsMultilingual.cpp','FTLWindowsUTF8Tail.hpp']:
        shutil.copyfile(ROOT / 'native/windows' / name, source / name)
    if args.qa_batch:
        shutil.copyfile(ROOT / 'native/windows/FTLWindowsBatchQA.hpp', source / 'FTLWindowsBatchQA.hpp')
    shutil.copyfile(ROOT/'native/FTLLocaleGrid.hpp',source/'FTLLocaleGrid.hpp')
    config = json.loads((ROOT / 'App/multilingual-native.json').read_bytes())
    codes = ['ru-vnrevival'] + [r['runtimeCode'] for r in config['locales'].values()]
    strings = ',\n'.join(json.dumps(code) for code in codes)
    labels=',\n'.join(json.dumps(r['nativeDisplayName'],ensure_ascii=False) for r in config['locales'].values())
    (source / 'FTLWindowsLocaleCodes.hpp').write_text('static const char *localeCodes[] = {\n' + strings + '\n};\nstatic const char *nativeLabels[] = {\n'+labels+'\n};\n')
    exe = (GAME / '.vnrevival-ftl-ru/original-FTLGame.exe').read_bytes()
    patched, plan = patch_executable(exe)
    (out / 'FTLGame.exe').write_bytes(patched)
    original = (GAME / '.vnrevival-ftl-ru/original-ftl.dat').read_bytes()
    assert sha(original) == ARCHIVE_SHA
    payload = ROOT / 'Sources/FTLTranslationInstaller/Resources/ModPayload'
    manifest = json.loads((payload / 'manifest.json').read_bytes())
    replacements = {}
    for m in manifest['members'] + manifest['additionalMembers']:
        value = (payload / m['file']).read_bytes(); assert sha(value) == m['sha256']
        replacements[m['path']] = value
    metadata = prepare(ROOT, source, config, replacements)
    resource_command = ['i686-w64-mingw32-windres', 'fonts.rc', '-O', 'coff', '-o', 'fonts.o']
    subprocess.run(resource_command, cwd=source, check=True)
    command = ['i686-w64-mingw32-g++', '-std=c++17', '-O2', '-shared', '-static', '-Wl,--kill-at', '-Wl,--enable-stdcall-fixup', str(source / 'FTLWindowsMultilingual.cpp'), str(source / 'fonts.o'), '-o', str(out / 'FTLMultilingual.dll'), '-lusp10', '-lgdi32', '-lshell32']
    if args.qa_batch:
        command.insert(1, '-DFTL_BATCH_QA=1')
    subprocess.run(command, check=True)
    rebuilt = replace_members(original, replacements)
    before, after = pkg_entries(original), pkg_entries(rebuilt)
    assert set(before) == set(after)
    for name in before:
        if name not in replacements: assert before[name]['data'] == after[name]['data']
    (out / 'ftl.dat').write_bytes(rebuilt)
    plan.update(schemaVersion=1, kind='Windows-native-renderer-technical-probe', qaBatch=args.qa_batch, sourceHashes={str(p.relative_to(source)): sha(p.read_bytes()) for p in source.rglob('*') if p.is_file()}, command=command, resourceCommand=resource_command, metadata=metadata, archiveSha256=sha(rebuilt), dllSha256=sha((out / 'FTLMultilingual.dll').read_bytes()), sourceArchiveSha256=ARCHIVE_SHA, gameImagesUnchanged=sum(name.startswith('img/') for name in before), scope='Native technical QA only; batch bridge builds must never be packaged.')
    (out / 'build.json').write_text(json.dumps(plan, indent=2) + '\n')
    print(json.dumps({k:v for k,v in plan.items() if k != 'patches'}, indent=2))

if __name__ == '__main__': main()
