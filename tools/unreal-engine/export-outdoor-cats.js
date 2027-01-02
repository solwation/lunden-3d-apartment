// The web's other outdoor cats (#2654, part of #2344): each cat's production model with the clips of its everyday
// activities, and a day of its own schedule baked from the web's brain (src/outdoorcatbrain.js schedulePose, the same pure
// function of the wall clock every web client runs). Kanel is one of them (#2344); export-courtyard-cat.js's `gard-kanel`
// model stays for the coat master and Djurboken.
import { OutdoorCatBrain } from '../../src/outdoorcatbrain.js';
import { OutdoorCats } from '../../src/outdoorcats.js';
import { BUTTERFLY, CAT_FISH, FOOTPRINTS, OUTDOOR_CATS, SEASON } from '../../src/config.js';
import { BREEDS, shapeOf } from '../../src/cat.js';
import { MAX_LEVEL } from '../../src/medalcatalog.js';
import { huntNames } from '../../src/outdoorcathunt.js';
import { chatterAt } from '../../src/outdoorcatprey.js';
import { catOut } from '../../src/footprinttrail.js';
import { butterflyMesh, foldButterfly } from '../../src/butterflymodel.js';
import { BufferGeometry, DoubleSide, Float32BufferAttribute, Group, Mesh, MeshStandardMaterial } from 'three';
import { catHabitatFree } from '../../src/cathabitat.js';
import { catRig } from './export-courtyard-cat.js';
import { roundCm, webRotationYToUnrealYaw, webToUnrealRounded } from './coordinates.mjs';

const C = OUTDOOR_CATS, B = C.brain;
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
  { name: 'Climb', walk: true, activity: 'climb', speed: B.climb, climbing: 1 },
  { name: 'Look', walk: false, activity: 'look', st: 'look' },
  { name: 'Wash', walk: false, activity: 'wash', clock: true, seconds: 6 },
  { name: 'Sleep', walk: false, activity: 'sleep', st: 'look' },
  { name: 'Sniff', walk: false, activity: 'sniff', up: true, seconds: 2 * Math.PI / 0.8 },
  { name: 'Pounce', walk: false, activity: 'pounce', up: true, seconds: 1.4, hop: hopPounce },
  // #2938 / #2928: eating a fish (outdoorcats.js animate 'eat', src/cat.js updateFish: the head down, munching at 14 rad/s; six
  // munches a loop); never in a baked day, the visitor layer plays it at a raw caught fish
  { name: 'Eat', walk: false, activity: 'eat', eatT: 1, seconds: 2 * Math.PI * 6 / 14 },
  // #3552: down a trunk head first, on all four (the way up is Climb: upright, the belly to the trunk)
  { name: 'Descend', walk: true, activity: 'climb', speed: B.climb },
  // #3097: poses only the visitor layer plays (never in a baked day). Nose to nose with another cat: the head rub of the pair's
  // second cat (catnuzzlepose.js poseCatNuzzle; the first is its mirror, the same clip read backwards), one turn of both its waves
  { name: 'Nuzzle', walk: false, activity: 'nuzzle', up: true, seconds: 2 * Math.PI, rub: C.nuzzle },
  // at a bird out of reach: low on its feet, the head raised (`lookUp`, outdoorcats.js's own where the bird's height is not known),
  // jaw and tail in the brain's bursts: four of them, when the tail's beat is almost round too
  { name: 'Chatter', walk: false, activity: 'chatter', up: true, seconds: 4 * B.hunt.burstEvery, chatter: chatterAt, lookUp: 0.5 },
  // stopped at its prey: low on all four, the bottom wiggle (eight of its beats, 25 rad/s)
  { name: 'Crouch', walk: false, activity: 'crouch', up: true, seconds: 2 * Math.PI * 8 / 25 },
  // after the leap: sitting, the head up after the bird (outdoorcatbrain.js 'leap')
  { name: 'LookUp', walk: false, activity: 'look', st: 'leap', lookUp: 0.5 },
];
const DESCEND = CAT_CLIPS.findIndex((c) => c.name === 'Descend'), UPRIGHT = -0.35; // (outdoorcats.js step: steeper than this it climbs upright)
// #2928: src/audio.js meow's voices (export-indoor-cats.js VOICES: src/cat.js voice, a rare breed has its own)
const VOICES = ['ordinary', 'rasp', 'trill', 'kitten'];
const GAITS = ['creep', 'chase', 'climb'], SITS = ['wash', 'sleep', 'sniff', 'pounce'];
/** The clip for a scheduled pose (outdoorcats.js step: walking → its gait, else the sitting activity). */
export function clipOf(walking, activity, pitch = 0) {
  if (walking && activity === 'climb' && pitch >= UPRIGHT) return DESCEND;
  const name = walking ? (GAITS.includes(activity) ? activity : 'walk') : SITS.includes(activity) ? activity : 'look';
  return CAT_CLIPS.findIndex((c) => c.activity === name);
}

