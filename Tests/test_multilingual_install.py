"""Exercise real three-component install failure and ownership boundaries."""
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest
from datetime import datetime, timezone
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
import install_multilingual_native as m

class InstallBoundary(unittest.TestCase):
 def fixture(self, root):
  game=root/'FTL.app';exe=game/'Contents/MacOS/FTL';archive=game/'Contents/Resources/ftl.dat'
  for path,data in [(exe,b'old executable'),(archive,b'old archive')]:path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(data)
  exe.chmod(0o755);m.BASE_EXE=m.SHA(exe);m.BASE_ARCHIVE=m.SHA(archive)
  newexe=root/'new-exe';newarchive=root/'new-archive';newexe.write_bytes(b'new executable');newarchive.write_bytes(b'new archive')
  runtime={}
  for name in ['FTLMultilingual.dylib','multilingual-native.json']:
   p=root/name;p.write_bytes(name.encode());runtime[name]=p
  return game,exe,archive,newexe,newarchive,runtime
 def test_failure_after_each_product_write_restores_original(self):
  for stage in ['runtime','archive','executable']:
   with self.subTest(stage=stage),tempfile.TemporaryDirectory() as folder:
    root=Path(folder);game,exe,archive,newexe,newarchive,runtime=self.fixture(root)
    def fail(s):
     if s==stage:raise RuntimeError('injected after '+s)
    with self.assertRaisesRegex(RuntimeError,'injected after '+stage):m.install_files(game,root/'backup',newarchive,newexe,runtime,fail)
    self.assertEqual(exe.read_bytes(),b'old executable');self.assertEqual(archive.read_bytes(),b'old archive')
    self.assertEqual(exe.stat().st_mode & 0o777,0o755);self.assertFalse((game/'Contents/Resources/VNRevival').exists())
    self.assertEqual(json.loads((root/'backup/install-journal.json').read_bytes())['status'],'rolled-back')
 def test_success_installs_exact_artifacts_and_preserves_backups(self):
  with tempfile.TemporaryDirectory() as folder:
   root=Path(folder);game,exe,archive,newexe,newarchive,runtime=self.fixture(root)
   receipt=m.install_files(game,root/'backup',newarchive,newexe,runtime)
   self.assertEqual(receipt['status'],'installed');self.assertEqual(exe.read_bytes(),newexe.read_bytes());self.assertEqual(archive.read_bytes(),newarchive.read_bytes())
   self.assertEqual((root/'backup/product-FTL').read_bytes(),b'old executable')
   self.assertEqual({p.name:p.read_bytes() for p in (game/'Contents/Resources/VNRevival').iterdir()},{n:p.read_bytes() for n,p in runtime.items()})
 def test_unowned_change_survives_failed_install(self):
  with tempfile.TemporaryDirectory() as folder:
   root=Path(folder);game,exe,archive,newexe,newarchive,runtime=self.fixture(root)
   def change_then_fail(stage):
    if stage=='archive':exe.write_bytes(b'foreign concurrent executable');raise RuntimeError('injected foreign change')
   with self.assertRaisesRegex(RuntimeError,'injected foreign change'):m.install_files(game,root/'backup',newarchive,newexe,runtime,change_then_fail)
   self.assertEqual(exe.read_bytes(),b'foreign concurrent executable');self.assertEqual(archive.read_bytes(),b'old archive')
   self.assertEqual(json.loads((root/'backup/install-journal.json').read_bytes())['status'],'rollback-needs-reconciliation')


