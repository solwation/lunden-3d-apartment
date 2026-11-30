"""Compare displayed glazing contributions using the same fixed pixel centres in both engines."""
from hashlib import sha256
from math import sqrt
from pathlib import Path
import json
import sys

from PIL import Image

web, native = map(Path, sys.argv[1:])
paths = {
    'web': {name: web / f'web-glass-{name}.png' for name in ('original', 'zero', 'one', 'restored')},
    'windows': {name: native / filename for name, filename in {
        'original':'patio-original-before.png', 'zero':'patio-opacity-zero.png',
        'one':'patio-opacity-one.png', 'restored':'patio-original-after.png',
    }.items()}
}
centres = {'door':(237,254), 'lower-window':(334,220), 'upper-window':(212,54)}
def to_linear(rgb):
    value=rgb/255
    return value/12.92 if value<=0.04045 else ((value+0.055)/1.055)**2.4
def to_display(value):
    return 255*(12.92*value if value<=0.0031308 else 1.055*value**(1/2.4)-0.055)
def rmse(values):
    return sqrt(sum(value*value for value in values)/len(values))
def delta(first, second):
    return [first[i]-second[i] for i in range(3)]
def mean_rgb(pixels):
    return [sum(rgb[i] for rgb in pixels)/len(pixels) for i in range(3)]

output = {'cameraCentres':centres,'platforms':{}}
for platform, files in paths.items():
    images = {name:Image.open(file).convert('RGB') for name,file in files.items()}
    assert all(image.size==(640,360) for image in images.values())
    pixels = {name:image.load() for name,image in images.items()}
    result = {'frameHashes':{name:sha256(file.read_bytes()).hexdigest() for name,file in files.items()},'centres':{}}
    for region,(x,y) in centres.items():
        coords = [(px,py) for py in range(y-2,y+3) for px in range(x-2,x+3)]
        values = {mode:[p[coord] for coord in coords] for mode,p in pixels.items()}
        restore, effect, encoded_error, linear_error = [],[],[],[]
        for a,b,c,d in zip(values['original'],values['zero'],values['one'],values['restored']):
            restore.extend(delta(a,d))
            effect.extend(delta(a,b))
            encoded_error.extend(a[i] - (0.9*b[i] + 0.1*c[i]) for i in range(3))
            linear_error.extend(a[i] - to_display(0.9*to_linear(b[i]) + 0.1*to_linear(c[i])) for i in range(3))
        result['centres'][region] = {
            'sampleCount':len(coords), 'meanRgb':{mode:mean_rgb(rgb) for mode,rgb in values.items()},
            'originalMinusZeroMeanRgb':mean_rgb([delta(a,b) for a,b in zip(values['original'],values['zero'])]),
            'restorationRgbRmse':rmse(restore), 'originalVsZeroRgbRmse':rmse(effect),
            'displayRgbBlendRmse':rmse(encoded_error), 'linearSrgbBlendRmse':rmse(linear_error),
        }
    output['platforms'][platform]=result
print(json.dumps(output,indent=2))
