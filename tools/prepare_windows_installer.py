#!/usr/bin/env python3
"""Bind existing Russian assets to the supported Windows FTL; never install.

The Windows game has an additional platform-only archive member. All sixteen
source XML files are required to match the shared source byte for byte.
"""
import hashlib
import json
from pathlib import Path
import struct
import sys

import localize_text as text

ROOT = Path(__file__).resolve().parents[1]
GAME = Path('/Users/antonkrutov/Library/Application Support/CrossOver/Bottles/Steam/drive_c/Program Files (x86)/Steam/steamapps/common/FTL Faster Than Light')
ARCHIVE_SHA = 'd7c4744f91f96303c0342b30c2dcb63843050e0f489426200c683d02fb8abc7d'
EXE_SHA = '216ab7ec04af5c9c5d09c9c449d409a4cf0501e6c09c8cf252f650d5674d634c'
OUT = ROOT / 'Windows/Resources/ModPayload'
sha = lambda b: hashlib.sha256(b).hexdigest()

def index(data):
    magic, head, size, count, names_size = struct.unpack_from('>4sHHII', data)
    assert (magic, head, size) == (b'PKG\n', 16, 20)
    names = data[16 + count * 20:16 + count * 20 + names_size]
    result = {}
    for i in range(count):
        _, flags, start, length, plain = struct.unpack_from('>IIIII', data, 16 + 20 * i)
        pos = flags & 0xffffff
        name = names[pos:names.index(b'\0', pos)].decode()
        assert name not in result and flags >> 24 == 0 and length == plain
        assert start >= 16 + count * 20 + names_size and start + length <= len(data)
        result[name] = (i, start, length)
    return result

