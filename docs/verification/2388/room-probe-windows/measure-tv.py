"""Calculate the downstairs TV opening control from the same locked source rectangle."""
import argparse
import json
from math import floor
from pathlib import Path
from statistics import mean

from PIL import Image


def pixels_in_locked_rect(contract, image):
    x0, y0, x1, y1 = contract['rects']['window-interior']
    width, height = image.size
    x, y, w, h = [floor(value + 0.5) for value in (
        x0 * width, y0 * height, (x1 - x0) * width, (y1 - y0) * height)]
    return [(i, j) for j in range(y, y + h) for i in range(x, x + w)]


def mean_channels(image, coords):
    return list(map(mean, zip(*(image.getpixel(point) for point in coords), strict=True)))


def analyze(root):
    contract = json.loads((root.parent / 'linux-partial/locked-acceptance.json').read_text())
    images = {'web': Image.open(root / 'web/web-glass-zero.png').convert('RGB')}
    for name in ('original', 'hidden', 'no-dielectric-specular', 'unlit-base', 'restored'):
        images[name] = Image.open(root / f'windows/tv-{name}.png').convert('RGB')

    cells = pixels_in_locked_rect(contract, images['web'])
    dark = [point for point in cells if max(images['web'].getpixel(point)) < 5]
    # Hide a single exported mesh. Pixels whose change exceeds 12 levels are
    # confirmed by this intervention, even when both neighbouring colours are dark.
    visible_screen = [point for point in dark
                      if max(abs(a - b) for a, b in zip(images['original'].getpixel(point),
                                                      images['hidden'].getpixel(point), strict=True)) > 12]
    assert len(cells) == 2482 and len(dark) == 688 and len(visible_screen) == 284
    return {'lockedLowerPixels': len(cells), 'webNearBlackPixels': len(dark),
            'confirmedNativeScreenPixels': len(visible_screen),
            'meanScreenRGB': {name: mean_channels(image, visible_screen)
                              for name, image in images.items()}}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('evidence', nargs='?', type=Path, default=Path(__file__).resolve().parent)
    print(json.dumps(analyze(parser.parse_args().evidence), indent=2))
