"""usage: crops2521.py <web dir> <unreal dir> [<unreal before dir>] -> per house/round wall crops: linear luminance mean, ratio, grain std (sRGB luma)."""
import json, sys, os
from PIL import Image
import statistics as st
C = json.load(open('../../../docs/verification/2436/crops.json'))
def lin(c):
    c /= 255; return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
def stats(path, box):
    im = Image.open(path).convert('RGB'); W, H = im.size
    c = im.crop((round(box[0]*W), round(box[1]*H), round(box[2]*W), round(box[3]*H)))
    px = list(c.getdata())
    L = [0.2126*lin(r)+0.7152*lin(g)+0.0722*lin(b) for r, g, b in px]
    luma = [0.2126*r+0.7152*g+0.0722*b for r, g, b in px]
    return st.mean(L), st.pstdev(luma)
dirs = sys.argv[1:]
out = {}
for rnd in ('day', 'evening'):
    for h in ('hus-a', 'hus-b', 'hus-c', 'hus-l'):
        for crop in ('wall', 'wall-low'):
            row = []
            for d in dirs:
                p = os.path.join(d, f'{h}-{rnd}.png')
                row.append(stats(p, C[h][crop]) if os.path.exists(p) else None)
            w = row[0]
            txt = ' | '.join(f'L {r[0]:.4f} ({r[0]/w[0]:.3f}) grain {r[1]:.2f}' for r in row if r)
            print(f'{rnd:7} {h} {crop:8} {txt}')
            out[f'{rnd}/{h}/{crop}'] = [{'luminance': r[0], 'ratioToWeb': r[0]/w[0], 'grainStd': r[1]} for r in row if r]
json.dump(out, open('crop-stats.json', 'w'), indent=1)
