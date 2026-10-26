#!/usr/bin/env python3
"""Bound store controls and the complete shared augmentation-title inventory.

The owner's 2x native captures show 235px augmentation fields and roughly
100px repair label cells. Reserve padding: 220px and 80px respectively.
The med-bot title is 259px in JustinFont12Bold, matching the visible overflow.
Check the sale heading conservatively in both outline fonts at 3x scale.
These metric bounds do not establish native rendering or narrower surfaces.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct

import localize_text as text
from build_font_punctuation import Font
from check_ru_settings_layout import metrics, measure

ROOT = Path(__file__).resolve().parents[1]
FONTS = {
    'JustinFont12Bold': '11463777db52bb5602694ef140939606d6589374c30285e6e08dc6ddc5503a3a',
    'HL1': 'a98bfcaaed58546a75acf36aaf4a3839618465a4b262709d60f46d47f7242592',
    'HL2': '7f35046ba1240fff8a93314576f80c94c3619295153c85f009c2d890f24f0cb2',
}


def selected(rows):
    return [r for r in rows if
            (r['alias'].startswith('aug_') and r['alias'].endswith('_title'))
            or ('augBlueprint[' in r.get('locator', '') and '/title[' in r['locator'])]


def font_metrics(name):
    raw = (ROOT / 'resource-inspection/source-data/fonts' / (name + '.font')).read_bytes()
    assert hashlib.sha256(raw).hexdigest() == FONTS[name], 'Recalibrate after a font change'
    if name == 'JustinFont12Bold':
        return metrics(raw)
    # Native HL1 contains an original duplicate code point. Use its first
    # record without normalizing or modifying the original font table.
    return {cp: (struct.unpack_from('b', rec, 12)[0], rec[8],
                 struct.unpack_from('b', rec, 14)[0])
            for cp, rec in Font(raw).records.items()}


def check(rows, targets):
    aliases = {r['alias']: r for r in rows}
    titles = selected(rows)
    assert len(titles) == len({r['id'] for r in titles}) == 32
    plain = font_metrics('JustinFont12Bold')
    results = []

    def case(row, name, glyphs, budget, scale=1):
        value = targets[row['id']]
        width, missing = measure(value, glyphs)
        results.append(dict(id=row['id'], alias=row['alias'], source=row['source'],
                            target=value, font=name, scale=scale, width=width * scale,
                            budget=budget, missingGlyphs=missing,
                            passed=width * scale <= budget and not missing
                            and '\\n' not in value and '\n' not in value))

    for row in titles:
        case(row, 'JustinFont12Bold', plain, 220)
    for alias in ['repair_one_button', 'repair_all_button']:
        case(aliases[alias], 'JustinFont12Bold', plain, 80)
    for name in ['HL1', 'HL2']:
        case(aliases['sell_box_title'], name, font_metrics(name), 230, 3)
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report', type=Path)
    args = parser.parse_args()
    rows, _, targets, _ = text.load()
    results = check(rows, targets)
    report = dict(fonts=FONTS, checked=len(results),
                  failed=sum(not r['passed'] for r in results), cases=results,
                  boundary='Pinned source metrics and screenshot-derived budgets; native verification is separate.')
    if args.report:
        args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps({k: v for k, v in report.items() if k != 'cases'}, indent=2))
    assert not report['failed'], [r for r in results if not r['passed']]


if __name__ == '__main__':
    main()
