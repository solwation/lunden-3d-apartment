"""Measure camera-only AmbientCubemap changes at previously confirmed TV pixels."""
import json
from pathlib import Path
from statistics import mean

from PIL import Image


def analyze(root):
    contract = json.loads((root.parent / 'linux-partial/locked-acceptance.json').read_text())
    web = Image.open(root / 'web/web-glass-zero.png').convert('RGB')
    tv_original = Image.open(root / 'windows/tv-original.png').convert('RGB')
    tv_hidden = Image.open(root / 'windows/tv-hidden.png').convert('RGB')
    x0, y0, x1, y1 = contract['rects']['window-interior']
    width, height = web.size
    x, y, w, h = [int(value + 0.5) for value in (
        x0 * width, y0 * height, (x1 - x0) * width, (y1 - y0) * height)]
    dark = [(i, j) for j in range(y, y + h) for i in range(x, x + w)
            if max(web.getpixel((i, j))) < 5]
    # The independently captured hide/unhide pair identifies native TV pixels.
    screen = [point for point in dark
              if max(abs(a - b) for a, b in zip(tv_original.getpixel(point),
                                               tv_hidden.getpixel(point), strict=True)) > 12]
    assert len(dark) == 688 and len(screen) == 284
    frames = {path.stem: Image.open(path).convert('RGB')
              for path in sorted((root / 'ambient-cubemap').glob('*.png'))}
    baseline = frames['patio-opacity-zero']

    def stats(image, points):
        actual = [image.getpixel(point) for point in points]
        diffs = (mean(abs(a - b) for a, b in zip(pixel, baseline.getpixel(point), strict=True))
                 for pixel, point in zip(actual, points, strict=True))
        return {'mean': list(map(mean, zip(*actual, strict=True))), 'meanAbsToOriginal': mean(diffs)}

    return {name: {'mask': stats(image, dark), 'confirmedTV': stats(image, screen)}
            for name, image in frames.items()}


if __name__ == '__main__':
    print(json.dumps(analyze(Path(__file__).resolve().parent), indent=2))
