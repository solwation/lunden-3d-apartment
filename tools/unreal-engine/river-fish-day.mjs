// #2664 (part of #2345): the fish in Höje å for Unreal, baked from the web's own pure swim functions.
// src/riverfishswim.js places every fish as a pure function of (seed, id, life, the room's clock) and src/riverfishschool.js draws
// each one at `presentAt` (its loose school, the still moments in the lee of a stone or lily patch, the quick takes at the surface).
// Nothing depends on the hour, so Unreal does not need a whole day: one loop of `length` s of the web's clock, a divisor of a day so
// midnight joins on, is sampled every STEP s and the last BLEND s ease into the loop's start (the loop with the smallest seam is
// chosen). The game plays it at BP_LundenSky.Hour x 3600 mod length, so every Windows player and a late joiner sees the same fish
// at the same place. Rings: each shared rise (riverfishswim.js ringsAt, moved by moveRing) and each take (takeRings) of the loop,
// once, with its birth time, place and size. No three.js: node runs it (tools/unreal-engine/river-fish-day-test.mjs).
import { RIVER_FISH as C, RIVER_FISH_SCHOOL as SC, RIVER_FLORA, SITE } from '../../src/config.js';
import { fishSpec, ringsAt, riverPoint, riverProject, waterAt } from '../../src/riverfishswim.js';
import { swimWater } from '../../src/farwalk.js';
import { schoolContext, presentAt, coverFrame, takeRings, moveRing } from '../../src/riverfishschool.js';
import { onParkPath, parkDeckAt, parkFillAt } from '../../src/riverpark.js';
import { deckAt } from '../../src/riverbridge.js';
import { lampGroundY, renderedTerrainY, treeFeet } from '../../src/surroundings.js';
import { roundCm, webRotationYToUnrealYaw, webToUnrealRounded } from './coordinates.mjs';

const DAY = 86400, STEP = 0.2, BLEND = 60, TOL_CM = 3, TOL_DEG = 6, MIN_LOOP = 1200, MAX_LOOP = 3600;
const sm = (t) => (t <= 0 ? 0 : t >= 1 ? 1 : t * t * (3 - 2 * t));
const wrapPi = (a) => { a %= 2 * Math.PI; return a > Math.PI ? a - 2 * Math.PI : a < -Math.PI ? a + 2 * Math.PI : a; };

/** The loop lengths tried: the divisors of a day between MIN_LOOP and MAX_LOOP s (whole seconds). */
export const loopLengths = () => { const out = []; for (let l = MIN_LOOP; l <= MAX_LOOP; l++) if (DAY % l === 0) out.push(l); return out; };

/** The context every fish is drawn in: all of them alive in their first life, the same seasonal cover as RiverFish.update. */
export function fishContext(cover) {
  const specs = Array.from({ length: C.count }, (_, id) => fishSpec(id, 0, C.seed));
  return schoolContext(specs, C.seed, coverFrame(cover.leaves ? cover.stones.concat(cover.lilies) : cover.stones));
}

/** Fish `id` drawn at web time `t`: [x, y, z, yaw (three.js rotation.y), speed m/s, water y, s along, d across the river]. */
function drawn(id, t, ctx, o = {}) {
  presentAt(id, t, ctx, o);
  return [o.x, o.y, o.z, o.yaw, o.speed, o.water, o.s, o.d];
}
const RP = {};

/** Keep the keys straight interpolation needs: a sample is dropped while every skipped sample lies within TOL_CM / TOL_DEG of
 *  the line between the last kept key and the next candidate. */
function reduce(samples, winter) {
  const keep = [0];
  let a = 0;
  const off = (rows, i, j, k) => {
    const u = (rows[k].t - rows[i].t) / (rows[j].t - rows[i].t), A = rows[i], B = rows[j], K = rows[k];
    const d = Math.hypot(...[0, 1, 2].map((c) => A.cm[c] + (B.cm[c] - A.cm[c]) * u - K.cm[c]));
    const yaw = A.yaw + wrapPi((B.yaw - A.yaw) * Math.PI / 180) * 180 / Math.PI * u;
    return d > TOL_CM || Math.abs(wrapPi((yaw - K.yaw) * Math.PI / 180)) * 180 / Math.PI > TOL_DEG;
  };
  for (let j = 2; j < samples.length; j++) {
    let bad = false;
    for (let k = a + 1; k < j && !bad; k++) bad = off(samples, a, j, k) || off(winter, a, j, k);
    if (bad) { keep.push(j - 1); a = j - 1; }
  }
  keep.push(samples.length - 1);
  return keep;
}

