#!/usr/bin/env python3
"""Inventory the complete union of official localized PNG resources, no redraws."""
import argparse
from collections import defaultdict
import hashlib
import io
import json
from pathlib import Path
import sys
from PIL import Image

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from build_ru_probe import GAME, pkg_entries
import localize_locale as text

SOURCE_SHA = '2f2d7107ced7498af188016fc2944e29572d9065119482803e094fc80b306b1d'
sha = lambda raw: hashlib.sha256(raw).hexdigest()


def bindings():
    result = {'Text_pause1.png': ['paused'], 'Text_pause2.png': ['paused'],
              'autopause.png': ['auto_paused', 'auto_paused_text'],
              'customizeUI/advanced_warning.png': ['hangar_advanced_warning'],
              'ipad/pause.png': ['button_pause'], 'main_menus/Loading_main.png': ['loading'],
              'map/map_fuel_text_nofuel.png': ['map_nofuel'],
              'map/map_fuel_text_waiting.png': ['map_waiting'],
              'numbers/text_miss.png': ['miss'], 'numbers/text_resist.png': ['resist']}
    for image, alias in [('continue', 'continue'), ('start', 'newgame'), ('tutorial', 'tutorial'),
                         ('stats', 'stats'), ('options', 'options'), ('credits', 'credits'), ('quit', 'quit')]:
        for state in ['off', 'on', 'select2']:
            result[f'main_menus/{image}_{state}.png'] = ['mainmenu_' + alias]
    for image, title, body in [
        ('crewselection', 'crew', 'crew'), ('doors', 'door', 'door'), ('hacking', 'hacking', 'hacking'),
        ('mind', 'mind', 'mind'), ('roomselection', 'room', 'room'), ('target', 'targeting', 'targeting'),
        ('target_beam', 'targeting', 'targeting_text_beam'),
        ('teleport_arrive', 'teleport', 'teleport_text_in'), ('teleport_leave', 'teleport', 'teleport_text_out')]:
        body_key = 'paused_' + body if '_text_' in body else 'paused_' + body + '_text'
        result['pause_' + image + '.png'] = ['paused_' + title, body_key]
    assert len(result) == 40
    return result


def metadata(raw):
    image = Image.open(io.BytesIO(raw))
    assert image.format == 'PNG'
    rgba = image.convert('RGBA')
    alpha = rgba.getchannel('A')
    rows = [y for y in range(image.height) if alpha.crop((0, y, image.width, y + 1)).getbbox()]
    bands = []
    for y in rows:
        if bands and y == bands[-1][1]: bands[-1][1] = y + 1
        else: bands.append([y, y + 1])
    return {'sha256': sha(raw), 'bytes': len(raw), 'width': image.width, 'height': image.height,
            'format': image.format, 'mode': image.mode, 'rgbaSha256': sha(rgba.tobytes()),
            'alphaSha256': sha(alpha.tobytes()), 'alphaBounds': alpha.getbbox(), 'occupiedRowBands': bands}


def prepare(output):
    output = output.resolve()
    assert output.is_relative_to(ROOT / 'dist') and not output.exists()
    source = GAME.parent / ('.vnrevival-ftl-ru/original-' + SOURCE_SHA + '.dat')
    raw = source.read_bytes()
    assert sha(raw) == SOURCE_SHA
    members = pkg_entries(raw)
    variants = defaultdict(dict)
    for path, record in members.items():
        if path.startswith('img/loc-') and path.endswith('.png'):
            _, locale, relative = path.split('/', 2)
            variants[relative][locale[4:]] = record['data']
    policy = bindings()
    assert set(variants) == set(policy), 'Reconcile every newly discovered image before handoff'
    config = json.loads((ROOT / 'App/multilingual-native.json').read_bytes())
    _, _, _, rows, aliases, _, _ = text.load('hu')
    output.mkdir(parents=True)
    records = []
    for relative in sorted(variants):
        path = 'img/' + relative
        base = members[path]['data']
        target = output / 'source/base' / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(base)
        official = {}
        for locale, data in sorted(variants[relative].items()):
            target = output / 'source/official' / locale / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
            official[locale] = metadata(data)
        fields = [{'id': aliases[key]['id'], 'alias': key, 'source': aliases[key]['source']}
                  for key in policy[relative]]
        records.append({'path': path, 'source': metadata(base), 'fields': fields,
                        'officialVariants': official,
                        'platform': 'iPad' if relative == 'ipad/pause.png' else 'native role requires binding verification',
                        'protectedArtwork': 'unclassified; no redraw authorized by this inventory',
                        'regionPlan': 'pending exact text/frame/style analysis', 'runtimeLoading': 'not-run'})
    result = {'schemaVersion': 1, 'kind': 'complete-official-localized-image-union',
              'sourceArchiveSha256': SOURCE_SHA, 'sourceMemberCount': len(members),
              'imageCount': len(records), 'officialLocaleCount': 9, 'targetLocales': list(config['locales']),
              'images': records, 'newWording': False, 'mapping': 'Every image field maps to an existing canonical English stable ID; no alternate official wording used as source.',
              'production': 'not-run; final text/fonts and reviewed style/region plans required',
              'visual': 'not-run', 'boundary': 'Source extraction and format/alpha metadata only. No translated texture or native asset-load acceptance.'}
    (output / 'inventory.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps({'images': len(records), 'sourceArchiveSha256': SOURCE_SHA, 'output': str(output), 'production': 'not-run'}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    prepare(parser.parse_args().output)
