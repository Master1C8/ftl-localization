#!/usr/bin/env python3
"""Verify native frame provenance and restoration; never infer visual acceptance."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
from native_capture_compatibility import artifacts, capture_artifacts, verify_retained_capture


def check(batch):
    manifest = json.loads((batch / 'manifest.json').read_bytes())
    folder = Path(manifest['screenshotsDirectory'])
    records = {}
    compatibility_cache={}
    for path in (batch / 'runs').glob('*/capture-records/*.json'):
        record = json.loads(path.read_bytes())
        target = Path(record['path'])
        if target.parent != folder:
            continue
        assert target.name not in records, 'Duplicate final capture receipt'
        assert target.exists() and hashlib.sha256(target.read_bytes()).hexdigest() == record['sha256']
        with target.open('rb') as stream:
            header = stream.read(24)
        assert header[:8] == b'\x89PNG\r\n\x1a\n' and struct.unpack('>II', header[16:24]) == (1280, 720)
        if 'retainedCapture' in record:
            verify_retained_capture(record,manifest,compatibility_cache)
        else:
            assert capture_artifacts(record)==artifacts(manifest),'Capture belongs to a different artifact'
        records[target.name] = (path, record)
    assert all(p.suffix == '.png' and p.name in records for p in folder.iterdir()), 'Unexpected final folder contents'
    restored, counts, pending = [], {}, []
    for locale in manifest['locales']:
        names = [f"{locale}-{s['order']:02d}-{s['key']}.png" for s in manifest['scenes']]
        count = 0
        for name, scene in zip(names, manifest['scenes']):
            if name not in records:
                pending.append(name)
                continue
            path, record = records[name]
            assert record['locale'] == locale and record['requestedScene'] == scene['nativeScene']
            assert record['weaponTooltipRequired'] == scene.get('weaponTooltip', False)
            for edge in ['before', 'after']:
                assert record[edge]['scene']['scene'] == scene['nativeScene']
                if scene.get('weaponTooltip'):
                    assert record[edge]['scene']['weaponTooltip'] is True
            run = path.parent.parent
            archive_restored = json.loads((run / 'archive-restoration.json').read_bytes())
            profile_restored = json.loads((run / 'native/restoration.json').read_bytes())
            assert all(archive_restored[k] for k in ['productArchiveRestored', 'productExecutableRestored', 'gameStopped'])
            if archive_restored.get('baselineRuntimeFiles'):
                assert archive_restored['installedRuntimeRestored'] and archive_restored['runtimeFilesAfter']==archive_restored['baselineRuntimeFiles'], 'Installed runtime was not restored exactly'
                fixture=json.loads((run/'fixture.json').read_bytes())
                assert archive_restored['baselineRuntimeFiles']==fixture['baselineRuntimeFiles'], 'Runtime restoration baseline differs from the pinned fixture'
            else:
                assert archive_restored['temporaryRuntimeRemoved']
            assert all(profile_restored[k] for k in ['gameStopped', 'aclAndModesRestored', 'realProfileByteExact'])
            count += 1
        counts[locale] = count
        if count == len(manifest['scenes']):
            restored.append(locale)
    progress = {'captured': len(records), 'expected': manifest['expectedImages'],
                'restoredLocales': restored, 'perLocale': counts, 'pending': pending,
                'acceptedImages': 0, 'visual': 'pending-independent-original-review',
                'status': 'capture-restored-complete' if not pending else 'capture-in-progress'}
    (batch / 'progress.json').write_text(json.dumps(progress, indent=2) + '\n')
    print(json.dumps({k: progress[k] for k in ['captured', 'expected', 'restoredLocales', 'status']}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--batch', type=Path, required=True)
    check(parser.parse_args().batch.resolve())