/** The seam of a loop of `length` s from web time `t0`: the summed distance (m) between each fish's place at the loop's end and start. */
function seam(ctx, t0, length) {
  let sum = 0; const a = {}, b = {};
  for (let id = 0; id < C.count; id++) {
    drawn(id, t0, ctx, a); drawn(id, t0 + length, ctx, b);
    sum += Math.hypot(a.x - b.x, a.y - b.y, a.z - b.z);
  }
  return sum;
}

/** Every ring of the loop once: shared rises (ringsAt + moveRing) and school takes (takeRings), with their birth in loop time. */
function loopRings(ctx, t0, length) {
  const seen = new Map();
  const add = (r, t) => {
    const born = t - r.age - t0, key = `${r.id}:${r.take ? 't' : 'r'}:${born.toFixed(2)}`;
    if (born < 0 || born >= length || seen.has(key)) return;
    seen.set(key, { born, cm: webToUnrealRounded([r.x, r.y, r.z]), life: r.life ?? C.ring.life, r: r.r ?? C.ring.r,
      glow: r.glow ?? C.ring.glow, take: !!r.take, fish: r.id });
  };
  for (let t = t0; t < t0 + length + C.ring.life + 1; t += STEP) {
    const out = [];
    for (let id = 0; id < C.count; id++) {
      const from = out.length; ringsAt(ctx.specs.get(id), t, out, C.seed);
      for (let i = from; i < out.length; i++) moveRing(out[i], t, ctx);
    }
    takeRings(t, ctx, out);
    for (const r of out) add(r, t);
  }
  return [...seen.values()].sort((a, b) => a.born - b.born);
}

function samplesFor(id, ctx, t0, length) {
  const f = ctx.specs.get(id), samples = [], o = {};
  const n = Math.round(length / STEP);
  for (let i = 0; i <= n; i++) {
    const u = i * STEP;
    let [x, y, z, yaw, speed, water, s, d] = drawn(id, t0 + u, ctx, o);
    const w = sm((u - (length - BLEND)) / BLEND);
    if (w > 0) { // ease into the loop's start (the place the web has `length` s earlier) along the river, never across a bank
      const [, y0, , yaw0, speed0, water0, s0, d0] = drawn(id, t0 + u - length, ctx, {});
      s += (s0 - s) * w; d += (d0 - d) * w; y += (y0 - y) * w; speed += (speed0 - speed) * w; water += (water0 - water) * w;
      riverPoint(s, RP);
      const room = Math.max(0, RP.hw - C.edge - f.spec.len / 2); d = Math.max(-room, Math.min(room, d));
      x = RP.x + RP.nx * d; z = RP.z + RP.nz * d;
      yaw += wrapPi(yaw0 - yaw) * w;
    }
    samples.push({ t: Math.round(u * 1000) / 1000, cm: webToUnrealRounded([x, y, z]), yaw: webRotationYToUnrealYaw(yaw),
      speed: Math.round(speed * 1000) / 1000, waterCm: roundCm(water * 100) });
  }
  return samples;
}

/** The baked loop: { length, t0, fish: [{ id, species, keys: { times, cm, yaw, speed, waterCm } }], rings }. `cover` is RiverFlora's
 *  cover ({ stones, lilies } in the world, src/riverfloraview.js) on the export's site. */
export function fishLoop(cover, t0 = 0) {
  const ctx = fishContext({ ...cover, leaves: true }), bare = fishContext({ ...cover, leaves: false });
  const lengths = loopLengths();
  let length = lengths[0], best = Infinity;
  for (const l of lengths) { const s = seam(ctx, t0, l); if (s < best) { best = s; length = l; } }
  const fish = [];
  for (let id = 0; id < C.count; id++) {
    const f = ctx.specs.get(id);
    const summer = samplesFor(id, ctx, t0, length), winter = samplesFor(id, bare, t0, length);
    // Keep the same indices for both seasons. Only send the winter values that differ at those indices.
    const indices = reduce(summer, winter), keys = indices.map((i) => summer[i]), changes = [];
    indices.forEach((i, index) => {
      const a = summer[i], b = winter[i];
      if (a.yaw !== b.yaw || a.speed !== b.speed || a.waterCm !== b.waterCm || a.cm.some((v, j) => v !== b.cm[j]))
        changes.push([index, b.cm, b.yaw, b.speed, b.waterCm]);
    });
    fish.push({ id, winter: changes, species: f.spec.name, wag: Math.round(f.wag * 1e4) / 1e4, keys: { times: keys.map((k) => k.t), cm: keys.map((k) => k.cm), yaw: keys.map((k) => k.yaw),
      speed: keys.map((k) => k.speed), waterCm: keys.map((k) => k.waterCm) } });
  }
  const schools = [...ctx.groups.values()].filter((g) => g.rank === 0 && g.size > 1).map((g) => g.members);
  // Cover changes where the fish rises, never when. Keep one set of births, sizes and lifetimes.
  const rings = loopRings(ctx, t0, length), winterRings = loopRings(bare, t0, length);
  if (rings.length !== winterRings.length) throw new Error('Seasonal fish ring counts differ');
  rings.forEach((ring, i) => {
    const other = winterRings[i];
    if (ring.born !== other.born || ring.fish !== other.fish || ring.take !== other.take)
      throw new Error('Seasonal fish ring order differs');
    if (ring.cm.some((v, j) => v !== other.cm[j])) ring.winterCm = other.cm;
  });
  return { length, t0, seamM: Math.round(best * 100) / 100, blendSeconds: BLEND, fish, schools, views: footpathViews(ctx, t0, length, schools),
    leafMonths: RIVER_FLORA.lilies.months, rings };
}

