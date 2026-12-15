#!/usr/bin/env python3
"""Validate and deliver an immutable Windows build; preserve prior deliverables."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
from datetime import datetime, timezone

ROOT=Path(__file__).resolve().parents[1]
work=Path(sys.argv[1]).resolve();version=sys.argv[2]
stage=work/f'FTL-VN-Installer-{version}-Windows'
candidate=json.loads((work/'candidate/candidate.json').read_bytes())
assert candidate['kind']=='Windows-multilingual-installer-candidate' and candidate['releaseAccepted'] is False
archive=work/(stage.name+'.zip')
assert work.is_relative_to(ROOT/'dist/windows-builds')
assert archive.stat().st_size<=100_000_000
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
provenance_path=work/'vnrevival-release.json'
provenance=json.loads(provenance_path.read_bytes())
assert provenance['version']==version
for path in [stage/'FTL VN Revival Installer.exe',stage/'Resources/FTLInstallerCore.exe']:
    description=subprocess.check_output(['file',str(path)],text=True)
    assert 'PE32+ executable' in description and 'x86-64' in description
assert not any('test' in p.name.lower() for p in stage.rglob('*') if p.is_file())
assert sha(stage/'Resources/FTLInstallerCore.exe')==candidate['coreSha256']
assert sha(stage/'Resources/ModPayload/FTLMultilingual.dll')==candidate['runtimeSha256']
assert sha(stage/'Resources/ModPayload/manifest.bin')==candidate['manifestBinarySha256']
for name in ['OFL-Noto.txt','OFL-NotoCJK.txt','NOTICES.txt','manifest.json']:
    assert (stage/'ThirdParty'/name).is_file()
inventory=[dict(path=str(p.relative_to(stage)),bytes=p.stat().st_size,sha256=sha(p)) for p in sorted(stage.rglob('*')) if p.is_file()]
assert not any(p['path'].endswith('ftl.dat') or p['path'].endswith('FTLGame.exe') for p in inventory)
receipt=dict(version=version,platform='Windows-x64',gameVersion='1.6.14',createdAt=datetime.now(timezone.utc).isoformat(),
             buildDirectory=str(work),stage=str(stage),archive=str(archive),bytes=archive.stat().st_size,
             sha256=sha(archive),files=inventory,provenance=provenance,base='Windows/BASE-ADAPTATION.json',tests='not-run',
             note='Candidate only. Build and payload verification do not establish runtime or native rendering acceptance.',
             candidate=str(work/'candidate/candidate.json'),candidateSha256=sha(work/'candidate/candidate.json'),releaseAccepted=False)
(work/'build-receipt.json').write_text(json.dumps(receipt,ensure_ascii=False,indent=2)+'\n')
# Compare every archived byte with the stage before making this candidate reviewable.
import zipfile
with zipfile.ZipFile(archive) as zipped:
    records={str(stage.name+'/'+row['path']):row for row in inventory}
    records[provenance_path.name]={'sha256':sha(provenance_path)}
    actual=[info for info in zipped.infolist() if not info.is_dir()]
    assert len(actual)==len(records) and {info.filename for info in actual}==set(records)
    for info in actual:
        assert hashlib.sha256(zipped.read(info)).hexdigest()==records[info.filename]['sha256']
print(json.dumps({k:receipt[k] for k in ['archive','bytes','sha256','buildDirectory','releaseAccepted']}))
