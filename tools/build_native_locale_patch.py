#!/usr/bin/env python3
"""Prepare a bounded macOS x86_64 FTL language-list extension; never install.

Preserve all ten built-in entries, including the official ru slot. The one new
short libc++ string is constructed in verified zero header padding in __TEXT.
Only the exact original executable is accepted. A real native restart is still
required to establish game behavior; the standalone harness tests the ABI only.
"""
import hashlib
import json
from pathlib import Path
import struct
import subprocess

ROOT = Path(__file__).resolve().parents[1]
GAME = Path('/Users/antonkrutov/Library/Application Support/Steam/steamapps/common/FTL Faster Than Light/FTL.app')
SOURCE_SHA = '3bf3ea9dedc7a22b3ca3661cd7a6a2e4e218f5cadc96d23991517393f33b3003'
CODE = 'ru-vnrevival'
sha = lambda b: hashlib.sha256(b).hexdigest()


def thunk(address, end_pointer, code=CODE):
    assert 0 < len(code.encode('ascii')) <= 22
    out = bytearray()
    def rip(prefix, target, tail=b''):
        disp = target - (address + len(out) + len(prefix) + 4 + len(tail))
        out.extend(prefix + struct.pack('<i', disp) + tail)
    # Reproduce the displaced final increment after construction of built-in #10.
    rip(b'\x48\x83\x05', end_pointer, b'\x18')
    out.extend(b'\x9c\x50\x51')  # preserve resulting flags, rax, rcx
    rip(b'\x48\x8b\x05', end_pointer)
    value = bytes([len(code) * 2]) + code.encode('ascii')
    value = value.ljust(24, b'\0')
    for offset in [0, 8, 16]:
        out.extend(b'\x48\xb9' + value[offset:offset + 8])  # movabs rcx, immediate
        out.extend(b'\x48\x89\x08' if offset == 0 else b'\x48\x89\x48' + bytes([offset]))
    rip(b'\x48\x83\x05', end_pointer, b'\x18')
    out.extend(b'\x59\x58\x9d\xc3')
    return bytes(out)


