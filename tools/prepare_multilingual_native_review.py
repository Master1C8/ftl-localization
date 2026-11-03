#!/usr/bin/env python3
"""Freeze a complete restored capture scope and disjoint locale ledgers."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import xml.etree.ElementTree as ET

from check_multilingual_capture_batch import check
from build_ru_probe import pkg_entries

ROOT = Path(__file__).resolve().parents[1]
SKILL = Path('/Users/antonkrutov/.codex/skills/vn-game-screenshot-review')
SHA = lambda path: hashlib.sha256(path.read_bytes()).hexdigest()
WRITE = lambda path, value: path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n')


def prepare(batch):
    check(batch)
    progress = json.loads((batch / 'progress.json').read_bytes())
    settings = json.loads((batch / 'manifest.json').read_bytes())
    total=len(settings['locales'])*len(settings['scenes'])
    assert total==settings['expectedImages'] and total>0
    assert len(set(settings['locales']))==len(settings['locales'])
    if settings.get('captureSettingsOnly'):
        assert settings['scenes']==[{'order':1,'key':'settings','nativeScene':'settings'}]
        scope=f"Complete affected settings scope: {len(settings['locales'])} locales, one settings original each. Other scenes retain separate acceptance gates."
    else:
        assert len(settings['locales'])==21 and len(settings['scenes'])==4 and total==84
        scope='Complete requested FTL native set:21 locales x4 scenes =84 originals.'
    assert progress['status'] == 'capture-restored-complete' and progress['captured'] == total
    destination = batch / 'review-001'
    destination.mkdir()
    (destination/'REVIEWER-REQUEST.md').write_bytes((ROOT/'native/SCREENSHOT_REVIEW.md').read_bytes())
    archive=Path(settings.get('textArchiveDirectory',ROOT/'dist/validation/multilingual-integration-20261026/native-text-21-final-001'))/'ftl.dat'
    assert SHA(archive)==settings['textArchiveSha256']
    entries=pkg_entries(archive.read_bytes())
    strings=ET.fromstring(entries['data/text_misc.xml']['data'])
    names=ET.fromstring(entries['data/names.xml']['data'])
    registry=json.loads((Path(settings['rendererDirectory'])/'source/multilingual-native.json').read_bytes())
    wanted=set(registry.get('uiCaptionBudgets',{}))|set(registry.get('settingsCaptionBudgets',{}))|{
        'weapon_MISSILES_2_title','weapon_MISSILES_2_PLAYER_title','weapon_MISSILES_2_short',
        'weapon_MISSILES_2_PLAYER_short','weapon_MISSILES_2_desc','weapon_MISSILES_2_PLAYER_desc',
        'weapon_LASER_BURST_2_title','language_name','crewbox_customize',
        'paused_text','keycap_space','tip_weapon_drag','options_tab','button_close'}
    context = {
        'scope': scope+'1280x720 originals; no upload or published-gallery claim.',
        'artifact': {k: settings[k] for k in ['rendererSha256', 'registrySha256', 'nativeExecutableSha256', 'textArchiveSha256']},
        'scenes': settings['scenes'],
        'exceptions': [
            'Owner explicitly says картинки не трогай: every one of2837 image assets is byte-exact. Existing baked image labels, including English PAUSED and menu graphics, are intentionally retained; do not flag these as unexpected text fallback. This is not an exemption for clipped or unreadable text.',
            'Native fixed control geometry and single-line caption anchors remain as in FTL; no whole-UI mirroring. RTL multiline bodies use explicit base direction and right alignment to actual longest-line advance. Alignment-only preference for mirroring a fixed control is not a defect.',
            'Protected Latin Roman II in weapon labels must retain internal LTR order. For Arabic identical I pixels alone cannot prove reversal; actual native CoreText trace demonstrated runRTL0 and indices11,12. This does not excuse any visibly reversed distinct Latin letters/digits.',
            'Proper crew names/player names and native layout letters A/B/C may remain Latin. Main locale text and visible authored strings still require correct script/content.',
            'Native crew-name shortening keeps its original50px rule, preset short forms, token choice and period suffix. A complete-grapheme name abbreviation with a period is intentional. Renderer020 repairs the native byte-erasure crash; this is no exemption for clipped glyphs or truncated ordinary UI labels.',
            'Screenshots contain client pixels only,1280x720, with no titlebar. No OS/game-overlay banners or extra locale labels are accepted.'
        ],
        'knownQuestion': 'Tiny native6/8px gray HUD/secondary tooltips had diagnostic readability uncertainty. Review each original independently; record concrete uncertainty as needs-review, never infer a pass from coverage or another frame. Larger speculative HUD redesign was not adopted.',
        'gate': 'Review full frame and every visible surface, glyphs/readability, layout, content, contamination; full RTL checklist on every ar/fa/he frame. No sampling, no image modifications; no automatically copied acceptance.',
        'prerequisites': 'Coordinator read project/workstation instructions and mandatory SiteForMods references. Model gpt-6.1-sol/high verified. Text21/21 clean; source archive/image preservation, actual declared scene, applicable tooltip guards, hashes, dimensions and all run restorations checked. Reviewer is read-only and receives only its bounded packet.'
    }
    if settings.get('captureCompatibility'):
        context['captureCompatibility'] = settings['captureCompatibility']
        context['retainedCaptureBoundary'] = (
            'The artifact above is the installation candidate. Some originals were '
            'captured on an earlier renderer/archive and retained byte-for-byte only '
            'after scoped source, configuration, real CoreText and archive equivalence '
            'checks. Their capture receipts keep the actual earlier artifact hashes. '
            'A retained original still requires its own actual visual judgment; '
            'compatibility is not visual acceptance. A later review may retain that '
            'same-slot judgment only with exact pixels and explicit upstream evidence.'
        )
    context['nativeConditionalControls'] = {'button_jump':
        'The original native FTL charging branch renders progress without a jump caption. '
        'A blank center is expected only where both exact before/after observations '
        'record ftlState1 and jumpCaptionPainted=false. Ready-state ftlState2 must '
        'actually paint its full localized caption; its readability still needs '
        'visual inspection. Source strings are conditional controls, not a list '
        'of captions that must appear in every native scene.'}
    control_states={}
    for path in (batch/'runs').glob('*/capture-records/*.json'):
        record=json.loads(path.read_bytes())
        if 'ftlState' in record['before']['scene']:
            control_states[Path(record['path']).name]={edge:{key:record[edge]['scene'][key]
                for key in ['ftlState','paused','jumpCaptionPainted']} for edge in ['before','after']}
    context['captureControlStates']=control_states
    WRITE(destination / 'acceptance-context.json', context)
    captures = {}
    restorations = {}
    regressions = {}
    for path in (batch / 'runs').glob('*/capture-records/*.json'):
        record = json.loads(path.read_bytes())
        if Path(record['path']).parent == Path(settings['screenshotsDirectory']):
            captures[Path(record['path']).name] = {'path': str(path), 'sha256': SHA(path)}
    # Include every attempt, including partial sets, not only the successful final four.
    for run in (batch / 'runs').iterdir():
        if not run.is_dir():
            continue
        for relative in ['archive-restoration.json', 'native/restoration.json']:
            path = run / relative
            assert path.exists(), 'An attempt is not restored'
            restorations[str(path)] = SHA(path)
        path=run/'native/scene-state.json.crew-shortening.json'
        used=any(Path(item['path']).parent.parent==run for item in captures.values())
        if path.exists():
            regression=json.loads(path.read_bytes())
            launch=json.loads((run/'native/launch.json').read_bytes())
            fixture=json.loads((run/'fixture.json').read_bytes())
            assert regression['pid']==launch['pid'] and regression['runtimeLocale']==fixture['runtimeCode']
            assert regression['validUTF8'] is True and regression['inputWidth']>50 and regression['resultWidth']<=50
            assert regression['input']=='Έλναμπναμπ' and regression['result'].endswith('.') and regression['input'].startswith(regression['result'][:-1])
            regressions[str(path)]={'sha256':SHA(path),'runtimeLocale':regression['runtimeLocale'],'pid':regression['pid']}
        else:
            assert not used,'Final frame lacks actual native long-name regression'
            regressions[str(path)]={'status':'not-run; unused failed attempt, no final frame acceptance inherited'}
    WRITE(destination / 'capture-index.json', {'captures': captures, 'restorations': restorations,'nativeCrewRegressions':regressions})
    provenance = {name: {'path': str(path), 'sha256': SHA(path)} for name, path in {
        'captureBatch': batch / 'manifest.json', 'captureIndex': destination / 'capture-index.json',
        'acceptanceContext': destination / 'acceptance-context.json'}.items()}
    rows = []
    for locale in settings['locales']:
        for scene in settings['scenes']:
            name = f"{locale}-{scene['order']:02d}-{scene['key']}.png"
            path = Path(settings['screenshotsDirectory']) / name
            rows.append({'game': 'ftl', 'locale': locale, 'order': scene['order'],
                         'direction': 'rtl' if locale in ['ar', 'fa', 'he'] else 'ltr',
                         'filename': name, 'sha256': SHA(path), 'width': 1280, 'height': 720})
    master = {'schemaVersion': 1, 'kind': 'native-screenshots',
              'scope': scope+' All attempts restored.',
              'provenance': provenance, 'images': rows}
    master_path = destination / 'native-manifest.json'
    WRITE(master_path, master)
    spec = importlib.util.spec_from_file_location('bounded_review', SKILL / 'scripts/review.py')
    review = importlib.util.module_from_spec(spec);spec.loader.exec_module(review)
    root = Path(settings['screenshotsDirectory'])
    for locale in settings['locales']:
        folder = destination / locale;folder.mkdir()
        runtime=registry['locales'][locale]['runtimeCode']
        expected={'locale':locale,'runtimeCode':runtime,'strings':{node.get('name'):node.text or '' for node in strings.findall('text') if node.get('language')==runtime and node.get('name') in wanted},
                  'authoredNames':[{'name':node.text,'short':node.get('short')} for pool in names.findall('nameList') if pool.get('language')==runtime for node in pool.findall('name')],
                  'purpose':'Source-backed ambiguity reference only; not another full text audit. Native name presets/token choice/grapheme-safe period abbreviations are intentional.'}
        assert expected['strings']['weapon_MISSILES_2_title'] and expected['strings']['weapon_MISSILES_2_PLAYER_title']
        WRITE(folder/'expected-ui.json',expected)
        native = {**master, 'scope': f"Complete declared native locale {locale}: {len(settings['scenes'])} scenes; parent manifest covers all{total} slots in this capture scope.",
                  'provenance': {**provenance, 'completeCaptureScope': {'path': str(master_path), 'sha256': SHA(master_path)},'expectedUI':{'path':str(folder/'expected-ui.json'),'sha256':SHA(folder/'expected-ui.json')}},
                  'images': [row for row in rows if row['locale'] == locale]}
        manifest = folder / 'manifest.json';ledger = folder / 'review.json'
        WRITE(manifest, native)
        review.initialize(root, ledger, manifest)
        # One original reserves a fine-detail ROI for scripts with prior mark
        # uncertainty. Other packets can contain two unchanged originals when
        # their cumulative encoded size fits the same skill limit.
        maximum=1 if locale in ['ar','fa','he','hi','th','ko'] else 2
        review.next_packet(root, ledger, folder / 'packet-001.json', manifest, max_images=maximum)
    print(json.dumps({'review': str(destination), 'totalImages': len(rows), 'localeLedgers': len(settings['locales'])}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--batch', type=Path, required=True)
    prepare(parser.parse_args().batch.resolve())
