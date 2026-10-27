import copy
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from retain_multilingual_native_review import verify_retained_review


class RetainedJudgment(unittest.TestCase):
    def fixture(self, root):
        def write(name, value):
            path = root / name
            path.write_text(json.dumps(value))
            return {'path': str(path), 'sha256': hashlib.sha256(path.read_bytes()).hexdigest()}
        image = root / 'hi-02-hangar-weapon.png'
        image.write_bytes(b'opaque fixture bytes, not a rendered image')
        row = dict(game='ftl', locale='hi', order=2, direction='ltr', filename=image.name,
            sha256=hashlib.sha256(image.read_bytes()).hexdigest(), width=1280, height=720,
            reviewer='actual-fixture-reviewer', reviewedAt='2026-10-27T00:00:00+00:00',
            observations='Fixture attribution; does not establish native visual correctness.',
            findings=[], checks=dict(layout='passed', glyphs='passed', content='passed', contamination='passed', rtl='not-applicable'))
        artifact = dict(rendererSha256='renderer', registrySha256='registry', nativeExecutableSha256='exe', textArchiveSha256='archive')
        record = dict(runtimeFiles={'FTLMultilingual.dylib': 'renderer', 'multilingual-native.json': 'registry'},
            archiveSha256='archive', executableSha256='exe', sha256=row['sha256'])
        packet = write('packet.json', {'images': [{'path': str(image), 'review': row}]})
        result = write('result.json', {'packetSha256': packet['sha256'], 'images': [row]})
        references = dict(sourcePacket=packet, sourceResult=result,
            sourceManifest=write('manifest.json', {'images': [row]}),
            sourceContext=write('context.json', {'artifact': artifact}),
            captureRecord=write('capture.json', record))
        return {**row, 'retainedReview': references}

    def test_exact_upstream_judgment_and_corrupt_evidence(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); row = self.fixture(root)
            self.assertTrue(verify_retained_review(row))
            Path(row['retainedReview']['sourceResult']['path']).write_text('{}')
            with self.assertRaisesRegex(AssertionError, 'evidence changed'):
                verify_retained_review(row)

    def test_other_slot_or_changed_observation_cannot_inherit(self):
        with tempfile.TemporaryDirectory() as tmp:
            row = self.fixture(Path(tmp))
            self.assertTrue(verify_retained_review(row))
            for key, value in [('order', 3), ('observations', 'Invented new judgment')]:
                changed = copy.deepcopy(row); changed[key] = value
                with self.assertRaisesRegex(AssertionError, 'differs from actual reviewer result'):
                    verify_retained_review(changed)


if __name__ == '__main__': unittest.main()
