"""Exercise the reported failures and every shared augmentation title."""
import json
from pathlib import Path
import sys
import unittest
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import check_ru_store_layout as layout


class StoreLayoutTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows, cls.aliases, cls.targets, _ = layout.text.load()
        cls.audit = ROOT / 'localization/ru/audit/store-layout-001'
        cls.fixes = json.loads((cls.audit / 'corrections.json').read_text())

    def test_complete_inventory_and_positive_controls(self):
        # Reconcile against every actual augmentation blueprint, rather than
        # assuming all native title references follow the alias convention.
        refs = set()
        for path in (ROOT / 'resource-inspection/source-data/data').glob('*.xml'):
            for node in ET.fromstring(path.read_bytes()).iter('augBlueprint'):
                title = node.find('title')
                self.assertIsNotNone(title)
                self.assertIsNotNone(title.get('id'))
                refs.add(title.get('id'))
        selected = layout.selected(self.rows)
        self.assertEqual(refs, {r['alias'] for r in selected})
        results = layout.check(self.rows, self.targets)
        self.assertEqual(len(results), 36)
        self.assertFalse([r for r in results if not r['passed']])
        for alias in ['aug_ENERGY_SHIELD_title', 'aug_ROCK_ARMOR_title']:
            self.assertTrue(next(r for r in results if r['alias'] == alias)['passed'])

    def test_original_failures_reject_width_specifically(self):
        original = dict(self.targets)
        for row in self.fixes:
            original[row['id']] = row['before']
        failed = [r for r in layout.check(self.rows, original) if not r['passed']]
        self.assertEqual({r['id'] for r in failed}, {r['id'] for r in self.fixes})
        self.assertTrue(all(r['width'] > r['budget'] and not r['missingGlyphs'] for r in failed))

    def test_only_declared_fields_changed_and_descriptions_retained(self):
        prior = json.loads((self.audit / 'prior.json').read_text())
        original_path = ROOT / 'localization/ru/generated-runs' / prior['exportSnapshot']
        layout.text.verify_exports(original_path, prior['inputBinding'])
        original = {r['id']: r['translation'] for r in map(json.loads, (original_path / 'corpus.jsonl').read_text().splitlines())}
        # Historical preservation assertions bind both immutable snapshots;
        # later authorized repairs must not invalidate an unchanged receipt.
        final = json.loads((self.audit / 'result.json').read_text())
        audited_path = ROOT / 'localization/ru/generated-runs' / final['exportSnapshot']
        layout.text.verify_exports(audited_path)
        audited = {r['id']: r['translation'] for r in map(json.loads, (audited_path / 'corpus.jsonl').read_text().splitlines())}
        changed = {key for key in audited if audited[key] != original[key]}
        self.assertEqual(changed, {r['id'] for r in self.fixes})
        self.assertEqual(len(changed), 20)
        self.assertTrue(all(audited[r['id']] == original[r['id']]
                            for r in self.rows if r['alias'].endswith('_desc')))
        self.assertEqual(self.targets[self.aliases['repair_max']['id']], 'МАКС.')


if __name__ == '__main__':
    unittest.main()
