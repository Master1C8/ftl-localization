import struct
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import ru_punctuation_runtime_review as qa
from build_ru_probe import pkg_entries


def archive(member):
    members = [('data/newEvents.xml', member), ('fonts/example.font', b'font-sentinel')]
    names = b''.join(name.encode() + b'\0' for name, _ in members)
    start, name_start = 16 + 20 * len(members) + len(names), 0
    header = bytearray(struct.pack('>4sHHII', b'PKG\n', 16, 20, len(members), len(names)))
    for name, value in members:
        header.extend(struct.pack('>IIIII', 0, name_start, start, len(value), len(value)))
        name_start += len(name) + 1
        start += len(value)
    return bytes(header) + names + b''.join(value for _, value in members)


class DeterministicTipTests(unittest.TestCase):
    def test_only_selection_is_replaced(self):
        member = b'<FTL><textList name="TIPS_LIST_PC"><text load="TIPS_LIST"/><text id="text_TIPS_LIST_PC_3"/></textList><event name="control"/></FTL>'
        original = archive(member)
        patched, evidence = qa.select_tip(original)
        after = pkg_entries(patched)
        self.assertEqual(after['fonts/example.font']['data'], b'font-sentinel')
        self.assertEqual(after['data/newEvents.xml']['data'], b'<FTL>' + evidence['qaSelection'].encode() + b'<event name="control"/></FTL>')
        self.assertEqual(pkg_entries(original)['data/newEvents.xml']['data'], member)

    def test_unknown_tip_source_is_rejected(self):
        with self.assertRaises(AssertionError):
            qa.select_tip(archive(b'<FTL><textList name="TIPS_LIST_PC"><text id="wrong"/></textList></FTL>'))

    def test_atomic_expected_state_and_overlapping_values(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'archive.dat'
            old, new = b'old', b'old-with-additions'
            path.write_bytes(old)
            qa.atomic_replace(new, path, qa.sha(old))
            self.assertEqual(path.read_bytes(), new)
            with self.assertRaises(AssertionError):
                qa.atomic_replace(b'wrong', path, qa.sha(old))
            self.assertEqual(path.read_bytes(), new)
            qa.atomic_replace(old, path, qa.sha(new))
            self.assertEqual(path.read_bytes(), old)
            self.assertEqual(list(Path(directory).iterdir()), [path])


if __name__ == '__main__':
    unittest.main()
