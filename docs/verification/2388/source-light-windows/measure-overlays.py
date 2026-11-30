"""Compare live scene glass terms with isolated glass and fixed shadow maps."""
import argparse
import hashlib
import json
import math
from pathlib import Path
from statistics import mean
import struct

from PIL import Image

def half(bits):
    return struct.unpack('<e', struct.pack('<H', bits))[0]

def brightness_stats(samples):
    return [mean(channel) for channel in zip(*samples, strict=True)]

def analyze(web):
    [shot] = json.loads((web / 'web-capture.json').read_text())['shots']
    raw = shot['rawGlass']
    decoded = {
        case['mode']: {
            state['name']: [tuple(map(half, pixel)) for pixel in state['rgba16f']]
            for state in case['samples']
        }
        for case in raw['measurements']
    }
    assert all(len(values) == len(raw['positions']) == 75 for case in decoded.values() for values in case.values())
    assert all(all(math.isfinite(v) for v in pixel) for case in decoded.values()
               for values in case.values() for pixel in values)
    baseline = (web / 'web-glass-original.png').read_bytes()
    assert baseline == (web / 'web-glass-afterLinear.png').read_bytes()
    result = {'fog': raw['fog'], 'visibleMultiplicativeOverlays': raw['edges'],
              'restoredPngSha256': hashlib.sha256(baseline).hexdigest(), 'regions': {}}
    for region in ('door', 'lower', 'upper'):
        rows = [i for i, point in enumerate(raw['positions']) if point['region'] == region]
        assert len(rows) == 25
        by_mode = {}
        for mode, terms in decoded.items():
            with Image.open(web / f'web-glass-{mode}.png') as image:
                screen = [image.getpixel((raw['positions'][i]['x'], raw['positions'][i]['y']))[:3] for i in rows]
            by_mode[mode] = {
                'meanScreenRGB': brightness_stats(screen),
                'meanLinearRGBA16F': {
                    state: brightness_stats([pixels[i] for i in rows])
                    for state, pixels in terms.items()
                }
            }
        result['regions'][region] = by_mode
    return result

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('web', type=Path)
    print(json.dumps(analyze(parser.parse_args().web), indent=2))
