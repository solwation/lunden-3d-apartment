"""#2489 surface AO contract: source multiplier, wall quads, data texture and post-process text; no Unreal import.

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
    def test_fill_walls(self):  # #2833: a wall's white cells take the shade beside them, an open floor stays as it is
        row = [0.99, 0.9, 0.7, 1.0, 1.0, 1.0, 1.0, 0.99]
        self.assertEqual(surface_ao.fill_walls(8, 1, row), [0.99, 0.9, 0.7, 0.7, 0.7, 1.0, 1.0, 0.99])

    def test_source_multiplier_and_decode(self):
        data = surface_ao.validate(sample())
        self.assertAlmostEqual(surface_ao.multiplier(data, [0, 100, 100, 100]), .7)
        self.assertAlmostEqual(surface_ao.multiplier(data, [.12, 100, 100, 100]), 1-.3*math.exp(-1))
        self.assertEqual(surface_ao.multiplier(data, [100, 100, 100, 100]), 1.0)
        self.assertEqual(surface_ao.level_for('L1004'), surface_ao.VISIT_LEVEL)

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
        # step 2: the post-process data texture's quads reproduce every source vertex; its canvases decode losslessly
        worst = 0.0
        for unit in data['units']:
            for wall in unit['walls']:
                for q, quad in enumerate(surface_ao.wall_quads(wall)):
                    for i in range(6*q, 6*q+6):
                        x, y, z = wall['positions'][3*i:3*i+3]
                        worst = max(worst, abs(surface_ao.quad_factor(data, quad, x, y, z)
                                               - surface_ao.multiplier(data, wall['aDist'][4*i:4*i+4])))
        self.assertLess(worst, 1e-9)
        layout = surface_ao.data_layout(data)
        self.assertEqual(len(layout['raw']), 16 * layout['width'] * layout['height'])
        self.assertLessEqual(layout['max_cell'], 64)
        code = surface_ao.post_code(data, layout)
        self.assertNotIn('--', code)  # a negative literal after '-' is a decrement for DXC
        self.assertNotRegex(code, r'\bint\(')  # function-style casts in multi-declarators broke DXC
        self.assertIn('return Scene.rgb*v;', code)
        plane = data['units'][0]['planes'][1]
        w, h, values = surface_ao.decode_png(plane['png'])
        self.assertEqual((w, h, len(values)), (plane['width'], plane['height'], w*h))
        self.assertTrue(all(0 <= v <= 1 for v in values))


if __name__ == '__main__':
    unittest.main()
