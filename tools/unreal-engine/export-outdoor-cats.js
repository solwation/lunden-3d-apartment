// The web's other outdoor cats (#2654, part of #2344): each cat's production model with the clips of its everyday
// activities, and a day of its own schedule baked from the web's brain (src/outdoorcatbrain.js schedulePose, the same pure
// function of the wall clock every web client runs). Kanel keeps its own courtyard patrol (export-courtyard-cat.js).
import { OutdoorCatBrain } from '../../src/outdoorcatbrain.js';
import { OutdoorCats } from '../../src/outdoorcats.js';
import { BUTTERFLY_SURFACE, OUTDOOR_CATS, SEASON } from '../../src/config.js';
import { butterflyGeometry } from '../../src/butterflymodel.js';
import { Color, DoubleSide, Float32BufferAttribute, Group, Mesh, MeshStandardMaterial } from 'three';
import { catHabitatFree } from '../../src/cathabitat.js';
import { catRig } from './export-courtyard-cat.js';
import { roundCm, webRotationYToUnrealYaw, webToUnrealRounded } from './coordinates.mjs';

const C = OUTDOOR_CATS, B = C.brain;
export const OUTDOOR_CAT_SKIP = ['Kanel']; // (export-courtyard-cat.js)
const SLUG = { ö: 'o', ä: 'a', å: 'a', é: 'e' };
export const catSlug = (name) => name.toLowerCase().replace(/[öäåé]/g, (c) => SLUG[c]);
export const catZone = (name) => `utekatt-${catSlug(name)}`;
const label = (name) => { const s = catSlug(name); return s[0].toUpperCase() + s.slice(1); };

// The clips, in the order the schedule's `clip` indexes them: outdoorcats.js animate in each activity the brain reports
// (poseAt / catAt / CatExploration). Gaits move at their outing speeds (brain.trot, creep, climb; the loop's `speed`).
const hopPounce = (t) => 0.1 * Math.max(0, Math.sin(Math.PI * Math.min(1, Math.max(0, (t / 1.4 - 0.35) / 0.4))));
export const CAT_CLIPS = [
  { name: 'Walk', walk: true, activity: 'walk', speed: C.speed },
  { name: 'Creep', walk: true, activity: 'creep', speed: B.creep },
  { name: 'Chase', walk: true, activity: 'chase', speed: B.trot, hop: (t) => 0.12 * Math.max(0, Math.sin(t * 5)) },
  { name: 'Climb', walk: true, activity: 'climb', speed: B.climb },
  { name: 'Look', walk: false, activity: 'look', st: 'look' },
  { name: 'Wash', walk: false, activity: 'wash', clock: true, seconds: 6 },
  { name: 'Sleep', walk: false, activity: 'sleep', st: 'look' },
  { name: 'Sniff', walk: false, activity: 'sniff', up: true, seconds: 2 * Math.PI / 0.8 },
  { name: 'Pounce', walk: false, activity: 'pounce', up: true, seconds: 1.4, hop: hopPounce },
];
const GAITS = ['creep', 'chase', 'climb'], SITS = ['wash', 'sleep', 'sniff', 'pounce'];
/** The clip for a scheduled pose (outdoorcats.js step: walking → its gait, else the sitting activity). */
export function clipOf(walking, activity) {
  const name = walking ? (GAITS.includes(activity) ? activity : 'walk') : SITS.includes(activity) ? activity : 'look';
  return CAT_CLIPS.findIndex((c) => c.activity === name);
}

// One baked day per season (local midnight, Europe/Stockholm, so the web's `hour()` is the time of day): a butterfly month
// (brain.butterflyMonths) and a month without butterflies or snow. The game picks the day by its month and plays it by its
// hour; snow months hide the cats (outdoorcats.js isOut, SEASON.snowMonths), as rain above OUTDOOR_CATS.rain does.
export const BAKE_DAYS = {
  summer: { start: Date.UTC(2027, 6, 14, 22) / 1000, month: 7 },
  spring: { start: Date.UTC(2027, 3, 14, 22) / 1000, month: 4 },
};
const DAY = 86400, STEP = 0.5, TOL_CM = 2, TOL_DEG = 2;
// #2926: the butterfly's flight (src/outdoorcatbrain.js bfAt / poseAt, whose numbers are literals there): about from `before`
// s ahead of the chase to `after` s past it; height (m) base + lift·sin(rate·u + ph) + wobble·sin(wobbleRate·u), u the chase
// time clamped to the chase, rising `riseIn` m/s per s before it and `riseOut` after; checked against the brain below.
export const FLIGHT = { before: 6, after: 5, base: 0.525, lift: 0.175, rate: 1.7, wobble: 0.05, wobbleRate: 13, riseIn: 0.08, riseOut: 0.6 };

