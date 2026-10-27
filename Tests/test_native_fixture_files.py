"""Real temporary files exercise interruption after each native install write."""
import hashlib
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from native_fixture_files import restore_owned_file, atomic_replace

sha = lambda value: hashlib.sha256(value).hexdigest()

with tempfile.TemporaryDirectory(prefix='native-rollback-', dir=ROOT / 'dist') as temp:
    root = Path(temp)
    for completed in range(5):
        folder = root / str(completed)
        folder.mkdir()
        records = []
        for name, mode in [('archive', 0o640), ('executable', 0o755), ('renderer',0o644), ('registry',0o644)]:
            old, candidate = (name + '-candidate-old').encode(), (name + '-candidate').encode()
            path, backup = folder / name, folder / (name + '.backup')
            path.write_bytes(old)
            path.chmod(mode)
            backup.write_bytes(old)
            records.append((path, backup, old, candidate, mode))
        try:
            for path, _, old, candidate, _ in records[:completed]:
                atomic_replace(candidate, path, sha(old))
            raise RuntimeError('Injected between/after component writes, before success flags')
        except RuntimeError:
            for path, backup, old, candidate, _ in reversed(records):
                restore_owned_file(path, backup, sha(old), sha(candidate), atomic_replace)
        for path, _, old, _, mode in records:
            assert path.read_bytes() == old and path.stat().st_mode & 0o777 == mode
    path, backup, old, candidate, _ = records[0]
    foreign = b'owner modification after candidate write'
    path.write_bytes(foreign)
    try:
        restore_owned_file(path, backup, sha(old), sha(candidate), atomic_replace)
        raise AssertionError('Unowned file accepted')
    except AssertionError as error:
        assert 'Unowned installed modification' in str(error)
    assert path.read_bytes() == foreign
print('PASS: failure before, between and after real file writes restores exact bytes/modes; unknown owner bytes survive.')
