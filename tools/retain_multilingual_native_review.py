#!/usr/bin/env python3
"""Rebind an actual same-slot judgment to exact retained native pixels.

This does not judge pixels. The original reviewer, timestamp, observations and
checks remain unchanged; every retained row links its actual upstream result.
"""
import argparse
import copy
import hashlib
import importlib.util
import json
from pathlib import Path

from native_capture_compatibility import capture_artifacts, verify_retained_capture

SHA = lambda path: hashlib.sha256(path.read_bytes()).hexdigest()
WRITE = lambda path, data: path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n')


def verify_retained_review(row):
    """Recheck upstream attribution without inventing or refreshing a judgment."""
    evidence = row['retainedReview']
    values = {}
    for key in ('sourcePacket', 'sourceResult', 'sourceManifest', 'sourceContext', 'captureRecord'):
        reference = evidence[key]
        path = Path(reference['path'])
        assert path.is_absolute() and path.is_file() and not path.is_symlink()
        assert SHA(path) == reference['sha256'], 'Retained review evidence changed'
        values[key] = json.loads(path.read_bytes())
    original = {key: value for key, value in row.items() if key != 'retainedReview'}
    packet, result = values['sourcePacket'], values['sourceResult']
    assert result['packetSha256'] == evidence['sourcePacket']['sha256']
    assert len(packet['images']) == len(result['images'])
    matches = [(item, judged) for item, judged in zip(packet['images'], result['images']) if judged == original]
    assert len(matches) == 1, 'Retained judgment differs from actual reviewer result'
    item, judged = matches[0]
    image = Path(item['path'])
    assert image.is_file() and not image.is_symlink() and SHA(image) == row['sha256']
    assert image.name == row['filename']
    assert values['sourceContext']['artifact'] == capture_artifacts(values['captureRecord'])
    assert values['captureRecord']['sha256'] == row['sha256']
    identity = ('game', 'locale', 'order', 'direction', 'filename', 'sha256', 'width', 'height')
    assert {key: item['review'][key] for key in identity} == {key: row[key] for key in identity}
    assert sum(all(target[key] == row[key] for key in identity) for target in values['sourceManifest']['images']) == 1
    return True