class VisualEvidenceBoundary(unittest.TestCase):
 def fixture(self, root):
  batch=root/'batch';batch.mkdir();review=batch/'review';review.mkdir();images=root/'captures';images.mkdir()
  locales=['es-419','ko','tr','zh-TW','th','vi','id','uk','ar','cs','hu','nl','fa','ro','hi','fil','el','bg','sr','sw','he']
  scenes=[{'order':n,'key':key} for n,key in enumerate(['settings','hangar-weapon','newgame-introduction','equipment-weapon'],1)]
  artifact={key:str(n)*64 for n,key in enumerate(['rendererSha256','registrySha256','nativeExecutableSha256','textArchiveSha256'],1)}
  def write(path,value):path.write_text(m.JSON(value))
  write(batch/'manifest.json',{'locales':locales,'scenes':scenes,'screenshotsDirectory':str(images),**artifact})
  write(review/'acceptance-context.json',{'artifact':artifact})
  provenance={key:{'path':str(path),'sha256':m.SHA(path)} for key,path in [('captureBatch',batch/'manifest.json'),('acceptanceContext',review/'acceptance-context.json')]}
  rows=[]
  for locale in locales:
   for scene in scenes:
    name=f"{locale}-{scene['order']:02d}-{scene['key']}.png"
    # Opaque test bytes exercise evidence/hash binding, not PNG decoding or
    # native rendering. Actual visual judgments are never generated here.
    (images/name).write_bytes(('fixture '+name).encode())
    rows.append({'game':'ftl','locale':locale,'order':scene['order'],'direction':'rtl' if locale in ['ar','fa','he'] else 'ltr','filename':name,'sha256':m.SHA(images/name),'width':1280,'height':720})
  master={'schemaVersion':1,'kind':'native-screenshots','scope':'Test84-slot metadata boundary','provenance':provenance,'images':rows}
  write(review/'native-manifest.json',master)
  spec=importlib.util.spec_from_file_location('fixture_review','/Users/antonkrutov/.codex/skills/vn-game-screenshot-review/scripts/review.py');helper=importlib.util.module_from_spec(spec);spec.loader.exec_module(helper)
  for locale in locales:
   folder=review/locale;folder.mkdir()
   manifest={**master,'provenance':{**provenance,'complete84':{'path':str(review/'native-manifest.json'),'sha256':m.SHA(review/'native-manifest.json')}},'images':[row for row in rows if row['locale']==locale]}
   write(folder/'manifest.json',manifest)
   report=helper.inventory_rows(images,folder/'manifest.json')
   for row in report['images']:
    row.update(reviewer='fixture reviewer',reviewedAt=datetime.now(timezone.utc).isoformat(),observations='Synthetic metadata positive control; no visual claim.',findings=[],checks={key:('not-applicable' if key=='rtl' and row['direction']=='ltr' else 'passed') for key in helper.CHECKS})
   write(folder/'review.json',report)
  return batch,review
 def test_exact84_accepted_evidence_positive_control(self):
  with tempfile.TemporaryDirectory() as folder:
   batch,review=self.fixture(Path(folder));result=m.verify_visual_review(batch,review)
   self.assertEqual(result['status'],'passed');self.assertEqual(result['images'],84);self.assertEqual(len(result['locales']),21)
 def test_actual_pending_or_uncertain_row_blocks_install(self):
  for state in ['pending','needs-review','failed']:
   with self.subTest(state=state),tempfile.TemporaryDirectory() as folder:
    batch,review=self.fixture(Path(folder));path=review/'ko/review.json';report=json.loads(path.read_bytes());report['images'][2]['checks']['glyphs']=state;path.write_text(m.JSON(report))
    with self.assertRaisesRegex(ValueError,'Visual review incomplete or has open findings: ko'):
     m.verify_visual_review(batch,review)
 def test_different_renderer_rejected_at_artifact_boundary(self):
  with tempfile.TemporaryDirectory() as folder:
   batch,review=self.fixture(Path(folder));path=review/'acceptance-context.json';context=json.loads(path.read_bytes());context['artifact']['rendererSha256']='f'*64;path.write_text(m.JSON(context))
   with self.assertRaisesRegex(ValueError,'different artifact'):m.verify_visual_review(batch,review)
 def test_changed_frame_bytes_rejected_even_when_judgment_passed(self):
  with tempfile.TemporaryDirectory() as folder:
   batch,review=self.fixture(Path(folder));(Path(folder)/'captures/he-04-equipment-weapon.png').write_bytes(b'changed frame')
   with self.assertRaisesRegex(ValueError,'Native image missing or hash changed'):m.verify_visual_review(batch,review)

if __name__=='__main__':unittest.main()
