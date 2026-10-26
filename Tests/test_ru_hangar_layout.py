"""Exercise full short-name inventory and unchanged full tooltip wording."""
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import check_ru_hangar_layout as layout


class HangarLayoutTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows, _, cls.targets, _ = layout.text.load()
        cls.fixes = json.loads((ROOT / 'localization/ru/audit/hangar-layout-001/corrections.json').read_text())

    def test_all_weapon_short_fields(self):
        results = layout.check(self.rows, self.targets)
        self.assertEqual(len(results), 66)
        self.assertEqual(sum(r['alias'].startswith('u') for r in results), 12)
        self.assertFalse([r for r in results if not r['passed']])

    def test_original_width_failures_and_positive_control(self):
        original = dict(self.targets)
        for row in self.fixes:
            original[row['id']] = row['before']
        results = layout.check(self.rows, original)
        failed = [r for r in results if not r['passed']]
        self.assertEqual(len(failed), 16)
        self.assertTrue(all(r['width'] > r['budget'] and not r['missingGlyphs'] for r in failed))
        self.assertTrue(next(r for r in results if r['alias'] == 'weapon_MISSILES_2_PLAYER_short')['passed'])

    def test_only_declared_short_and_button_fields_change(self):
        prior = json.loads((ROOT / 'localization/ru/audit/hangar-layout-001/prior-current.json').read_text())['acceptedInputs']
        fingerprint = layout.text.sha(json.dumps(prior, sort_keys=True, ensure_ascii=False).encode())
        path = ROOT / 'localization/ru/generated-runs' / fingerprint
        layout.text.verify_exports(path, prior)
        original = {r['id']: r['translation'] for r in map(json.loads, (path / 'corpus.jsonl').read_text().splitlines())}
        # Bind the historical delta to its immutable final snapshot. Later
        # authorized repairs may change other fields in the current corpus.
        receipt = json.loads((ROOT / 'localization/ru/audit/hangar-layout-001/result.json').read_text())
        audited_path = ROOT / 'localization/ru/generated-runs' / receipt['exportSnapshot']
        layout.text.verify_exports(audited_path)
        audited = {r['id']: r['translation'] for r in map(json.loads, (audited_path / 'corpus.jsonl').read_text().splitlines())}
        changed = {key for key in audited if audited[key] != original[key]}
        self.assertEqual(changed, {r['id'] for r in self.fixes})
        weapon_ids = {r['id'] for r in layout.selected(self.rows)}
        buttons = {r['id'] for r in self.rows if r['alias'] in
                   {'ship_rename_button', 'crewbox_rename', 'normal_button', 'start_button'}}
        self.assertTrue(changed <= weapon_ids | buttons)


if __name__ == '__main__':
    unittest.main()
