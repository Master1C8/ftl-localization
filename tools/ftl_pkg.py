"""Append independently gated resources while preserving all existing PKG members.

Format/algorithm reference (no SIL implementation copied):
https://github.com/PSP-Archive/System-Interface-Library/blob/master/src/resource/package-pkg.h
The hash is an ASCII-case-insensitive rotate/XOR checksum; indexes sort by it.
"""
import struct
from build_ru_probe import pkg_entries


def path_hash(path):
    value = 0
    for byte in path.encode('utf-8').lower():
        value = (((value >> 5) | (value << 27)) & 0xFFFFFFFF) ^ byte
    return value


def index_records(raw):
    magic, header, size, count, name_size = struct.unpack_from('>4sHHII', raw)
    assert (magic, header, size) == (b'PKG\n', 16, 20)
    names = raw[header + count * size:header + count * size + name_size]
    records = []
    for i in range(count):
        digest, flags, offset, length, plain = struct.unpack_from('>IIIII', raw, header + i * size)
        name_offset = flags & 0xFFFFFF
        name = names[name_offset:names.index(b'\0', name_offset)].decode('utf-8')
        assert digest == path_hash(name), ('Unverified native path hash', name)
        assert flags >> 24 == 0 and length == plain and offset + length <= len(raw)
        records.append((name, digest, flags, offset, length, plain))
    keys = [(r[1], r[0].encode('utf-8').lower()) for r in records]
    assert keys == sorted(keys) and len({k[1] for k in keys}) == count
    return names, records


def append_members(raw, additions):
    names, records = index_records(raw)
    if not additions:
        return raw  # Preserve original bytes, padding and unused historical spans.
    existing = {name.encode('utf-8').lower() for name, *_ in records}
    assert len(additions) == len({p.encode('utf-8').lower() for p in additions})
    assert not existing.intersection(p.encode('utf-8').lower() for p in additions), 'Existing resources are never replaced here'
    additions = sorted(additions.items())
    name_offsets = {}
    for path, data in additions:
        assert path and '\0' not in path and isinstance(data, bytes)
        name_offsets[path] = len(names)
        names += path.encode('utf-8') + b'\0'
    assert len(names) < 1 << 24
    count = len(records) + len(additions)
    prefix_size = (16 + 20 * count + len(names) + 3) & ~3
    output = bytearray(prefix_size)
    output.extend(raw)  # Old payload including every original span remains byte-exact.
    rebuilt = [(name, digest, flags, prefix_size + offset, length, plain)
               for name, digest, flags, offset, length, plain in records]
    for path, data in additions:
        output.extend(b'\0' * (-len(output) % 4))
        offset = len(output)
        output.extend(data)
        rebuilt.append((path, path_hash(path), name_offsets[path], offset, len(data), len(data)))
    assert len(output) < 1 << 32
    rebuilt.sort(key=lambda r: (r[1], r[0].encode('utf-8').lower()))
    struct.pack_into('>4sHHII', output, 0, b'PKG\n', 16, 20, count, len(names))
    for i, (_, digest, flags, offset, length, plain) in enumerate(rebuilt):
        struct.pack_into('>IIIII', output, 16 + i * 20, digest, flags, offset, length, plain)
    names_start = 16 + 20 * count
    output[names_start:names_start + len(names)] = names
    result = bytes(output)
    index_records(result)
    before, after = pkg_entries(raw), pkg_entries(result)
    assert set(after) == set(before) | {p for p, _ in additions}
    for path, entry in before.items():
        assert after[path]['data'] == entry['data'], path
    for path, data in additions:
        assert after[path]['data'] == data, path
    return result