def native_patch(original):
    assert sha(original) == EXE_SHA
    pe = struct.unpack_from('<I', original, 60)[0]
    assert original[pe:pe+4] == b'PE\0\0'
    machine, count, _, _, _, optional_size, _ = struct.unpack_from('<HHIIIHH', original, pe+4)
    optional = pe + 24
    assert machine == 0x14c and struct.unpack_from('<H', original, optional)[0] == 0x10b
    base = struct.unpack_from('<I', original, optional + 28)[0]
    sections = []
    for i in range(count):
        p = optional + optional_size + i * 40
        name, vs, va, rs, rp, _, _, _, _, flags = struct.unpack_from('<8sIIIIIIHHI', original, p)
        sections.append(dict(header=p, name=name.rstrip(b'\0'), vs=vs, va=va, rs=rs, rp=rp, flags=flags))
    def offset(va):
        for s in sections:
            if base+s['va'] <= va < base+s['va']+s['rs']:
                return s['rp']+va-base-s['va']
        raise AssertionError(hex(va))
    section = next(s for s in sections if s['name'] == b'.text')
    cave = (section['rp'] + section['vs'] + 15) & ~15
    cave_va = base + section['va'] + cave - section['rp']
    global_end = 0x916844
    # GCC's Windows string is pointer/length/16-byte SSO, 24 bytes total.
    # No absolute addresses in the thunk: it remains valid with PE ASLR.
    body = bytearray(b'\x9c\x50\x53\x8d\x43\x08\x89\x03')
    code = b'ru-vnrevival'
    assert len(code) <= 15
    body += b'\xc7\x43\x04' + struct.pack('<I', len(code))
    literal = (code + b'\0').ljust(16, b'\0')
    for n in range(4):
        body += b'\xc7\x43' + bytes([8+4*n]) + literal[4*n:4*n+4]
    body += b'\x83\xc3\x18\xe8\0\0\0\0'
    popped_pc = cave_va + len(body)
    body += b'\x58\x05' + struct.pack('<i', global_end - popped_pc)
    body += b'\x89\x18\x5b\x58\x9d\xc3'
    assert cave+len(body) <= section['rp']+section['rs']
    assert not any(original[cave:cave+len(body)])
    hook = 0x869fe0
    assert original[offset(hook):offset(hook)+6] == bytes.fromhex('891d44689100')
    ops = [
        (offset(0x869f01)+3, struct.pack('<I',240), struct.pack('<I',264)),
        (offset(0x869f1e)+2, struct.pack('<I',240), struct.pack('<I',264)),
        (offset(hook), bytes.fromhex('891d44689100'), b'\xe8'+struct.pack('<i',cave_va-hook-5)+b'\x90'),
        (cave, bytes(len(body)), bytes(body)),
        (section['header']+8, struct.pack('<I',section['vs']), struct.pack('<I',cave+len(body)-section['rp'])),
    ]
    # The original absolute MOV had a HIGHLOW relocation at operand +2.
    # Leaving it would relocate the new relative CALL and corrupt its target.
    reloc_rva, reloc_size = struct.unpack_from('<II',original,optional+96+5*8)
    pos = offset(base+reloc_rva); end = pos+reloc_size; removed=[]
    while pos < end:
        page, length = struct.unpack_from('<II',original,pos)
        assert length >= 8 and length % 2 == 0
        for at in range(pos+8,pos+length,2):
            entry = struct.unpack_from('<H',original,at)[0]
            if (entry>>12, page+(entry&4095)) == (3,hook-base+2):
                ops.append((at,struct.pack('<H',entry),struct.pack('<H',entry&4095)))
                removed.append(hex(page+(entry&4095)))
        pos += length
    assert pos == end and len(removed) == 1
    result=bytearray(original)
    for start,before,after in ops:
        assert len(before)==len(after) and original[start:start+len(before)]==before
        result[start:start+len(before)] = after
    plan=dict(schemaVersion=1,platform='Windows-x86',gameVersion='1.6.14',runtimeCode='ru-vnrevival',
              sourceExecutableSha256=EXE_SHA,patchedExecutableSha256=sha(result),
              patches=[dict(offset=p,beforeHex=b.hex(),afterHex=a.hex()) for p,b,a in ops],
              nativeEntriesBefore=['','de','es','fr','it','pl','pt','ru','ja','zh-Hans'],
              nativeEntriesAfter=['','de','es','fr','it','pl','pt','ru','ja','zh-Hans','ru-vnrevival'],
              cave=dict(offset=cave,va=hex(cave_va),bytes=len(body)),removedAbsoluteRelocations=removed,
              registerContract='Preserve registers and flags; 24-byte GCC SSO string; PIC thunk; append one initialized slot before publishing vector end.',
              runtime='not-run; separate actual game check required')
    return bytes(result),ops,plan

