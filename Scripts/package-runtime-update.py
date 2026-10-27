#!/usr/bin/env python3
"""Repackage a reviewed renderer into the verified universal macOS installer."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import plistlib
import shutil
import tempfile
import zipfile

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('archive_tools',ROOT/'Scripts/repackage-app-icon.py')
archive_tools=importlib.util.module_from_spec(spec)
spec.loader.exec_module(archive_tools)
run,sha,files=archive_tools.run,archive_tools.sha,archive_tools.files


def package(source,renderer,review,output,prepare_only=False):
    source,renderer,review,output=[p.resolve() for p in (source,renderer,review,output)]
    assert all(p.is_relative_to(ROOT) for p in (source,renderer,review,output))
    known=json.loads((ROOT/'App/icon-update-20261027.json').read_text())
    assert sha(source)==known['archiveSha256'],'Use the exact verified icon-update archive'
    build=json.loads((renderer/'build.json').read_text())
    assert sha(renderer/'FTLMultilingual.dylib')==build['dylibSha256']
    for name,digest in build['sourceHashes'].items():assert sha(renderer/'source'/name)==digest
    acceptance=json.loads(review.read_text())
    assert acceptance['images']==12
    if not prepare_only:
        assert acceptance['alignmentStatus']=='passed','Caption review incomplete; only local --prepare-only output is allowed'
    assert acceptance['locales']==['ar','fa','he']
    assert acceptance['rendererSha256']==build['dylibSha256']
    assert acceptance['registrySha256']==sha(renderer/'source/multilingual-native.json')
    # The acceptance receipt must bind the actual immutable per-frame evidence.
    assert acceptance['evidence']
    for row in acceptance['evidence']:
        assert sha(Path(row['path']))==row['sha256'],'Review evidence changed'
    with zipfile.ZipFile(source) as zipped:
        names=zipped.namelist()
        assert not any(Path(n).is_absolute() or '..' in Path(n).parts for n in names)
        apps={n.split('/')[0] for n in names if '.app/' in n and not n.startswith('__MACOSX/')}
        assert len(apps)==1
    app_name=apps.pop();output.mkdir(parents=True,exist_ok=False)
    run('/usr/bin/ditto','-x','-k',str(source),str(output));app=output/app_name
    run('/usr/bin/codesign','--verify','--deep','--strict',str(app));before=files(app)
    bundle=app/'Contents/Resources/FTLTranslationInstaller_FTLTranslationInstaller.bundle'
    payload=bundle/'ModPayload';manifest=payload/'manifest.json'
    original=json.loads(manifest.read_text());updated=json.loads(manifest.read_text())
    sources={'FTLMultilingual.dylib':renderer/'FTLMultilingual.dylib',
             'multilingual-native.json':renderer/'source/multilingual-native.json'}
    assert {r['path'] for r in updated['runtimeFiles']}==set(sources)
    changed={str(manifest.relative_to(app)),'Contents/Info.plist'}
    for row in updated['runtimeFiles']:
        old=payload/row['file'];assert sha(old)==row['sha256']
        new=sources[row['path']];shutil.copyfile(new,old)
        row.update(sha256=sha(new),bytes=new.stat().st_size);changed.add(str(old.relative_to(app)))
    assert {k:v for k,v in original.items() if k!='runtimeFiles'}=={k:v for k,v in updated.items() if k!='runtimeFiles'}
    manifest.write_text(json.dumps(updated,ensure_ascii=False,indent=2)+'\n')
    info=plistlib.loads((app/'Contents/Info.plist').read_bytes())
    current=plistlib.loads((ROOT/'App/Info.plist').read_bytes())
    assert {k:v for k,v in info.items() if k!='CFBundleVersion'}=={k:v for k,v in current.items() if k!='CFBundleVersion'}
    assert int(current['CFBundleVersion'])>int(info['CFBundleVersion'])
    shutil.copyfile(ROOT/'App/Info.plist',app/'Contents/Info.plist')
    assert sha(app/'Contents/Resources/App.icns')==sha(ROOT/'App/App.icns')
    exe=app/'Contents/MacOS'/info['CFBundleExecutable'];changed.add(str(exe.relative_to(app)))
    with tempfile.TemporaryDirectory(dir=output,prefix='signature-check-') as temporary:
        old_code=Path(temporary)/'old';new_code=Path(temporary)/'new'
        shutil.copy2(exe,old_code);run('/usr/bin/codesign','--remove-signature',str(old_code))
        run('/usr/bin/codesign','--force','--sign','-',str(app))
        run('/usr/bin/codesign','--verify','--deep','--strict',str(app))
        shutil.copy2(exe,new_code);run('/usr/bin/codesign','--remove-signature',str(new_code))
        assert old_code.read_bytes()==new_code.read_bytes(),'Installer executable code changed'
    after=files(app)
    actual=sorted(k for k in before.keys()|after.keys() if before.get(k)!=after.get(k))
    assert all(k in changed or k.startswith('Contents/_CodeSignature/') for k in actual),actual
    package_check=run(str(exe),'--check-package').strip()
    archive=output/'FTL-VN-Installer-1.2.1-macOS.zip'
    run('/usr/bin/ditto','-c','-k','--sequesterRsrc','--keepParent',str(app),str(archive))
    with zipfile.ZipFile(archive) as zipped:
        for relative,digest in after.items():
            assert hashlib.sha256(zipped.read(app_name+'/'+relative)).hexdigest()==digest
    size=sum(p.stat().st_size for p in app.rglob('*') if p.is_file());assert size<=100_000_000
    receipt=dict(app=str(app),archive=str(archive),archiveSha256=sha(archive),
        archiveBytes=archive.stat().st_size,appBytes=size,sourceArchiveSha256=sha(source),
        rendererSha256=build['dylibSha256'],registrySha256=sha(sources['multilingual-native.json']),
        reviewPath=str(review),reviewSha256=sha(review),build=current['CFBundleVersion'],
        fullVisualReview=acceptance['fullVisualStatus'],
        publicationReady=not prepare_only and acceptance['alignmentStatus']=='passed',
        version=current['CFBundleShortVersionString'],changedFiles=actual,
        installerCodeUnchanged=True,translationFilesByteExact=True,gameIconUnchanged=True,
        codesign='verified',finalZipReadback='verified',packageCheck=package_check)
    (output/'verification.json').write_text(json.dumps(receipt,indent=2)+'\n')
    print(json.dumps(receipt,indent=2))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ['source-archive','renderer','review','output']:parser.add_argument('--'+name,type=Path,required=True)
    parser.add_argument('--prepare-only',action='store_true',help='Build a local candidate without claiming completed review or upload readiness')
    a=parser.parse_args();package(a.source_archive,a.renderer,a.review,a.output,a.prepare_only)