/** A brain for `spec` on the export's site, with its own clock: the returned function poses it `t` s into the baked day. */
function dayBrain(spec, id, { ground, walkable, free, trees }, day) {
  let now = day.start;
  const env = { now: () => now, hour: () => (now - day.start) / 3600, month: () => day.month, ground, prey: null, perched: null, free, trees,
    clear: (ax, az, bx, bz) => OutdoorCats.prototype.clearWay.call({ ground, walkable }, ax, az, bx, bz) };
  const brain = new OutdoorCatBrain(spec, id, env), poseAt = brain.poseAt.bind(brain);
  let outing = null;
  brain.poseAt = (o, e) => { outing = { o, e }; return poseAt(o, e); }; // (#2926: which outing, how far into its stop)
  return (t) => { now = day.start + t; outing = null; const p = brain.schedulePose(true); p.outing = outing; return p; };
}

/** A cat's day sampled every STEP s with schedulePose(near) and reduced to the keys linear interpolation needs; `chases`
 *  collects its butterfly's chases (#2926, see flightRows). */
export function bakeDay(spec, id, site, day, chases = []) {
  const { ground } = site, at = dayBrain(spec, id, site, day);
  const samples = [], seen = new Map();
  for (let k = 0; k * STEP <= DAY; k++) {
    const t = k * STEP, p = at(t);
    const g = ground(p.x, p.z);
    const y = (Number.isFinite(g) ? g : 0) + (p.h ?? 0);
    samples.push({ t, cm: webToUnrealRounded([p.x, y, p.z]), yaw: webRotationYToUnrealYaw(p.yaw ?? 0) - 90,
      roll: ((p.pitch ?? 0) * 180) / Math.PI, clip: clipOf(p.walking, p.activity) });
    if (p.bf && p.outing?.o.bf) flight(p, t, ground, seen);
  }
  chases.push(...seen.values());
  return reduce(samples);
}

/** #2926: the chase of the butterfly `p.bf` (at day second `t`): its outing's `bf` on the day's clock, checked against the
 *  brain's own position of it. */
function flight(p, t, ground, seen) {
  const bf = p.outing.o.bf, base = t - p.outing.e, key = Math.round((base + bf.t0) * 1000);
  if (!seen.has(key)) {
    const g = ground(bf.q.x, bf.q.z);
    const a = bf.sx * BF_RX, b = bf.sz * BF_RZ;
    seen.set(key, { start: base + bf.t0 - FLIGHT.before, end: base + bf.t1 + FLIGHT.after, t0: base + bf.t0, t1: base + bf.t1,
      q: bf.q, ground: Number.isFinite(g) ? g : 0, a, b, w1: bf.w1, w2: bf.w2, ph: bf.ph });
  }
  const c = seen.get(key), w = flightAt(c, t);
  if (Math.abs(w.x - p.bf.x) + Math.abs(w.z - p.bf.z) + Math.abs(w.y - p.bf.y) > 1e-6) {
    throw Error(`The butterfly's flight in outdoorcatbrain.js changed (at ${t} s: ${JSON.stringify(p.bf)} vs ${JSON.stringify(w)}): update FLIGHT`);
  }
}

const BF_RX = 1.45, BF_RZ = 1.05; // outdoorcatbrain.js BF.rx / rz (checked with FLIGHT by flight())
/** The butterfly of chase `c` at day second `t` (web m; y above the ground): BP_LundenOutdoorCat AdvanceButterfly's sums. */
export function flightAt(c, t) {
  const u = Math.max(c.t0, Math.min(c.t1, t)) - c.t0, F = FLIGHT;
  return { x: c.q.x + c.a * Math.sin(c.w1 * u), z: c.q.z + c.b * Math.sin(c.w2 * u),
    y: F.base + F.lift * Math.sin(u * F.rate + c.ph) + F.wobble * Math.sin(u * F.wobbleRate)
      + F.riseIn * Math.max(0, c.t0 - t) + F.riseOut * Math.max(0, t - c.t1) };
}

