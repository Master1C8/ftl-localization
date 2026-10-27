#!/usr/bin/env python3
"""Reuse exact prepared payload bytes for a local installer UI candidate only."""
import argparse
import hashlib
import json
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parents[1]


def sha(data):
    return hashlib.sha256(data).hexdigest()


def copy_resources(destination):
    destination = destination.resolve()
    assert destination.is_relative_to(ROOT / 'dist'), 'Candidate output must stay in dist'
    active = json.loads((ROOT / 'App/native-runtime-update.json').read_bytes())
    receipt_path = Path(active['candidatePackageReceipt']).resolve()
    assert receipt_path.is_relative_to(ROOT)
    assert sha(receipt_path.read_bytes()) == active['candidatePackageReceiptSha256']
    receipt = json.loads(receipt_path.read_bytes())
    assert receipt['publicationReady'] is False, 'This entry point is only for held local candidates'
    archive = Path(receipt['archive']).resolve()
    assert archive.is_relative_to(ROOT)
    assert sha(archive.read_bytes()) == receipt['archiveSha256']
    assert receipt['rendererSha256'] == active['rendererSha256']
    assert receipt['registrySha256'] == active['registrySha256']
    with zipfile.ZipFile(archive) as zipped:
        names = zipped.namelist()
        assert len(names) == len(set(names))
        assert all(not Path(n).is_absolute() and '..' not in Path(n).parts for n in names)
        apps = {n.split('/')[0] for n in names if '.app/' in n and not n.startswith('__MACOSX/')}
        assert len(apps) == 1
        prefix = apps.pop() + '/Contents/Resources/FTLTranslationInstaller_FTLTranslationInstaller.bundle/'
        members = {n[len(prefix):]: zipped.read(n) for n in names if n.startswith(prefix) and not n.endswith('/')}
    config = (ROOT / 'Sources/FTLTranslationInstaller/Resources/PackageConfig.json').read_bytes()
    assert members['PackageConfig.json'] == config, 'Candidate must use the current package configuration'
    manifest = json.loads(members['ModPayload/manifest.json'])
    source_payload = ROOT / 'Sources/FTLTranslationInstaller/Resources/ModPayload'
    current_manifest = json.loads((source_payload / 'manifest.json').read_bytes())
    assert {k: v for k, v in manifest.items() if k != 'runtimeFiles'} == {k: v for k, v in current_manifest.items() if k != 'runtimeFiles'}, 'Candidate translation metadata is stale'
    for row in manifest['members'] + manifest.get('additionalMembers', []) + [manifest['executablePatch']]:
        assert members['ModPayload/' + row['file']] == (source_payload / row['file']).read_bytes(), 'Candidate translations or executable patch are stale'
    for row in manifest['members'] + manifest.get('additionalMembers', []) + manifest['runtimeFiles'] + [manifest['executablePatch']]:
        assert Path(row['file']).name == row['file'] and not row['file'].startswith('.')
        data = members['ModPayload/' + row['file']]
        assert len(data) == row['bytes'] and sha(data) == row['sha256']
    runtime = {row['path']: row['sha256'] for row in manifest['runtimeFiles']}
    assert runtime == {'FTLMultilingual.dylib': active['rendererSha256'], 'multilingual-native.json': active['registrySha256']}
    bundle = destination / 'FTLTranslationInstaller_FTLTranslationInstaller.bundle'
    assert not bundle.exists(), 'Do not replace an existing resource bundle'
    for name, data in members.items():
        path = bundle / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    print(json.dumps({'sourceArchiveSha256': receipt['archiveSha256'], 'publicationReady': False, 'resourceFiles': len(members)}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destination', type=Path)
    copy_resources(parser.parse_args().destination)
