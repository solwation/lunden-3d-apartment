// #2662: a whole day of the web's local mallard flock for Unreal, without three.js (export-river-ducks.js adds the models;
// node tools/unreal-engine/river-duck-day-test.mjs runs it on the web's analytic river ground).
import { DuckFlock, DUCKS } from '../../src/duckbrain.js';
import { duckHabitat } from '../../src/duckhabitat.js';
import { riverAt, waterYAt, deckAt } from '../../src/riverbridge.js';
import { onRoad } from '../../src/roads.js';
import { DuckActivity, DUCK_MOTION, wakeVertices, wakeVertexCount } from '../../src/duckmotion.js';
import { duckNight, DUCK_LIFE } from '../../src/ducklife.js';
import { roundCm, webRotationYToUnrealYaw, webToUnrealRounded } from './coordinates.mjs';

const M = DUCK_MOTION, mean = ([a, b]) => a + b / 2;
export const DUCK_GAITS = ['idle', 'swim', 'waddle', 'flap', 'eat']; // the rig's own clips (ducks.js setupRigged)
// Clips baked from duckPose / duckSleepPose on top of a rig clip, at a fixed length; the day scales each instance's play
// rate to its seeded duration. `side` is DuckActivity's random side (preen), the sleep's side is the sex's (ducks.js).
export const DUCK_POSES = [
  { name: 'sleep', base: 'idle', seconds: 4 },
  { name: 'dabble', base: 'idle', kind: 'dabble', seconds: mean(M.dur.dabble) },
  { name: 'preen', base: 'idle', kind: 'preen', side: 1, seconds: mean(M.dur.preen) },
  { name: 'preenLeft', base: 'idle', kind: 'preen', side: -1, seconds: mean(M.dur.preen) },
  { name: 'shake', base: 'idle', kind: 'shake', seconds: mean(M.dur.shake) },
  { name: 'takeoff', base: 'flap', kind: 'takeoff', seconds: mean(M.dur.takeoff) },
];
export const DUCK_CLIPS = [...DUCK_GAITS, ...DUCK_POSES.map((p) => p.name)];
const DAY = 86400, STEP = 0.25, SIM = DUCKS.maxStep, WARM_FROM = 18, TOL_CM = 2, TOL_DEG = 2;

/** Which clip a bird shows (ducks.js update: resting behaviour, roost sleep, else its gait) and its play rate. */
function clipOf(b, a) {
  if (a.kind === 'dabble' || a.kind === 'shake') return [DUCK_CLIPS.indexOf(a.kind), mean(M.dur[a.kind]) / a.dur];
  if (a.kind === 'preen') return [DUCK_CLIPS.indexOf(a.side < 0 ? 'preenLeft' : 'preen'), mean(M.dur.preen) / a.dur];
  if (b.sleeping) return [DUCK_CLIPS.indexOf('sleep'), 1];
  return [DUCK_CLIPS.indexOf(!b.moving ? 'idle' : b.swimming ? 'swim' : 'waddle'), 1];
}

const ROAD_GRID = 0.05; // m: the bake asks onRoad once per cell (55 µs a call made a day take a quarter of an hour)
/** duckHabitat(ground) with its own `contains` formula, the road test memoised on ROAD_GRID cells. */
export function bakeHabitat(ground) {
  const habitat = duckHabitat(ground), H = DUCKS.habitat, roads = new Map();
  const road = (x, z) => {
    const i = Math.round(x / ROAD_GRID), j = Math.round(z / ROAD_GRID), key = i * 1e6 + j;
    let on = roads.get(key);
    if (on === undefined) roads.set(key, (on = onRoad(i * ROAD_GRID, j * ROAD_GRID, 0.5)));
    return on;
  };
  habitat.contains = (x, z) => {
    const r = riverAt(x, z), s = r.along - habitat.origin;
    return s >= H.range[0] && s <= H.range[1] && r.distance <= r.width / 2 + r.bank * 0.4 + H.extraBank &&
      ground(x, z) <= waterYAt(x, z, r) + H.maxShoreHeight && deckAt(x, z) === null && !road(x, z);
  };
  return habitat;
}

