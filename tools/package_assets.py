#!/usr/bin/env python3
"""Package only selected localization assets; read back every delivered ZIP entry."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import zipfile

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / 'dist'
RAW = ROOT / 'resource-inspection/source-data'
META = ROOT / 'localization-assets'
DIST.mkdir(exist_ok=True)


def digest(stream):
    result = hashlib.sha256()
    for block in iter(lambda: stream.read(1024 * 1024), b''):
        result.update(block)
    return result.hexdigest()


inventory = json.loads((META / 'archive-inventory.json').read_text())
selected = {str((RAW / row['path']).relative_to(ROOT)): row['sha256'] for row in inventory if row['extracted']}
platform = json.loads((META / 'platform-manifest.json').read_text())
selected.update({str((RAW / name).relative_to(ROOT)): row['sha256'] for name, row in platform['files'].items()})
for folder in [META, ROOT / 'tools']:
    for path in sorted(folder.rglob('*')):
        if path.is_file() and '__pycache__' not in path.parts:
            with path.open('rb') as stream:
                selected[str(path.relative_to(ROOT))] = digest(stream)
for name in ['README.md', '.gitignore']:
    with (ROOT / name).open('rb') as stream:
        selected[name] = digest(stream)
assert not any(Path(n).suffix.lower() in {'.png', '.jpg', '.webp', '.mp4', '.avi', '.mov', '.ogg', '.wav'} for n in selected)
assert not any('localized-png' in n for n in selected)
for name, expected in selected.items():
    with (ROOT / name).open('rb') as stream:
        assert digest(stream) == expected, 'Source changed before packaging: ' + name

output = DIST / 'ftl-1.6.13-localization-assets.zip'
temporary = output.with_suffix('.zip.tmp')
with zipfile.ZipFile(temporary, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
    for name in sorted(selected):
        info = zipfile.ZipInfo(name, date_time=(2026, 10, 25, 0, 0, 0))
        info.compress_type = zipfile.ZIP_DEFLATED
        info.external_attr = 0o100644 << 16
        with (ROOT / name).open('rb') as source, archive.open(info, 'w') as target:
            shutil.copyfileobj(source, target, length=1024 * 1024)
with zipfile.ZipFile(temporary) as archive:
    assert len(archive.namelist()) == len(set(archive.namelist())) == len(selected)
    assert set(archive.namelist()) == set(selected)
    assert archive.testzip() is None
    for name, expected in selected.items():
        with archive.open(name) as stream:
            assert digest(stream) == expected, 'Delivered entry differs: ' + name
with temporary.open('rb') as stream:
    zip_sha = digest(stream)
os.replace(temporary, output)
receipt = {'schemaVersion': 1, 'file': output.name, 'sha256': zip_sha, 'bytes': output.stat().st_size,
           'entries': len(selected), 'archiveOriginalFiles': sum(row['extracted'] for row in inventory),
           'macOSOriginalFiles': len(platform['files']), 'everyEntryReadBackAndSha256Matched': True,
           'excludedStandaloneTexturesVideoAudio': True, 'files': selected}
(DIST / 'package-manifest.json').write_text(json.dumps(receipt, indent=2) + '\n')
(DIST / (output.name + '.sha256')).write_text(zip_sha + '  ' + output.name + '\n')
print(json.dumps({k: v for k, v in receipt.items() if k != 'files'}, indent=2))