def prepare():
    rows, _, targets, batches = text.load()
    binding = text.export_binding(rows,targets,batches)
    text.verify_exports(text.OUT/'generated',binding)
    archive_path = GAME/'ftl.dat'; exe_path=GAME/'FTLGame.exe'
    backup=GAME/'.vnrevival-ftl-ru'
    if sha(archive_path.read_bytes()) != ARCHIVE_SHA:
        archive_path=backup/'original-ftl.dat'
    if sha(exe_path.read_bytes()) != EXE_SHA:
        exe_path=backup/'original-FTLGame.exe'
    original=archive_path.read_bytes(); exe=exe_path.read_bytes()
    assert sha(original)==ARCHIVE_SHA and sha(exe)==EXE_SHA
    members=index(original);assert len(members)==3219
    parity=[]
    for name in sorted({r['file'] for r in rows if r['file'].startswith('data/')}):
        _,start,length=members[name];value=original[start:start+length]
        assert value==(ROOT/'resource-inspection/source-data'/name).read_bytes(),name
        parity.append(dict(path=name,sha256=sha(value),bytes=length,byteIdenticalToSharedSource=True))
    mac=ROOT/'Sources/FTLTranslationInstaller/Resources/ModPayload'
    prior=json.loads((mac/'manifest.json').read_text())
    assert prior['authoredSnapshot']==binding
    replacements={}
    for m in prior['members']:
        value=(mac/m['file']).read_bytes();assert sha(value)==m['sha256']
        if m['path'].startswith('fonts/'):
            _,font_start,font_size=members[m['path']]
            assert original[font_start:font_start+font_size] == (ROOT/'resource-inspection/source-data'/m['path']).read_bytes()
        replacements[m['path']]=(m['file'],value)
    rebuilt=bytearray(original);manifest_members=[]
    for name,(i,start,length) in members.items():
        if name not in replacements:continue
        filename,value=replacements[name]
        rebuilt.extend(bytes(-len(rebuilt)%4));at=len(rebuilt);rebuilt.extend(value)
        struct.pack_into('>III',rebuilt,16+i*20+8,at,len(value),len(value))
        manifest_members.append(dict(path=name,file=filename,index=i,bytes=len(value),
            originalSha256=sha(original[start:start+length]),sha256=sha(value)))
    actual=index(rebuilt)
    assert list(actual)==list(members)
    official=0
    for name,(_,start,length) in members.items():
        _,after,size=actual[name]
        assert rebuilt[after:after+size]==replacements.get(name,('',original[start:start+length]))[1]
        if name.startswith('data/text-') and name.endswith('.xml'):
            assert name not in replacements
            official+=1
    assert official==9 and len(manifest_members)==10+len(prior.get('fontPunctuation',{}).get('fonts',[]))
    patched,ops,plan=native_patch(exe)
    binary=bytearray(b'FTLVNW2\0')
    binary+=struct.pack('<8I',2,len(manifest_members),len(ops),len(members),len(original),len(exe),len(rebuilt),len(patched))
    for digest in [ARCHIVE_SHA,EXE_SHA,sha(rebuilt),sha(patched)]:binary+=bytes.fromhex(digest)
    for m in manifest_members:
        path=m['path'].encode();filename=m['file'].encode()
        binary+=struct.pack('<4I',m['index'],m['bytes'],len(path),len(filename))
        binary+=bytes.fromhex(m['originalSha256'])+bytes.fromhex(m['sha256'])+path+filename
    for offset,before,after in ops:
        binary+=struct.pack('<2I',offset,len(before))+before+after
    OUT.mkdir(parents=True,exist_ok=True)
    for _,(filename,value) in replacements.items():(OUT/filename).write_bytes(value)
    (OUT/'manifest.bin').write_bytes(binary)
    manifest=dict(schemaVersion=2,uniqueID='VNRevival.FTL.Russian.Windows',gameVersion='1.6.14',steamBuildID='4710954',
        runtimeCode='ru-vnrevival',nativeDisplayName='русский VN',sourceArchiveSha256=ARCHIVE_SHA,
        sourceExecutableSha256=EXE_SHA,expectedInstalledArchiveSha256=sha(rebuilt),expectedInstalledExecutableSha256=sha(patched),
        manifestBinarySha256=sha(binary),members=manifest_members,sourceParity=parity,archiveMembersReadBack=len(actual),
        officialOverlaysByteIdentical=official,translatedArchiveUnits=5493,macOSStartupUnitsExcluded=3,
        authoredSnapshot=binding,executablePatch=plan,fontPunctuation=prior.get('fontPunctuation'),
        knownLocalizationFindings='See current App/install-verification.json and localization/ru/audit/current.json; full visual acceptance remains separate')
    (OUT/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n')
    win=ROOT/'Windows'
    (win/'payload-identity.h').write_text('/* Generated by tools/prepare_windows_installer.py. */\nstatic const unsigned char expected_manifest_sha[32] = {'+','.join('0x'+sha(binary)[i:i+2] for i in range(0,64,2))+'};\n')
    (win/'native-locale-patch.json').write_text(json.dumps(plan,ensure_ascii=False,indent=2)+'\n')
    receipt={k:v for k,v in manifest.items() if k not in {'authoredSnapshot','executablePatch'}}
    receipt['payloadBytes']=sum(m['bytes'] for m in manifest_members)+len(binary)
    (win/'payload-receipt.json').write_text(json.dumps(receipt,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps({k:receipt[k] for k in ['gameVersion','translatedArchiveUnits','archiveMembersReadBack','officialOverlaysByteIdentical','payloadBytes','expectedInstalledArchiveSha256','expectedInstalledExecutableSha256']}))

if __name__=='__main__':prepare()
