#!/usr/bin/env python3
"""Check the shared hangar weapon-name field, including inline/test weapons.

JustinFont8 matches the attached native labels (Artemis=55px). The 100px
weapon card leaves an 88px text budget after borders/padding. This bounds
hangar/equipment names; narrower combat HUD fields remain a separate check.
Outline menu buttons are checked in the native frame, not by this font.
"""
import argparse
import hashlib
import json
from pathlib import Path

import localize_text as text
from check_ru_settings_layout import metrics, measure

ROOT = Path(__file__).resolve().parents[1]
FONT = ROOT / 'resource-inspection/source-data/fonts/JustinFont8.font'
FONT_SHA256 = '7328d8206149b775a018919f99be9569062a440115dda417db413fcd125dc0d9'


def selected(rows):
    return [r for r in rows if
            (r['alias'].startswith('weapon_') and r['alias'].endswith('_short'))
            or ('weaponBlueprint[' in r.get('locator', '') and '/short[' in r['locator'])]


def check(rows, translations):
    data = FONT.read_bytes()
    assert hashlib.sha256(data).hexdigest() == FONT_SHA256, 'Recalibrate after a font change'
    glyphs = metrics(data)
    result = []
    weapons = selected(rows)
    assert len(weapons) == 66 and len({r['id'] for r in weapons}) == 66
    for row in weapons:
        value = translations[row['id']]
        width, missing = measure(value, glyphs)
        result.append(dict(id=row['id'], alias=row['alias'], source=row['source'],
                           target=value, width=width, budget=88, missingGlyphs=missing,
                           passed=width <= 88 and not missing and '\\n' not in value))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report', type=Path)
    args = parser.parse_args()
    rows, _, targets, _ = text.load()
    results = check(rows, targets)
    report = dict(font=str(FONT.relative_to(ROOT)), fontSha256=FONT_SHA256,
                  checked=len(results), failed=sum(not r['passed'] for r in results), cases=results,
                  boundary='Shared hangar weapon field only; outline buttons and combat HUD require native checks.')
    if args.report:
        args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps({k: v for k, v in report.items() if k != 'cases'}, indent=2))
    assert not report['failed'], [r for r in results if not r['passed']]


if __name__ == '__main__':
    main()
