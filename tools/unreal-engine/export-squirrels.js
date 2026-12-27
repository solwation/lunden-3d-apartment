// The web's ten squirrels for Unreal (#2663, part of #2345): each squirrel's look on the web's rigged model with its five
// clips, and a whole summer day (#3350: and one day for each other season, SEASON_DAYS) of the web's own Squirrels (src/squirrels.js: the tree graph with every tree's climbing
// frame from src/squirrelclimb.js, the NutField and each animal's SquirrelBrain) baked on the site the export builds, with
// nobody near. The game plays the day by the shared sky hour (squirrels.py), so every Windows player sees the same
// squirrel climbing the same trunk at the same hour.
import * as THREE from 'three';
import { GLTFExporter } from 'three/addons/exporters/GLTFExporter.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { Squirrels, squirrelRigGeometry } from '../../src/squirrels.js';
import { SQUIRRELS as C, SEASON, SQUIRREL_LIFE } from '../../src/config.js';
import { pickNutSpot } from '../../src/squirrelbrain.js';
import { treeFeet, southTreeFeet, treeForms, aoTrees, parkGround, renderedTerrainY } from '../../src/surroundings.js';
import { onRoad, onVehicle, onWalk } from '../../src/roads.js';
import { onParkPath } from '../../src/riverpark.js';
import { riverAt, waterYAt } from '../../src/riverbridge.js';
import { farWalls } from '../../src/farwalk.js';
import { roundCm, webRotationYToUnrealYaw, webToUnrealRounded } from './coordinates.mjs';

const RIG = new URL('../../models/squirrel-rigged.glb', import.meta.url);
export const SQUIRREL_CLIPS = ['idle', 'run', 'flick', 'climb', 'eat']; // the rig's own clips (squirrels.js pose)
const HAUNCH = 0.065; // m: squirrels.js HAUNCH, the group's origin behind the body centre (it sits up round it)
// The baked day: 15 July 2027 from local midnight (Europe/Stockholm, UTC+2), so the brains' wall clock (homeS) is that
// day's and the hour is the time of day. Warm from 22:00 the day before: midnight finds every squirrel asleep in its drey.
export const BAKE_DAY = { start: Date.UTC(2027, 6, 14, 22) / 1000, month: 7 };
// #3350: one baked day per season of SQUIRREL_LIFE.seasons (the month sets the brains' caching, scanning and digging, and the
// date drifts the home ranges): the 15th of a middle month, from local midnight (CEST UTC+2, CET UTC+1 in January). Summer
// (BAKE_DAY) first, so the game's clock for July is the day as before; the others follow in the game's arrays.
export const SEASON_DAYS = [
  { name: 'summer', ...BAKE_DAY },
  { name: 'autumn', start: Date.UTC(2027, 9, 14, 22) / 1000, month: 10 },
  { name: 'winter', start: Date.UTC(2027, 0, 14, 23) / 1000, month: 1 },
  { name: 'spring', start: Date.UTC(2027, 3, 14, 22) / 1000, month: 4 },
];
// #3350: the NutField's places for the game's own nuts (squirrel nuts without the room): per tree of the field up to
// NUT_SPOTS.perTree places from pickNutSpot's rule (1.5 ... spread m from the trunk where the nut rule agrees), seeded
const NUT_SPOTS = { perTree: 4, tries: 12, seed: 3350, max: 2400 };
const DAY = 86400, SIM = 1 / 20, STEP = 0.1, WARM = 2 * 3600, TOL_CM = 4, TOL_DEG = 8, BLIP = 0.45;
const SLUG = { ö: 'o', ä: 'a', å: 'a', é: 'e' };
export const squirrelZone = (name) => 'squirrel-' + name.toLowerCase().replace(/[öäåé]/g, (c) => SLUG[c]).replace(/[^a-z0-9]+/g, '-');

/** The site main.js gives Squirrels (main.js squirrelWalk and the nut rule). */
export function site() {
  const squirrelWalk = (x, z) => {
    const r = riverAt(x, z); if (r.distance > r.width / 2 + C.dry) return true;
    const w = waterYAt(x, z, r) + 0.3; return parkGround(x, z) > w && renderedTerrainY(x, z) > w;
  };
  return { feet: treeFeet, southFeet: southTreeFeet, road: onVehicle, crowns: aoTrees, ground: parkGround, walkable: squirrelWalk,
    nutWalls: farWalls, forms: treeForms,
    nutOk: (x, z) => squirrelWalk(x, z) && !onRoad(x, z, 0.5) && !onWalk(x, z, 0.5) && !onParkPath(x, z, 0.4) };
}

