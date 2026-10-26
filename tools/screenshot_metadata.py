#!/usr/bin/env python3
"""Inspect decoded screenshot metadata; never infer format from its suffix.

Regression: CUA can return JPEG bytes for a file historically named *.png.
Reading bytes 16..24 as a PNG IHDR then invents enormous dimensions.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

def inspect(path):
    path = path.resolve(strict=True)
    raw = path.read_bytes()
    result = subprocess.check_output(['/usr/bin/sips', '-g', 'format', '-g', 'pixelWidth',
                                      '-g', 'pixelHeight', str(path)], text=True)
    fields = dict(line.strip().split(': ', 1) for line in result.splitlines()[1:] if ': ' in line)
    return dict(path=str(path), sha256=hashlib.sha256(raw).hexdigest(), bytes=len(raw),
                format=fields['format'], width=int(fields['pixelWidth']), height=int(fields['pixelHeight']))

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('paths', type=Path, nargs='+')
    p.add_argument('--require-png', action='store_true')
    a = p.parse_args()
    rows = [inspect(path) for path in a.paths]
    print(json.dumps(rows, ensure_ascii=False, indent=2))
    if a.require_png and any(row['format'] != 'png' for row in rows):
        raise SystemExit('Not uploadable PNG: actual decoded format differs; preserve the original evidence.')

if __name__ == '__main__':
    main()
