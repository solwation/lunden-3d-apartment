"""Check that isolated RGBA16F glass terms compose and reproduce screen RGB."""
import argparse
import hashlib
import json
import math
import statistics
import struct
from pathlib import Path
from PIL import Image

def half(bits):
    return struct.unpack('<e', struct.pack('<H', bits))[0]

def screen(rgb, exposure):
    color = [value * exposure for value in rgb]
    low = min(color)
    offset = low - 6.25 * low * low if low < 0.08 else 0.04
    color = [value - offset for value in color]
    peak = max(color)
    if peak >= 0.76:
        new_peak = 1.0 - 0.24 ** 2 / (peak + 0.24 - 0.76)
        mix = 1.0 - 1.0 / (0.15 * (peak - new_peak) + 1.0)
        color = [value * new_peak / peak * (1 - mix) + new_peak * mix for value in color]
    return [
        round(255 * min(1.0, max(0.0, 12.92 * value if value <= 0.0031308
                                 else 1.055 * value ** (1 / 2.4) - 0.055)))
        for value in color
    ]

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def check(web):
    [shot] = json.loads((web / 'web-capture.json').read_text())['shots']
    raw = shot['rawGlass']
    points = raw['positions']
    terms = {part['name']: [tuple(map(half, pixel)) for pixel in part['rgba16f']]
             for part in raw['components']}
    assert len(points) == 75 and all(len(pixels) == 75 for pixels in terms.values())
    assert all(all(math.isfinite(v) for v in p) and p[3] == 1
               for pixels in terms.values() for p in pixels)
    assert all(all(v == 0 for v in p[:3]) for p in terms['dark'])
    assert sha(web / 'web-glass-original.png') == sha(web / 'web-glass-afterLinear.png')
    result = {}
    for region in sorted({point['region'] for point in points}):
        indices = [index for index, point in enumerate(points) if point['region'] == region]
        assert len(indices) == 25
        parts = {name: [statistics.mean(pixels[i][c] for i in indices) for c in range(3)]
                 for name, pixels in terms.items()}
        errors = [abs(terms['all'][i][c] - terms['scenelights'][i][c] -
                      terms['painted'][i][c] + terms['dark'][i][c])
                  for i in indices for c in range(3)]
        entry = {'meansLinearRgb': parts, 'compositionMaxAbs': max(errors)}
        for term, image in [('all', 'one'), ('scenelights', 'noEnvironment')]:
            with Image.open(web / f'web-glass-{image}.png') as rendered:
                errors = []
                for i in indices:
                    point = points[i]
                    actual = rendered.getpixel((point['x'], point['y']))
                    expected = screen(terms[term][i][:3], raw['baseToneExposure'])
                    errors.extend(abs(got - want) for got, want in zip(actual, expected))
            entry[f'{term}ScreenMax8bit'] = max(errors)
        result[region] = entry
    return result

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('web', type=Path)
    args = parser.parse_args()
    print(json.dumps(check(args.web), indent=2))
