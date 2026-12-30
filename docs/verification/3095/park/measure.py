"""Recheck the #2516 shrub, grass and green crown crops in the lossless captures."""
import json
from pathlib import Path
from statistics import mean
import sys

import png_crop

BOXES = {"bush": (.393, .844, .434, .939), "grass": (.486, .844, .532, .939),
         "crown": (.812, .273, .915, .330)}


def linear(value):
    v = value / 255
    return v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4


def lightness(r, g, b):
    y = .2126 * linear(r) + .7152 * linear(g) + .0722 * linear(b)
    return 116 * y ** (1 / 3) - 16 if y > (6 / 29) ** 3 else (29 / 3) ** 3 * y


def measure(path):
    w, h, stride, rows = png_crop.rows(path)
    assert (w, h) == (1440, 810)
    out = {}
    for key in (["crown"] if "courtyard" in path.name else ["bush", "grass"]):
        x0, y0, x1, y1 = [round(r * size) for r, size in zip(BOXES[key], (w, h, w, h))]
        rgb = [row[x * stride:x * stride + 3] for row in rows[y0:y1] for x in range(x0, x1)]
        if key == "crown":
            out["brick_percent"] = round(100 * mean(r >= max(g, b) + 14 for r, g, b in rgb), 2)
            rgb = [(r, g, b) for r, g, b in rgb if g >= r + 5 and g >= b + 8]
        out[key] = {"box": [x0, y0, x1, y1], "pixels": len(rgb),
                    "Lstar": round(mean(lightness(*p) for p in rgb), 3),
                    "sRGB": [round(mean(ch), 2) for ch in zip(*rgb)]}
    return out


if __name__ == "__main__":
    print(json.dumps({p.name: measure(p) for p in sorted(map(Path, sys.argv[1:]))}, indent=2))