const seeded = (seed) => () => ((seed = (seed * 16807) % 2147483647) / 2147483647);
const isClimbing = (b) => (b.state === 'up' || b.state === 'down' || b.state === 'limb') && Math.abs(b.pitch) > 0.9; // (squirrels.js)

/** squirrels.js pose: the clip and its rate, and whether it is out of the drey. */
function clipOf(b) {
  if (b.state === 'nest') return [-1, 1];
  if (b.state === 'eat' || b.state === 'take') return [SQUIRREL_CLIPS.indexOf('eat'), 1];
  if (isClimbing(b)) return [SQUIRREL_CLIPS.indexOf('climb'), 1];
  if (b.run > 0.05) return [SQUIRREL_CLIPS.indexOf('run'), Math.max(0.6, Math.round(b.run * (b.spec.speed ?? 1) * 2) / 2)];
  return [SQUIRREL_CLIPS.indexOf('idle'), 1];
}

/** squirrels.js pose: the group's place (the haunch, `back` behind the brain's point along the body) and turn. Unreal yaw is
 *  the web's rotation.y; the body's nose-up turn (pitch, sitting up) is roll about the nose axis, nose up negative. */
function poseOf(b) {
  const back = HAUNCH * b.spec.scale, cp = Math.cos(b.pitch), sp = Math.sin(b.pitch);
  const p = [b.x - Math.sin(b.yaw) * cp * back, b.y - sp * back, b.z - Math.cos(b.yaw) * cp * back];
  return { cm: webToUnrealRounded(p), yaw: webRotationYToUnrealYaw(b.yaw), roll: (-(b.pitch + b.rise * 1.05) * 180) / Math.PI };
}

/** The web's Squirrels on the export's site with a seeded random source and nobody near, driven as Squirrels.update
 *  drives a solo leader's brains (focus, then update), with the NutField out. Returns each animal's reduced day, or with
 *  `stopAt` (s into the day, a multiple of STEP) the Squirrels themselves at that moment of the same day. */
export function squirrelDay(where = site(), day = BAKE_DAY, stopAt = null) {
  let now = day.start - WARM;
  const camera = new THREE.PerspectiveCamera();
  camera.position.set(1e5, 0, 1e5);
  const S = new Squirrels({ scene: new THREE.Scene(), camera, player: { crouched: false }, ...where, onFeed: () => {}, rnd: seeded(2663) });
  if (S.animals.length !== C.animals.length) throw Error(`Expected ${C.animals.length} squirrels, the site gave ${S.animals.length}`);
  const env = S.animals[0].brain.env;
  env.now = () => now;
  Object.assign(S, { month: day.month, winter: false });
  S.nuts.setActive(true); // (#3350: in every season's bake, as the summer's)
  const hourAt = () => (((now - day.start) / 3600) % 24 + 24) % 24;
  const tick = () => {
    S.hour = hourAt();
    S.nuts.update(SIM);
    for (const a of S.animals) { S.focus(a.brain); a.brain.update(SIM); }
    now += SIM;
  };
  while (now < day.start - 1e-6) tick();
  now = day.start;
  const samples = S.animals.map(() => []), per = Math.round(STEP / SIM);
  for (let k = 0; k * STEP <= DAY; k++) {
    if (k) for (let i = 0; i < per; i++) tick();
    if (stopAt !== null && k * STEP >= stopAt - 1e-6) { now = day.start + k * STEP; S.hour = hourAt(); return S; } // (tests/squirrels-web.cjs)
    now = day.start + k * STEP; // (no float drift over the day)
    S.animals.forEach((a, i) => {
      const [clip, rate] = clipOf(a.brain);
      samples[i].push({ t: Math.round(k * STEP * 10) / 10, ...poseOf(a.brain), clip, rate });
    });
  }
  const out = S.animals.map((a, i) => {
    const full = reduce(smooth(samples[i]));
    samples[i] = null;
    return { name: a.spec.name, seconds: clipSecondsOf(full), fullKeys: full.times.length, day: loopDay(full) };
  });
  release(S);
  return out;
}

/** #3350: Squirrels registers itself with seasons.js for good (registerSeasonal), so every bake's instance, with its tree
 *  graph and climbing frames, would stay in the page's heap: four days and the nut places ran the renderer out of memory.
 *  The bake is done with it: drop what it holds. */
function release(S) {
  for (const key of Object.keys(S)) S[key] = null;
}