/** The chases as rows for Unreal (Unreal axes, cm, s of the day), in time order: `start`/`end` the stretch it is about,
 *  `t0`/`t1` the chase, `centre` the middle of its ellipse on the ground under it, `amp` its half axes, `rate` [w1, w2, ph]. */
export function flightRows(chases) {
  const r = (v) => Math.round(v * 1000) / 1000;
  return [...chases].sort((p, q) => p.start - q.start).map((c) => ({ start: r(c.start), end: r(c.end), t0: r(c.t0), t1: r(c.t1),
    centre: webToUnrealRounded([c.q.x, c.ground, c.q.z]), amp: webToUnrealRounded([c.a, 0, c.b]), rate: [c.w1, c.w2, c.ph].map((v) => Math.round(v * 1e6) / 1e6) }));
}

/** #2926: the butterflies' meshes (src/butterflymodel.js butterflyGeometry, the colour outdoorcats.js gives a cat of its
 *  zone): one static mesh per colour, the web's tints as vertex colours times the colour, UV0.x the web's `wing` attribute
 *  (1 on the wings, which the material hinges as hingeButterfly does). Built on its own seeded random (three.js UUIDs), so
 *  the export's sequence for the other zones stays as it was. */
export const BUTTERFLY_ZONE = 'utekatt-fjarilar';
export const BUTTERFLY_NODES = { yellow: 'utekatt-fjaril-gul', orange: 'utekatt-fjaril-orange' };
export const butterflyColour = (spec) => (spec.zone === 'innergården' ? 'yellow' : 'orange');
function butterflyModel(formatVersion) {
  const random = Math.random;
  let seed = 2926;
  Math.random = () => ((seed = (seed * 16807) % 2147483647) - 1) / 2147483646;
  try {
    const root = new Group();
    root.name = BUTTERFLY_ZONE;
    root.userData = { id: BUTTERFLY_ZONE, kind: 'zone', zone: BUTTERFLY_ZONE, formatVersion };
    let triangles = 0;
    for (const [colour, node] of Object.entries(BUTTERFLY_NODES)) {
      const g = butterflyGeometry(), c = new Color(BUTTERFLY_SURFACE.colors[colour]), tint = g.attributes.color, wing = g.attributes.wing;
      const rgb = new Float32Array(tint.count * 3), uv = new Float32Array(tint.count * 2);
      for (let i = 0; i < tint.count; i++) {
        rgb.set([tint.getX(i) * c.r, tint.getY(i) * c.g, tint.getZ(i) * c.b], i * 3);
        uv[i * 2] = wing.getX(i);
      }
      g.setAttribute('color', new Float32BufferAttribute(rgb, 3));
      g.setAttribute('uv', new Float32BufferAttribute(uv, 2));
      g.deleteAttribute('wing');
      const material = new MeshStandardMaterial({ vertexColors: true, roughness: 1, side: DoubleSide });
      material.name = `${node}_vc`;
      const mesh = new Mesh(g, material);
      mesh.name = node;
      mesh.userData = { id: node, zone: BUTTERFLY_ZONE, kind: 'part', name: node, noCollision: true };
      root.add(mesh);
      triangles += g.attributes.position.count / 3;
    }
    return { zone: BUTTERFLY_ZONE, root, animations: [], triangles, what: 'the butterflies the outdoor cats chase' };
  } finally {
    Math.random = random;
  }
}

const wrapDeg = (a) => ((a % 360) + 540) % 360 - 180;
/** Keep a sample where the clip changes or straight interpolation from the last key misses it by TOL_CM / TOL_DEG. */
function reduce(s) {
  const keep = [0];
  let a = 0;
  const fits = (a, j) => {
    const A = s[a], J = s[j];
    if (A.clip !== J.clip) return false;
    for (let i = a + 1; i < j; i++) {
      const k = (s[i].t - A.t) / (J.t - A.t), I = s[i];
      if (I.clip !== A.clip) return false;
      for (let c = 0; c < 3; c++) if (Math.abs(A.cm[c] + (J.cm[c] - A.cm[c]) * k - I.cm[c]) > TOL_CM) return false;
      if (Math.abs(wrapDeg(A.yaw + wrapDeg(J.yaw - A.yaw) * k - I.yaw)) > TOL_DEG) return false;
      if (Math.abs(A.roll + (J.roll - A.roll) * k - I.roll) > TOL_DEG) return false;
    }
    return true;
  };
  const same = (p, q) => p.clip === q.clip && p.yaw === q.yaw && p.roll === q.roll && p.cm.every((v, c) => v === q.cm[c]);
  let still = true; // (every sample since the key is the key's own: a rest needs no check)
  for (let j = 2; j < s.length; j++) {
    still = still && same(s[a], s[j - 1]);
    if (still && same(s[a], s[j])) continue;
    if (!fits(a, j)) { keep.push(j - 1); a = j - 1; still = true; }
  }
  if (keep.at(-1) !== s.length - 1) keep.push(s.length - 1);
  const ks = keep.map((i) => s[i]);
  return { times: ks.map((k) => k.t), cm: ks.map((k) => k.cm), yaw: ks.map((k) => roundCm(wrapDeg(k.yaw))),
    roll: ks.map((k) => roundCm(k.roll)), clip: ks.map((k) => k.clip) };
}

