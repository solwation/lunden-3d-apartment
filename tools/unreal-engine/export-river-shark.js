// The weekly shark in Höje å for Unreal (#2965, the web's #1769). Its meshes go into the `river-fish` zone (river_fish.py
// imports them with the fish) and its schedule into site.riverFish.shark; river_shark.py draws it.
// - Meshes (src/shark.js): the swimming fin (finGeometry(SHARK.fin x 1.15), shark.glb's Shark_fin), the body under the
//   water (src/sharksurface.js sharkBodyGeometry at SHARK.len, the cut where the fin was painted as its back, with the fish's
//   flex in UV0 as export-river-fish.js), the caught shark on its side rolled either way (the web's carcass, lifted onto the
//   ground), the skeleton (skeletonGeometry, shark.glb's Shark_skeleton) and the V of the wake.
// - When: src/sharkswim.js sharkWindow for the room's default seed, every period from RIVER_FISH.epoch for WINDOWS periods,
//   written on Lund's civil clock (BP_LundenSky's date and hour, seconds since 2026-11-01 00:00 civil), with the path's own
//   numbers (pathOf: centre, half span, phases) so the game evaluates sharkAt itself; plus the river's centre line
//   (riverfishswim.js riverPoint: the path's vertices, blended normals and half widths) and the water's fall (waterAt).
// - checks: sharkAt itself at a few instants, for river-shark-test.mjs and the PIE test.
import { BufferGeometry, Color, Float32BufferAttribute, BufferAttribute, Mesh, MeshStandardMaterial, Vector3 } from 'three';
import { FISH_SURFACE, RIVER_FISH as C, SHARK as S, SITE } from '../../src/config.js';
import { finGeometry, loadSharkModel, skeletonGeometry } from '../../src/shark.js';
import { sharkBodyGeometry } from '../../src/sharksurface.js';
import { caughtFishGeometry } from '../../src/caughtfish.js';
import { riverPoint, waterAt } from '../../src/riverfishswim.js';
import { sharkAt, sharkNow, sharkWindow } from '../../src/sharkswim.js';
import { roundCm, webToUnrealRounded, webRotationYToUnrealYaw } from './coordinates.mjs';

export const SHARK_NODES = {
  fin: 'river-fish-shark-fin', body: 'river-fish-shark-body', carcassLeft: 'river-fish-shark-carcass-l',
  carcassRight: 'river-fish-shark-carcass-r', bones: 'river-fish-shark-bones', wake: 'river-fish-shark-wake',
};
export const SHARK_WINDOWS = 522; // ten years of weekly windows from RIVER_FISH.epoch (2026-11-01)
export const SHARK_ZONE_TIME = 'Europe/Stockholm';
const ROLL = 1.05; // src/shark.js: the carcass on its side
const FIN_SINK = 0.04; // src/shark.js place: the fin's base this far under the surface
const FIN_SCALE = 1.15; // src/shark.js build: finGeometry(S.fin * 1.15)
const RAMP = 20; // src/sharkswim.js sharkAt: s the fin takes to rise and to sink
const SWAY = [0.06, 1.3]; // src/shark.js place: the fin's yaw sway (rad, rad/s)
const EDGE = C.edge + 0.35; // src/sharkswim.js base: the free half width is hw - this
const RING_GLOW = 0.3; // src/shark.js update: 0.3 x (0.25 + 0.75 daylight) x (1 - age / life)^2
const r4 = (v) => Math.round(v * 1e4) / 1e4;

/** Lund's civil clock at UTC ms (the serial BP_LundenSky shows, as UTC). */
const civilParts = new Intl.DateTimeFormat('en-GB', { timeZone: SHARK_ZONE_TIME, hourCycle: 'h23', year: 'numeric', month: '2-digit',
  day: '2-digit', hour: '2-digit', minute: '2-digit', second: '2-digit' });