// #2663: a whole day at the web's fidelity is ~170 000 keys per squirrel (the dashes stop and start several times a
// second), far too much for a level actor. The day keeps the drey, the morning out of it and the evening back exactly,
// and repeats one 15-30 min stretch of the squirrel's own day in between: a stretch that starts and ends standing at
// the same spot (LOOP.nearCm) and holds climbs. #2952: Unreal need not replay the web's day key for key.
const LOOP = { minSeconds: 900, maxSeconds: 1800, nearCm: 30, minClimbKeys: 300, candidates: 3000, stride: 5 };
const lowerBound = (T, x) => { let lo = 0, hi = T.length; while (lo < hi) { const m = (lo + hi) >> 1; if (T[m] < x) lo = m + 1; else hi = m; } return lo; };
const dist = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]);

/** The compressed day: keys up to the morning's first stop at the loop spot (real time), one loop (from `loop.start`, `loop.length`
 *  s), then the evening from the last stop at the spot (from loop.start + length). A clock t plays t before loop.start,
 *  loop.start + (t - loop.start) mod length until `loop.until`, and t - (until - start - length) after it.
 *  `loop.source`/`eveningSource` are the web day's own times of the loop's and the evening's first key. */
export function loopDay(d) {
  const T = d.times, C = d.clip, P = d.cm, n = T.length;
  const IDLE = SQUIRREL_CLIPS.indexOf('idle'), CLIMB = SQUIRREL_CLIPS.indexOf('climb');
  let w = -1, s = -1;
  for (let i = 0; i < n; i++) if (C[i] >= 0) { if (w < 0) w = i; s = i; }
  if (w < 0) return { ...d, loop: null };
  const climbs = [0];
  for (let i = 0; i < n; i++) climbs.push(climbs[i] + (C[i] === CLIMB ? 1 : 0));
  const idle = [];
  for (let i = w; i <= s; i++) if (C[i] === IDLE) idle.push(i);
  const near = (k, i) => C[k] === IDLE && dist(P[k], P[i]) < LOOP.nearCm;
  let best = null;
  for (let a = 0; a < idle.length; a += Math.max(1, Math.floor(idle.length / LOOP.candidates))) {
    const i = idle[a];
    for (let j = lowerBound(T, T[i] + LOOP.minSeconds); j < n && T[j] <= T[i] + LOOP.maxSeconds; j += LOOP.stride) {
      if (!near(j, i) || climbs[j] - climbs[i] < LOOP.minClimbKeys) continue;
      let m = w; while (!near(m, i)) m++;
      let e = s; while (!near(e, i)) e--;
      const cost = (m - w) + (j - i) + (s - e);
      if (!best || cost < best.cost) best = { cost, i, j, m, e };
      break;
    }
  }
  if (!best) throw Error('No loop stretch in a squirrel\'s day: widen LOOP');
  const { i, j, m, e } = best, A = T[m], L = T[j] - T[i];
  const until = A + Math.max(1, Math.round((T[e] - A) / L)) * L;
  const keys = [];
  for (let k = 0; k <= m; k++) keys.push([k, T[k]]);
  for (let k = i + 1; k <= j; k++) keys.push([k, Math.round((A + T[k] - T[i]) * 10) / 10]);
  for (let k = e + 1; k < n; k++) keys.push([k, Math.round((A + L + T[k] - T[e]) * 10) / 10]);
  const pick = (arr) => keys.map(([k]) => arr[k]);
  return { times: keys.map(([, t]) => t), cm: pick(P), yaw: pick(d.yaw), roll: pick(d.roll), clip: pick(C), rate: pick(d.rate),
    loop: { start: A, length: Math.round(L * 10) / 10, until: Math.round(until * 10) / 10, source: T[i], eveningSource: T[e] } };
}

/** The dashes' wary stops (SQUIRRELS.roam.pause, 0.2-0.8 s) and the run's ease in and out switch the clip several times a
 *  second: a stop or a rate shorter than BLIP s between two runs keeps the run's clip and rate (the place still stops). */
function smooth(s) {
  const run = SQUIRREL_CLIPS.indexOf('run');
  let i = 0;
  while (i < s.length) {
    let j = i;
    while (j + 1 < s.length && s[j + 1].clip === s[i].clip && s[j + 1].rate === s[i].rate) j++;
    const before = s[i - 1], after = s[j + 1];
    if (before && after && before.clip === run && after.clip === run && (s[i].clip === run || s[i].clip === SQUIRREL_CLIPS.indexOf('idle')) &&
        s[j].t - s[i].t + STEP <= BLIP) for (let k = i; k <= j; k++) Object.assign(s[k], { clip: run, rate: before.rate });
    i = j + 1;
  }
  return s;
}