def retain(batch, source, locale, orders):
    spec = importlib.util.spec_from_file_location('ftl_retained_review',
        '/Users/antonkrutov/.codex/skills/vn-game-screenshot-review/scripts/review.py')
    helper = importlib.util.module_from_spec(spec); spec.loader.exec_module(helper)
    settings = helper.load(batch / 'manifest.json')
    destination = batch / 'review-001'
    folder = destination / locale
    old = source / locale
    source_context = helper.load(source / 'acceptance-context.json')
    target_context = helper.load(destination / 'acceptance-context.json')
    assert source_context['exceptions'] == target_context['exceptions'], 'Review waivers changed'
    source_manifest = helper.load(old / 'manifest.json')
    # Packet paths supply the actual old image root, which may differ from the
    # new flat directory. Never infer it by stripping a locale or filename.
    candidates = []
    for packet in old.glob('packet-*.json'):
        data = helper.load(packet)
        candidates.extend(Path(item['path']).parent for item in data['images'])
    assert candidates and len(set(candidates)) == 1
    source_root = candidates[0]
    helper.check(source_root, old / 'review.json', old / 'manifest.json')
    root = Path(settings['screenshotsDirectory'])
    helper.check(root, folder / 'review.json', folder / 'manifest.json')
    report = helper.load(old / 'review.json')
    rows = {row['order']: row for row in report['images']}
    selected = {}
    cache = {}
    for order in orders:
        row = rows[order]
        assert row['locale'] == locale and row['findings'] == []
        assert all(row['checks'][key] == ('not-applicable' if key == 'rtl' and row['direction'] == 'ltr' else 'passed') for key in helper.CHECKS)
        assert SHA(source_root / row['filename']) == SHA(root / row['filename']) == row['sha256']
        records = []
        for path in (batch / 'runs').glob('*/capture-records/*.json'):
            value = helper.load(path)
            if value['path'] == str(root / row['filename']): records.append((path, value))
        assert len(records) == 1
        record_path, record = records[0]
        if 'retainedCapture' in record:
            verify_retained_capture(record, settings, cache)
        assert source_context['artifact'] == capture_artifacts(record), 'Judgment did not review the actual source artifact'
        upstream = []
        for packet in old.glob('packet-*.json'):
            number = packet.stem.split('-')[-1]
            result = old / f'result-{number}.json'
            if not result.exists(): continue
            assignment, data = helper.load(packet), helper.load(result)
            assert data['packetSha256'] == SHA(packet)
            assert assignment['inputs'] == report['inputs']
            for entry, judged in zip(assignment['images'], data['images']):
                if judged == row:
                    assert {key: entry['review'].get(key) for key in helper.IDENTITY} == {key: row.get(key) for key in helper.IDENTITY}
                    upstream.append((packet, result))
        assert len(upstream) == 1, 'Missing or ambiguous actual reviewer result'
        packet, result = upstream[0]
        selected[order] = copy.deepcopy(row)
        selected[order]['retainedReview'] = {
            'kind': 'Actual same-slot judgment on byte-identical native pixels; no new visual inspection',
            'sourcePacket': {'path': str(packet), 'sha256': SHA(packet)},
            'sourceResult': {'path': str(result), 'sha256': SHA(result)},
            'sourceManifest': {'path': str(old / 'manifest.json'), 'sha256': SHA(old / 'manifest.json')},
            'sourceContext': {'path': str(source / 'acceptance-context.json'), 'sha256': SHA(source / 'acceptance-context.json')},
            'captureRecord': {'path': str(record_path), 'sha256': SHA(record_path)},
        }
        verify_retained_review(selected[order])
    # Prepared, undispatched packets may include more than the selected rows.
    # Archive them explicitly instead of changing their contents or submitting
    # a synthetic result for an unreviewed neighboring image.
    dispatches = helper.load(destination / 'dispatches.json') if (destination / 'dispatches.json').exists() else {}
    for packet in folder.glob('packet-*.json'):
        number = packet.stem.split('-')[-1]
        if not (folder / f'result-{number}.json').exists():
            assert f'{locale}/{number}' not in dispatches, 'A reviewer owns this packet'
            archived = folder / ('unissued-' + packet.name)
            assert not archived.exists()
            packet.rename(archived)
    for order, row in selected.items():
        current = helper.load(folder / 'review.json')
        index = next(i for i, target in enumerate(current['images']) if target['order'] == order)
        target = current['images'][index]
        assert 'pending' in target['checks'].values(), 'Do not replace an existing judgment'
        assert {key: row.get(key) for key in helper.IDENTITY} == {key: target.get(key) for key in helper.IDENTITY}
        path = root / target['filename']
        packet = folder / f'retained-packet-{order:03d}.json'
        result = folder / f'retained-result-{order:03d}.json'
        assert not packet.exists() and not result.exists()
        WRITE(packet, {'schemaVersion': 1, 'reviewSha256': SHA(folder / 'review.json'),
            'inputs': current['inputs'], 'singleOriginalPilot': False, 'overDefaultBudget': False,
            'encodedBytesEstimate': 4 * ((path.stat().st_size + 2) // 3) + 128,
            'images': [{'index': index, 'path': str(path), 'review': target}]})
        WRITE(result, {'packetSha256': SHA(packet), 'images': [row]})
        helper.apply_packet(root, folder / 'review.json', packet, result, folder / 'manifest.json')
    return {'locale': locale, 'retainedOrders': orders, 'newVisualJudgments': 0}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--batch', type=Path, required=True)
    parser.add_argument('--source-review', type=Path, required=True)
    parser.add_argument('--locale', required=True)
    parser.add_argument('--orders', type=int, nargs='+', required=True)
    args = parser.parse_args()
    print(json.dumps(retain(args.batch.resolve(), args.source_review.resolve(), args.locale, args.orders)))
