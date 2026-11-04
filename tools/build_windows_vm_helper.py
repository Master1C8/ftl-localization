#!/usr/bin/env python3
"""Freeze and compile the existing native Windows QA helper; never launch it."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
VALIDATION = ROOT / 'dist/validation/installer-site-update-20261027'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--batch', action='store_true')
    args = parser.parse_args()
    out = args.output.resolve()
    assert out.parent == VALIDATION and not out.exists()
    source = out / 'source'
    source.mkdir(parents=True)
    names = ['windows_vm_probe.cpp'] + (['windows_vm_batch.cpp'] if args.batch else [])
    for name in names:
        (source / name).write_bytes((ROOT / 'tools' / name).read_bytes())
    executable = out / ('FTLQABatch.exe' if args.batch else 'FTLQAProbe.exe')
    entry = 'windows_vm_batch.cpp' if args.batch else 'windows_vm_probe.cpp'
    command = ['x86_64-w64-mingw32-g++', '-std=c++17', '-O2', '-static', '-municode', '-mwindows',
               str(source / entry), '-o', str(executable), '-lole32', '-lwindowscodecs', '-lgdi32', '-luuid', '-ladvapi32', '-lshell32']
    subprocess.run(command, check=True)
    sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
    (out / 'build.json').write_text(json.dumps({'batch': args.batch, 'command': command,
        'sourceHashes': {name: sha(source / name) for name in names},
        'exeSha256': sha(executable)}, indent=2) + '\n')
    print(json.dumps({'helper': str(executable), 'sha256': sha(executable), 'batch': args.batch}))


if __name__ == '__main__':
    main()