const wrapDeg = (a) => ((a % 360) + 540) % 360 - 180;
/** Keep a sample where the clip or rate changes or straight interpolation from the last key misses it (TOL_CM, TOL_DEG). */
function reduce(s) {
  const keep = [0];
  let a = 0;
  const fits = (a, j) => {
    const A = s[a], J = s[j];
    if (J.clip !== A.clip || J.rate !== A.rate) return false;
    for (let i = a + 1; i < j; i++) {
      const k = (s[i].t - A.t) / (J.t - A.t), I = s[i];
      if (I.clip !== A.clip || I.rate !== A.rate) return false;
      for (let c = 0; c < 3; c++) if (Math.abs(A.cm[c] + (J.cm[c] - A.cm[c]) * k - I.cm[c]) > TOL_CM) return false;
      if (Math.abs(wrapDeg(A.yaw + wrapDeg(J.yaw - A.yaw) * k - I.yaw)) > TOL_DEG) return false;
      if (Math.abs(A.roll + (J.roll - A.roll) * k - I.roll) > TOL_DEG) return false;
    }
    return true;
  };
  const same = (p, q) => p.clip === q.clip && p.rate === q.rate && p.yaw === q.yaw && p.roll === q.roll && p.cm.every((v, c) => v === q.cm[c]);
  let still = true; // (every sample since the key is the key's own: a night in the drey needs no check)
  for (let j = 1; j < s.length; j++) {
    still = still && same(s[a], s[j - 1]);
    if (still && same(s[a], s[j])) continue;
    if (!fits(a, j)) { a = j - 1 > a ? j - 1 : j; keep.push(a); still = true; }
  }
  if (keep.at(-1) !== s.length - 1) keep.push(s.length - 1);
  const ks = keep.map((i) => s[i]);
  return { times: ks.map((k) => k.t), cm: ks.map((k) => k.cm), yaw: ks.map((k) => roundCm(wrapDeg(k.yaw))),
    roll: ks.map((k) => roundCm(k.roll)), clip: ks.map((k) => k.clip), rate: ks.map((k) => k.rate) };
}

/** What a day holds: s per clip (-1: in the drey), for the tests and the verification notes. */
export function clipSecondsOf(day) {
  const out = {};
  for (let i = 0; i + 1 < day.times.length; i++) {
    const n = day.clip[i] < 0 ? 'nest' : SQUIRREL_CLIPS[day.clip[i]];
    out[n] = (out[n] ?? 0) + day.times[i + 1] - day.times[i];
  }
  return out;
}

/** One squirrel's look on the web's rig (Squirrels.setupRigged: the rig geometry of its look, vertex colours, roughness 0.85). */
async function squirrelModel(bytes, spec, formatVersion) {
  const gltf = await new GLTFLoader().parseAsync(bytes, '');
  const zone = squirrelZone(spec.name), rig = [];
  gltf.scene.traverse((node) => { if (node.isSkinnedMesh) rig.push(node); });
  if (rig.length !== 1) throw Error(`Expected one rigged mesh for ${zone}`);
  const [mesh] = rig;
  mesh.geometry = squirrelRigGeometry(spec);
  mesh.material = new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.85, metalness: 0.05 });
  const animations = SQUIRREL_CLIPS.map((name) => {
    const clip = gltf.animations.find((item) => item.name === name);
    if (!clip?.tracks.length || clip.duration <= 0) throw Error(`The web squirrel rig lacks ${name}`);
    return clip.clone();
  });
  const root = new THREE.Group();
  root.name = zone;
  root.userData = { id: zone, kind: 'zone', zone, formatVersion };
  root.add(...gltf.scene.children.slice());
  let nodes = 0;
  root.traverse((node) => {
    nodes++;
    if (node === root) return;
    node.name = `${zone}-${node.name}`;
    node.userData = { id: node.name, kind: 'part', zone };
  });
  for (const clip of animations) for (const track of clip.tracks) track.name = `${zone}-${track.name}`;
  const model = await new GLTFExporter().parseAsync(root, { binary: true, animations, trs: true });
  return { zone, model, nodes, triangles: mesh.geometry.index.count / 3, clips: animations.map(({ name, duration }) => ({ name, seconds: duration })) };
}

/** #2947: the scare (squirrelbrain.js scared / frighten, squirrels.js trackVisitor; #1698) for the game's own layer over the
 *  baked day (squirrel_scare.py): the thresholds in cm, and each look's speed, shy range and calm. */