// Baked days per season (local midnight, Europe/Stockholm, so the web's `hour()` is the time of day): a butterfly month
// (brain.butterflyMonths) and a month without butterflies or snow. #2928: VARIANTS consecutive days of each (`start` is the
// first, variant k starts k days later), since the web's days differ by date (each lap's direction, the needs per block,
// the explorers' day); the game plays variant (day of the year mod VARIANTS) of the season's days by its hour. Rain above
// OUTDOOR_CATS.rain hides the cats; lying snow too, except the short outings of a snow day (footprinttrail.js catOut,
// baked as windows of the WINTER days', the spring day's routine played in them: the brain differs by month only in its
// butterflies, and no snow month has any).
export const BAKE_DAYS = {
  summer: { start: Date.UTC(2027, 6, 14, 22) / 1000, month: 7 },
  spring: { start: Date.UTC(2027, 3, 14, 22) / 1000, month: 4 },
};
export const VARIANTS = 3;
export const WINTER = { start: Date.UTC(2028, 0, 14, 23) / 1000, month: 1 };
export const variantDay = (day, k) => ({ start: day.start + k * 86400, month: day.month });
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
  return (t) => { now = day.start + t; outing = null; const p = brain.schedulePose(true); p.outing = outing; p.kind = brain.kind; return p; };
}

/** A cat's day sampled every STEP s with schedulePose(near) and reduced to the keys linear interpolation needs; `chases`
 *  collects its butterfly's chases (#2926, see flightRows). */
export function bakeDay(spec, id, site, day, chases = []) {
  const { ground } = site, at = dayBrain(spec, id, site, day);
  const samples = [], seen = new Map(), seek = [];
  for (let k = 0; k * STEP <= DAY; k++) {
    const t = k * STEP, p = at(t);
    if (p.kind === 'seek' && !p.walking) { // #2928: a stop the brain gave to company (outdoorcatbrain.js update: the full seek range)
      if (seek.length && seek.at(-1)[1] === t - STEP) seek.at(-1)[1] = t; else seek.push([t, t]);
    }
    const g = ground(p.x, p.z);
    const y = (Number.isFinite(g) ? g : 0) + (p.h ?? 0);
    samples.push({ t, cm: webToUnrealRounded([p.x, y, p.z]), yaw: webRotationYToUnrealYaw(p.yaw ?? 0) - 90,
      // (the climbing model stands upright by itself: only the way down leans the whole cat, outdoorcats.js step)
      roll: ((p.pitch < UPRIGHT ? 0 : p.pitch ?? 0) * 180) / Math.PI, clip: clipOf(p.walking, p.activity, p.pitch) });
    if (p.bf && p.outing?.o.bf) flight(p, t, ground, seen);
  }
  chases.push(...seen.values());
  return { ...reduce(samples), seek };
}

/** #2928: the windows (s of the day) a snow day has cat `id` out (footprinttrail.js catOut, the clock's own slots). */
export function snowWindows(spec, id, day) {
  const o = FOOTPRINTS.catOuting, T0 = day.start - C.epoch + spec.phase, out = [];
  for (let slot = Math.floor(T0 / o.slot); slot * o.slot < T0 + DAY; slot++) {
    const a = slot * o.slot, T = Math.max(a, T0);
    if (T - a >= o.out || !catOut(spec, id, T)) continue;
    out.push([Math.max(0, a - T0), Math.min(DAY, a + o.out - T0)]);
  }
  for (let t = 0; t < DAY; t += 7) { // (checked against catOut itself)
    if (catOut(spec, id, T0 + t) !== out.some(([a, b]) => t >= a && t < b)) throw Error(`snowWindows misses catOut at ${t} s`);
  }
  return out;
}

