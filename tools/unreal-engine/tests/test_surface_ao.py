"""#2489 surface AO contract: source multiplier, decode, coordinates and shader text; no Unreal import.

Optionally validates a real export: python3 test_surface_ao.py <measurements.json>
"""
import json
import math
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'python'))
import surface_ao

MEASUREMENTS = sys.argv.pop(1) if len(sys.argv) > 1 and sys.argv[1].endswith('.json') else None


def sample():
    wall = {'triangles': 1, 'yMin': 0, 'yMax': .6,
            'positions': [1, 0, 2, 1, .6, 2, 1, 0, 3], 'aDist': [0, 2.5, 100, 100, .6, 1.9, 100, 100, 0, 2.5, 100, .2]}
    # a no-floor triangle above the stair opening, as buildWallAO's hole corner columns
    wall['triangles'] = 2
    wall['positions'] += [2, 1, 2, 2, 1.5, 2, 2, 1, 3]
    wall['aDist'] += [100, 1.5, .1, 100, 100, 1.0, .1, 100, 100, 1.5, 1.1, 100]
    plane = {'kind': 'floor', 'y': .007, 'width': 4, 'height': 4, 'png': 'iVBORw0KGgo=',
             'vertices': [[0, .007, 0, 0, 0], [1, .007, 0, 1, 0], [0, .007, 1, 0, 1]], 'indices': [0, 1, 2]}
    return {'version': 1, 'native': 'modulate-srgb-decoded', 'blendSpace': 'display-srgb-multiply',
            'coordinates': {'units': 'metres', 'axes': 'x east, y up, z south'},
            'coefficients': {'floor': [.3, .12], 'ceil': [.25, .2], 'corner': [.3, .16]},
            'units': [{'id': 'l1007', 'walls': [wall], 'planes': [plane, dict(plane, kind='ceiling')]}]}


class SurfaceAO(unittest.TestCase):
    def test_source_multiplier_and_decode(self):
        data = surface_ao.validate(sample())
        self.assertAlmostEqual(surface_ao.multiplier(data, [0, 100, 100, 100]), .7)
        self.assertAlmostEqual(surface_ao.multiplier(data, [.12, 100, 100, 100]), 1-.3*math.exp(-1))
        self.assertEqual(surface_ao.multiplier(data, [100, 100, 100, 100]), 1.0)
        self.assertEqual(surface_ao.srgb_decode(1.0), 1.0)
        self.assertAlmostEqual(surface_ao.srgb_decode(.5), 0.21404114, places=6)

    def test_axes_and_channels(self):
        wall = sample()['units'][0]['walls'][0]
        corners = surface_ao.wall_vertices(wall)
        self.assertEqual(corners[1], ([100, 200, 60], (100, 100)))
        self.assertEqual(corners[2][1], (100, .2))
        heights = surface_ao.storey(wall)
        self.assertAlmostEqual(heights[0], 0)
        self.assertAlmostEqual(heights[1], 2.5)
        for k, corner in enumerate(corners):
            for got, want in zip(surface_ao.decode(heights, corner), wall['aDist'][4*k:4*k+4]):
                self.assertAlmostEqual(got, want)
        self.assertEqual(surface_ao.level_for('l1007'), surface_ao.LEVELS['l1007'])
        self.assertEqual(surface_ao.level_for('L1004'), surface_ao.VISIT_LEVEL)

    def test_shader_uses_every_source_term(self):
        code = surface_ao.wall_code(sample())
        for term in ('d.x,0.0)/0.12', 'd.y,0.0)/0.20000000000000001', 'd.z', 'd.w', 'h-Y0', 'YC-h', 'pow((v+0.055)/1.055,2.4)'):
            self.assertIn(term, code)

    def test_display_factor_matches_web_after_neutral_tone_mapping(self):
        for x in (0.005, 0.05, 0.3, 0.76, 1.5, 6.0):  # toe, linear, shoulder
            for v in (0.55, 0.75, 0.95, 1.0):
                m = surface_ao.display_factor(v, x)
                shown = surface_ao.srgb_encode(surface_ao.neutral_grey(x))
                self.assertAlmostEqual(surface_ao.srgb_encode(surface_ao.neutral_grey(m*x)), v*shown, places=5)
        self.assertEqual(surface_ao.display_factor(1.0, 0.0), 1.0)
        self.assertIn('o<=0.0031308?o*12.92', surface_ao.plane_code())

    def test_rejects_broken_arrays(self):
        bad = sample()
        bad['units'][0]['walls'][0]['aDist'].pop()
        with self.assertRaises(ValueError):
            surface_ao.validate(bad)
        bad = sample()
        bad['units'][0]['planes'].pop()
        with self.assertRaises(ValueError):
            surface_ao.validate(bad)

    @unittest.skipUnless(MEASUREMENTS, 'no export given')
    def test_actual_export(self):
        data = json.loads(Path(MEASUREMENTS).read_text())['site']['surfaceAO']
        surface_ao.validate(data)
        self.assertEqual(sorted(u['id'] for u in data['units']), ['L1004', 'L1201', 'l1007'])
        self.assertGreater(data['ported']['triangles'], 0)
        worst = 0.0
        for unit in data['units']:
            for wall in unit['walls']:
                heights = surface_ao.storey(wall)
                for k, corner in enumerate(surface_ao.wall_vertices(wall)):
                    source = wall['aDist'][4*k:4*k+4]
                    worst = max(worst, abs(surface_ao.multiplier(data, surface_ao.decode(heights, corner))
                                           - surface_ao.multiplier(data, source)))
        self.assertLess(worst, 1e-4)  # the shader's reconstruction gives the source multiplier at every vertex


if __name__ == '__main__':
    unittest.main()
