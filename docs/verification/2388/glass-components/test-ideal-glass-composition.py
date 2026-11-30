"""Measure counterfactual display RGB composition, with no edits to either renderer."""
import json
from math import floor, sqrt
from pathlib import Path
import sys

from PIL import Image

contract, web, native = map(Path, sys.argv[1:])
spec = json.loads(contract.read_text())
inputs = {
    'webOriginal': web / 'web-glass-original.png',
    'webBackground': web / 'web-glass-zero.png',
    'webGlass': web / 'web-glass-one.png',
    'nativeOriginal': native / 'patio-original-before.png',
    'nativeBackground': native / 'patio-opacity-zero.png',
    'nativeGlass': native / 'patio-opacity-one.png',
}
images = {k: Image.open(p).convert('RGB') for k,p in inputs.items()}
assert all(image.size==(640,360) for image in images.values())
pixels = {k: image.load() for k,image in images.items()}
alpha=0.1

def luma(rgb):
    linear=[v/12.92 if v<=0.04045 else ((v+0.055)/1.055)**2.4 for v in (c/255 for c in rgb)]
    return sum(a*b for a,b in zip(linear,(0.2126,0.7152,0.0722)))

def sat(rgb):
    high=max(rgb)
    return (high-min(rgb))/high if high else 0.0

def stats(data):
    return {name:sum(fn(rgb) for rgb in data)/len(data) for name,fn in (('luminance',luma),('saturation',sat))}

def composite(bg,glass,coords):
    return [[(1-alpha)*a+alpha*b for a,b in zip(pixels[bg][xy],pixels[glass][xy])] for xy in coords]

rows={}
for name,(x0,y0,x1,y1) in spec['rects'].items():
    x,y,w,h=(floor(v+0.5) for v in (x0*640,y0*360,(x1-x0)*640,(y1-y0)*360))
    coords = [(i,j) for j in range(y,y+h) for i in range(x,x+w)]
    reference = [pixels['webOriginal'][xy] for xy in coords]
    reference_stats=stats(reference)
    web_check=composite('webBackground','webGlass',coords)
    models={
        'actualWindows':[pixels['nativeOriginal'][xy] for xy in coords],
        'nativeBackgroundWebGlass':composite('nativeBackground','webGlass',coords),
        'webBackgroundNativeGlass':composite('webBackground','nativeGlass',coords),
    }
    rows[name]={'webModelRmse':sqrt(sum((a-b)**2 for ra,rb in zip(reference,web_check) for a,b in zip(ra,rb))/(3*len(coords)))}
    for model,data in models.items():
        r={k:val/reference_stats[k] for k,val in stats(data).items()}
        rows[name][model]={'ratios':r,'passes':all(0.85 <= n <= 1.15 for n in r.values())}
print(json.dumps({'classification':'Numerical counterfactual, display-encoded RGB only','alpha':alpha,'rows':rows},indent=2))
