#!/usr/bin/env python3
"""Bound the compact player FTL labels; native outline-button review is separate."""
import argparse
import json
from pathlib import Path
import localize_text as text
from check_ru_settings_layout import metrics, measure

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report', type=Path)
    args = parser.parse_args()
    _, aliases, targets, _ = text.load()
    font = metrics((ROOT / 'resource-inspection/source-data/fonts/JustinFont8.font').read_bytes())
    rows = []
    for alias, budget in [('ftl_drive', 80), ('button_jump', 36), ('ftl_charging', 80), ('ftl_ready', 80)]:
        value = targets[aliases[alias]['id']]
        width, missing = measure(value, font)
        rows.append(dict(alias=alias, target=value, width=width, budget=budget,
                         missingGlyphs=missing, passed=width <= budget and not missing))
    report = dict(cases=rows, failed=sum(not r['passed'] for r in rows),
                  boundary='Nominal small-text width budget; ready button must also be checked at native outline scale.')
    if args.report:
        args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps(report, ensure_ascii=False, indent=2))
    assert not report['failed']


if __name__ == '__main__':
    main()
