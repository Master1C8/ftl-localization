#!/usr/bin/env python3
"""Replace branding in the verified release without rebuilding its game payload."""
import argparse
import hashlib
import json
from pathlib import Path
import plistlib
import shutil
import subprocess
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(*args):
    return subprocess.run(args, check=True, capture_output=True, text=True).stdout


def files(app):
    return {str(p.relative_to(app)): sha(p) for p in app.rglob('*') if p.is_file()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-archive', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    source, output = args.source_archive.resolve(), args.output.resolve()
    if not source.is_relative_to(ROOT) or not output.is_relative_to(ROOT):
        raise ValueError('Artifacts must stay in the canonical FTL project.')
    evidence = json.loads((ROOT / 'App/multilingual-installer-verification.json').read_text())['build']
    if sha(source) != evidence['zipSha256'] or source.stat().st_size != evidence['zipBytes']:
        raise ValueError('Source must match the verified published 1.2.1 archive.')
    with zipfile.ZipFile(source) as archive:
        names = archive.namelist()
        if any(Path(n).is_absolute() or '..' in Path(n).parts for n in names):
            raise ValueError('Unsafe archive member.')
        apps = {n.split('/')[0] for n in names if '.app/' in n and not n.startswith('__MACOSX/')}
        if len(apps) != 1:
            raise ValueError('Expected exactly one release application.')
    app_name = apps.pop()
    output.mkdir(parents=True, exist_ok=False)
    run('/usr/bin/ditto', '-x', '-k', str(source), str(output))
    app = output / app_name
    run('/usr/bin/codesign', '--verify', '--deep', '--strict', str(app))
    before = files(app)
    old_info = plistlib.loads((app / 'Contents/Info.plist').read_bytes())
    new_info = plistlib.loads((ROOT / 'App/Info.plist').read_bytes())
    if {k: v for k, v in old_info.items() if k != 'CFBundleVersion'} != {
        k: v for k, v in new_info.items() if k != 'CFBundleVersion'
    } or int(new_info['CFBundleVersion']) <= int(old_info['CFBundleVersion']):
        raise ValueError('Only an increasing bundle build number may change.')
    executable = app / 'Contents/MacOS' / old_info['CFBundleExecutable']
    with tempfile.TemporaryDirectory(dir=output, prefix='signature-check-') as temporary:
        original_code = Path(temporary) / 'original'
        shutil.copy2(executable, original_code)
        run('/usr/bin/codesign', '--remove-signature', str(original_code))
        shutil.copyfile(ROOT / 'App/App.icns', app / 'Contents/Resources/App.icns')
        shutil.copyfile(ROOT / 'App/Info.plist', app / 'Contents/Info.plist')
        run('/usr/bin/codesign', '--force', '--sign', '-', str(app))
        run('/usr/bin/codesign', '--verify', '--deep', '--strict', str(app))
        updated_code = Path(temporary) / 'updated'
        shutil.copy2(executable, updated_code)
        run('/usr/bin/codesign', '--remove-signature', str(updated_code))
        if original_code.read_bytes() != updated_code.read_bytes():
            raise ValueError('Executable code changed beyond its signature.')
    after = files(app)
    changes = sorted(k for k in before.keys() | after.keys() if before.get(k) != after.get(k))
    allowed = {'Contents/Info.plist', 'Contents/Resources/App.icns', str(executable.relative_to(app))}
    if any(k not in allowed and not k.startswith('Contents/_CodeSignature/') for k in changes):
        raise ValueError('Unexpected packaged file change: ' + repr(changes))
    package_check = run(str(executable), '--check-package').strip()
    archive = output / 'FTL-VN-Installer-1.2.1-macOS.zip'
    run('/usr/bin/ditto', '-c', '-k', '--sequesterRsrc', '--keepParent', str(app), str(archive))
    # Inspect the final delivery archive, not only the staging application.
    with zipfile.ZipFile(archive) as zipped:
        for relative, digest in after.items():
            if hashlib.sha256(zipped.read(app_name + '/' + relative)).hexdigest() != digest:
                raise ValueError('ZIP differs from the verified app: ' + relative)
    size = sum(p.stat().st_size for p in app.rglob('*') if p.is_file())
    if size > 100_000_000:
        raise ValueError('Application exceeds the package size limit.')
    receipt = dict(schemaVersion=1, app=str(app), archive=str(archive),
        sourceArchiveSha256=sha(source), archiveSha256=sha(archive),
        archiveBytes=archive.stat().st_size, appBytes=size,
        iconSha256=sha(ROOT / 'App/App.icns'), version=new_info['CFBundleShortVersionString'],
        build=new_info['CFBundleVersion'], changedFiles=changes,
        executableCodeUnchanged=True, payloadFilesByteExact=True,
        signedApplicationVerified=True, finalZipReadbackVerified=True,
        packageCheck=package_check, runtime='not-run; branding-only package verification')
    (output / 'verification.json').write_text(json.dumps(receipt, indent=2) + '\n')
    print(json.dumps(receipt, indent=2))


if __name__ == '__main__':
    main()