// #2928: the ground the visitor layer may walk a cat on (outdoorcats.js clearWay: walkable, no drop over maxStep, and free of
// walls and fences as its outings): a grid of WALK_CELL m round every place of the cat's baked days, WALK_MARGIN m out (seek
// and flee stay that close: brain.seekRange, brain.reach + 3), each cell its ground in Unreal cm or WALK_BLOCKED, each row
// kept only from its first to its last walkable cell.
export const WALK_CELL = 0.5, WALK_MARGIN = 14, WALK_BLOCKED = -1000000;
export function walkGrid(days, { ground, walkable, free }) {
  let x0 = Infinity, x1 = -Infinity, z0 = Infinity, z1 = -Infinity;
  for (const d of days) for (const [X, Y] of d.cm) { x0 = Math.min(x0, X / 100); x1 = Math.max(x1, X / 100); z0 = Math.min(z0, Y / 100); z1 = Math.max(z1, Y / 100); }
  const snap = (v) => Math.floor(v / WALK_CELL) * WALK_CELL;
  x0 = snap(x0 - WALK_MARGIN); z0 = snap(z0 - WALK_MARGIN);
  const nx = Math.ceil((x1 + WALK_MARGIN - x0) / WALK_CELL) + 1, nz = Math.ceil((z1 + WALK_MARGIN - z0) / WALK_CELL) + 1;
  const near = new Uint8Array(nx * nz), r = Math.ceil(WALK_MARGIN / WALK_CELL), places = new Set();
  for (const d of days) for (const [X, Y] of d.cm) places.add(Math.round((X / 100 - x0) / WALK_CELL) * nz + Math.round((Y / 100 - z0) / WALK_CELL));
  for (const c of places) { // (only cells within the margin of a baked place: the rest stays blocked)
    const i = Math.floor(c / nz), j = c - i * nz;
    for (let a = Math.max(0, i - r); a <= Math.min(nx - 1, i + r); a++) for (let b = Math.max(0, j - r); b <= Math.min(nz - 1, j + r); b++) {
      if ((a - i) ** 2 + (b - j) ** 2 <= r * r) near[a * nz + b] = 1;
    }
  }
  // per row (x) only the span from its first to its last walkable cell is kept: row a's cell b is cm[start[a] + b - j0[a]]
  const cm = [], j0 = [], start = [], len = [];
  for (let a = 0; a < nx; a++) {
    const row = [];
    for (let b = 0; b < nz; b++) {
      const x = x0 + a * WALK_CELL, z = z0 + b * WALK_CELL, g = near[a * nz + b] ? ground(x, z) : NaN;
      row.push(Number.isFinite(g) && walkable(x, z) && free(x, z) ? Math.round(g * 100) : WALK_BLOCKED);
    }
    const first = row.findIndex((v) => v !== WALK_BLOCKED), last = row.findLastIndex((v) => v !== WALK_BLOCKED);
    j0.push(Math.max(0, first)); start.push(cm.length); len.push(first < 0 ? 0 : last - first + 1);
    if (first >= 0) cm.push(...row.slice(first, last + 1));
  }
  return { x0: Math.round(x0 * 100), y0: Math.round(z0 * 100), cellCm: WALK_CELL * 100, nx, ny: nz, j0, start, len, cm };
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

/** #2926: the butterflies' meshes (src/butterflymodel.js butterflyMesh, #3559: Foundry's): one static mesh per kind with its
 *  own vertex colours at the size the web draws it, UV0.x 1 on the wings, which the material hinges (Foundry's wing shapes
 *  turn them the same way, about `hinge`). Built on its own seeded random (three.js UUIDs), so the export's sequence for
 *  the other zones stays as it was. */
export const BUTTERFLY_ZONE = 'utekatt-fjarilar';
export const BUTTERFLY_NODES = { yellow: 'utekatt-fjaril-gul', orange: 'utekatt-fjaril-orange' };
export const butterflyColour = (spec) => (spec.zone === 'innergården' ? 'yellow' : 'orange');
/** How the web's wings turn, for the material: the hinge's distance from the middle and its height (cm) and the beat's two angles (radians). */
export function butterflyHinge() {
  const mesh = butterflyMesh('yellow'), at = mesh.geometry.attributes.position, wings = mesh.geometry.morphAttributes.position[0];
  const i = Array.from({ length: at.count }, (_, k) => k).find((k) => wings.getX(k));
  const angle = (amount) => { const [c, sn] = foldButterfly(mesh, amount).morphTargetInfluences; return Math.round(Math.atan2(sn, 1 + c) * 1e4) / 1e4; };
  const { min, max, hz, rest } = BUTTERFLY.fold;
  const cm = (v) => Math.round(v * mesh.scale.x * 1e5) / 1e3;
  return { hingeCm: cm(Math.abs(at.getX(i) - wings.getX(i))), riseCm: cm(at.getY(i) - wings.getY(i)), fold: { min: angle(min), max: angle(max), hz, rest: angle(rest) } };
}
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
      const source = butterflyMesh(colour), wings = source.geometry.morphAttributes.position[0], g = new BufferGeometry(), k = source.scale.x;
      const at = source.geometry.attributes.position, uv = new Float32Array(at.count * 2);
      for (let i = 0; i < at.count; i++) if (wings.getX(i) || wings.getY(i)) uv[i * 2] = 1;
      for (const name of ['position', 'normal', 'color']) g.setAttribute(name, source.geometry.attributes[name].clone());
      g.scale(k, k, k);
      g.setAttribute('uv', new Float32BufferAttribute(uv, 2));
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
export async function exportOutdoorCats(formatVersion, nameMaterial, site) {
  const trees = OutdoorCats.prototype.climbable.call({}, site.feet, site.crowns);
  const free = site.free ?? ((x, z) => catHabitatFree(x, z));
  const env = { ground: site.ground, walkable: site.walkable, free, trees };
  const models = [], cats = [];
  for (const [id, spec] of C.cats.entries()) {
    // (Kanel's node names get the zone's prefix: `kanel-*` are the courtyard model's)
    const zone = catZone(spec.name), prefix = spec.name === 'Kanel' ? zone : catSlug(spec.name);
    const rig = await catRig(spec, { zone, prefix, label: label(spec.name), clips: CAT_CLIPS, formatVersion, nameMaterial });
    const clips = rig.animations.map((a) => ({ name: a.name, seconds: a.duration }));
    models.push({ zone, root: rig.root, animations: rig.animations, triangles: rig.triangles, what: `${spec.name}, outdoor cat ${spec.zone}` });
    const days = {}, flights = {};
    for (const [k, d] of Object.entries(BAKE_DAYS)) {
      days[k] = []; flights[k] = [];
      for (let v = 0; v < VARIANTS; v++) {
        const chases = [];
        days[k].push(bakeDay(spec, id, env, variantDay(d, v), chases));
        flights[k].push(flightRows(chases));
      }
    }
    const traits = { social: 0.5, shy: 0.2, curious: 0.5, lazy: 0.5, ...spec.traits };
    const breed = BREEDS.find((b) => b.name === spec.breed), coat = breed.coats.find((c) => c.name === spec.coat);
    cats.push({ name: spec.name, zone, breed: spec.breed, coat: spec.coat, area: spec.zone, kind: spec.kind, explores: !!spec.explore,
      clips, days, butterfly: { node: BUTTERFLY_NODES[butterflyColour(spec)], days: flights },
      social: traits.social, shy: traits.shy,
      // #2928: a fish (outdoorcats.js feed: reach x curiosity; outdoorcatbrain.js foodWait: the hesitation by personality), its
      // meow and purr (src/audio.js: pitch coat x breed, voice), its size (CAT_FISH.stop x size), the found card (a rare breed)
      // and its place in the hunt's round (src/outdoorcathunt.js huntNames)
      curious: traits.curious, lazy: traits.lazy, pitch: (coat.pitch ?? 1) * (breed.pitch ?? 1),
      voice: Math.max(0, VOICES.indexOf((breed.rare || breed.superRare) && breed.voice ? breed.voice : 'ordinary')),
      size: shapeOf(breed, false).size, rare: !!breed.rare, hunt: huntNames().indexOf(spec.name),
      snow: Array.from({ length: VARIANTS }, (_, v) => snowWindows(spec, id, variantDay(WINTER, v))),
      walk: walkGrid([...days.summer, ...days.spring], { ground: site.ground, walkable: site.walkable, free }) });
  }
  const butterflies = butterflyModel(formatVersion);
  models.push(butterflies);
  return { models, rows: {
    version: 1, source: 'src/config.js OUTDOOR_CATS.cats; src/outdoorcatbrain.js schedulePose; src/outdoorcats.js animate; src/cat.js createCatPuppet',
    clipNames: CAT_CLIPS.map((c) => c.name), stepSeconds: STEP, toleranceCm: TOL_CM, daySeconds: DAY,
    summerMonths: [...B.butterflyMonths], snowMonths: [...SEASON.snowMonths], dryWeatherMax: C.rain, drawDistanceCm: C.drawDist * 100,
    bakeDays: Object.fromEntries(Object.entries(BAKE_DAYS).map(([k, d]) => [k, { start: new Date(d.start * 1000).toISOString(), month: d.month }])),
    variants: VARIANTS, snowDays: { start: new Date(WINTER.start * 1000).toISOString(), month: WINTER.month, slot: FOOTPRINTS.catOuting.slot, out: FOOTPRINTS.catOuting.out },
    // #2928: the visitor layer (outdoorcatbrain.js update; outdoorcats.js step): m → cm, speeds in cm/s, times in s
    visitor: { noticeCm: C.notice * 100, seekRangeCm: B.seekRange * 100, seekSpeedCm: B.seekSpeed * 100, seekStopCm: B.seekStop * 100,
      seekShare: 0.55, shyRangeCm: B.shyRange * 100, shyCalm: B.shyCalm, fleeSpeedCm: B.fleeSpeed * 100, fleeStepCm: 80,
      reachCm: (B.reach + 3) * 100, returnSpeedCm: C.returnSpeed * 100, maxReturnCm: C.maxReturn * 100, away: C.away,
      maxStepCm: C.maxStep * 100, react: 0.25, check: 0.5, stillCmPerS: 25, noticeCool: 20, idleCool: 60, noticeFor: 45,
      walkCellCm: WALK_CELL * 100, walkBlocked: WALK_BLOCKED,
      // #2928: becoming the ordinary cat within `take` of a noticing cat, back within `release`, then a social one (social ≥
      // followSocial) follows the visitor for followTime s, 2 m short (outdoorcats.js promote/demote; outdoorcatbrain.js 'follow')
      takeCm: C.take * 100, releaseCm: C.release * 100, followTime: B.followTime, followStopCm: 200, followSocial: 0.6,
      followCool: 30, followGiveUpCm: (C.release + 6) * 100, groundSlackCm: 30,
      // #2928: a raw caught fish lying near (outdoorcats.js feed / eat, outdoorcatbrain.js 'food' / 'eat'; C.food, CAT_FISH): looked
      // for every scan s within reach x (0.8 + 0.4 curious) on the ground (within foodGroundCm), up to maxReturn - 5 m from its
      // place on the day; hesitates wait x its personality (at most maxWait), walks at speed, stops CAT_FISH.stop x its size
      // short, eats for CAT_FISH.eat s with a chew every 0.6 s at 0.45 (sfx.chew), a meow when it goes for it within 2 x near
      foodReachCm: C.food.reach * 100, foodWait: C.food.wait, foodMaxWait: C.food.maxWait, foodSpeedCm: C.food.speed * 100,
      foodScan: C.food.scan, foodGroundCm: 15, foodHomeCm: (C.maxReturn - 5) * 100, fishStopCm: CAT_FISH.stop * 100,
      fishEat: CAT_FISH.eat, chewEvery: 0.6, chewGain: 0.45, meowNearCm: C.near * 2 * 100 },
    // #2928: "Hitta alla utekatter" (src/outdoorcathunt.js, outdoorcats.js onSeen): the round's cats in order (Kanel too), seen
    // within `near` and in view; the medal's top level (src/medalcatalog.js MAX_LEVEL) for the round's badge
    hunt: { names: huntNames(), nearCm: C.near * 100, maxLevel: MAX_LEVEL },
    cats,
    // #2926: the butterflies' zone and how they look and move (outdoorcats.js: drawn only while the cat is near; butterflymodel.js)
    butterflies: { zone: BUTTERFLY_ZONE, nodes: Object.values(BUTTERFLY_NODES), triangles: butterflies.triangles,
      drawDistanceCm: C.near * 100, ...butterflyHinge(), flight: FLIGHT,
      source: 'src/outdoorcatbrain.js outingAt, bfAt, poseAt; src/outdoorcats.js bfMesh; src/butterflymodel.js; src/config.js BUTTERFLY' },
  } };
}
