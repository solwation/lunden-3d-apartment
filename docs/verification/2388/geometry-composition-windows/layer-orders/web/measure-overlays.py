"""Measure interventions on the actual Web glass with the original locked crops."""
import argparse
import json
from math import floor
from pathlib import Path
from statistics import mean

from PIL import Image


def measure(contract, folder):
    size = contract['nativeCamera']
    width, height = size['width'], size['height']
    baseline = Image.open(folder / 'web-glass-baseline.png').convert('RGB')
    assert baseline.size == (width, height)
    files = [folder / f'web-glass-{name}.png' for name in ('allOverlay', 'othersOverlay')]
    files += sorted(folder.glob('web-glass-overlay-*.png'))
    overlays = {file.stem.removeprefix('web-glass-'): Image.open(file).convert('RGB')
                for file in files}

    results = {}
    for name, (x0, y0, x1, y1) in contract['rects'].items():
        x, y, w, h = [floor(value + 0.5) for value in (
            x0 * width, y0 * height, (x1 - x0) * width, (y1 - y0) * height
        )]
        rect = (x, y, x + w, y + h)
        base = list(baseline.crop(rect).get_flattened_data())
        regions = {}
        for overlay, image in overlays.items():
            inputs = zip(base, image.crop(rect).get_flattened_data(), strict=True)
            differences = [tuple(y - x for x, y in zip(original, after, strict=True))
                           for original, after in inputs]
            regions[overlay] = {
                'changedPixels': sum(any(diff) for diff in differences),
                'meanRGBDifference': [mean(column) for column in zip(*differences, strict=True)]
            }
        results[name] = regions
    return results


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('contract', type=Path)
    parser.add_argument('folder', type=Path)
    args = parser.parse_args()
    print(json.dumps(measure(json.loads(args.contract.read_text()), args.folder), indent=2))
