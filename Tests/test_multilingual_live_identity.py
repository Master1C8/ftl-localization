"""Real filesystem regression for cached native artifact identity guards."""
import importlib.util
import json
import os
from pathlib import Path
import tempfile
import unittest
from datetime import datetime,timezone

SPEC=importlib.util.spec_from_file_location('guard',Path(__file__).resolve().parents[1]/'tools/multilingual_profile_guard.py')
g=importlib.util.module_from_spec(SPEC);SPEC.loader.exec_module(g)

class ArtifactIdentity(unittest.TestCase):
 def test_unchanged_then_same_size_rewrite_with_restored_mtime(self):
  with tempfile.TemporaryDirectory() as folder:
   root=Path(folder);run=root/'run/native';run.mkdir(parents=True)
   game=root/'FTL.app';exe=game/'Contents/MacOS/FTL';archive=game/'Contents/Resources/ftl.dat'
   for p in [exe,archive]:p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b'original')
   g.GAME=game;g.EXE=str(exe);g.pids=lambda:[987654]
   launch={'pid':987654,'at':datetime.now(timezone.utc).isoformat(),'deadlineSeconds':600}
   for p,k in [(exe,'executable'),(archive,'archive')]:launch[k+'Sha256']=g.sha(p);launch[k+'Identity']=g.file_identity(p)
   (run/'launch.json').write_text(json.dumps(launch))
   self.assertEqual(g.require_live_session(run)['state'],'guarded-live')
   old=archive.stat();archive.write_bytes(b'changed!');os.utime(archive,ns=(old.st_atime_ns,old.st_mtime_ns))
   with self.assertRaisesRegex(AssertionError,'archive changed since its verified launch hash'):g.require_live_session(run)

if __name__=='__main__':unittest.main()
