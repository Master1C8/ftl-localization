#!/usr/bin/env python3
"""Reproduce bounded native caption rules from the canonical field selectors."""
import argparse
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import localize_locale as text
import check_ru_hangar_layout as hangar
import check_ru_store_layout as store


def rules():
    _, _, _, rows, _, _, _ = text.load('es-419')
    inline = json.loads((ROOT / 'Sources/FTLTranslationInstaller/Resources/ModPayload/manifest.json').read_bytes())['nativeInlineIdBindings']
    inline = {r['id']: r['key'] for r in inline}
    result = {
        'start_button': {'width': 160, 'nativeSizes': [48], 'evidence': 'pilot-native-005 independent native button bounds x1066..1249, reserve23px'},
        'ship_rename_button': {'width': 96, 'nativeSizes': [24], 'evidence': 'pilot-native-005 independent native button bounds x0..116, reserve20px'},
        'button_delete_profile': {'width': 120, 'height': 64, 'splitLines': True, 'nativeSizes': [36], 'evidence': 'Hosted review found Dutch and Filipino split-line captions reaching inner borders. Independent Dutch source-PNG/WebP comparison confirms the source defect: visible inner field is approximately134px, while the second-line ink spans approximately137px. The161px sprite includes transparent/shadow/bevel margins and is not the usable caption field. Fit the complete logical caption and native split-line consumers to120px, reserving approximately14px inside the observed inner field. Preserve authored text, control anchors and every image byte. New native and delivered-image review is required; this budget is not visual acceptance.'},
        'options_tab': {'width': 156, 'nativeSizes': [24], 'evidence': 'Renderer-020 Ukrainian settings title at x260..447 reaches sloping tab borders. Reserve padding at both ends of the centered native title; exclude larger escape-menu/title roles.'},
        'button_close': {'width': 360, 'height': 32, 'nativeSizes': [36], 'evidence': 'Hindi settings original and renderer022 independent recheck: lower glyph strokes touch the inner bottom outline of the native42px-high Close button (y438..480). Fit complete fallback-font line within32px, retaining10px vertical padding; keep native button geometry and caption meaning.'},
        'equipment_no_system': {'width': 536, 'nativeSizes': [36], 'evidence': 'renderer-020 Greek final native hangar/equipment review: complete status overflowed both drone fields. Narrower hangar field x383..943 is560px; retain24px total padding. Equipment field x211..798 is587px. Fit the complete caption at the shared native36 role, without changing translation or image assets.'},
        'crewbox_customize': {'width': 96, 'height': 24, 'alignmentBandHeight': 20, 'minimumCap': 10.25, 'minimumCapByRuntimeCode': {'hi-vnrevival':12,'el-vnrevival':12}, 'nativeSizes': [11], 'minimumBrightness': 0.75, 'evidence': 'Native100px control permits96px advance and24px height, aligned above20px band. Independent text-reviewed adaptations: shorter equivalent Hindi caption and complete Greek title-case noun with proper tonos permit12px preference within the same measured width/height bounds. Other locales retain10.25px. Preserve all logical characters, native geometry, hue/alpha and image bytes; no diacritic stripping. Actual native readability remains a separate gate.'},
        'weapons_label': {'width': 88, 'nativeSizes': [24], 'runtimeCodes': ['bg-vnrevival'], 'evidence': 'Two native Bulgarian reviews confirm the104.986px weapons heading is clipped by the autofire-button border. Fit the complete heading to88px at its actual native24 role, preserving the control and every letter. This locale scope leaves other accepted headings unchanged.'},
    }
    for selected, width, evidence in [
        (hangar.selected(rows), 88, 'Verified100px hangar/equipment weapon card; retain12px borders and padding; tooltip title size24 excluded'),
        (store.selected(rows), 220, 'Verified235px augmentation field,15px padding; larger tooltip title role excluded'),
    ]:
        for row in selected:
            key = row['alias'] if row['file'].startswith('data/text_') else inline[row['id']]
            assert key not in result
            result[key] = {'width': width, 'nativeSizes': [12], 'evidence': evidence}
            if width==88:
                result[key]['height']=30
                result[key]['evidence']+='; renderer023 Korean native55px-wrapped HUD regression crossed pictogram band. Retain at most30px for the complete caption; bounded font fit preserves all characters across wrap transitions.'
    for key in ['repair_one_button', 'repair_all_button']:
        result[key] = {'width': 80, 'nativeSizes': [12], 'evidence': 'Verified100px repair label cell,20px padding'}
    for key in ['ftl_drive', 'ftl_charging', 'ftl_ready']:
        result[key] = {'width': 80, 'nativeSizes': [11, 12], 'evidence': 'Existing native HUD width contract; excludes larger title/button font roles'}
        result[key]['minimumBrightness']=0.85
        result[key]['alignmentBandHeight']=12
        result[key]['evidence']+='; renderer025 Korean dimmed equipment header/status remained uncertain after neutral-gray floor0.55. Use0.85 only for these small drive captions; preserve alpha and native colored states.'
    result['ftl_drive']['height']=20
    result['ftl_drive']['alignmentBandHeight']=12
    result['ftl_drive']['evidence']+='; renderer025 height12 shrank Korean header to cap6.59744. Permit20px actual glyph height above the native12px alignment band, shifting only excess height upward so the jump control remains clear.'
    result['button_jump'] = {'width': 80, 'nativeSizes': [24], 'evidence': 'Renderer-020 Dutch final review: SPRINGEN116.509px overflows native jump control x515..623. Exact renderer trace is font12/native24, not native11/12; target80px retains28px total padding. Indonesian LOMPAT88.4302px is a neighboring uncertain case. Preserve original control geometry and fit the complete label.'}
    assert len(result) == 112
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    path = ROOT / 'App/multilingual-native.json'
    config = json.loads(path.read_bytes())
    expected = rules()
    if args.write:
        config['uiCaptionBudgets'] = expected
        for code, entry in config['locales'].items():
            entry['smallTextRaster'] = 'antialiased'
            entry['smallTextWeight'] = 'bold'
            entry['smallTextMinimumCap'] = 10 if code in {'ko', 'zh-TW'} else 9
            entry['smallTextMinimumBrightness'] = 0.75 if code=='sr' else 0.55
            if code in {'bg','sr'}:entry['fitSingleWordCaptions']=True
            else:entry.pop('fitSingleWordCaptions',None)
            entry.pop('smallTextFontFaces',None)
        path.write_text(json.dumps(config, ensure_ascii=False, indent=2) + '\n')
    assert config['uiCaptionBudgets'] == expected
    assert len(config['locales']) == 21
    for locale, entry in config['locales'].items():
        expected_faces = ({'regular': 'PingFangTC-Regular', 'bold': 'PingFangTC-Semibold'} if locale == 'zh-TW'
                          else {'regular': 'Helvetica', 'bold': 'Helvetica-Bold'})
        assert entry['fontFaces'] == expected_faces, locale
        assert entry.get('smallTextFontFaces') is None,locale
        assert entry['paragraphDirection'] == ('rtl' if locale in {'ar', 'fa', 'he'} else 'ltr'), locale
        assert entry['smallTextRaster'] == 'antialiased', locale
        assert entry['smallTextWeight'] == 'bold', locale
        assert entry['smallTextMinimumCap'] == (10 if locale in {'ko', 'zh-TW'} else 9), locale
        assert entry['smallTextMinimumBrightness'] == (0.75 if locale=='sr' else 0.55), locale
        assert entry.get('fitSingleWordCaptions',False)==(locale in {'bg','sr'}),locale
    print(json.dumps({'captionRules': len(expected), 'explicitFontLocales': len(config['locales']),
                      'boundary': 'Configuration/selector checks only; per-script native readability separate.'}))
