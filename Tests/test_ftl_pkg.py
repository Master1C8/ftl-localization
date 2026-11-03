"""Verify against all original native hashes and independent index lookup."""
import bisect
import hashlib
from pathlib import Path
import struct
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from build_ru_probe import GAME, pkg_entries
from ftl_pkg import append_members, index_records, path_hash

original = (GAME.parent / '.vnrevival-ftl-ru/original-2f2d7107ced7498af188016fc2944e29572d9065119482803e094fc80b306b1d.dat').read_bytes()
assert hashlib.sha256(original).hexdigest() == '2f2d7107ced7498af188016fc2944e29572d9065119482803e094fc80b306b1d'
assert append_members(original, {}) == original
_, baseline = index_records(original)
assert len(baseline) == 3218
added = {'img/loc-qa-vnrevival/new-resource.png': b'isolated synthetic package-member probe',
         'img/loc-qa-vnrevival/Second.png': b'second independent resource'}
output = append_members(original, added)
_, records = index_records(output)
hashes = [r[1] for r in records]

def lookup(path):
    digest = path_hash(path)
    index = bisect.bisect_left(hashes, digest)
    while index < len(records) and records[index][1] == digest:
        name, _, _, start, length, _ = records[index]
        if name.encode().lower() == path.encode().lower():
            return output[start:start + length]
        index += 1
    return None

for path, entry in pkg_entries(original).items():
    assert lookup(path) == entry['data']
for path, data in added.items():
    assert lookup(path.upper()) == data
assert lookup('img/loc-qa-vnrevival/missing.png') is None
for collision in [{'IMG/LOC-QA-VNREVIVAL/SECOND.PNG': b'x'}, {'img/Text_pause1.png': b'x'}]:
    try:
        append_members(output, collision)
        raise RuntimeError('Case-fold collision accepted')
    except AssertionError as error:
        assert 'Existing resources' in str(error)
print('PASS: 3218 real native hashes, byte-exact no-op/preserved members, added case-insensitive lookup and collision rejection.')
