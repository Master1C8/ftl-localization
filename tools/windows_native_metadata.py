"""Compile source-bound UI metadata and private font resources for Windows."""
import hashlib
import json
from pathlib import Path
import xml.etree.ElementTree as ET
from native_fixture_files import clone_copy


def cpp(value):
    return json.dumps(value, ensure_ascii=False)


def prepare(root, source, config, replacements):
    texts = {}
    for path, raw in replacements.items():
        if not path.endswith('.xml'):
            continue
        tree = ET.fromstring(raw)
        for node in tree.iter('text'):
            if node.get('name'):
                texts[(node.get('language', ''), node.get('name'))] = ''.join(node.itertext())
    headings = sorted({text for (locale, key), text in texts.items() if key == 'choose_language'})
    assert len(headings) >= 23
    tip_keys = sorted(key for locale, key in texts if locale == next(iter(config['locales'].values()))['runtimeCode'] and key.startswith('text_TIPS_LIST_'))
    assert len(tip_keys) == 41
    lines = ['#pragma once', '#include "FTLCaptionRule.hpp"',
             'static constexpr int bundledFontFirst=101;',
             'static constexpr int bundledFontCount=14;',
             'struct NativeLocaleStyle {const char* code;float minimumCap;bool smallBold;float minimumBrightness;};',
             'static const NativeLocaleStyle localeStyles[] = {' + ','.join('{' + cpp(entry['runtimeCode']) + ',' + str(entry.get('smallTextMinimumCap', 0)) + ',' + ('true' if entry.get('smallTextWeight') == 'bold' else 'false') + ',' + str(entry.get('smallTextMinimumBrightness', 0)) + '}' for entry in config['locales'].values()) + '};',
             'static const char* chooserHeadings[] = {' + ','.join(map(cpp, headings)) + '};',
             'struct QAEventExpected {const char* locale; const char* text;};',
             'static const QAEventExpected qaEventExpected[] = {' + ','.join(
                 '{' + cpp(entry['runtimeCode']) + ',' + cpp(texts[(entry['runtimeCode'], 'event_START_GAME_text')]) + '}'
                 for entry in config['locales'].values()) + '};',
             'static const QAEventExpected qaEventTips[] = {' + ','.join(
                 '{' + cpp(entry['runtimeCode']) + ',' + cpp(texts[(entry['runtimeCode'], key)]) + '}'
                 for entry in config['locales'].values() for key in tip_keys) + '};',
             'struct ScopedCaption {const char* locale; FTLCaptionRule rule;};']
    specs = {key: {'width': width, 'nativeSizes': []} for key, width in config['settingsCaptionBudgets'].items()}
    specs.update(config['uiCaptionBudgets'])
    windows_layout = json.loads((root / 'App/windows-renderer-layout.json').read_bytes())
    assert windows_layout['schemaVersion'] == 1
    specs.update(windows_layout['captionOverrides'])
    missing = []
    count = 0
    parameters = {}
    captions = []
    for entry in config['locales'].values():
        locale = entry['runtimeCode']
        for key, spec in specs.items():
            value = texts.get((locale, key))
            if value is None:
                missing.append([locale, key])
                continue
            value = value.replace('\\n', '\n')
            values = [(value, spec.get('height', 0))]
            if spec.get('splitLines'):
                parts = value.split('\n')
                values += [(part, spec.get('height', 0) / len(parts)) for part in parts if part]
            for value, height in values:
                prefix, marker, suffix = value.partition('\\1')
                fields = [cpp(prefix), cpp(suffix), str(spec['width']), 'true' if marker else 'false',
                          '{' + ','.join(map(str, spec['nativeSizes'])) + '}', str(height),
                          str(spec.get('rtlPreferredCap', 0)), str(spec.get('rtlYOffset', 0)),
                          str(spec.get('alignmentBandHeight', 0)), str(spec.get('minimumBrightness', 0)),
                          str(spec.get('minimumCap', 0)),
                          '{' + ','.join('{' + cpp(code) + ',' + str(cap) + '}' for code, cap in spec.get('minimumCapByRuntimeCode', {}).items()) + '}',
                          '{' + ','.join(map(cpp, spec.get('runtimeCodes', []))) + '}']
                # Store text as plain static data and share the small parameter
                # table. Thousands of nontrivial aggregate temporaries in one
                # generated function make GCC's exception cleanup very costly.
                parameter_key = tuple(fields[2:])
                if parameter_key not in parameters:
                    parameters[parameter_key] = len(parameters)
                captions.append('{' + ','.join([cpp(locale), fields[0], fields[1], str(parameters[parameter_key])]) + '},')
                count += 1
    assert not missing, missing
    lines += ['static const FTLCaptionRule captionParameters[] = {']
    lines += ['{"","",' + ','.join(key) + '},' for key in parameters]
    lines += ['};',
              'struct CaptionText {const char* locale;const char* prefix;const char* suffix;unsigned parameters;};',
              'static const CaptionText captionTexts[] = {']
    lines += captions
    lines += ['};',
              'inline const std::vector<ScopedCaption>& compiledCaptions(){',
              'static const std::vector<ScopedCaption> rules = [](){',
              'std::vector<ScopedCaption> result;',
              'result.reserve(sizeof(captionTexts)/sizeof(*captionTexts));',
              'for(const auto& text:captionTexts){',
              'FTLCaptionRule rule=captionParameters[text.parameters];',
              'rule.prefix=text.prefix;rule.suffix=text.suffix;',
              'result.push_back({text.locale,std::move(rule)});',
              '}', 'return result;', '}(); return rules;', '}']
    lines += ['#ifdef FTL_BATCH_QA',
              'struct QABatchText {const char* locale;const char* key;const char* text;};',
              'static const QABatchText qaBatchHeadings[] = {']
    lines += ['{' + ','.join(map(cpp, [entry['runtimeCode'], 'choose_language', texts[(entry['runtimeCode'], 'choose_language')]])) + '},'
              for entry in config['locales'].values()]
    lines += ['};', 'static const QABatchText qaBatchTooltips[] = {']
    lines += ['{' + ','.join(map(cpp, [locale, key, value])) + '},'
              for (locale, key), value in sorted(texts.items())
              if key.startswith('weapon_') and key.endswith('_desc') and len(value) >= 20]
    lines += ['};', '#endif']
    (source / 'FTLWindowsCaptions.hpp').write_text('\n'.join(lines) + '\n')
    clone_copy(root / 'native/FTLCaptionRule.hpp', source / 'FTLCaptionRule.hpp')
    clone_copy(root / 'native/FTLTextContrast.hpp', source / 'FTLTextContrast.hpp')
    font_root = root / 'native/windows/fonts'
    manifest = json.loads((font_root / 'manifest.json').read_bytes())
    assert len(manifest['fonts']) == 14
    target = source / 'fonts'
    target.mkdir()
    resources = []
    for index, row in enumerate(manifest['fonts'], 101):
        path = font_root / row['file']
        assert hashlib.sha256(path.read_bytes()).hexdigest() == row['sha256']
        clone_copy(path, target / row['file'])
        resources.append(f'{index} RCDATA "fonts/{row["file"]}"')
    (source / 'fonts.rc').write_text('\n'.join(resources) + '\n')
    for name in ['manifest.json', 'OFL-Noto.txt', 'OFL-NotoCJK.txt', 'NOTICES.txt']:
        clone_copy(font_root / name, target / name)
    return {'captionKeys': len(specs), 'compiledRules': count, 'missing': missing,
            'fonts': len(manifest['fonts']), 'fontManifestSha256': hashlib.sha256((font_root / 'manifest.json').read_bytes()).hexdigest()}