def prepare():
    original = (GAME / 'Contents/MacOS/FTL').read_bytes()
    if sha(original) != SOURCE_SHA:
        backup = GAME.parent / '.vnrevival-ftl-ru'
        receipt = json.loads((backup / 'receipt.json').read_text())
        assert receipt['uniqueID'] == 'VNRevival.FTL.Russian' and receipt['installedExecutableSha256'] == sha(original)
        original = (backup / f'original-executable-{SOURCE_SHA}.bin').read_bytes()
    assert sha(original) == SOURCE_SHA, 'Unsupported or already modified game executable'
    magic, cpu, _, _, commands, size, _, _ = struct.unpack_from('<IiiIIIII', original)
    assert magic == 0xfeedfacf and cpu == 0x1000007
    pos, sections, executable_header = 32, [], False
    for _ in range(commands):
        kind, length = struct.unpack_from('<II', original, pos)
        if kind == 0x19:
            name, va, _, offset, _, _, protection, count, _ = struct.unpack_from('<16sQQQQiiII', original, pos + 8)
            if name.rstrip(b'\0') == b'__TEXT':
                assert offset == 0 and protection & 4
                executable_header = True
            for i in range(count):
                sections.append(struct.unpack_from('<16s16sQQIIIIIIII', original, pos + 72 + i * 80))
        pos += length
    assert pos == size + 32 and executable_header
    first = min(section[4] for section in sections if section[4])
    cave = (pos + 64 + 15) // 16 * 16
    base = 0x100000000
    call = 0x1001008c4
    end = 0x10034b7a8
    body = thunk(base + cave, end)
    assert cave + len(body) <= first and not any(original[pos:first])
    expected = b'\x48\x83\x05' + struct.pack('<i', end - (call + 8)) + b'\x18'
    assert original[call - base:call - base + 8] == expected
    operations = [
        (0x10010079e - base, bytes.fromhex('bff0000000'), bytes.fromhex('bf08010000')),
        (0x1001007b6 - base, bytes.fromhex('488d88f0000000'), bytes.fromhex('488d8808010000')),
        (call - base, expected, b'\xe8' + struct.pack('<i', base + cave - (call + 5)) + b'\x90' * 3),
        (cave, b'\0' * len(body), body),
    ]
    output = bytearray(original)
    patches = []
    for offset, before, after in operations:
        assert len(before) == len(after) and original[offset:offset + len(before)] == before
        output[offset:offset + len(before)] = after
        patches.append({'offset': offset, 'beforeHex': before.hex(), 'afterHex': after.hex()})
    evidence = ROOT / 'dist/validation/ru-installer/native-locale'
    evidence.mkdir(parents=True, exist_ok=True)
    staging = evidence / 'signed-staging'
    staging.mkdir(exist_ok=True)
    executable = staging / 'FTL'
    executable.write_bytes(output)
    executable.chmod(0o755)
    subprocess.run(['codesign', '--force', '--sign', '-', '--identifier', 'com.example.FTL', str(executable)], check=True)
    subprocess.run(['codesign', '--verify', '--strict', str(executable)], check=True)
    signed = executable.read_bytes()
    # Ship the small signed delta, not the original game executable. Merge
    # neighboring signature-byte changes into bounded, exact-before edits.
    spans = []
    for index, (before, after) in enumerate(zip(original, signed)):
        if before == after:
            continue
        if spans and index - spans[-1][1] <= 32:
            spans[-1][1] = index + 1
        else:
            spans.append([index, index + 1])
    if len(original) != len(signed):
        end = min(len(original), len(signed))
        if spans and end - spans[-1][1] <= 32:
            spans[-1][1] = len(original)
        else:
            spans.append([end, len(original)])
    signed_patches = []
    for index, (start, end) in enumerate(spans):
        target_end = len(signed) if index == len(spans) - 1 and end == len(original) else end
        signed_patches.append({'offset': start, 'beforeHex': original[start:end].hex(), 'afterHex': signed[start:target_end].hex()})
    check = bytearray(original)
    for edit in reversed(signed_patches):
        start = edit['offset']; before = bytes.fromhex(edit['beforeHex'])
        assert check[start:start + len(before)] == before
        check[start:start + len(before)] = bytes.fromhex(edit['afterHex'])
    assert check == signed
    directory = ROOT / 'App'
    plan = {'schemaVersion': 1, 'uniqueID': 'VNRevival.FTL.NativeLocale', 'platform': 'macOS-x86_64',
            'sourceExecutableSha256': SOURCE_SHA, 'unsignedPatchedExecutableSha256': sha(output),
            'runtimeCode': CODE, 'nativeLanguageName': 'русский VN', 'nativeRegisterPatches': patches,
            'patchedExecutableSha256': sha(signed), 'patches': signed_patches,
            'nativeEntriesBefore': ['', 'de', 'es', 'fr', 'it', 'pl', 'pt', 'ru', 'ja', 'zh-Hans'],
            'nativeEntriesAfter': ['', 'de', 'es', 'fr', 'it', 'pl', 'pt', 'ru', 'ja', 'zh-Hans', CODE],
            'headerPadding': {'start': pos, 'firstSection': first, 'thunkOffset': cave, 'bytes': len(body)},
            'registerContract': 'Preserve all general registers and flags from the displaced increment; no calls or unwinding inside the thunk',
            'scope': 'Increase existing vector allocation/capacity by one string; append one distinct native locale; keep official IDs and entries',
            'runtime': 'not-run', 'codesign': 'Real staged Mach-O ad-hoc signature verified; exact signed delta shipped, original executable not bundled'}
    (directory / 'native-locale-patch.json').write_text(json.dumps(plan, ensure_ascii=False, indent=2) + '\n')
    (evidence / 'abi-thunk.bin').write_bytes(thunk(0, 4096))
    print(json.dumps({'patches': len(patches), 'thunkBytes': len(body), 'builtInEntriesPreserved': 10,
                      'addedRuntimeCode': CODE, 'unsignedPatchedExecutableSha256': sha(output)}, indent=2))


if __name__ == '__main__':
    prepare()
