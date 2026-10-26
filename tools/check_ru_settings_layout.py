#!/usr/bin/env python3
"""Check every assembled settings value using the shipped bitmap-font metrics.

Native FTL 1.6.13 uses JustinFont12Bold at 1:1 in its 1280x720 UI.
The attached 2560x1440 capture doubles those coordinates. Labels start at
x=260/660; panel ends are x=640/1040. Reserve 20px of right padding.
Sound labels start at x=405 and sliders at x=555; reserve 12px there.
This is a width/glyph regression check, not a replacement for native review.

Character layout reference (no third-party code copied):
https://github.com/D-side/ftl_font/blob/master/lib/ftl_font/binary/character.rb
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct

import localize_text as text

ROOT = Path(__file__).resolve().parents[1]
FONT = ROOT / 'resource-inspection/source-data/fonts/JustinFont12Bold.font'
FONT_SHA256 = '11463777db52bb5602694ef140939606d6589374c30285e6e08dc6ddc5503a3a'
VARIANTS = {
    'fullscreen': ['fullscreen_0', 'fullscreen_1', 'fullscreen_2', 'fullscreen_3'],
    'v_sync': ['on', 'off'], 'frame_limit': ['on', 'off'],
    'dynamic_back': ['on', 'off'], 'colorblind': ['enabled', 'disabled'],
    'event_choice': ['event_choice_no_delay', 'event_choice_brief_delay', 'event_choice_disable_hotkeys'],
    'show_paths': ['enabled', 'disabled'], 'show_paths_ipad': ['enabled', 'disabled'],
    'achievement_popup': ['enabled', 'disabled'], 'window_focus': ['on', 'off'],
    'touch_autopause': ['on', 'off'],
}


def metrics(data):
    assert data[:5] == b'FONT\x01'
    start, count, size = struct.unpack_from('>IHH', data, 8)
    assert start == 24 and size == 16 and start + count * size <= len(data)
    result = {}
    for index in range(count):
        pos = start + index * size
        code = struct.unpack_from('>I', data, pos)[0]
        assert code not in result
        width = data[pos + 8]
        # The pinned shipped v1 font stores signed 8-bit spacings at 12/14,
        # each followed by padding. In particular Cyrillic л has before=-1;
        # reading the preceding zero plus FF as a signed BE16 gives +255.
        assert all(data[pos + pad] == 0 for pad in (11, 13, 15))
        before = struct.unpack_from('b', data, pos + 12)[0]
        after = struct.unpack_from('b', data, pos + 14)[0]
        result[code] = (before, width, after)
    return result


def measure(value, glyphs):
    cursor, right = 0, 0
    missing = sorted({c for c in value if ord(c) not in glyphs})
    for char in value:
        if ord(char) not in glyphs:
            continue
        before, width, after = glyphs[ord(char)]
        cursor += before
        right = max(right, cursor + width)
        cursor += width + after
    return max(right, cursor), missing


def check(values, glyphs):
    results = []
    for alias, states in VARIANTS.items():
        for state in states:
            assert values[alias].count('\\1') == 1
            assembled = values[alias].replace('\\1', values[state])
            width, missing = measure(assembled, glyphs)
            results.append(dict(alias=alias, state=state, text=assembled, width=width,
                                budget=360, missingGlyphs=missing,
                                passed=width <= 360 and not missing))
    for alias in ['sound_volume', 'music_volume']:
        width, missing = measure(values[alias], glyphs)
        results.append(dict(alias=alias, state=None, text=values[alias], width=width,
                            budget=138, missingGlyphs=missing,
                            passed=width <= 138 and not missing))
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report', type=Path)
    args = parser.parse_args()
    rows, _, translations, _ = text.load()
    values = {r['alias']: translations[r['id']] for r in rows}
    data = FONT.read_bytes()
    assert hashlib.sha256(data).hexdigest() == FONT_SHA256, 'Recalibrate layout after a font change'
    results = check(values, metrics(data))
    report = dict(font=str(FONT.relative_to(ROOT)), fontSha256=hashlib.sha256(data).hexdigest(),
                  cases=results, checked=len(results), failed=sum(not r['passed'] for r in results),
                  boundary='Shipped glyph advances and assembled enum variants; native runtime remains a separate check.')
    if args.report:
        args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps({k: v for k, v in report.items() if k != 'cases'}, indent=2))
    assert not report['failed'], [r for r in results if not r['passed']]


if __name__ == '__main__':
    main()