/** A whole local day of the web's flock with no player near (no bread, no rush, no kiss): DuckFlock.update with
 *  duckNight(hour) and each bird's DuckActivity, as Ducks.update runs them. Starts at dusk the day before, so midnight
 *  finds the pairs on their dry-bank roosts as the end of the day does. Sampled every STEP s and reduced to the keys
 *  straight interpolation needs; a clip change is always a key, so each behaviour starts on its own key. */
export function duckDay(ground) {
  const habitat = bakeHabitat(ground);
  const flock = new DuckFlock(habitat);
  const acts = flock.brains.map((b) => new DuckActivity(b.seed * 31 + b.id + 2126));
  const birds = flock.brains.map(({ id, female, pair, mate }) => ({ id, female, pair, mate, s: [] }));
  const tick = (hour) => {
    // Deep night with the whole flock asleep on its roosts: nothing moves or starts (DuckActivity waits while roosting).
    if (duckNight(hour) >= 1 && flock.brains.every((b) => b.sleeping)) return;
    flock.brains.forEach((b, i) => acts[i].update(SIM, b, { disturbed: false, asleep: false }));
    flock.update(SIM, null, () => true, duckNight(hour));
  };
  for (let t = WARM_FROM * 3600; t < 24 * 3600; t += SIM) tick(t / 3600);
  const per = Math.round(STEP / SIM);
  for (let k = 0; k * STEP <= DAY; k++) {
    if (k) for (let i = 0; i < per; i++) tick(((k - 1) * STEP + i * SIM) / 3600);
    flock.brains.forEach((b, i) => {
      if (!habitat.contains(b.x, b.z)) throw Error(`Duck ${b.id} left its river habitat at ${k * STEP} s`);
      const [clip, rate] = clipOf(b, acts[i]);
      birds[i].s.push({ t: k * STEP, cm: webToUnrealRounded([b.x, b.y, b.z]), yaw: webRotationYToUnrealYaw(b.yaw), clip, rate });
    });
  }
  const T = M.takeoff;
  return {
    version: 2, source: 'src/duckbrain.js DuckFlock; src/duckmotion.js DuckActivity, duckPose; src/ducklife.js duckNight, duckSleepPose; src/ducks.js update, feed',
    clipNames: DUCK_CLIPS, stepSeconds: STEP, daySeconds: DAY, toleranceCm: TOL_CM, drawDistanceCm: DUCKS.draw * 100,
    takeoff: { disturbCm: T.disturb * 100, disturbCmPerSec: T.disturbSpeed * 100, maxCmPerSec: T.maxSpeed * 100,
      heightCm: DUCKS.maxFeedHeight * 100, cooldownSeconds: T.cooldown, seconds: mean(M.dur.takeoff), alertSeconds: DUCK_LIFE.alert },
    // #2939: feeding with a slice of bread (src/ducks.js feed and its pick box, DuckBrain.feed, quack; src/audio.js sfx.quack)
    feed: { reachCm: DUCKS.feedReach * 100, heightCm: DUCKS.maxFeedHeight * 100, cooldownSeconds: DUCKS.cooldown, eatSeconds: DUCKS.eat,
      quackCooldownSeconds: DUCKS.quackCooldown, pickCm: [DUCKS.pick.size[0] * 100, DUCKS.pick.size[2] * 100, DUCKS.pick.size[1] * 100],
      pickLiftCm: DUCKS.pick.height * 100, scorePerDay: DUCKS.scorePerDay,
      quack: { ref: DUCK_LIFE.sound.ref, femaleGain: DUCK_LIFE.sound.femaleGain, maleGain: DUCK_LIFE.sound.maleGain,
        female: DUCK_LIFE.sound.female, male: DUCK_LIFE.sound.male },
      texts: { fed: 'Ankan åt en bit bröd', chewing: 'Ankan tuggar', bread: 'Håll en brödskiva utan pålägg' } },
    // #2940: the V wake behind a swimming bird (src/duckmotion.js wakeVertices, DuckActivity.update; src/ducks.js
    // buildWake/updateWake): the ribbon of a bird at the origin heading web +z, in cm across (web x) and ahead (web z)
    wake: wakeRows(),
    birds: birds.map(({ s, ...bird }) => ({ ...bird, day: reduce(s) })),
  };
}

