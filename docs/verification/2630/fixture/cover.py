"""cover.py img... : excess luminance (lines/net brighter than local grass) in fixed regions of the football view, at 960x540."""
import sys, json
from PIL import Image, ImageFilter
REG = {'far-net': (584, 233, 636, 257), 'centre-circle': (410, 267, 545, 286), 'far-lines': (380, 262, 700, 292), 'near-lines': (300, 330, 760, 540)}
def lum(p): return 0.2126*p[0]+0.7152*p[1]+0.0722*p[2]
out = {}
for f in sys.argv[1:]:
    im = Image.open(f).convert('RGB')
    if im.size != (960, 540):
        im = im.resize((960, 540), Image.LANCZOS)
    bg = im.filter(ImageFilter.MedianFilter(9))
    row = {}
    for k, b in REG.items():
        s = 0.0; n = 0
        for y in range(b[1], b[3]):
            for x in range(b[0], b[2]):
                d = lum(im.getpixel((x, y))) - lum(bg.getpixel((x, y)))
                if d > 8: s += d
                n += 1
        row[k] = round(s / n, 3)
    out[f.split('/')[-1]] = row
print(json.dumps(out, indent=1))
