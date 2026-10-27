"""Real APFS clone regressions: independence, replacement and rollback."""
import hashlib
from pathlib import Path
import sys
import tempfile
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from native_fixture_files import clone_copy,atomic_replace,atomic_replace_from_file,restore_owned_file
H=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()

class NativeCOW(unittest.TestCase):
 def test_clone_is_not_a_hardlink_and_later_writes_are_independent(self):
  with tempfile.TemporaryDirectory() as folder:
   a=Path(folder)/'source';b=Path(folder)/'clone';a.write_bytes(b'original');clone_copy(a,b)
   self.assertNotEqual(a.stat().st_ino,b.stat().st_ino);self.assertEqual(b.read_bytes(),a.read_bytes())
   b.write_bytes(b'changed clone');self.assertEqual(a.read_bytes(),b'original')
 def test_recover_after_writer_committed_before_raising(self):
  with tempfile.TemporaryDirectory() as folder:
   root=Path(folder);original=root/'backup';candidate=root/'candidate';installed=root/'installed'
   original.write_bytes(b'old');candidate.write_bytes(b'new');installed.write_bytes(b'old');installed.chmod(0o755)
   old,new=H(original),H(candidate)
   def interrupted(source,path,expected):
    atomic_replace_from_file(source,path,expected);raise RuntimeError('after committed clone replacement')
   with self.assertRaisesRegex(RuntimeError,'after committed clone replacement'):interrupted(candidate,installed,old)
   self.assertEqual(H(installed),new)
   restore_owned_file(installed,original,old,new,atomic_replace,atomic_file_writer=atomic_replace_from_file)
   self.assertEqual(installed.read_bytes(),b'old');self.assertEqual(installed.stat().st_mode & 0o777,0o755)
   installed.write_bytes(b'later installed change');self.assertEqual(original.read_bytes(),b'old');self.assertEqual(candidate.read_bytes(),b'new')
 def test_unknown_destination_survives_and_staging_is_removed(self):
  with tempfile.TemporaryDirectory() as folder:
   root=Path(folder);source=root/'source';target=root/'target';source.write_bytes(b'candidate');target.write_bytes(b'foreign')
   with self.assertRaisesRegex(AssertionError,'Installed file changed concurrently'):atomic_replace_from_file(source,target,hashlib.sha256(b'old').hexdigest())
   self.assertEqual(target.read_bytes(),b'foreign');self.assertEqual(set(p.name for p in root.iterdir()),{'source','target'})

if __name__=='__main__':unittest.main()
