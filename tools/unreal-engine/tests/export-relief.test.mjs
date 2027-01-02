// #3096: bump maps worked out as glTF normal maps (export-relief.js), and the roofs' seam in the tile shader against the web's own map.
import assert from 'node:assert/strict';
import fs from 'node:fs';
import test from 'node:test';
import { bumpNormals, seen } from '../export-relief.js';
import { roofMapPixels } from '../../../src/roofsurface.js';
import { ROOF_SURFACE as R } from '../../../src/config.js';

const picture = (w, h, grey) => ({ width: w, height: h, data: Uint8Array.from({ length: w * h * 4 }, (_, i) => (i % 4 === 3 ? 255 : grey((i >> 2) % w, Math.floor((i >> 2) / w)))) });
const at = (p, x, y) => [...p.data.slice((y * p.width + x) * 4, (y * p.width + x) * 4 + 3)].map((v) => v / 127.5 - 1);

test('a flat height gives straight normals and nothing to see', () => {
  const p = bumpNormals(picture(8, 8, () => 140), { scale: 3 });
  assert.equal(seen(p), false);
  assert.ok(at(p, 3, 3).every((v, i) => Math.abs(v - [0, 0, 1][i]) < 0.005));
});

test('a slope leans away from where it rises, as steep as bumpScale says', () => {
  const ramp = picture(16, 16, (x) => x * 10), n = at(bumpNormals(ramp, { scale: 2, wrapS: false }), 8, 8);
  const slope = 2 * 10 / 255;
  assert.ok(Math.abs(n[0] / n[2] + slope) < 0.01 && Math.abs(n[1]) < 0.005, String(n));
});

test('v runs up a picture whose first row is its top, and down the rows of one that is not', () => {
  const ramp = picture(16, 16, (x, y) => y * 10);
  assert.ok(at(bumpNormals(ramp, { scale: 2, wrapT: false, up: true }), 8, 8)[1] > 0.05);
  assert.ok(at(bumpNormals(ramp, { scale: 2, wrapT: false, up: false }), 8, 8)[1] < -0.05);
});

test('strengths written in metres tilt nothing one can see, on the web or here', () => {
  const rough = picture(32, 32, (x, y) => ((x * 7 + y * 13) % 5) * 60);
  for (const scale of [0.0006, 0.004, 0.0045]) assert.equal(seen(bumpNormals(rough, { scale })), false, String(scale));
  assert.equal(seen(bumpNormals(rough, { scale: 0.5 })), true);
});

test("the roofs' seam in the tile shader is the web map's three texels", () => {
  const source = fs.readFileSync(new URL('../python/build_materials.py', import.meta.url), 'utf8');
  const [, a, b, c, base] = source.match(/float3\((-?[\d.]+), (-?[\d.]+), (-?[\d.]+)\)\) \/ ([\d.]+);/).map(Number);
  assert.deepEqual([a, b, c, base], [-R.seamShadow, R.seamLip, -R.seamBack, R.base]);
  const map = roofMapPixels(), strip = R.size / R.panels; // and they are the strip's first, second and last texel
  const mean = (x) => { let sum = 0; for (let y = 0; y < R.size; y++) for (let s = 0; s < R.panels; s++) sum += map[y * R.size + s * strip + x]; return sum / R.size / R.panels; };
  const face = mean(strip / 2);
  for (const [x, step] of [[0, a], [1, b], [strip - 1, c]]) assert.ok(Math.abs(mean(x) - face - step) < 6, `${x}: ${mean(x) - face} for ${step}`);
  const roofs = Object.entries(JSON.parse(fs.readFileSync(new URL('../material-map.json', import.meta.url), 'utf8')).materials)
    .filter(([, m]) => m.params?.SnowRoof && m.parent?.endsWith('/M_LundenTiled'));
  assert.equal(roofs.length, 3);
  for (const [name, { params }] of roofs) assert.deepEqual([params.SeamTexels, params.Size[0], params.Joint], [R.size, 1 / R.panels, 0], name);
});