export function scareRows() {
  return { touchCm: Math.round(C.touch * 100), reachFactor: C.scareReach, speedCmPerSec: Math.round(C.scareSpeed * 100), roseSeconds: C.roseFor,
    calmSeconds: [...C.scareTime], fleeCmPerSec: Math.round(C.flee * 100), runCmPerSec: Math.round(C.run * 100),
    lure: lureRows(),
    animals: C.animals.map((spec) => ({ name: spec.name, speed: spec.speed ?? 1, shyCm: Math.round(spec.shy * 100), calm: spec.calm ?? 1,
      lureCm: Math.round(spec.lure * 100) })) };
}

/** #2947: the lure and the feeding (squirrels.js watchPlayer / take / chirp, squirrelbrain.js approach / take; #1699) for the
 *  game's feed layer (squirrel_feed.py): the still rule, the hand point, the creep, the take, the hearts and the chirp. */
export function lureRows() {
  return { stillCmPerSec: Math.round(C.still * 100), stillSeconds: C.stillFor, handAheadCm: Math.round(C.handAhead * 100),
    reachCm: Math.round(C.reach * 100), approachCmPerSec: Math.round(C.run * 0.7 * 100), takeSeconds: C.take, quitFactor: 1.4, fleeNearCm: 300,
    hearts: C.hearts, heartScale: C.heartScale, chirp: { ...C.chirp } };
}

/** #3350: the places of the game's own NutField (squirrelbrain.js NutField: `preferred` the path pairs of #1831 per slot,
 *  `spots` pickNutSpot's places round the field's trees) in Unreal cm with the ground's height, and its numbers. */
export function nutSpots(where = site()) {
  const camera = new THREE.PerspectiveCamera();
  camera.position.set(1e5, 0, 1e5);
  const S = new Squirrels({ scene: new THREE.Scene(), camera, player: { crouched: false }, ...where, onFeed: () => {}, rnd: seeded(NUT_SPOTS.seed) });
  const F = S.nuts, rnd = seeded(NUT_SPOTS.seed), cm = (x, z) => webToUnrealRounded([x, F.ground(x, z), z]);
  const spots = [];
  for (const tree of F.trees) {
    for (let k = 0; k < NUT_SPOTS.perTree && spots.length < NUT_SPOTS.max; k++) {
      const at = pickNutSpot([tree], rnd, F.ok, NUT_SPOTS.tries);
      if (at) spots.push(cm(at.x, at.z));
    }
  }
  const preferred = F.preferred.map((p) => cm(p.x, p.z));
  release(S);
  return { preferred, spots, maxNuts: C.maxNuts, lifeSeconds: [...C.life],
    respawnSeconds: [...C.respawn], heap: C.heap, heapRadiusCm: C.heapRadius.map((r) => Math.round(r * 100)),
    nearPlayerCm: C.nutNearPlayer * 100, bias: C.nutBias };
}

export async function squirrelExport(formatVersion) {
  const response = await fetch(RIG);
  if (!response.ok) throw Error(`The source squirrel rig could not be loaded (HTTP ${response.status})`);
  const bytes = await response.arrayBuffer();
  const models = [];
  for (const spec of C.animals) models.push(await squirrelModel(bytes, spec, formatVersion));
  const t0 = performance.now();
  const days = squirrelDay();
  const more = SEASON_DAYS.slice(1).map((day) => squirrelDay(site(), day)); // #3350
  const bakeSeconds = Math.round((performance.now() - t0) / 100) / 10;
  return { models, rows: {
    version: 2, source: 'src/squirrels.js Squirrels (pose, setupRigged, squirrelRigGeometry); src/squirrelbrain.js SquirrelBrain, NutField, linkTrees; src/squirrelclimb.js climbFrame; src/config.js SQUIRRELS',
    clipNames: SQUIRREL_CLIPS, stepSeconds: STEP, daySeconds: DAY, toleranceCm: TOL_CM, toleranceDeg: TOL_DEG, bakeSeconds,
    bakeDay: { start: new Date(BAKE_DAY.start * 1000).toISOString(), month: BAKE_DAY.month },
    drawDistanceCm: C.drawDist * 100, haunchCm: HAUNCH * 100, snowMonths: [...SEASON.snowMonths], scare: scareRows(),
    seasons: SEASON_DAYS.map(({ name, start, month }) => ({ name, start: new Date(start * 1000).toISOString(), month,
      months: [...SQUIRREL_LIFE.seasons[name]] })), nuts: nutSpots(),
    animals: C.animals.map((spec, i) => ({ name: spec.name, zone: models[i].zone, scale: spec.scale, home: spec.home ?? 'valley',
      clips: models[i].clips, seconds: days[i].seconds, fullKeys: days[i].fullKeys, day: days[i].day,
      seasonDays: more.map((d) => d[i].day) })),
  } };
}
