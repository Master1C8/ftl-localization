#!/usr/bin/env python3
"""Add missing Russian punctuation to pinned native FTL bitmap fonts.

No wording or existing glyph is changed. New glyphs reuse each font's own
strokes; atlas dimensions and original UVs stay fixed. Outputs are local
resources, not a claim of permission to distribute original game fonts.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct

ROOT = Path(__file__).resolve().parents[1]
POLICY = ROOT / 'App/font-patch-policy.json'
SOURCE = ROOT / 'resource-inspection/source-data/fonts'
sha = lambda b: hashlib.sha256(b).hexdigest()


class Font:
    def __init__(self, raw):
        self.raw = raw
        assert raw[:5] == b'FONT\x01'
        start, count, size = struct.unpack_from('>IHH', raw, 8)
        self.tex_offset, tex_size = struct.unpack_from('>II', raw, 16)
        assert start == 24 and size == 16 and self.tex_offset + tex_size == len(raw)
        self.records = {}
        self.record_list = []
        for i in range(count):
            record = raw[start + i * size:start + (i + 1) * size]
            cp = struct.unpack_from('>I', record)[0]
            self.record_list.append(record)
            self.records.setdefault(cp, record)
        self.padding = raw[start + count * size:self.tex_offset]
        assert not any(self.padding)
        self.tex_header = raw[self.tex_offset:self.tex_offset + 32]
        assert self.tex_header[:8] == b'TEX\n\x02\x40\0\0'
        self.width, self.height = struct.unpack_from('>HH', self.tex_header, 8)
        assert struct.unpack_from('>II', self.tex_header, 16) == (32, self.width * self.height)
        self.pixels = bytearray(raw[self.tex_offset + 32:])
        assert len(self.pixels) == self.width * self.height
        self.original_records = list(self.record_list)
        self.ordered = all(self.record_list[i][:4] <= self.record_list[i + 1][:4]
                           for i in range(len(self.record_list) - 1))
        self.original_pixels = bytes(self.pixels)
        self.occupied = bytearray(bool(p) for p in self.pixels)
        for rec in self.record_list:
            x, y = struct.unpack_from('>HH', rec, 4)
            w, h = rec[8:10]
            assert x + w <= self.width and y + h <= self.height
            if w and h:
                self.mark(x - 1, y - 1, w + 2, h + 2)

    def mark(self, x, y, width, height):
        for yy in range(max(0, y), min(self.height, y + height)):
            for xx in range(max(0, x), min(self.width, x + width)):
                self.occupied[yy * self.width + xx] = 1

    def bitmap_record(self, rec):
        x, y = struct.unpack_from('>HH', rec, 4)
        width, height = rec[8:10]
        result = [list(self.pixels[(y + dy) * self.width + x:(y + dy) * self.width + x + width])
                  for dy in range(height)]
        return result

    def bitmap(self, cp):
        result = self.bitmap_record(self.records[cp])
        assert result and result[0] and any(any(row) for row in result), hex(cp)
        return result

    def space(self, width, height):
        # Integral occupancy map: find a genuinely free rectangle with a 1px
        # border, including non-glyph source pixels that must not be touched.
        pitch = self.width + 1
        integral = [0] * (pitch * (self.height + 1))
        for y in range(self.height):
            running = 0
            for x in range(self.width):
                running += self.occupied[y * self.width + x]
                integral[(y + 1) * pitch + x + 1] = integral[y * pitch + x + 1] + running
        rw, rh = width + 2, height + 2
        for y in range(self.height - rh + 1):
            for x in range(self.width - rw + 1):
                total = (integral[(y + rh) * pitch + x + rw] - integral[y * pitch + x + rw]
                         - integral[(y + rh) * pitch + x] + integral[y * pitch + x])
                if total == 0:
                    self.mark(x, y, rw, rh)
                    return x + 1, y + 1
        raise AssertionError('No free native atlas rectangle; do not resize or overwrite old glyphs')

    def add(self, cp, prototype, bitmap, baseline=None):
        assert cp not in self.records
        width, height = len(bitmap[0]), len(bitmap)
        assert 0 < width < 256 and 0 < height < 256 and all(len(row) == width for row in bitmap)
        x, y = self.space(width, height)
        rec = bytearray(self.records[prototype])
        struct.pack_into('>IHH', rec, 0, cp, x, y)
        rec[8:10] = bytes((width, height))
        if baseline is not None:
            struct.pack_into('b', rec, 10, baseline)
        for dy, row in enumerate(bitmap):
            at = (y + dy) * self.width + x
            assert not any(self.pixels[at:at + width])
            self.pixels[at:at + width] = bytes(row)
        self.records[cp] = bytes(rec)
        if self.ordered:
            at = next((i for i, old in enumerate(self.record_list)
                       if struct.unpack_from('>I', old)[0] > cp), len(self.record_list))
            self.record_list.insert(at, bytes(rec))
        else:
            self.record_list.append(bytes(rec))

    def emit(self):
        header = bytearray(self.raw[:24])
        # Originals are not sorted, and HL1 contains two U+201E entries.
        # Preserve old relative order/multiplicity; keep ordered fonts ordered.
        table = b''.join(self.record_list)
        padding = bytes(-(len(header) + len(table)) % 64)
        struct.pack_into('>H', header, 12, len(self.record_list))
        struct.pack_into('>I', header, 16, len(header) + len(table) + len(padding))
        return bytes(header) + table + padding + self.tex_header + bytes(self.pixels)


def stretch(bitmap, width):
    # Extend the middle of the original hyphen; keep both antialiased ends.
    assert width >= len(bitmap[0])
    return [[row[0]] + [row[len(row) // 2]] * (width - 2) + [row[-1]] for row in bitmap]


def shrink(bitmap, width, height):
    # Max pooling retains thin native bitmap strokes in the superscript o.
    h, w = len(bitmap), len(bitmap[0])
    return [[max(bitmap[sy][sx] for sy in range(y * h // height, max(y * h // height + 1, (y + 1) * h // height))
                 for sx in range(x * w // width, max(x * w // width + 1, (x + 1) * w // width)))
             for x in range(width)] for y in range(height)]


def add_missing(font, required):
    added = []
    for cp in required:
        if cp in font.records:
            continue
        if cp in (0x2013, 0x2014):
            hyphen = font.bitmap(ord('-'))
            em_width = max(len(hyphen[0]) * 3, font.records[ord('M')][8])
            width = em_width if cp == 0x2014 else max(len(hyphen[0]) + 1, (em_width + 1) // 2)
            font.add(cp, ord('-'), stretch(hyphen, width))
        elif cp == 0x2026:
            dot = font.bitmap(ord('.'))
            gap = [0] * max(1, len(dot[0]) // 2)
            font.add(cp, ord('.'), [row + gap + row + gap + row for row in dot])
        elif cp == 0x00D7:
            font.add(cp, ord('x'), font.bitmap(ord('x')))
        elif cp == 0x201C:
            # Reuse the font's upper quote shape rather than choosing between
            # the ambiguous duplicate lower-quote entries in the source HL1.
            font.add(cp, ord('"'), font.bitmap(ord('"')))
        elif cp == 0x2116:
            n, o = font.bitmap(ord('N')), font.bitmap(ord('o'))
            small = shrink(o, max(2, (len(o[0]) + 1) // 2), max(2, (len(o) + 1) // 2))
            width, height = len(n[0]) + 1 + len(small[0]), len(n)
            bitmap = [[0] * width for _ in range(height)]
            for y, row in enumerate(n):
                bitmap[y][:len(row)] = row
            for y, row in enumerate(small):
                bitmap[y][len(n[0]) + 1:] = row
            assert len(small) + 1 < height
            bitmap[len(small) + 1][len(n[0]) + 1:] = [max(map(max, n))] * len(small[0])
            font.add(cp, ord('N'), bitmap)
        else:
            raise AssertionError('No reviewed punctuation recipe: ' + hex(cp))
        added.append(cp)
    return added


def verify_preservation(original, patched, required):
    before, after = Font(original), Font(patched)
    assert (before.width, before.height, before.tex_header) == (after.width, after.height, after.tex_header)
    existing = [rec for rec in after.record_list if struct.unpack_from('>I', rec)[0] in before.records]
    assert existing == before.record_list
    for rec in before.record_list:
        assert before.bitmap_record(rec) == after.bitmap_record(rec)
    assert all(not old or old == new for old, new in zip(before.pixels, after.pixels))
    assert all(cp in after.records and any(map(any, after.bitmap(cp))) for cp in required)
    return after


def replacements():
    policy = json.loads(POLICY.read_bytes())
    result, evidence = {}, []
    for name, expected in policy['fonts'].items():
        original = (SOURCE / name).read_bytes()
        assert sha(original) == expected, 'Pinned original font changed: ' + name
        font = Font(original)
        assert font.emit() == original, 'No-op font round trip changed source: ' + name
        added = add_missing(font, policy['requiredCodepoints'])
        patched = font.emit()
        verify_preservation(original, patched, policy['requiredCodepoints'])
        assert not add_missing(font, policy['requiredCodepoints']) and font.emit() == patched
        result['fonts/' + name] = patched
        evidence.append(dict(path='fonts/' + name, sourceSha256=sha(original), patchedSha256=sha(patched),
                             addedCodepoints=[f'U+{cp:04X}' for cp in added], originalGlyphs=len(font.original_records),
                             finalGlyphs=len(font.record_list), atlas=[font.width, font.height], preservedExistingGlyphs=True))
    return result, evidence


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report', type=Path)
    args = parser.parse_args()
    data, evidence = replacements()
    report = dict(fonts=evidence, count=len(data), addedGlyphs=sum(len(e['addedCodepoints']) for e in evidence),
                  policySha256=sha(POLICY.read_bytes()), runtime='not established by static checks')
    if args.report:
        args.report.write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