const EYE = 1.6; // m: an eye over the path (the player's eye height, *guess* for the pictures only)
// #2966: the timber bridge and its earth ramps are separate from the valley mesh.
// An eye inside a ramp sees through its back faces on the web but fails PIE's two-sided trace.
const fishEye = (x, z, ground) => [x, Math.max(ground, parkDeckAt(x, z) ?? -Infinity, parkFillAt(x, z) ?? -Infinity) + EYE, z];
// The timber deck itself can still hide a fish even with clear ground below it.
function fishSight(eye, look) {
  const { deckY, slab } = SITE.riverPark.woodBridge;
  const dx = look[0] - eye[0], dy = look[1] - eye[1], dz = look[2] - eye[2];
  // Check the sides too. Sample only the stretch inside the slab's height range, every 5 cm.
  if (eye[1] > deckY && look[1] < deckY - slab) {
    const top = (deckY - eye[1]) / dy, bottom = (deckY - slab - eye[1]) / dy;
    const steps = Math.max(1, Math.ceil(Math.hypot(dx, dz) * (bottom - top) / 0.05));
    for (let i = 0; i <= steps; i++) {
      const t = top + (bottom - top) * i / steps;
      if (parkDeckAt(eye[0] + dx * t, eye[2] + dz * t) !== null) return false;
    }
  }
  return clearSight(eye, look, lampGroundY);
}
/** Points every metre along the river park's paths (SITE.riverPark.paths) that onParkPath confirms, and along the GC bridge's
 *  deck over the river (SITE.bridges.gc): [x, z, ground y]. */
export function pathPoints() {
  const out = [], line = (pts, keep) => {
    for (let i = 1; i < pts.length; i++) {
      const [a, b] = pts[i - 1], [c, d] = pts[i], n = Math.max(1, Math.ceil(Math.hypot(c - a, d - b)));
      for (let k = 0; k < n; k++) { const x = a + (c - a) * k / n, z = b + (d - b) * k / n, y = keep(x, z); if (y !== null) out.push([x, z, y]); }
    }
  };
  for (const p of SITE.riverPark.paths) line(p.path, (x, z) => (onParkPath(x, z) ? renderedTerrainY(x, z) : null));
  line(SITE.bridges.gc.ends, (x, z) => deckAt(x, z));
  return out;
}
const TRUNK = 0.8; // m: a sight line keeps this clear of every tree foot (treeFeet, filled once the site is built)
/** True when the drawn ground stays under and every trunk clear of the straight line from the eye [x, y, z] to the point looked at. */
export function clearSight(eye, look, surface = renderedTerrainY) {
  const [ex, ey, ez] = eye, [lx, ly, lz] = look, n = Math.ceil(Math.hypot(lx - ex, lz - ez) / 0.25);
  for (let i = 1; i < n; i++) {
    const k = i / n, x = ex + (lx - ex) * k, z = ez + (lz - ez) * k, y = ey + (ly - ey) * k;
    if (Math.hypot(lx - x, lz - z) > 1.5 && surface(x, z) > y) return false;
  }
  const dx = lx - ex, dz = lz - ez, l2 = dx * dx + dz * dz;
  return !treeFeet.some((t) => { const k = Math.max(0, Math.min(1, ((t.x - ex) * dx + (t.z - ez) * dz) / l2)); return Math.hypot(ex + dx * k - t.x, ez + dz * k - t.z) < TRUNK; });
}
/** Footpath views for the pictures and the PIE test: for each school (most members first, then the big lone fish) the loop
 *  moment when its fish are together (within 2.5 m), nearest a park path (3-25 m) and nearest the surface, with the path points
 *  that see them over the drawn ground and past the trunks; the eye EYE m over the drawn ground or deck: { clock, fish, depthCm, eyeCm,
 *  lookCm, eyes (the next clear path points, nearest first, for a game whose trees or ground hide the first) }. The first school
 *  is also seen from the bank top 2-8 m beyond the water's edge (`bank`), where a walker leaves the path to look. */
