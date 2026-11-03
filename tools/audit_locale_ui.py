"""Read-only audit of every locale against the prior Russian UI regressions.

Common Russian product fonts are an explicit diagnostic hypothesis for the
21 unwired locales. No native locale/font mapping or visual acceptance is
invented. Missing glyphs make a width unmeasurable; they are never skipped.
"""
import argparse
import collections
import csv
from datetime import datetime, timezone
import hashlib
import html
import json
from pathlib import Path
import subprocess
import sys
import unicodedata

ROOT = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--output', required=True, type=Path)
args = parser.parse_args()
OUT = args.output.resolve()
assert OUT.is_relative_to(ROOT / 'dist'), 'Keep QA artifacts in the canonical project'
assert not OUT.exists(), 'Preserve prior immutable report; choose a new output directory'
OUT.mkdir(parents=True)
sys.path.insert(0, str(ROOT / 'tools'))
import localize_text as ru
import localize_locale as multi
import check_ru_settings_layout as settings
import check_ru_hangar_layout as hangar
import check_ru_store_layout as store
from build_font_punctuation import Font, replacements

sha = lambda b: hashlib.sha256(b).hexdigest()
encode = lambda x: json.dumps(x, ensure_ascii=False, indent=2) + '\n'
cfg = json.loads((ROOT / 'localization/multilingual.json').read_text())
text_status = json.loads(subprocess.check_output([sys.executable, str(ROOT / 'tools/localization_status.py')], cwd=ROOT, text=True))
(OUT / 'text-status.json').write_text(encode(text_status))
modified = subprocess.check_output(['git', 'ls-files', '-m'], cwd=ROOT, text=True).splitlines()
baseline = dict(head=subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip(), trackedModified={p: sha((ROOT/p).read_bytes()) for p in modified})
(OUT / 'worktree-baseline.json').write_text(encode(baseline))
statuses = {r['locale']: r for r in text_status['locales']}
patched, evidence = replacements()
fonts = {}
for path, data in patched.items():
    parsed = Font(data)
    fonts[Path(path).stem] = {
        cp: (int.from_bytes(rec[12:13], 'big', signed=True), rec[8],
             int.from_bytes(rec[14:15], 'big', signed=True))
        for cp, rec in parsed.records.items()}
ru_rows, ru_aliases, ru_targets, _ = ru.load()
reference = {r['alias']: ru_targets[r['id']] for r in ru_rows}


def row_case(locale, rows, alias, target, font, budget, surface, state=None,
             scale=1, comparison_only=False):
    row = rows[alias]
    case = dict(locale=locale, id=row['id'], alias=alias, state=state,
                source=row['source'], target=target, surface=surface,
                font=font, fontHypothesis='Russian 1.1.4 common font',
                scale=scale, budget=budget, comparisonOnly=comparison_only)
    if target is None:
        case.update(status='missing-translation', width=None, missingGlyphs=[])
        return case
    width, missing = settings.measure(target, fonts[font])
    case['missingGlyphs'] = [dict(character=c, codepoint=f'U+{ord(c):04X}',
                                 name=unicodedata.name(c, 'UNNAMED')) for c in missing]
    # A partial known-glyph sum is not a width. Never report it as fitting.
    case['width'] = None if missing else width * scale
    if missing:
        case['status'] = 'missing-glyphs'
    elif '\\n' in target or '\n' in target:
        case['status'] = 'multiline-in-single-line-field'
    elif comparison_only:
        rw, rm = settings.measure(reference[alias], fonts[font])
        assert not rm
        case['russianReferenceWidth'] = rw * scale
        case['status'] = ('longer-than-russian-reference' if width > rw
                          else 'native-geometry-unverified')
    else:
        case['status'] = 'over-budget' if width * scale > budget else 'within-metric-budget'
    return case


