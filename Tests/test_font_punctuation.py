"""Exercise the actual native font repair, source anomalies and preservation."""
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import build_font_punctuation as patch


class PunctuationFontTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.patched, cls.evidence = patch.replacements()
        cls.policy = json.loads(patch.POLICY.read_bytes())

    def test_every_required_punctuation_has_ink(self):
        self.assertEqual(len(self.patched), 9)
        self.assertEqual(sum(len(r['addedCodepoints']) for r in self.evidence), 35)
        for value in self.patched.values():
            font = patch.Font(value)
            for cp in self.policy['requiredCodepoints']:
                self.assertTrue(any(map(any, font.bitmap(cp))))

    def test_all_original_records_and_pixels_survive(self):
        for path, value in self.patched.items():
            old = (ROOT / 'resource-inspection/source-data' / path).read_bytes()
            font = patch.verify_preservation(old, value, self.policy['requiredCodepoints'])
            self.assertEqual(font.emit(), value)

    def test_original_dash_gap_is_the_intended_negative_boundary(self):
        original = patch.Font((patch.SOURCE / 'JustinFont12Bold.font').read_bytes())
        self.assertNotIn(0x2013, original.records)
        self.assertNotIn(0x2014, original.records)
        self.assertIn(ord('1'), original.records)
        self.assertIn(ord('4'), original.records)
        fixed = patch.Font(self.patched['fonts/JustinFont12Bold.font'])
        self.assertGreater(fixed.records[0x2013][8], fixed.records[ord('-')][8])
        self.assertGreater(fixed.records[0x2014][8], fixed.records[0x2013][8])

    def test_source_order_and_duplicate_lower_quote_are_preserved(self):
        original = patch.Font((patch.SOURCE / 'HL1.font').read_bytes())
        fixed = patch.Font(self.patched['fonts/HL1.font'])
        cp = lambda rec: int.from_bytes(rec[:4], 'big')
        self.assertEqual(sum(cp(r) == 0x201E for r in original.record_list), 2)
        self.assertEqual([r for r in fixed.record_list if cp(r) in original.records], original.record_list)
        ordered = patch.Font(self.patched['fonts/JustinFont12Bold.font'])
        self.assertEqual([cp(r) for r in ordered.record_list], sorted(cp(r) for r in ordered.record_list))

    def test_noop_and_second_application_are_byte_identical(self):
        for path, value in self.patched.items():
            original = (ROOT / 'resource-inspection/source-data' / path).read_bytes()
            self.assertEqual(patch.Font(original).emit(), original)
            font = patch.Font(value)
            self.assertEqual(patch.add_missing(font, self.policy['requiredCodepoints']), [])
            self.assertEqual(font.emit(), value)


if __name__ == '__main__':
    unittest.main()
