"""Measure the fixed #3095 crops. Run with tools/unreal-engine/tests on PYTHONPATH."""
from pathlib import Path
import json
import sys
import png_crop

BOXES = {
    'a': [(1248, 440, 1275, 461), (640, 642, 742, 679), (177, 628, 214, 670)],
    'b': [(670, 365, 762, 431)],
    'start': [(0, 205, 12, 220)],
    'retaining': [(1380, 30, 1392, 42), (1280, 210, 1292, 222)],
}


def linear(value):
    v = value / 255
    return v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4


def measure(path):
    camera = path.name.split('-')[1]
    w, h, n, rows = png_crop.rows(path)
    assert (w, h) == ((640, 360) if camera == 'start' else (1440, 810)), path
    for x, y, right, bottom in BOXES[camera]:
        count = (right - x) * (bottom - y)
        channels = [[row[i*n + c] for row in rows[y:bottom] for i in range(x, right)] for c in range(3)]
        rgb = [sum(a)/count for a in channels]
        lum = sum(weight * sum(map(linear, a)) for weight, a in zip((.2126, .7152, .0722), channels)) / count
        yield [*rgb, lum]


if __name__ == '__main__':
    print(json.dumps({'boxes': BOXES, 'rgbY': {p.name: list(measure(p)) for p in sorted(map(Path, sys.argv[1:]))}}, indent=2))
