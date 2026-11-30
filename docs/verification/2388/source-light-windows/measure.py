'''Measure fixed-capture RGB against the locked #2388 web reference.'''
import argparse
from hashlib import sha256
from math import floor
from pathlib import Path
import json

from PIL import Image, ImageChops

def read_image(path, size):
    image = Image.open(path)
    assert image.size == size, path
    if image.format == 'PNG':
        assert image.convert('RGBA').getextrema()[3] == (255, 255), path
    return image.convert('RGB')


linear = [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055)**2.4
          for v in (channel / 255 for channel in range(256))]

def measure(image, rect):
    width, height = image.size
    x0, y0, x1, y1 = rect
    x, y, w, h = [floor(value + 0.5)
                  for value in (x0*width, y0*height, (x1-x0)*width, (y1-y0)*height)]
    sum_y, sum_s = 0.0, 0.0
    for r, g, b in image.crop((x, y, x+w, y+h)).getdata():
        sum_y += 0.2126 * linear[r] + 0.7152 * linear[g] + 0.0722 * linear[b]
        high = max(r, g, b)
        sum_s += (high - min(r, g, b)) / high if high else 0.0
    return {'luminance': round(sum_y/(w*h), 4), 'saturation': sum_s/(w*h), 'pixelRect': [x, y, w, h]}

def diff_pixels(first, second, rect=None):
    diff = ImageChops.difference(first, second)
    if rect is not None:
        x, y, w, h = rect
        diff = diff.crop((x, y, x+w, y+h))
    pixels=list(diff.getdata())
    return {'changed': sum(any(rgb) for rgb in pixels), 'maxChannelDifference': max(map(max,pixels)),
            'rgbAverageAbsolute': sum(map(sum,pixels))/(3*len(pixels))}


def report(contract, reference, candidates):
    spec = json.loads(contract.read_text())
    camera = spec['nativeCamera']
    size = (camera['width'], camera['height'])
    criteria = spec['criteria']
    metrics = {'luminance': 'luminanceRatio', 'saturation': 'meanPixelHSV_SaturationRatio'}
    masks = spec['rects']
    web = read_image(reference, size)
    baseline = read_image(candidates[0], size)
    records = {}
    for path in candidates:
        image = read_image(path, size)
        regions = {}
        for region, rect in masks.items():
            actual = measure(image, rect)
            expected = measure(web, rect)
            ratios = {metric: actual[metric] / expected[metric] for metric in metrics}
            passed = all(criteria[limit][0] <= ratios[metric] <= criteria[limit][1]
                         for metric, limit in metrics.items())
            regions[region] = {'ratios': ratios, 'passed': passed,
                               'diffToFirstCapture': diff_pixels(baseline, image, expected['pixelRect'])}
        records[path.name] = {'sha256': sha256(path.read_bytes()).hexdigest(), 'regions': regions}
    return {'contractSha256': sha256(contract.read_bytes()).hexdigest(),
            'referenceSha256': sha256(reference.read_bytes()).hexdigest(), 'captures': records}

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('contract', type=Path)
    parser.add_argument('reference', type=Path)
    parser.add_argument('candidates', nargs='+', type=Path)
    args = parser.parse_args()
    print(json.dumps(report(args.contract, args.reference, args.candidates), indent=2))
