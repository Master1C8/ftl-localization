"""Exercise real shipped font metrics, original regressions and enum coverage."""
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import check_ru_settings_layout as layout


class SettingsLayoutTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        rows, _, targets, _ = layout.text.load()
        cls.values = {r['alias']: targets[r['id']] for r in rows}
        cls.glyphs = layout.metrics(layout.FONT.read_bytes())

    def test_final_all_settings_variants(self):
        results = layout.check(self.values, self.glyphs)
        self.assertEqual(len(results), 27)
        self.assertFalse([r for r in results if not r['passed']])

    def test_original_defects_are_rejected_at_intended_boundaries(self):
        original = dict(self.values)
        for row in json.loads((ROOT / 'localization/ru/audit/settings-layout-001/corrections.json').read_text()):
            original[row['alias']] = row['before']
        results = layout.check(original, self.glyphs)
        by_key = {(r['alias'], r['state']): r for r in results}
        for key in [('show_paths', 'enabled'), ('event_choice', 'event_choice_brief_delay'),
                    ('event_choice', 'event_choice_disable_hotkeys'), ('sound_volume', None),
                    ('music_volume', None)]:
            row = by_key[key]
            self.assertFalse(row['missingGlyphs'])
            self.assertGreater(row['width'], row['budget'])
            self.assertFalse(row['passed'])
        self.assertIn('—', by_key['fullscreen', 'fullscreen_1']['missingGlyphs'])
        self.assertTrue(by_key['v_sync', 'on']['passed'])

    def test_negative_bearing_and_missing_glyph(self):
        self.assertEqual(self.glyphs[ord('л')][0], -1)
        self.assertEqual(layout.measure('Громкость музыки', self.glyphs), (160, []))
        self.assertEqual(layout.measure('—', self.glyphs)[1], ['—'])


if __name__ == '__main__':
    unittest.main()