/** #2940: wakeVertices of a bird at the origin facing web +z (yaw 0) on open water, with each vertex's place u along its
 *  arm (0 at the apex, 1 at the end) and the ribbon's triangles as ducks.js buildWake indexes them. The fade along the
 *  arm and the travelling ripple run in the Unreal material from u (the same expression as wakeVertices' alpha). */
export function wakeRows() {
  const W = M.wake, n = wakeVertexCount(), pos = new Float32Array(n * 3), alpha = new Float32Array(n);
  wakeVertices({ x: 0, z: 0, yaw: 0, phase: 0 }, 1, 0, () => true, pos, alpha);
  const u = Array.from({ length: n }, (_, v) => Math.round((Math.floor(v / 2) % (W.segments + 1)) / W.segments * 1e4) / 1e4);
  const triangles = [];
  for (let side = 0; side < 2; side++) for (let i = 0; i < W.segments; i++) {
    const v = side * (W.segments + 1) * 2 + i * 2;
    triangles.push(v, v + 2, v + 1, v + 1, v + 2, v + 3);
  }
  return {
    source: 'src/duckmotion.js wakeVertices, DuckActivity.update (wake); src/ducks.js buildWake, updateWake; DUCK_MOTION.wake',
    cm: Array.from({ length: n }, (_, v) => [roundCm(pos[v * 3] * 100), roundCm(pos[v * 3 + 2] * 100)]), u, triangles,
    alpha: W.alpha, liftCm: W.lift * 100,
    // the bird's feet stand DUCKS.habitat.sink under the water (src/duckhabitat.js surface: waterYAt - sink); the wake lies
    // `lift` over the water (ducks.js updateWake: waterYAt + lift)
    sinkCm: DUCKS.habitat.sink * 100, ease: W.ease, ripple: W.ripple, colour: '#' + W.color.toString(16).padStart(6, '0'),
    // b.phase grows by the distance swum x DUCKS.phaseSwim (src/duckbrain.js), at DUCKS.swimSpeed m/s
    phasePerSecond: DUCKS.swimSpeed * DUCKS.phaseSwim,
  };
}

const wrapDeg = (a) => ((a % 360) + 540) % 360 - 180;
/** Keep a sample where the clip or rate changes or straight interpolation from the last key misses it (TOL_CM, TOL_DEG). */
function reduce(s) {
  const keep = [0];
  let a = 0;
  const fits = (a, j) => {
    const A = s[a], J = s[j];
    if (J.clip !== A.clip || J.rate !== A.rate) return false; // (every earlier sample of the run already matched)
    for (let i = a + 1; i < j; i++) {
      const k = (s[i].t - A.t) / (J.t - A.t), I = s[i];
      for (let c = 0; c < 3; c++) if (Math.abs(A.cm[c] + (J.cm[c] - A.cm[c]) * k - I.cm[c]) > TOL_CM) return false;
      if (Math.abs(wrapDeg(A.yaw + wrapDeg(J.yaw - A.yaw) * k - I.yaw)) > TOL_DEG) return false;
    }
    return true;
  };
  const same = (p, q) => p.clip === q.clip && p.rate === q.rate && p.yaw === q.yaw && p.cm.every((v, c) => v === q.cm[c]);
  let still = true; // (every sample since the key is the key's own: a long roost needs no check)
  for (let j = 1; j < s.length; j++) {
    still = still && same(s[a], s[j - 1]);
    if (still && same(s[a], s[j])) continue;
    if (!fits(a, j)) { a = j - 1 > a ? j - 1 : j; keep.push(a); still = true; }
  }
  if (keep.at(-1) !== s.length - 1) keep.push(s.length - 1);
  const ks = keep.map((i) => s[i]);
  return { times: ks.map((k) => k.t), cm: ks.map((k) => k.cm), yaw: ks.map((k) => roundCm(wrapDeg(k.yaw))),
    clip: ks.map((k) => k.clip), rate: ks.map((k) => Math.round(k.rate * 1e4) / 1e4) };
}
