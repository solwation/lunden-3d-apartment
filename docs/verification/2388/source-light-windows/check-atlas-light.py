"""Reproduce Three r170's painted-environment light at the captured glass rays."""
import argparse
import json
import math
import struct
from pathlib import Path
from statistics import mean
from importlib import import_module

def dot(a, b):
    return sum(x * y for x, y in zip(a, b, strict=True))

def normalize(v):
    length = math.sqrt(dot(v, v))
    return tuple(x / length for x in v)

class Atlas:
    width = 336
    height = 256
    max_mip = 6

    def __init__(self, path):
        self.pixels = path.read_bytes()
        assert len(self.pixels) == 8 * self.width * self.height

    def pixel(self, x, y):
        x = min(self.width - 1, max(0, x))
        y = min(self.height - 1, max(0, y))
        return struct.unpack_from('<3e', self.pixels, 8 * (y * self.width + x))

    def bilinear_cube(self, direction, mip):
        x, y, z = direction
        ax, ay, az = map(abs, direction)
        if ax > az and ax > ay:
            face, uu, vv, scale = (0, z, y, ax) if x > 0 else (3, -z, y, ax)
        elif az >= ax and az > ay:
            face, uu, vv, scale = (2, -x, y, az) if z > 0 else (5, x, y, az)
        else:
            face, uu, vv, scale = (1, -x, -z, ay) if y > 0 else (4, -x, z, ay)
        size = 2 ** max(4, mip)
        u = (1 + uu / scale) * (size - 2) / 2 + 0.5
        v = (1 + vv / scale) * (size - 2) / 2 + 0.5
        u += (face % 3) * size + max(4 - mip, 0) * 48
        v += (size if face > 2 else 0) + 4 * (2 ** self.max_mip - size)
        left, bottom = math.floor(u), math.floor(v)
        dx, dy = u - left, v - bottom
        corners = (self.pixel(left, bottom), self.pixel(left + 1, bottom),
                   self.pixel(left, bottom + 1), self.pixel(left + 1, bottom + 1))
        return tuple(zip(*corners, strict=True)), (
            (1 - dx) * (1 - dy), dx * (1 - dy), (1 - dx) * dy, dx * dy)

    def lookup(self, direction, mip):
        channels, weights = self.bilinear_cube(direction, mip)
        return tuple(dot(channel, weights) for channel in channels)

def painted_illumination(atlas, point, material):
    n = normalize(point['normal'])
    v = tuple(-x for x in normalize(point['direction']))
    if dot(n, v) < 0:
        n = tuple(-x for x in n)
    nv = min(1.0, max(0.0, dot(n, v)))
    # Plane geometry has constant normals, so the geometric roughness is zero.
    roughness = max(0.0525, material['roughness'])
    assert -2 * math.log2(1.16 * roughness) >= atlas.max_mip
    r = normalize(tuple((2 * nv * normal - view) * (1 - roughness ** 2) +
                        normal * roughness ** 2 for normal, view in zip(n, v, strict=True)))
    assert material['rotation'][:3] == [0, 0, 0]
    assert material['metalness'] == material['clearcoat'] == material['sheen'] == 0
    radiance = atlas.lookup(r, atlas.max_mip)
    diffuse = atlas.lookup(n, -2)
    rx, ry, rz, rw = (
        coefficient * roughness + bias
        for coefficient, bias in zip((-1, -0.0275, -0.572, 0.022), (1, 0.0425, 1.04, -0.04))
    )
    a = min(rx ** 2, 2 ** (-9.28 * nv)) * rx + ry
    fab_x, fab_y = -1.04 * a + rz, 1.04 * a + rw
    ior = material['ior']
    f0 = ((ior - 1) / (ior + 1)) ** 2 * material['specularIntensity']
    single = f0 * fab_x + material['specularIntensity'] * fab_y
    missing = 1 - (fab_x + fab_y)
    average = f0 + (1 - f0) / 21
    multiple = single * average / (1 - missing * average) * missing
    return tuple(material['intensity'] * (rad * single + sky * (multiple + base * (1 - single - multiple)))
                 for rad, sky, base in zip(radiance, diffuse, material['base'], strict=True))

def scene_illumination(point, material, lights, sun_direction):
    n = normalize(point['normal'])
    v = tuple(-x for x in normalize(point['direction']))
    if dot(n, v) < 0:
        n = tuple(-x for x in n)
    nv = max(0.0, dot(n, v))
    diffuse = material['base']
    roughness = max(0.0525, material['roughness'])
    alpha2 = roughness ** 4

    hemi, ambient, fill, sun = lights
    assert [light['type'] for light in lights] == [
        'HemisphereLight', 'AmbientLight', 'DirectionalLight', 'DirectionalLight']
    diffuse_weight = 0.5 * dot(n, normalize(hemi['position'])) + 0.5
    total = [(base / math.pi) * (ambient['amount'] * a + hemi['amount'] *
             (ground * (1 - diffuse_weight) + sky * diffuse_weight))
             for base, a, ground, sky in zip(diffuse, ambient['rgb'], hemi['ground'], hemi['rgb'], strict=True)]
    for light, direction in ((fill, normalize(fill['position'])), (sun, sun_direction)):
        nl = max(0.0, dot(n, direction))
        if nl == 0:
            continue
        halfway = normalize(tuple(a + b for a, b in zip(direction, v, strict=True)))
        nh = max(0.0, dot(n, halfway))
        vh = max(0.0, dot(v, halfway))
        fresnel = 0.04 + 0.96 * 2 ** ((-5.55473 * vh - 6.98316) * vh)
        distribution = alpha2 / max((nh * nh * (alpha2 - 1.0) + 1.0) ** 2, 1.0e-6)
        gv = nl * math.sqrt(alpha2 + (1 - alpha2) * nv * nv)
        gl = nv * math.sqrt(alpha2 + (1 - alpha2) * nl * nl)
        visibility = 0.5 / max(gv + gl, 1.0e-6)
        total = [current + nl * light['amount'] * rgb * (base + fresnel * distribution * visibility) / math.pi
                 for current, rgb, base in zip(total, light['rgb'], diffuse, strict=True)]
    return total

def check(web, mode='normal'):
    [shot] = json.loads((web / 'web-capture.json').read_text())['shots']
    raw = shot['rawGlass']
    atlas = Atlas(web / 'painted-environment.rgba16f')
    if 'measurements' in raw:
        [samples] = [case['samples'] for case in raw['measurements'] if case['mode'] == mode]
    else:
        samples = raw['components']
    observed = {part['name']: part['rgba16f'] for part in samples}
    half = import_module('check-linear').half
    groups = {}
    for i, point in enumerate(raw['positions']):
        estimates = {
            'painted': painted_illumination(atlas, point, raw['material']),
            'scenelights': scene_illumination(point, raw['material'], raw['lights'], shot['sun']),
        }
        for name, expected in estimates.items():
            actual = tuple(map(half, observed[name][i][:3]))
            group = groups.setdefault(point['region'], {}).setdefault(name, [])
            group.extend(x - y for x, y in zip(expected, actual, strict=True))
    return {region: {name: {'meanAbs': mean(map(abs, errors)), 'maxAbs': max(map(abs, errors))}
                     for name, errors in terms.items()} for region, terms in groups.items()}

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('web', type=Path)
    parser.add_argument('--mode', default='normal')
    args = parser.parse_args()
    print(json.dumps(check(args.web, args.mode), indent=2))
