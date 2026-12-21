// #2664: the baked loop of the fish in Höje å (river-fish-day.mjs) against the web's own swim and school functions.
//   node tools/unreal-engine/river-fish-day-test.mjs
import assert from 'node:assert/strict';
import { Scene } from 'three';
import { floraSeason } from '../../src/riverflora.js';
import { RiverFlora } from '../../src/riverfloraview.js';
import { swimBedY, swimWater } from '../../src/farwalk.js';
import { RIVER_FISH as C } from '../../src/config.js';
import { fishSpec } from '../../src/riverfishswim.js';
import { presentAt } from '../../src/riverfishschool.js';
import { fishContext, fishLoop } from './river-fish-day.mjs';
import { unrealToWeb } from './coordinates.mjs';

const flora = new RiverFlora({ scene: new Scene(), bedY: swimBedY, open: swimWater });
const t0 = Date.now();
const loop = fishLoop(flora.cover);
const seconds = (Date.now() - t0) / 1000;
const ctx = fishContext(flora.cover);

assert.equal(loop.fish.length, C.count, 'every web fish');
assert.equal(86400 % loop.length, 0, 'the loop divides a day: midnight joins on');
const names = loop.fish.map((f) => f.species);
assert.deepEqual(names, Array.from({ length: C.count }, (_, id) => fishSpec(id, 0, C.seed).spec.name), 'the web species per fish');
const schools = new Set([...ctx.groups.values()].filter((g) => g.size > 1).map((g) => g.lead));
assert(schools.size >= 2, `loose schools among the fish (${schools.size})`);

const at = (k, t) => { let i = 0; while (i + 1 < k.times.length && k.times[i + 1] <= t) i++; return i; };
for (let month = 1; month <= 12; month++)
  assert.equal(month >= loop.leafMonths[0] && month <= loop.leafMonths[1], floraSeason(month).leaves);
assert(loop.rings.some((r) => r.winterCm), 'some rings follow the changed winter holds');
const bare = fishContext({ ...flora.cover, lilies: [] });
assert(bare.cover.length < ctx.cover.length && bare.cover.every((c) => c.kind === 'stone'));
let changed = 0, keys = 0, outside = 0, worst = 0;
for (const f of loop.fish) {
  const winter = structuredClone(f.keys);
  for (const [i, cm, yaw, speed, water] of f.winter) {
    assert(i >= 0 && i < winter.times.length);
    winter.cm[i] = cm; winter.yaw[i] = yaw; winter.speed[i] = speed; winter.waterCm[i] = water;
    changed++;
  }
  keys += f.keys.times.length;
  check(f.id, f.keys, ctx);
  check(f.id, winter, bare);
}
assert(changed > 0 && changed < keys / 2, 'store only the winter differences');
function check(id, k, context) {
  assert.equal(k.times[0], 0); assert(Math.abs(k.times.at(-1) - loop.length) < 1e-6, 'a key at the loop end');
  assert(k.times.every((t, i) => !i || t > k.times[i - 1]), 'keys strictly ascending');
  const a = unrealToWeb(k.cm[0]), b = unrealToWeb(k.cm.at(-1));
  assert(Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]) < 0.05, `fish ${id}: the loop closes`);
  for (let i = 0; i < k.times.length; i++) {
    const [x, y, z] = unrealToWeb(k.cm[i]);
    if (!swimWater(x, z)) outside++;
    assert(y < k.waterCm[i] / 100, `fish ${id} key ${i} under the water line`);
    assert(y > swimBedY(x, z), `fish ${id} key ${i} over the drawn bed`);
  }
  // between the keys, outside the eased seam, the loop is the web's own drawn place
  for (let t = 3.3; t < loop.length - loop.blendSeconds; t += 47.9) {
    const i = at(k, t), j = Math.min(i + 1, k.times.length - 1), u = j > i ? (t - k.times[i]) / (k.times[j] - k.times[i]) : 0;
    const p = [0, 1, 2].map((c) => k.cm[i][c] + (k.cm[j][c] - k.cm[i][c]) * u), w = unrealToWeb(p), o = presentAt(id, loop.t0 + t, context, {});
    worst = Math.max(worst, Math.hypot(w[0] - o.x, w[1] - o.y, w[2] - o.z));
  }
}
assert(worst < 0.06, `the keys follow the web within 6 cm (worst ${(worst * 100).toFixed(1)} cm)`);
assert(outside === 0, `every key in the open water between the banks (${outside} outside)`);
assert(keys < 80000, `a compact loop (${keys} keys)`);
assert(loop.rings.length > 100 && loop.rings.some((r) => r.take) && loop.rings.some((r) => !r.take), 'rises and takes leave rings');
console.log(`river fish loop ok: ${loop.length} s, seam ${loop.seamM} m, ${keys} keys, ${changed} winter changes, ${loop.rings.length} rings, ${schools.size} schools, ` +
  `worst ${(worst * 100).toFixed(1)} cm, ${seconds} s`);