function civilMs(utcMs) {
  const whole = Math.floor(utcMs / 1000) * 1000, p = Object.fromEntries(civilParts.formatToParts(new Date(whole)).map((x) => [x.type, x.value]));
  return Date.UTC(+p.year, +p.month - 1, +p.day, +p.hour, +p.minute, +p.second) + (utcMs - whole);
}
/** Fish time t (s since RIVER_FISH.epoch, UTC) as civil seconds since 2026-11-01 00:00 civil (the epoch is UTC midnight). */
export const civilSeconds = (t) => (civilMs((C.epoch + t) * 1000) - C.epoch * 1000) / 1000;
/** Civil seconds as the sky's date and hour. */
export function skyDate(civil) {
  const d = new Date((C.epoch + civil) * 1000);
  const hour = (civil - (Date.UTC(d.getUTCFullYear(), d.getUTCMonth(), d.getUTCDate()) / 1000 - C.epoch)) / 3600;
  return { year: d.getUTCFullYear(), month: d.getUTCMonth() + 1, day: d.getUTCDate(), hour: Math.round(hour * 1e7) / 1e7 };
}

/** pathOf (src/sharkswim.js, not exported) recovered from base(): s = c + half sin(2 pi u / pass + ph), lat = sin(... + ph2). */
function pathNumbers(w) {
  const at = (u) => sharkAt(w, w.start + u, {}, C.seed);
  // sharkAt is s at u and the sideways offset; solve c, half, ph from three samples of s and ph2 from lat
  const a = at(0), q = at(S.pass / 4), h = at(S.pass / 2);
  const c = (a.s + h.s) / 2, sinPh = (a.s - c), cosPh = (q.s - c);
  const half = Math.hypot(sinPh, cosPh), ph = Math.atan2(sinPh, cosPh);
  const free = (o) => Math.max(0, o.hw - EDGE) * S.side;
  const p2 = S.pass * 0.37, a2 = at(0), b2 = at(p2 / 4);
  const ph2 = Math.atan2(a2.lat / free(a2), b2.lat / free(b2));
  return { c, half, ph, ph2 };
}

function colourGeometry(g) {
  if (!g.attributes.normal) g.computeVertexNormals(); else g.normalizeNormals();
  if (g.attributes.uv) g.deleteAttribute('uv');
  return g;
}

function meshes() {
  const fin = colourGeometry(finGeometry(S.fin * FIN_SCALE).clone());
  // the swimming body: the landed surface at its length, the cut painted like the back (the fin stands there), the fish's flex
  const body = sharkBodyGeometry(false).clone();
  const cut = new Color(S.cut), back = new Color(S.look.back), col = body.attributes.color;
  for (let i = 0; i < col.count; i++) if (Math.abs(col.getX(i) - cut.r) < 1e-4 && Math.abs(col.getY(i) - cut.g) < 1e-4 && Math.abs(col.getZ(i) - cut.b) < 1e-4) col.setXYZ(i, back.r, back.g, back.b);
  const p = body.attributes.position, uv = new Float32Array(p.count * 2), amp = FISH_SURFACE.flex.amplitude * S.look.width * S.len;
  for (let i = 0; i < p.count; i++) { uv[i * 2] = Math.min(1, Math.max(0, 0.5 - p.getZ(i))); uv[i * 2 + 1] = amp; }
  body.scale(S.len, S.len, S.len);
  body.setAttribute('uv', new BufferAttribute(uv, 2));
  body.computeVertexNormals();
  // the carcass on the bank (src/shark.js build/update): scaled, rolled ±ROLL about its length, lifted onto y = 0
  const carcass = (roll) => {
    const g = caughtFishGeometry('haj', S.look).clone().scale(S.len, S.len, S.len).rotateZ(roll);
    g.computeBoundingBox(); g.translate(0, -g.boundingBox.min.y, 0);
    return colourGeometry(g);
  };
  const bones = colourGeometry(skeletonGeometry().clone());
  const { len, width } = S.wake;
  const wake = new BufferGeometry()
    .setAttribute('position', new Float32BufferAttribute([0, 0, 0.1, width / 2, 0, -len, width / 2 - 0.55, 0, -len, 0, 0, 0.1, -width / 2 + 0.55, 0, -len, -width / 2, 0, -len], 3))
    .setAttribute('color', new Float32BufferAttribute([0.32, 0.32, 0.32, 0, 0, 0, 0, 0, 0, 0.32, 0.32, 0.32, 0, 0, 0, 0, 0, 0], 3));
  wake.computeVertexNormals();
  return { [SHARK_NODES.fin]: fin, [SHARK_NODES.body]: body, [SHARK_NODES.carcassLeft]: carcass(ROLL), [SHARK_NODES.carcassRight]: carcass(-ROLL),
    [SHARK_NODES.bones]: bones, [SHARK_NODES.wake]: wake };
}