def inspect(locale):
    if locale == 'ru':
        rows, aliases, targets, batches = ru.load()
        runtime = 'ru-vnrevival'
    else:
        _, selected, _, rows, aliases, targets, batches = multi.load(locale)
        runtime = selected['nativeRuntimeLocale']
    values = {r['alias']: targets.get(r['id']) for r in rows}
    cases = []
    def add(alias, font, budget, surface, **kwargs):
        cases.append(row_case(locale, aliases, alias, values[alias], font, budget,
                              surface, **kwargs))
    for alias, states in settings.VARIANTS.items():
        for state in states:
            template, item = values[alias], values[state]
            assembled = (template.replace('\\1', item)
                         if template is not None and item is not None else None)
            if template is not None:
                assert template.count('\\1') == 1, (locale, alias)
            cases.append(row_case(locale, aliases, alias, assembled,
                                  'JustinFont12Bold', 360, 'settings', state=state))
    for alias in ['sound_volume', 'music_volume']:
        add(alias, 'JustinFont12Bold', 138, 'settings-sound')
    short = hangar.selected(rows)
    assert len(short) == 66
    for row in short:
        add(row['alias'], 'JustinFont8', 88, 'weapon-short-name')
    for alias, budget in [('ftl_drive', 80), ('button_jump', 36),
                          ('ftl_charging', 80), ('ftl_ready', 80)]:
        add(alias, 'JustinFont8', budget, 'ftl-hud')
    titles = store.selected(rows)
    assert len(titles) == 32
    for row in titles:
        add(row['alias'], 'JustinFont12Bold', 220, 'augmentation-title')
    for alias in ['repair_one_button', 'repair_all_button']:
        add(alias, 'JustinFont12Bold', 80, 'store-repair')
    for name in ['HL1', 'HL2']:
        add('sell_box_title', name, 230, 'sale-heading', scale=3)
        # Existing Russian evidence only establishes these final labels in
        # the native frame. There is no calibrated numeric field budget.
        for alias in ['ship_rename_button', 'crewbox_rename', 'normal_button', 'start_button']:
            add(alias, name, None, 'hangar-outline-button', scale=3, comparison_only=True)
    assert len(cases) == 141
    assert len({(c['alias'], c['state'], c['font']) for c in cases}) == 141
    chars = set(''.join(targets.values())) - {'\n', '\r', '\t'}
    coverage = {}
    for name, glyphs in fonts.items():
        missing = sorted(chars - {chr(cp) for cp in glyphs})
        coverage[name] = dict(uniqueCorpusCharacters=len(chars),
                              missingCount=len(missing),
                              missingCodepoints=[f'U+{ord(c):04X}' for c in missing],
                              missingCharacters=''.join(missing),
                              binding='actual common product fonts for ru; hypothetical diagnostic for unwired locales')
    result = dict(locale=locale, nativeRuntimeLocale=runtime,
                  nativeWiring='configured' if runtime else 'not-configured',
                  translatedUnits=len(targets), totalUnits=len(rows),
                  independent=statuses[locale]['independent'],
                  inputBatches=batches, cases=cases, commonFontCorpusCoverage=coverage,
                  caseCounts=dict(collections.Counter(c['status'] for c in cases)),
                  nativeCapture='not-run', visualReview='not-run',
                  scriptChecks=('RTL/bidi/joining/mixed Latin and counters required' if locale in {'ar','fa','he'}
                                else 'shaping/marks/line breaking and native scale unverified'),
                  boundary='Width findings use Russian UI constraints and common fonts; a future locale-specific font/layout needs recalibration. No native screenshot acceptance.')
    return result


locales = ['ru', *cfg['locales']]
reports = []
for locale in locales:
    result = inspect(locale)
    (OUT / (locale + '.json')).write_text(encode(result))
    reports.append(result)
    print(locale, result['caseCounts'], flush=True)

summary_rows = []
for r in reports:
    counts = r['caseCounts']
    summary_rows.append(dict(locale=r['locale'], translated=r['translatedUnits'],
        runtime=r['nativeRuntimeLocale'], cases=len(r['cases']),
        withinMetricBudget=counts.get('within-metric-budget', 0),
        overBudget=counts.get('over-budget', 0),
        glyphBlocked=counts.get('missing-glyphs', 0),
        missingTranslations=counts.get('missing-translation', 0),
        outlineComparisons=sum(counts.get(k, 0) for k in ['native-geometry-unverified','longer-than-russian-reference']),
        outlineLongerThanRussian=counts.get('longer-than-russian-reference', 0),
        nativeVisual='not-run', independent=r['independent']))
