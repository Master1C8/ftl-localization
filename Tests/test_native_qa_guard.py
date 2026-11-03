"""Exercise the exit race, actual Darwin ACL recovery, and UI session gate."""
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import ru_acl_runtime_review as guard


class NativeGuardTests(unittest.TestCase):
    def test_exit_between_identity_check_and_signal_is_benign(self):
        with patch.object(guard, 'pids', return_value=[123]), patch.object(guard.os, 'kill', side_effect=ProcessLookupError) as kill:
            self.assertFalse(guard.stop_owned(123))
            kill.assert_called_once_with(123, guard.signal.SIGTERM)

    def test_later_game_is_never_signaled(self):
        with patch.object(guard, 'pids', return_value=[456]), patch.object(guard.os, 'kill') as kill:
            self.assertFalse(guard.stop_owned(123))
            kill.assert_not_called()

    @unittest.skipUnless(sys.platform == 'darwin', 'Actual Darwin ACL boundary')
    def test_actual_file_and_directory_deny_recovery(self):
        with tempfile.TemporaryDirectory(prefix='ftl-guard-test-') as directory:
            parent = Path(directory)
            file = parent / 'save-sentinel.sav'
            file.write_bytes(b'owned fixture sentinel')
            paths = [file, parent]
            baseline = [dict(path=str(p), acl=guard.acl(p), mode=p.stat().st_mode) for p in paths]
            owner = subprocess.check_output(['id', '-un'], text=True).strip()
            rule = f'user:{owner} deny write,append,delete,delete_child,writeattr,writeextattr,chown'
            applied = []
            try:
                for p in paths:
                    subprocess.run(['chmod', '+a', rule, str(p)], check=True)
                    applied.append(p)
                with self.assertRaises(PermissionError):
                    os.open(file, os.O_WRONLY)
                self.assertTrue(guard.restore_guards(baseline, rule))
                self.assertEqual(file.read_bytes(), b'owned fixture sentinel')
                file.write_bytes(b'positive restored-write control')
                self.assertEqual(file.read_bytes(), b'positive restored-write control')
                self.assertTrue(guard.restore_guards(baseline, rule))
            finally:
                for entry in baseline:
                    p = Path(entry['path'])
                    if p in applied and guard.acl(p) != entry['acl']:
                        subprocess.run(['chmod', '-a', rule, str(p)], check=True)

    def test_foreign_acl_refuses_the_intended_boundary(self):
        with tempfile.TemporaryDirectory() as directory:
            p = Path(directory) / 'fixture'
            p.write_bytes(b'sentinel')
            baseline = [dict(path=str(p), acl=[], mode=p.stat().st_mode)]
            with patch.object(guard, 'acl', return_value=[' 0: user:test deny read']), patch.object(guard.subprocess, 'run') as chmod:
                with self.assertRaisesRegex(AssertionError, 'Unowned ACL change'):
                    guard.restore_guards(baseline, 'user:test deny write,append,delete,delete_child,writeattr,writeextattr,chown')
                chmod.assert_not_called()

    def test_session_gate_positive_and_exact_negative_boundaries(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            run = base / 'native'
            run.mkdir()
            game = base / 'FTL.app'
            archive = game / 'Contents/Resources/ftl.dat'
            archive.parent.mkdir(parents=True)
            archive.write_bytes(b'qa archive')
            exe = game / 'Contents/MacOS/FTL'
            exe.parent.mkdir()
            exe.write_bytes(b'qa executable')
            launch = dict(pid=123, deadlineSeconds=600, at=datetime.now(timezone.utc).isoformat(),
                          executableSha256=guard.sha(exe), archiveSha256=guard.sha(archive))
            write = lambda: (run / 'launch.json').write_text(json.dumps(launch))
            write()
            with patch.object(guard, 'pids', return_value=[123]), patch.object(guard, 'GAME', game), patch.object(guard, 'EXE', str(exe)):
                self.assertEqual(guard.require_live_session(run)['state'], 'guarded-live')
                (base / 'archive-restoration.json').write_text('{}')
                with self.assertRaisesRegex(AssertionError, 'already ended'):
                    guard.require_live_session(run)
                (base / 'archive-restoration.json').unlink()
                launch['at'] = (datetime.now(timezone.utc) - timedelta(seconds=550)).isoformat()
                write()
                with self.assertRaisesRegex(AssertionError, 'deadline too near'):
                    guard.require_live_session(run)
                launch['at'] = datetime.now(timezone.utc).isoformat()
                write()
                with patch.object(guard, 'pids', return_value=[456]):
                    with self.assertRaisesRegex(AssertionError, 'no longer live'):
                        guard.require_live_session(run)
                archive.write_bytes(b'external edit')
                with self.assertRaisesRegex(AssertionError, 'archive changed'):
                    guard.require_live_session(run)


if __name__ == '__main__':
    unittest.main()
