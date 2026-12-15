#!/usr/bin/env python3
"""Write the site release provenance for a clean committed Windows package."""
import argparse
import json
from pathlib import Path
import plistlib
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def release_provenance():
    def git(*args):
        return subprocess.check_output(['git', *args], cwd=ROOT, text=True).strip()

    repository = 'https://github.com/Master1C8/ftl-localization'
    if git('remote', 'get-url', 'origin').removesuffix('.git') != repository:
        raise ValueError('Use the canonical FTL repository for release packaging')
    if git('status', '--porcelain'):
        raise ValueError('Commit FTL source changes before release packaging')
    with (ROOT / 'App/Info.plist').open('rb') as source:
        version = plistlib.load(source)['CFBundleShortVersionString']
    return dict(schemaVersion=1, gameSlug='ftl-faster-than-light', platform='windows',
                version=version, repositoryUrl=repository,
                sourceCommit=git('rev-parse', 'HEAD'), sourceTreeClean=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    with args.output.open('x', encoding='utf-8') as output:
        json.dump(release_provenance(), output, indent=2)
        output.write('\n')
