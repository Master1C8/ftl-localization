#!/usr/bin/env python3
"""Read-only original-asset matching for navigation coordinates, not visual QA.

No pixels are written, cropped, resized or retouched. An exact native screenshot
and the unchanged native cursor image members supply coordinate evidence only.
"""
import argparse
import hashlib
import io
import json
from pathlib import Path
import numpy as np
from PIL import Image
from build_ru_probe import pkg_entries

EXPECTED_ARCHIVE = 'c26ee30eaadfafb8c988e3a449b80f6261bb68b784bda6d7d888f940e99e24d3'


class CursorReader:
    def __init__(self, archive):
        data = archive.read_bytes()
        assert hashlib.sha256(data).hexdigest() == EXPECTED_ARCHIVE
        entries = pkg_entries(data)
        self.templates = {}
        for name in ['img/mouse/pointerValid.png', 'img/mouse/pointerInvalid.png']:
            pixels = np.asarray(Image.open(io.BytesIO(entries[name]['data'])).convert('RGBA'))
            ys, xs = np.where(pixels[:, :, 3] == 255)
            self.templates[name] = (pixels, ys[::2], xs[::2])

    def read(self, frame):
        image = Image.open(frame)
        assert image.size == (1280, 720)
        pixels = np.asarray(image.convert('RGB'), dtype=np.int16)
        candidates = []
        for name, (template, ys, xs) in self.templates.items():
            height, width = template.shape[:2]
            errors = np.zeros((721-height, 1281-width), dtype=np.int32)
            for y, x in zip(ys, xs):
                errors += np.abs(pixels[y:y+errors.shape[0], x:x+errors.shape[1]] -
                                 template[y, x, :3].astype(np.int16)).sum(axis=2)
            y, x = np.unravel_index(errors.argmin(), errors.shape)
            mean = float(errors[y, x]) / (len(ys) * 3)
            errors[max(0, y-32):y+33, max(0, x-32):x+33] = 99999999
            second = float(errors.min()) / (len(ys) * 3)
            candidates.append({'template': name, 'assetOrigin': [int(x), int(y)],
                               'estimatedHotspot': [int(x)+1, int(y)+3],
                               'meanChannelError': mean, 'secondSeparatedError': second})
        result = min(candidates, key=lambda item: item['meanChannelError'])
        assert result['meanChannelError'] < 45 and result['secondSeparatedError'] > result['meanChannelError'] + 15, ('Ambiguous native cursor match', candidates)
        return {**result, 'frame': str(frame), 'boundary': 'Read-only cursor coordinate estimate; not screenshot visual acceptance.'}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--archive', type=Path, required=True)
    parser.add_argument('--frame', type=Path, nargs='+', required=True)
    args = parser.parse_args()
    reader = CursorReader(args.archive)
    for path in args.frame:
        print(json.dumps(reader.read(path)))