export function footpathViews(ctx, t0, length, schools, count = 4) {
  const views = [], o = {}, paths = pathPoints();
  const big = [...ctx.specs.values()].filter((f) => ctx.groups.get(f.id).size === 1 && f.spec.len >= 0.45).map((f) => [f.id]);
  for (const members of [...schools].sort((a, b) => b.length - a.length).concat(big)) {
    let best = null;
    for (let c = 30; c < length - BLEND; c += 5) {
      const at = members.map((id) => ({ ...presentAt(id, t0 + c, ctx, o) }));
      const cx = at.reduce((s, p) => s + p.x, 0) / at.length, cz = at.reduce((s, p) => s + p.z, 0) / at.length;
      const spread = Math.max(...at.map((p) => Math.hypot(p.x - cx, p.z - cz))), depth = at.reduce((s, p) => s + p.water - p.y, 0) / at.length;
      if (spread > 2.5) continue;
      const near = paths.map(([x, z, y]) => [x, z, y, Math.hypot(x - cx, z - cz)]).filter((e) => e[3] >= 3 && e[3] <= 25).sort((a, b) => a[3] - b[3]);
      if (!near.length || (best && near[0][3] + 10 * depth >= best.score)) continue;
      const look = [cx, at[0].water - 0.15, cz], eyes = [];
      for (const [x, z, y] of near) {
        const e = fishEye(x, z, y);
        if (eyes.length < 16 && eyes.every((q) => Math.hypot(q[0] - x, q[2] - z) > 1.5) && fishSight(e, look)) eyes.push(e);
      }
      if (eyes.length) best = { score: near[0][3] + 10 * depth, c, depth, look, eyes };
    }
    if (!best) continue;
    views.push({ clock: best.c, fish: members, depthCm: roundCm(best.depth * 100), eyeCm: webToUnrealRounded(best.eyes[0]),
      eyes: best.eyes.map(webToUnrealRounded), lookCm: webToUnrealRounded(best.look) });
    if (members.length > 1 && views.filter((v) => v.bank).length === 0) { // a school also from the bank top, a few metres off
      const [lx, , lz] = best.look, q = riverProject(lx, lz), r = riverPoint(q.s), eyes = [];
      for (const side of [1, -1]) for (let d = r.hw + 2; d <= r.hw + 8 && eyes.length < 16; d += 0.5) {
        const x = lx + r.nx * side * (d - q.d * side), z = lz + r.nz * side * (d - q.d * side), e = fishEye(x, z, renderedTerrainY(x, z));
        if (swimWater(x, z) === false && fishSight(e, best.look)) eyes.push(e);
      }
      if (eyes.length) views.push({ clock: best.c, fish: members, depthCm: roundCm(best.depth * 100), eyeCm: webToUnrealRounded(eyes[0]),
        eyes: eyes.map(webToUnrealRounded), lookCm: webToUnrealRounded(best.look), bank: true });
    }
    if (views.length >= count - 1) break;
  }
  // and one from the GC bridge: the fish that comes nearest under it in the loop, looked down at
  const deck = paths.filter((p) => deckAt(p[0], p[1]) !== null);
  let near = null;
  for (let c = 30; c < length - BLEND; c += 5) for (const f of ctx.specs.values()) {
    const p = presentAt(f.id, t0 + c, ctx, o);
    for (const [x, z, y] of deck) {
      const d = Math.hypot(x - p.x, z - p.z);
      if (d >= 2 && (!near || d + (p.water - p.y) < near.score)) near = { score: d + (p.water - p.y), c, id: f.id, depth: p.water - p.y, look: [p.x, p.water - 0.15, p.z], eye: [x, y + EYE, z] };
    }
  }
  if (near) views.push({ clock: near.c, fish: [near.id], depthCm: roundCm(near.depth * 100), eyeCm: webToUnrealRounded(near.eye),
    eyes: [webToUnrealRounded(near.eye)], lookCm: webToUnrealRounded(near.look), bridge: true });
  return views;
}

/** Where the web's swim functions put the river's water line at chainage `s` (for tests). */
export const waterLine = waterAt;
export { SC as schoolConfig };
