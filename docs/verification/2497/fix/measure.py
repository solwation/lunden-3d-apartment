"""#2497: paving raster and joint contrast in fixed full-frame rectangles (1440 x 810 originals).

Per rectangle, in linear Rec.709 luminance Y:
  dots   compact dark residuals as in ../README.md: pixels at least 0.04 below the 9 x 9 local median, counted in
         connected groups of 1-8 px (a continuous joint makes longer groups; a broken one makes dots);
  face   median Y (the slab faces dominate the rectangle);
  hf     mean |Y - Gaussian(Y, 1 px)|: pixel-scale high-frequency energy (raster, dashes, speckle);
  ink    mean of max(0, face - Y): the joints' darkness integrated over the area. A box filter keeps it, so it compares
         joint contrast between a point-sampled and a filtered (or mipmapped) picture.
usage: python3 measure.py image...  (the rectangle set follows the view name in the file name)
"""
import json
import sys

import numpy as np
from PIL import Image
from scipy import ndimage

RECTS = {  # x0, y0, x1, y1: slab paving only (no grass, kerb, bollard or shadow edge)
    "entrance-a": [(1010, 610, 1170, 700), (1070, 715, 1300, 805)],
    "courtyard": [(600, 610, 660, 800)],
    "patio-paving": [(440, 370, 660, 490), (260, 560, 620, 740)],
}


def lum(path):
    a = np.asarray(Image.open(path).convert("RGB"), dtype=np.float64) / 255
    lin = np.where(a <= 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4)
    return lin @ np.array([0.2126, 0.7152, 0.0722])


def measure(path):
    view = next(k for k in RECTS if k in path.rsplit("/", 1)[-1])
    y = lum(path)
    out = []
    for x0, y0, x1, y1 in RECTS[view]:
        r = y[y0:y1, x0:x1]
        dark = (ndimage.median_filter(r, size=9) - r) >= 0.04
        labels, n = ndimage.label(dark, structure=np.ones((3, 3)))
        sizes = ndimage.sum(dark, labels, range(1, n + 1)) if n else np.array([])
        face = float(np.median(r))
        out.append({"rect": [x0, y0, x1, y1], "dots": int(sizes[(sizes >= 1) & (sizes <= 8)].sum()),
                    "face": round(face, 4), "ink": round(float(np.maximum(0, face - r).mean()), 5),
                    "p2": round(float(np.percentile(r, 2)), 4),
                    "hf": round(float(np.abs(r - ndimage.gaussian_filter(r, 1.0)).mean()), 5)})
    return out


if __name__ == "__main__":
    print(json.dumps({p: measure(p) for p in sys.argv[1:]}, indent=1))
