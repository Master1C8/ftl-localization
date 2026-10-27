#!/usr/bin/env python3
"""Package exact accepted native artifacts using the existing two-stage SIL writer.

The first stage is the unchanged legacy Russian payload; the second appends the
21 accepted language tables. Reconstruct the actual reviewed archive byte-for-byte.
No installed game or owner save is a write target.
"""
import hashlib
import json
import plistlib
from pathlib import Path
import shutil
from build_ru_probe import pkg_entries, replace_members

ROOT=Path(__file__).resolve().parents[1]
D=ROOT/'dist/validation/multilingual-integration-20261026'
OUT=ROOT/'Sources/FTLTranslationInstaller/Resources/ModPayload'
SHA=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
ENCODE=lambda data:(json.dumps(data,ensure_ascii=False,indent=2)+'\n').encode()

def prepare():
    verification=json.loads((ROOT/'native/verification.json').read_bytes())
    assert verification['status']=='installed-and-verified' and verification['visual']['images']==84
    runtime_update=ROOT/'App/native-runtime-update.json'
    runtime_directory=D/'renderer-046'
    runtime_artifact=verification['artifact']
    if runtime_update.exists():
        update=json.loads(runtime_update.read_bytes());review=Path(update['reviewPath'])
        assert SHA(review)==update['reviewSha256']
        accepted=json.loads(review.read_bytes())
        assert accepted['alignmentStatus']=='passed', 'RTL caption review incomplete; release payload generation is blocked'
        assert accepted['images']==12 and accepted['locales']==['ar','fa','he'] and accepted['evidence']
        for evidence in accepted['evidence']:assert SHA(Path(evidence['path']))==evidence['sha256']
        runtime_directory=Path(update['rendererDirectory']);runtime_artifact=accepted
    old=json.loads((OUT/'manifest.json').read_bytes())
    base_hash=old.get('baseRussianArchiveSha256',old['expectedInstalledArchiveSha256'])
    # Canonical Desktop projects are independent of the installed game location.
    base=Path('/Users/antonkrutov/Library/Application Support/Steam/steamapps/common/FTL Faster Than Light/.vnrevival-ftl-ru')/('original-'+old['sourceArchiveSha256']+'.dat')
    assert SHA(base)==old['sourceArchiveSha256']
    stage_one={}
    for member in old['members']:
        path=OUT/member['file'];assert SHA(path)==member['sha256']
        stage_one[member['path']]=path.read_bytes()
    original=base.read_bytes()
    # The manifest is filename-sorted; the native Swift writer appends by
    # archive index. Equal visible members alone do not prove equal archives.
    stage_one={name:stage_one[name] for name in pkg_entries(original) if name in stage_one}
    russian=replace_members(original,stage_one)
    assert hashlib.sha256(russian).hexdigest()==base_hash
    archive=D/'native-text-21-final-004/ftl.dat'
    assert SHA(archive)==verification['artifact']['textArchiveSha256']
    final=pkg_entries(archive.read_bytes());intermediate=pkg_entries(russian)
    observed={name for name,row in final.items() if row['data']!=intermediate[name]['data']}
    order=json.loads((D/'native-text-21-final-004/manifest.json').read_bytes())['changedMembers']
    assert set(order)==observed
    changed={name:final[name]['data'] for name in order}
    assert set(changed)=={'data/text_misc.xml','data/names.xml'}
    assert replace_members(russian,changed)==archive.read_bytes()
    additional=[]
    for name,data in changed.items():
        filename='multilingual-'+Path(name).name;(OUT/filename).write_bytes(data)
        additional.append({'path':name,'file':filename,'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()})
    native=json.loads((D/'native-all-locales/native-patch.json').read_bytes())
    assert native['patchedExecutableSha256']==verification['artifact']['nativeExecutableSha256']
    native.update(uniqueID='VNRevival.FTL.NativeLocale',runtimeCode='ru-vnrevival')
    patch=ENCODE(native);(OUT/'native-locale-patch.json').write_bytes(patch)
    runtime=[]
    for name,source in [('FTLMultilingual.dylib',runtime_directory/'FTLMultilingual.dylib'),('multilingual-native.json',runtime_directory/'source/multilingual-native.json')]:
        expected=runtime_artifact['rendererSha256' if name.endswith('.dylib') else 'registrySha256'];assert SHA(source)==expected
        filename='runtime-'+name;shutil.copyfile(source,OUT/filename)
        runtime.append({'path':name,'file':filename,'bytes':source.stat().st_size,'sha256':expected})
    registry=json.loads((ROOT/'App/multilingual-native.json').read_bytes());codes=['ru-vnrevival']+[row['runtimeCode'] for row in registry['locales'].values()]
    assert len(codes)==len(set(codes))==22
    version=plistlib.loads((ROOT/'App/Info.plist').read_bytes())['CFBundleShortVersionString']
    old.update(schemaVersion=2,languageName='VN Revival',baseRussianArchiveSha256=base_hash,expectedInstalledArchiveSha256=SHA(archive),additionalMembers=additional,runtimeFiles=runtime,languageCodes=codes,executablePatch={'path':'Contents/MacOS/FTL','file':'native-locale-patch.json','sha256':hashlib.sha256(patch).hexdigest(),'bytes':len(patch)},releaseVersion=version,siteLocales=['ru',*registry['locales']],preservation='Exact accepted archive and signed executable reconstructed from the supported originals; all2837 image members and official overlays unchanged. Owner saves/settings are not installer targets.')
    (OUT/'manifest.json').write_bytes(ENCODE(old))
    configuration=ROOT/'Sources/FTLTranslationInstaller/Resources/PackageConfig.json';config=json.loads(configuration.read_bytes());config.update(schemaVersion=2,siteLocale='en',languageCodes=codes,nativeLanguageName='VN Revival')
    config['copy'].update(windowTitle='FTL — VN Revival',preparingTitle='FTL — VN Revival',installingTranslationMessage='Installing translations…',installedMessage='Translations installed')
    configuration.write_bytes(ENCODE(config))
    assert old['schemaVersion']==config['schemaVersion'] and old['languageName']==config['nativeLanguageName'] and old['languageCodes']==config['languageCodes']
    print(json.dumps({'locales':len(codes),'nativeEntries':32,'archiveSha256':SHA(archive),'runtimeComponents':len(runtime),'payloadBytes':sum(p.stat().st_size for p in OUT.iterdir() if p.is_file())}))

if __name__=='__main__':prepare()
