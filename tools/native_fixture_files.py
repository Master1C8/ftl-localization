"""Restore only exact old/candidate file states owned by one native fixture."""
import hashlib
import os
import tempfile
import ctypes
import errno
import shutil
from pathlib import Path


def clone_copy(source, target):
    """Independent-inode copy; use an APFS clone when both paths share a volume."""
    assert source.is_file() and not source.is_symlink() and not target.exists()
    library=ctypes.CDLL(None,use_errno=True)
    clone=library.clonefile
    clone.argtypes=[ctypes.c_char_p,ctypes.c_char_p,ctypes.c_int]
    clone.restype=ctypes.c_int
    if clone(os.fsencode(source),os.fsencode(target),0):
        code = ctypes.get_errno()
        if code != errno.EXDEV:
            raise OSError(code,os.strerror(code))
        # CrossOver may reside on another mounted volume. Keep exclusive
        # creation and independent ownership; never fall back to a hard link.
        with source.open('rb') as reader, target.open('xb') as writer:
            shutil.copyfileobj(reader,writer,length=1024*1024)
            writer.flush();os.fsync(writer.fileno())
        shutil.copystat(source,target,follow_symlinks=False)
    assert source.stat().st_ino!=target.stat().st_ino


def atomic_replace_from_file(source, path, expected):
    """Publish an immutable candidate without allocating another full archive."""
    assert path.is_file() and not path.is_symlink()
    mode=path.stat().st_mode & 0o7777
    digest=hashlib.sha256(source.read_bytes()).hexdigest()
    descriptor,name=tempfile.mkstemp(prefix='.vnrevival-cow-',dir=path.parent)
    os.close(descriptor);os.unlink(name)
    staged=Path(name)
    try:
        clone_copy(source,staged)
        os.chmod(staged,mode)
        assert hashlib.sha256(staged.read_bytes()).hexdigest()==digest,'Candidate clone differs from immutable source'
        assert hashlib.sha256(path.read_bytes()).hexdigest()==expected,'Installed file changed concurrently; preserve and reconcile'
        os.replace(staged,path)
    finally:
        if staged.exists():staged.unlink()


def atomic_replace(data, path, expected):
    """Replace only the verified task-owned version, preserving native mode."""
    assert path.is_file() and not path.is_symlink()
    mode=path.stat().st_mode & 0o7777
    with tempfile.NamedTemporaryFile(prefix='.vnrevival-multilingual-',dir=path.parent,delete=False) as stream:
        staged=Path(stream.name);stream.write(data);stream.flush();os.fsync(stream.fileno())
    try:
        os.chmod(staged,mode)
        assert hashlib.sha256(path.read_bytes()).hexdigest()==expected,'Installed file changed concurrently; preserve and reconcile'
        os.replace(staged,path)
    finally:
        if staged.exists():staged.unlink()


def restore_owned_file(path, backup, old_hash, candidate_hash, atomic_writer, atomic_file_writer=None):
    assert path.is_file() and not path.is_symlink(), 'Unrecognized installed path; preserve it'
    assert backup.is_file() and not backup.is_symlink(), 'Unrecognized backup path'
    original = backup.read_bytes()
    assert hashlib.sha256(original).hexdigest() == old_hash, 'Backup changed; preserve installed state'
    current = hashlib.sha256(path.read_bytes()).hexdigest()
    if current == old_hash:
        return 'already-original'
    assert current == candidate_hash, 'Unowned installed modification; preserve and reconcile'
    if atomic_file_writer is None:
        atomic_writer(original, path, candidate_hash)
    else:
        atomic_file_writer(backup,path,candidate_hash)
    assert hashlib.sha256(path.read_bytes()).hexdigest() == old_hash
    return 'restored-owned-candidate'
