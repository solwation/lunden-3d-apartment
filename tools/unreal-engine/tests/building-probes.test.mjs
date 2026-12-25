// #3298: the exterior measurement rays (export-scene.js buildingProbes) stay clear of the garage's parked cars and
// racks. The exporter casts them past `collision` nodes, but test_exterior.py traces every actor of the zone, so a ray
// crossing a parked car's floor-to-ceiling box (export-parked-vehicles.js, #2374) fails in Unreal only.
//   node --test tools/unreal-engine/tests/building-probes.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { GARAGE } from '../../../src/config.js';

// The modules paint labels and textures on canvases while they load and build; no browser here.
globalThis.document ??= { createElement: () => {
  const canvas = { width: 1, height: 1, style: {} }, image = (w, h) => ({ data: new Uint8ClampedArray(Math.max(1, w * h * 4)), width: w, height: h });
  const ctx = new Proxy({
    canvas, measureText: (text) => ({ width: String(text).length * 10 }),
    createImageData: (w, h) => (typeof w === 'object' ? image(w.width, w.height) : image(w, h)),
    getImageData: (_x, _y, w, h) => image(w, h),
    createLinearGradient: () => ({ addColorStop() {} }), createRadialGradient: () => ({ addColorStop() {} }),
    createPattern: () => ({}),
  }, { get: (o, key) => (key in o ? o[key] : key === 'then' ? undefined : () => {}) });
  canvas.getContext = () => ctx;
  return canvas;
} };
const { buildingProbes } = await import('../export-scene.js');
const { Garage } = await import('../../../src/garage.js');

/** Is (x, z) inside the convex footprint `poly` ([[x, z] …], either winding)? */
const inside = (poly, x, z) => {
  let sign = 0;
  for (let i = 0; i < poly.length; i++) {
    const [ax, az] = poly[i], [bx, bz] = poly[(i + 1) % poly.length];
    const c = (bx - ax) * (z - az) - (bz - az) * (x - ax);
    if (Math.abs(c) < 1e-9) continue;
    if (sign && Math.sign(c) !== sign) return false;
    sign = Math.sign(c);
  }
  return true;
};

test('the garage measurement rays miss the parked cars and racks', () => {
  const garage = new Garage();
  // the same footprints export-parked-vehicles.js turns into collision boxes in the kvarteret zone (floor to ceiling)
  const boxes = [...garage.carPolys.map((foot, i) => ({ id: `garage car ${i}`, foot })),
    ...garage.parkedRackSegments.map((edges, i) => ({ id: `garage rack ${i}`, foot: edges.map(([x, z]) => [x, z]) }))];
  assert.ok(garage.carPolys.length > 0, 'the garage has parked cars');
  const rays = buildingProbes(10).filter((p) => p.zone === 'kvarteret');
  assert.ok(rays.some((p) => p.id === 'garage_wall'));
  for (const p of rays) {
    for (let k = 0; k <= 1000; k++) { // 1000 samples: under 2 cm apart on the longest garage ray
      const t = k / 1000, [x, y, z] = p.from.map((v, i) => v + (p.to[i] - v) * t);
      if (y < GARAGE.floor || y > GARAGE.ceiling) continue;
      const box = boxes.find((b) => inside(b.foot, x, z));
      assert.equal(box, undefined, `${p.id} crosses ${box?.id} at [${x.toFixed(2)}, ${y.toFixed(2)}, ${z.toFixed(2)}]`);
    }
  }
});
