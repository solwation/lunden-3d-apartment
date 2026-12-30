"""Measure the four cushions in #2540's fixed camera. Python 3 and Pillow."""
import json
from pathlib import Path
from statistics import mean
import sys

from PIL import Image

# Interior rectangles on the 640 x 360 reference. Keep the two stripe bands
# out of the pale cloth sample and the shadow boundary out of the red patches.
BOXES = {
    "red_top": (398, 304, 412, 311),
    "red_bottom": (404, 321, 419, 330),
    "stripe_pale": (438, 313, 456, 321),
    "stripe_dark": (436, 306, 454, 308),
    "sage": (482, 313, 506, 326),
    "ochre": (516, 300, 540, 323),
    "seat_left": (431, 343, 461, 351),
}


# Separate close-up with all four cushions. Same reference units as BOXES.
DETAIL = {
    "red_top": (117, 151, 171, 168),
    "red_bottom": (118, 195, 175, 216),
    "stripe_pale": (219, 175, 284, 193),
    "stripe_dark": (218, 157, 282, 163),
    "sage": (357, 176, 429, 213),
    "ochre": (478, 158, 534, 206),
    "seat_left": (96, 263, 178, 281),
}


def linear(c):
    x = c / 255
    return x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4


def measure(path):
    im = Image.open(path).convert("RGB")
    assert im.width * 9 == im.height * 16
    result = {}
    fields = DETAIL if "detail" in Path(path).stem else BOXES
    for key, box in fields.items():
        tile = im.crop(tuple(round(x * im.width / 640) for x in box))
        rows = [[sum(a * linear(b) for a, b in zip((.2126, .7152, .0722), tile.getpixel((x, y))))
                 for x in range(tile.width)] for y in range(tile.height)]
        luminance = mean(map(mean, rows))
        # Sample successive horizontal pixels across the weave, within a single band.
        contrast = mean(abs(a - b) for row in rows for a, b in zip(row, row[1:]))
        result[key] = {"Y": round(luminance, 5), "relativeStep": round(contrast / luminance, 5)}
    return result


if __name__ == "__main__":
    print(json.dumps({Path(p).name: measure(p) for p in sys.argv[1:]}, indent=2))
