// #2965: the weekly shark's export (export-river-shark.js) against the web's own src/sharkswim.js.
//   node tools/unreal-engine/river-shark-test.mjs   (from the repository root: models/shark.glb is read from there)
// `evaluate` is river_shark.py's Blueprint arithmetic in JavaScript: the civil clock, the window lookup, the path numbers and
// riverPoint on the exported vertices. It must put the fin where sharkAt does at any instant of any window.
import assert from 'node:assert/strict';
import { Group } from 'three';
import { RIVER_FISH as C, SHARK as S } from '../../src/config.js';
import { sharkAt, sharkNow, sharkWindow } from '../../src/sharkswim.js';
import { civilSeconds, sharkParts, skyDate, SHARK_WINDOWS } from './export-river-shark.js';

const root = new Group();
const { rows, triangles } = await sharkParts(root, 'river-fish');
assert.equal(root.children.length, Object.keys(rows.nodes).length, 'one mesh per node');
assert(triangles > 2000 && triangles < 6000, `a modest triangle count (${triangles})`);

/** The river's centre line at s (m) from the exported vertices, as RiverAt in river_shark.py. */
function riverAt(s) {
  const R = rows.river, n = R.s.length;
  let lo = 0; for (let i = 0; i < n; i++) if (R.s[i] <= s) lo = i; // (the Blueprint's binary search finds the same)
  lo = Math.min(lo, n - 2);
  const k = Math.max(0, Math.min(1, (s - R.s[lo]) / (R.s[lo + 1] - R.s[lo])));
  const lerp = (a, b) => a + (b - a) * k;
  let nx = lerp(R.normal[lo][0], R.normal[lo + 1][0]), ny = lerp(R.normal[lo][1], R.normal[lo + 1][1]);
  const l = Math.hypot(nx, ny) || 1; nx /= l; ny /= l;
  return { x: lerp(R.cm[lo][0], R.cm[lo + 1][0]), y: lerp(R.cm[lo][1], R.cm[lo + 1][1]), nx, ny, hw: lerp(R.halfWidthM[lo], R.halfWidthM[lo + 1]) };
}
function base(i, u) {
  const W = rows.windows, s = W.c[i] + W.half[i] * Math.sin((2 * Math.PI * u) / rows.passS + W.ph[i]);
  const p = riverAt(s), free = Math.max(0, p.hw - rows.edgeM);
  const lat = Math.sin((2 * Math.PI * u) / (rows.passS * 0.37) + W.ph2[i]) * rows.side * free * 100;
  return { x: p.x + p.nx * lat, y: p.y + p.ny * lat, s };
}
/** The fin's base (cm) and heading at the sky's civil seconds, or null outside every window. */
function evaluate(civil) {
  const W = rows.windows, k = Math.floor(civil / rows.periodS);
  for (const i of [k, k - 1]) {
    if (i < 0 || i >= W.start.length || civil < W.start[i] || civil >= W.end[i]) continue;
    const u = civil - W.start[i], o = base(i, u), a = base(i, u - 0.5), b = base(i, u + 0.5);
    const show = Math.max(0, Math.min(1, u / rows.rampS, (W.end[i] - civil) / rows.rampS));
    const water = rows.river.waterAtZeroCm - o.s * rows.river.fallPerM * 100;
    return { i, x: o.x, y: o.y, z: water - rows.finHeightCm * (1 - show) - rows.finSinkCm, heading: Math.atan2(b.y - a.y, b.x - a.x) * 180 / Math.PI, water };
  }
  return null;
}

assert.equal(rows.windows.start.length, SHARK_WINDOWS);
// every window and the instants round it: the same as the web, within 2 cm (rounding of the exported numbers)
let worst = 0, worstYaw = 0, seen = 0;
for (let k = 0; k < SHARK_WINDOWS; k += 7) {
  const w = sharkWindow(k, C.seed, false);
  for (const t of [w.start - 1, w.start + 0.01, w.start + 13, (w.start + w.end) / 2, w.end - 5, w.end + 1]) {
    const e = evaluate(civilSeconds(t)), web = sharkNow(t, C.seed, false);
    assert.equal(!!e, !!web, `window ${k} at ${t - w.start} s: in the window on both sides`);
    if (!e) continue;
    assert.equal(e.i, k);
    const o = sharkAt(w, t, {}, C.seed);
    const d = Math.hypot(e.x - o.x * 100, e.y - o.z * 100, e.water - o.y * 100);
    const yaw = Math.abs(((e.heading - (90 - o.yaw * 180 / Math.PI)) % 360 + 540) % 360 - 180);
    worst = Math.max(worst, d); worstYaw = Math.max(worstYaw, yaw); seen++;
  }
}
assert(worst < 2, `the fin where the web has it (worst ${worst.toFixed(2)} cm)`);
assert(worstYaw < 0.5, `heading as the web's (worst ${worstYaw.toFixed(3)} deg)`);
// the PIE test's instants: the sky date and hour put the game's fin on the web's
for (const c of rows.checks) {
  const civil = (Date.UTC(c.year, c.month - 1, c.day) / 1000 - C.epoch) + c.hour * 3600, e = evaluate(civil);
  assert(e && Math.hypot(e.x - c.cm[0], e.y - c.cm[1], e.z - c.cm[2]) < 2, `check ${JSON.stringify(c)}`);
}
const o = rows.outside;
assert.equal(evaluate((Date.UTC(o.year, o.month - 1, o.day) / 1000 - C.epoch) + o.hour * 3600), null, 'no shark outside the windows');
// summer time: a July window is two hours ahead of UTC on the sky's clock, a January one hour
assert.equal(skyDate(civilSeconds(sharkWindow(9).start)).hour - new Date((C.epoch + sharkWindow(9).start) * 1000).getUTCHours() | 0, 1);
assert(rows.bodyTopCm > 15 && rows.bodyTopCm < 45, `the body's back under the fin (${rows.bodyTopCm} cm)`);
assert.equal(rows.lengthM, S.len);
console.log(`river-shark-test OK: ${SHARK_WINDOWS} windows, ${seen} instants within ${worst.toFixed(2)} cm and ${worstYaw.toFixed(3)} deg, ${triangles} triangles, ` +
  `checks ${rows.checks.map((c) => `${c.year}-${c.month}-${c.day} ${c.hour.toFixed(3)} h`).join(', ')}`);
