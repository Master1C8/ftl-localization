#!/usr/bin/env python3
"""Run the existing protected native runner with one deterministic QA tip.

Only random tip selection is replaced. Font, text-table and executable bytes
are exactly the installed product. The product archive is restored after exit,
independently of the model, under the existing installer lock. This is a QA
fixture, not the delivered archive; the fixture receipt records that boundary.
"""
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import struct
import tempfile

import ru_acl_runtime_review as native

ROOT = Path(__file__).resolve().parents[1]
QA = ROOT / 'dist/validation/ru-punctuation-20261026'
sha = lambda b: hashlib.sha256(b).hexdigest()


def select_tip(original):
    _, _, _, count, names_size = struct.unpack_from('>4sHHII', original)
    names = original[16 + count * 20:16 + count * 20 + names_size]
    found = []
    for i in range(count):
        _, flags, start, length, plain = struct.unpack_from('>IIIII', original, 16 + i * 20)
        pos = flags & 0xffffff
        name = names[pos:names.index(b'\0', pos)].decode()
        if name == 'data/newEvents.xml':
            assert flags >> 24 == 0 and length == plain
            found.append((i, start, length))
    assert len(found) == 1
    index, start, length = found[0]
    member = original[start:start + length]
    pattern = rb'<textList name="TIPS_LIST_PC">.*?</textList>'
    groups = list(re.finditer(pattern, member, re.S))
    assert len(groups) == 1 and b'<text id="text_TIPS_LIST_PC_3"/>' in groups[0].group()
    replacement = b'<textList name="TIPS_LIST_PC"><text id="text_TIPS_LIST_PC_3"/></textList>'
    changed = member[:groups[0].start()] + replacement + member[groups[0].end():]
    result = bytearray(original)
    result.extend(bytes(-len(result) % 4))
    at = len(result)
    result.extend(changed)
    header = 16 + index * 20 + 8
    struct.pack_into('>III', result, header, at, len(changed), len(changed))
    assert result[:header] == original[:header]
    assert result[header + 12:len(original)] == original[header + 12:]
    return result, {'member': 'data/newEvents.xml', 'beforeSha256': sha(member), 'afterSha256': sha(changed),
                    'originalSelection': groups[0].group().decode(), 'qaSelection': replacement.decode(),
                    'boundary': 'Only random tip selector replaced; same existing PC_3 target string, product fonts and native renderer.'}


def atomic_replace(data, path, expected):
    mode = path.stat().st_mode & 0o7777
    with tempfile.NamedTemporaryFile(prefix='.vnrevival-punctuation-', dir=path.parent, delete=False) as stream:
        staged = Path(stream.name)
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    try:
        os.chmod(staged, mode)
        assert sha(path.read_bytes()) == expected, 'Archive changed concurrently; preserve and reconcile'
        os.replace(staged, path)
    finally:
        if staged.exists():
            staged.unlink()


def main():
    fixture = QA / 'fixture'
    assert not fixture.exists() and not native.pids(), 'Existing fixture/session must be reconciled first'
    fixture.mkdir()
    archive = native.GAME / 'Contents/Resources/ftl.dat'
    assert not archive.is_symlink()
    lock = (native.GAME.parent / '.vnrevival-ftl-ru/install.lock').open('a')
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    manifest = json.loads((ROOT / 'Sources/FTLTranslationInstaller/Resources/ModPayload/manifest.json').read_bytes())
    product = archive.read_bytes()
    expected = manifest['expectedInstalledArchiveSha256']
    assert sha(product) == expected
    backup = fixture / 'product-ftl.dat'
    try:
        os.link(archive, backup)
    except OSError:
        shutil.copyfile(archive, backup)
    assert sha(backup.read_bytes()) == expected
    qa_archive, detail = select_tip(product)
    qa_hash = sha(qa_archive)
    (fixture / 'fixture.json').write_text(json.dumps(dict(productSha256=expected, qaSha256=qa_hash,
        productBackup=str(backup), selection=detail, sameFontAndTextMembers=True,
        runnerSha256=sha(Path(native.__file__).read_bytes())), indent=2) + '\n')
    atomic_replace(qa_archive, archive, expected)
    del qa_archive
    native.RUN = QA / 'native'
    native.QA_HOME = native.RUN / 'profile-home'
    native.PROFILE = native.QA_HOME / 'Library/Application Support/FasterThanLight'
    try:
        native.main()
    finally:
        assert not native.pids(), 'Native process still live; retain QA archive and backup for reconciliation'
        assert sha(backup.read_bytes()) == expected
        atomic_replace(backup.read_bytes(), archive, qa_hash)
        assert sha(archive.read_bytes()) == expected
        (fixture / 'restoration.json').write_text(json.dumps(dict(productArchiveRestored=True,
            sha256=expected, gameStopped=True, qaSelectionNotDelivered=True), indent=2) + '\n')
        print('Exact product archive restored; deterministic selection was QA-only.', flush=True)


if __name__ == '__main__':
    main()