/** The fin's base at fish time t of window w as the game draws it: Unreal cm, the heading yaw, show. */
export function sharkFinAt(w, t) {
  const o = sharkAt(w, t, {}, C.seed);
  const cm = webToUnrealRounded([o.x, o.y - S.fin * FIN_SCALE * (1 - o.show) - FIN_SINK, o.z]);
  return { cm, waterCm: roundCm(o.y * 100), headingDeg: r4(webRotationYToUnrealYaw(o.yaw)), show: r4(o.show), speed: r4(o.speed) };
}

/** Adds the shark's meshes to `root` and returns its rows (site.riverFish.shark) and triangle count. */
export async function sharkParts(root, zone) {
  if (!(await loadSharkModel())) throw new Error('models/shark.glb did not load: the fin and the skeleton come from it');
  const geometries = meshes();
  let triangles = 0;
  const box = {};
  for (const [id, geometry] of Object.entries(geometries)) {
    const material = new MeshStandardMaterial({ vertexColors: true, roughness: 1 });
    material.name = `${id}_vc`;
    const mesh = new Mesh(geometry, material);
    mesh.name = id; mesh.userData = { id, zone, kind: 'part', name: id, noCollision: true };
    root.add(mesh);
    triangles += (geometry.index?.count ?? geometry.attributes.position.count) / 3;
    geometry.computeBoundingBox(); box[id] = geometry.boundingBox;
  }
  // the body hangs under the fin with its back, at the cut (sharkBodyGeometry's wound), just under the fin's base
  const wound = S.surface.wound.z * S.len, body = geometries[SHARK_NODES.body].attributes.position;
  let top = -Infinity;
  for (let i = 0; i < body.count; i++) if (Math.abs(body.getZ(i) - wound) < 0.04 * S.len) top = Math.max(top, body.getY(i));
  const P = S.schedule.period, windows = { start: [], end: [], c: [], half: [], ph: [], ph2: [], ringPhase: [] };
  let worst = 0;
  for (let k = 0; k < SHARK_WINDOWS; k++) {
    const w = sharkWindow(k, C.seed, false), n = pathNumbers(w);
    // the recovered numbers reproduce sharkAt (checked over the window)
    for (let u = 0; u <= w.end - w.start; u += 37) {
      const o = sharkAt(w, w.start + u, {}, C.seed), s = n.c + n.half * Math.sin((2 * Math.PI * u) / S.pass + n.ph);
      worst = Math.max(worst, Math.abs(s - o.s));
    }
    windows.start.push(r4(civilSeconds(w.start))); windows.end.push(r4(civilSeconds(w.end)));
    windows.c.push(r4(n.c)); windows.half.push(r4(n.half)); windows.ph.push(r4(n.ph)); windows.ph2.push(r4(n.ph2));
    windows.ringPhase.push(r4(((w.start % S.ring.every) + S.ring.every) % S.ring.every));
  }
  if (worst > 1e-3) throw new Error(`The shark's path numbers miss sharkAt by ${worst} m`);
  const path = SITE.river.path, s0 = [0];
  for (let i = 1; i < path.length; i++) s0.push(s0[i - 1] + Math.hypot(path[i][0] - path[i - 1][0], path[i][1] - path[i - 1][1]));
  const river = { s: [], cm: [], normal: [], halfWidthM: [] };
  for (let i = 0; i < path.length; i++) {
    // riverPoint at a vertex: its own normal (vn) and half width
    const at = i === 0 ? riverPoint(0) : riverPoint(s0[i] - 1e-9);
    river.s.push(r4(s0[i])); river.cm.push([roundCm(path[i][0] * 100), roundCm(path[i][1] * 100)]);
    river.normal.push([r4(at.nx), r4(at.nz)]); river.halfWidthM.push(r4(at.hw));
  }
  // checks: sharkAt itself in the first daytime window on winter time and the first on summer time, and one instant outside
  // every window; each with the river's side (cm) for a landing on the bank and the half width there
  const daytime = (k, months) => { const d = skyDate(civilSeconds(sharkWindow(k, C.seed, false).start)); return months.includes(d.month) && d.hour >= 10 && d.hour <= 14; };
  const winter = Array.from({ length: SHARK_WINDOWS }, (_, k) => k).find((k) => daytime(k, [11, 12, 1, 2]));
  const summer = Array.from({ length: SHARK_WINDOWS }, (_, k) => k).find((k) => daytime(k, [5, 6, 7, 8]));
  const checks = [];
  for (const [k, u] of [[winter, 300], [winter, 700], [summer, 150]]) {
    const w = sharkWindow(k, C.seed, false), t = w.start + u, o = sharkAt(w, t, {}, C.seed);
    checks.push({ k, u, ...skyDate(civilSeconds(t)), ...sharkFinAt(w, t), normal: [r4(o.nx), r4(o.nz)], halfWidthM: r4(o.hw), centreCm: webToUnrealRounded([o.x - o.nx * o.lat, o.y, o.z - o.nz * o.lat]) });
  }
  const outside = sharkWindow(winter, C.seed, false).start - 3 * 3600;
  if (sharkNow(outside, C.seed, false)) throw new Error('The outside check is inside a window');
  return {
    triangles, nodes: Object.keys(geometries).length,
    rows: {
      version: 1, nodes: SHARK_NODES, seed: C.seed, periodS: P, timeZone: SHARK_ZONE_TIME, civilEpoch: [2026, 11, 1], windows,
      river: { ...river, waterAtZeroCm: roundCm(waterAt(0) * 100), fallPerM: (waterAt(0) - waterAt(1)) },
      lengthM: S.len, passS: S.pass, side: S.side, edgeM: EDGE, rampS: RAMP, sway: SWAY,
      finHeightCm: roundCm(S.fin * FIN_SCALE * 100), finSinkCm: FIN_SINK * 100, finTopCm: roundCm(box[SHARK_NODES.fin].max.y * 100),
      bodyTopCm: roundCm(top * 100), bodyAheadCm: roundCm(wound * 100), drawDistanceCm: S.drawDist * 100,
      ring: { every: S.ring.every, life: S.ring.life, r: S.ring.r, glow: RING_GLOW }, wake: { len: S.wake.len, speedFull: 0.5 },
      roll: ROLL, bodyS: S.body, bonesS: S.bones,
      checks, outside: { k: winter, ...skyDate(civilSeconds(outside)) },
      source: 'src/sharkswim.js sharkWindow, sharkAt; src/shark.js finGeometry, skeletonGeometry, Shark.place/update; src/sharksurface.js ' +
        'sharkBodyGeometry; src/caughtfish.js caughtFishGeometry; src/riverfishswim.js riverPoint, waterAt; models/shark.glb; src/config.js SHARK',
    },
  };
}
