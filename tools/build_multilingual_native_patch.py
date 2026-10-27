#!/usr/bin/env python3
"""Prepare a signed native locale-list/dylib delta; never install it."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import subprocess

ROOT = Path(__file__).resolve().parents[1]
GAME = Path('/Users/antonkrutov/Library/Application Support/Steam/steamapps/common/FTL Faster Than Light/FTL.app')
SOURCE = '3bf3ea9dedc7a22b3ca3661cd7a6a2e4e218f5cadc96d23991517393f33b3003'
SHA = lambda data: hashlib.sha256(data).hexdigest()


def append_thunk(address, end_pointer, codes):
    assert codes and len(codes) == len(set(codes))
    out = bytearray()
    def rip(prefix, target, tail=b''):
        displacement = target - (address + len(out) + len(prefix) + 4 + len(tail))
        out.extend(prefix + struct.pack('<i', displacement) + tail)
    rip(b'\x48\x83\x05', end_pointer, b'\x18')
    out.extend(b'\x9c\x50\x51')
    for code in codes:
        encoded = code.encode('ascii')
        assert 0 < len(encoded) <= 22
        rip(b'\x48\x8b\x05', end_pointer)
        value = (bytes([len(encoded) * 2]) + encoded).ljust(24, b'\0')
        for offset in [0, 8, 16]:
            out.extend(b'\x48\xb9' + value[offset:offset + 8])
            out.extend(b'\x48\x89\x08' if offset == 0 else b'\x48\x89\x48' + bytes([offset]))
        rip(b'\x48\x83\x05', end_pointer, b'\x18')
    out.extend(b'\x59\x58\x9d\xc3')
    return bytes(out)


def prepare(locales, destination):
    assert not destination.exists(), 'Keep the previous native artifact immutable'
    configuration = json.loads((ROOT / 'App/multilingual-native.json').read_bytes())
    assert locales and len(locales) == len(set(locales)) and set(locales) <= set(configuration['locales'])
    codes = ['ru-vnrevival'] + [configuration['locales'][code]['runtimeCode'] for code in locales]
    original_path = GAME.parent / '.vnrevival-ftl-ru' / ('original-executable-' + SOURCE + '.bin')
    original = original_path.read_bytes()
    assert SHA(original) == SOURCE
    magic, cpu, _, _, count, size, _, _ = struct.unpack_from('<IiiIIIII', original)
    assert magic == 0xfeedfacf and cpu == 0x1000007
    pos, sections = 32, []
    for _ in range(count):
        kind, length = struct.unpack_from('<II', original, pos)
        if kind == 0x19:
            segment = struct.unpack_from('<16sQQQQiiII', original, pos + 8)
            for i in range(segment[-2]):
                sections.append(struct.unpack_from('<16s16sQQIIIIIIII', original, pos + 72 + i * 80))
        pos += length
    assert pos == size + 32
    first_section = min(section[4] for section in sections if section[4])
    assert not any(original[pos:first_section])
    library = b'@executable_path/../Resources/VNRevival/FTLMultilingual.dylib\0'
    command_size = (24 + len(library) + 7) // 8 * 8
    command = struct.pack('<IIIIII', 0xc, command_size, 24, 0, 0x10000, 0x10000)
    command = (command + library).ljust(command_size, b'\0')
    cave = (pos + command_size + 64 + 15) // 16 * 16
    base, call, end = 0x100000000, 0x1001008c4, 0x10034b7a8
    body = append_thunk(base + cave, end, codes)
    assert cave + len(body) <= first_section, 'Locale thunk exceeds verified header padding'
    capacity = (10 + len(codes)) * 24
    expected = b'\x48\x83\x05' + struct.pack('<i', end - (call + 8)) + b'\x18'
    operations = [
        (0x10010079e - base, bytes.fromhex('bff0000000'), b'\xbf' + struct.pack('<I', capacity)),
        (0x1001007b6 - base, bytes.fromhex('488d88f0000000'), b'\x48\x8d\x88' + struct.pack('<I', capacity)),
        (call - base, expected, b'\xe8' + struct.pack('<i', base + cave - (call + 5)) + b'\x90' * 3),
        (cave, b'\0' * len(body), body),
        (16, struct.pack('<I', count), struct.pack('<I', count + 1)),
        (20, struct.pack('<I', size), struct.pack('<I', size + command_size)),
        (pos, b'\0' * command_size, command),
    ]
    output = bytearray(original)
    for offset, before, after in operations:
        assert len(before) == len(after) and original[offset:offset + len(before)] == before
        output[offset:offset + len(before)] = after
    destination.mkdir(parents=True)
    executable = destination / 'FTL'
    executable.write_bytes(output)
    executable.chmod(0o755)
    subprocess.run(['codesign', '--force', '--sign', '-', '--identifier', 'com.example.FTL', str(executable)], check=True)
    subprocess.run(['codesign', '--verify', '--strict', str(executable)], check=True)
    signed = executable.read_bytes()
    spans = []
    for index, (before, after) in enumerate(zip(original, signed)):
        if before != after:
            if spans and index - spans[-1][1] <= 32:
                spans[-1][1] = index + 1
            else:
                spans.append([index, index + 1])
    if len(original) != len(signed):
        start = min(len(original), len(signed))
        if spans and start - spans[-1][1] <= 32:
            spans[-1][1] = len(original)
        else:
            spans.append([start, len(original)])
    patches = []
    for i, (start, stop) in enumerate(spans):
        target_stop = len(signed) if i == len(spans) - 1 and stop == len(original) else stop
        patches.append({'offset': start, 'beforeHex': original[start:stop].hex(), 'afterHex': signed[start:target_stop].hex()})
    reconstructed = bytearray(original)
    for patch in reversed(patches):
        at = patch['offset']; before = bytes.fromhex(patch['beforeHex'])
        assert reconstructed[at:at + len(before)] == before
        reconstructed[at:at + len(before)] = bytes.fromhex(patch['afterHex'])
    assert reconstructed == signed
    manifest = {'schemaVersion': 1, 'kind': 'signed-native-multilingual-delta',
                'platform': 'macOS-x86_64', 'sourceExecutableSha256': SOURCE,
                'patchedExecutableSha256': SHA(signed), 'locales': locales,
                'nativeEntriesBefore': configuration['officialRuntimeCodes'],
                'nativeEntriesAfter': configuration['officialRuntimeCodes'] + codes,
                'dylib': library.rstrip(b'\0').decode(), 'patches': patches,
                'headerPadding': {'start': pos, 'loadCommandBytes': command_size, 'thunkOffset': cave,
                                  'thunkBytes': len(body), 'firstSection': first_section},
                'nativeRuntime': 'not-run', 'installed': False,
                'boundary': 'All ten official entries retained in order; Russian VN and explicitly selected new entries appended. Signed byte delta read back; runtime/picker not established by compilation.'}
    (destination / 'native-patch.json').write_text(json.dumps(manifest, indent=2) + '\n')
    (destination / 'abi-thunk.bin').write_bytes(append_thunk(0, 4096, codes))
    print(json.dumps({'locales': locales, 'nativeEntries': len(manifest['nativeEntriesAfter']),
                      'thunkBytes': len(body), 'signedExecutableSha256': SHA(signed), 'installed': False}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--locales', nargs='+', required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    destination = args.output.resolve()
    assert destination.is_relative_to(ROOT / 'dist')
    prepare(args.locales, destination)