manifest = dict(createdAt=datetime.now(timezone.utc).isoformat(),
    scope='All 22 authored FTL locales; the same settings, hangar/weapon, FTL, sale/repair and augmentation regression fields as Russian',
    localeCount=len(reports), totalCases=sum(len(r['cases']) for r in reports),
    model='gpt-6.1-sol/high; no additional model calls or agents',
    sourceInventorySha256=sha((ROOT / 'localization-assets/english.jsonl').read_bytes()),
    configurationSha256=sha((ROOT / 'localization/multilingual.json').read_bytes()),
    commonProductFonts=evidence, summary=summary_rows,
    nativeBlocker='All 21 additional nativeRuntimeLocale values are null. No locale-specific native font, shaping/bidi, build or game UI binding exists in the declared adapter.',
    actualNativeScreenshotsReviewed=0,
    limitations=['This is static preflight, not screenshot or full semantic review.',
                  'Missing glyphs make width unmeasurable; no partial widths are accepted.',
                  'Eight outline-button cases per locale are comparative only: original Russian native labels have no calibrated numeric geometry budget.',
                  'Japanese bitmap fonts and zh-Hans/black.ttf exist but have no declared bindings for the new locales. No fallback is assumed.',
                  'Multiline descriptions, language picker, main-menu textures, dynamic HUD fields and dialogue progression require native checks.',
                  'No translated source, glossary, game, profile, installer or Git state was changed.'],
    outputs={locale+'.json':sha((OUT/(locale+'.json')).read_bytes()) for locale in locales})
(OUT / 'report.json').write_text(encode(manifest))
with (OUT / 'summary.csv').open('w', newline='') as f:
    writer=csv.DictWriter(f,fieldnames=list(summary_rows[0]));writer.writeheader();writer.writerows(summary_rows)
with (OUT / 'findings.csv').open('w', newline='') as f:
    fields=['locale','surface','alias','state','font','status','width','budget','target','missingCodepoints']
    writer=csv.DictWriter(f,fieldnames=fields);writer.writeheader()
    for r in reports:
        for c in r['cases']:
            if c['status'] == 'within-metric-budget':continue
            item={k:c.get(k) for k in fields};item['missingCodepoints']=' '.join(x['codepoint'] for x in c['missingGlyphs']);writer.writerow(item)
head='| Locale | Strings | Over budget | Glyph blocked | Longer outline | Native screenshots |\n|---|---:|---:|---:|---:|---|\n'
table=''.join(f"| {r['locale']} | {r['translated']}/5496 | {r['overBudget']} | {r['glyphBlocked']} | {r['outlineLongerThanRussian']} | not run |\n" for r in summary_rows)
(OUT/'REPORT.md').write_text('# FTL multilingual UI preflight\n\n'+
    'All 22 locales, 141 cases per locale. Counts are cases: repeated settings variants and outline fonts are separate.\n\n'+head+table+
    '\nThis report diagnoses the Russian 1.1.4 common-font hypothesis. None of the other 21 native locale/font bindings is configured. Missing glyphs prevent width measurement; no missing character is ignored. Eight hangar-outline comparisons per locale have uncalibrated geometry and remain review-only. No native capture or screenshot review ran.\n\n'+
    'Source/translation files, game and player profile remain unchanged. See report.json, per-locale JSON and findings.csv for exact text, code points, budgets and hashes.\n')
# Read back the deliverable and prove the positive Russian control and the
# same-glyph negative regression before accepting the report.
assert json.loads((OUT/'report.json').read_text())['localeCount'] == 22
assert reports[0]['caseCounts'] == {'within-metric-budget':133,'native-geometry-unverified':8}
probe=row_case('ru',ru_aliases,'repair_all_button','ПОЧИНИТЬ ВСЁ','JustinFont12Bold',80,'negative-control')
assert probe['status']=='over-budget' and not probe['missingGlyphs']
probe=row_case('ru',ru_aliases,'repair_all_button','\u10FFFF','JustinFont12Bold',80,'negative-control')
assert probe['status']=='missing-glyphs' and probe['width'] is None
for name,digest in manifest['outputs'].items():assert sha((OUT/name).read_bytes())==digest
baseline=json.loads((OUT/'worktree-baseline.json').read_text())
assert subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()==baseline['head']
assert subprocess.check_output(['git','ls-files','-m'],cwd=ROOT,text=True).splitlines()==list(baseline['trackedModified'])
for p,digest in baseline['trackedModified'].items():assert sha((ROOT/p).read_bytes())==digest
print('Verified report, Russian positive control, exact negative boundaries and unchanged tracked work.',flush=True)