/** What a day holds: s per clip (for the tests and the verification notes). */
export function clipSecondsOf(day) {
  const out = {};
  for (let i = 0; i + 1 < day.times.length; i++) {
    const n = CAT_CLIPS[day.clip[i]].name;
    out[n] = (out[n] ?? 0) + day.times[i + 1] - day.times[i];
  }
  return out;
}

/** The export: one model zone per cat (rig + clips) and the rows build_outdoor_cats.py places them from.
 *  `site`: { ground (outdoor cat ground, cathabitat.js createCatGround), walkable, free, feet, crowns } as main.js passes them. */
export function exportOutdoorCats(formatVersion, nameMaterial, site) {
  const trees = OutdoorCats.prototype.climbable.call({}, site.feet, site.crowns);
  const free = site.free ?? ((x, z) => catHabitatFree(x, z));
  const env = { ground: site.ground, walkable: site.walkable, free, trees };
  const models = [], cats = [];
  C.cats.forEach((spec, id) => {
    if (OUTDOOR_CAT_SKIP.includes(spec.name)) return;
    const zone = catZone(spec.name), prefix = catSlug(spec.name);
    const rig = catRig(spec, { zone, prefix, label: label(spec.name), clips: CAT_CLIPS, formatVersion, nameMaterial });
    const clips = rig.animations.map((a) => ({ name: a.name, seconds: a.duration }));
    models.push({ zone, root: rig.root, animations: rig.animations, triangles: rig.triangles, what: `${spec.name}, outdoor cat ${spec.zone}` });
    const chases = {}, days = Object.fromEntries(Object.entries(BAKE_DAYS).map(([k, d]) => [k, bakeDay(spec, id, env, d, chases[k] = [])]));
    const flights = Object.fromEntries(Object.entries(chases).map(([k, c]) => [k, flightRows(c)]));
    cats.push({ name: spec.name, zone, breed: spec.breed, coat: spec.coat, area: spec.zone, kind: spec.kind, explores: !!spec.explore,
      clips, days, fur: rig.fur, butterfly: { node: BUTTERFLY_NODES[butterflyColour(spec)], days: flights } });
  });
  const butterflies = butterflyModel(formatVersion);
  models.push(butterflies);
  return { models, rows: {
    version: 1, source: 'src/config.js OUTDOOR_CATS.cats; src/outdoorcatbrain.js schedulePose; src/outdoorcats.js animate; src/cat.js createCatPuppet',
    clipNames: CAT_CLIPS.map((c) => c.name), stepSeconds: STEP, toleranceCm: TOL_CM, daySeconds: DAY,
    summerMonths: [...B.butterflyMonths], snowMonths: [...SEASON.snowMonths], dryWeatherMax: C.rain, drawDistanceCm: C.drawDist * 100,
    bakeDays: Object.fromEntries(Object.entries(BAKE_DAYS).map(([k, d]) => [k, { start: new Date(d.start * 1000).toISOString(), month: d.month }])),
    cats,
    // #2926: the butterflies' zone and how they look and move (outdoorcats.js: drawn only while the cat is near; butterflymodel.js)
    butterflies: { zone: BUTTERFLY_ZONE, nodes: Object.values(BUTTERFLY_NODES), triangles: butterflies.triangles,
      drawDistanceCm: C.near * 100, hingeCm: BUTTERFLY_SURFACE.hinge * 100, fold: { ...BUTTERFLY_SURFACE.fold }, flight: FLIGHT,
      source: 'src/outdoorcatbrain.js outingAt, bfAt, poseAt; src/outdoorcats.js bfMesh; src/butterflymodel.js; src/config.js BUTTERFLY_SURFACE' },
  } };
}
