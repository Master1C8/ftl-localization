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
stage=work/f'FTL-ru-VN-Installer-{version}-Windows'
archive=work/(stage.name+'.zip')
assert work.is_relative_to(ROOT/'dist/windows-builds')
assert archive.stat().st_size<=100_000_000
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
for path in [stage/'FTL Russian VN Installer.exe',stage/'Resources/FTLInstallerCore.exe']:
    description=subprocess.check_output(['file',str(path)],text=True)
    assert 'PE32+ executable' in description and 'x86-64' in description
assert not (stage/'FTLInstallerCore-Tests.exe').exists()
inventory=[dict(path=str(p.relative_to(stage)),bytes=p.stat().st_size,sha256=sha(p)) for p in sorted(stage.rglob('*')) if p.is_file()]
assert not any(p['path'].endswith('ftl.dat') or p['path'].endswith('FTLGame.exe') for p in inventory)
receipt=dict(version=version,platform='Windows-x64',gameVersion='1.6.14',createdAt=datetime.now(timezone.utc).isoformat(),
             buildDirectory=str(work),stage=str(stage),archive=str(archive),bytes=archive.stat().st_size,
             sha256=sha(archive),files=inventory,base='Windows/BASE-ADAPTATION.json',tests='not-run',
             note='Build and payload verification only; runtime and native rendering are separate gates.')
(work/'build-receipt.json').write_text(json.dumps(receipt,ensure_ascii=False,indent=2)+'\n')
for source in [stage,archive]:
    target=ROOT/'dist'/source.name
    if target.exists():
        # Keep the previous artifact in this project's release history.
        old=ROOT/'dist/windows-builds'/('previous-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')+'-'+target.name)
        target.rename(old)
    if source.is_dir():shutil.copytree(source,target)
    else:shutil.copyfile(source,target)
receipt['deliveredArchive']=str(ROOT/'dist'/archive.name)
receipt['deliveredStage']=str(ROOT/'dist'/stage.name)
(ROOT/'Windows/build-receipt.json').write_text(json.dumps(receipt,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({k:receipt[k] for k in ['deliveredArchive','bytes','sha256','buildDirectory']}))
