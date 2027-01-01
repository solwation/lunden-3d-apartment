// #2662: a whole day of the web's local mallard flock for Unreal, without three.js (export-river-ducks.js adds the models;
// node tools/unreal-engine/river-duck-day-test.mjs runs it on the web's analytic river ground).
import { DuckFlock, DUCKS } from '../../src/duckbrain.js';
import { DuckKiss } from '../../src/duckkiss.js';
import { duckHabitat } from '../../src/duckhabitat.js';
import { riverAt, waterYAt, deckAt } from '../../src/riverbridge.js';
import { onRoad } from '../../src/roads.js';
import { DuckActivity, DUCK_MOTION, wakeVertices, wakeVertexCount } from '../../src/duckmotion.js';
import { duckNight, DUCK_LIFE } from '../../src/ducklife.js';
import { DUCK_MODEL, PLAYER } from '../../src/config.js';
import { roundCm, webRotationYToUnrealYaw, webToUnrealRounded } from './coordinates.mjs';

const M = DUCK_MOTION, mean = ([a, b]) => a + b / 2;
const STEPS = 6, STRIDE = 0.19 * DUCK_MODEL.size; // m: two steps of Foundry's duck (duck-rig.js `stride`)
// The clips Unreal plays, each baked from src/duckfigure.js at a fixed length; the day scales each instance's play rate to
// its seeded duration. `brain`: what the bird does, `kind`/`side`: DuckActivity's behaviour and its random side, `loop`: it goes
// round. `strokes`/`walk`: whole paddle turns and metres in the clip, at the web's own pace (DUCK_MODEL.stroke, DUCKS.speed).
// A bird that stands still, eats, preens or rushes off uses one clip on land and in the water: its body lies as high.
export const DUCK_BAKES = [
  { name: 'idle', loop: true, seconds: 12 },
  { name: 'swim', loop: true, seconds: 6, brain: { swimming: true, moving: true, kissing: true }, strokes: 5 },
  { name: 'waddle', loop: true, seconds: STEPS * STRIDE / DUCKS.speed, brain: { moving: true }, walk: STEPS * STRIDE },
  { name: 'flap', loop: true, seconds: mean(M.dur.shake), kind: 'shake' },
  { name: 'eat', seconds: DUCKS.eat, brain: { eating: DUCKS.eat } },
  { name: 'sleep', loop: true, seconds: 14, brain: { sleeping: true } },
  { name: 'dabble', kind: 'dabble', seconds: mean(M.dur.dabble), brain: { swimming: true } },
  { name: 'preen', kind: 'preen', side: 1, seconds: mean(M.dur.preen) },
  { name: 'preenLeft', kind: 'preen', side: -1, seconds: mean(M.dur.preen) },
  { name: 'shake', kind: 'shake', seconds: mean(M.dur.shake) },
  { name: 'takeoff', kind: 'takeoff', seconds: mean(M.dur.takeoff) },
  { name: 'stroke', loop: true, seconds: 6, brain: { swimming: true, moving: true }, strokes: 7 }, // #2943
  { name: 'upend', kind: 'dabble', side: -1, seconds: mean(M.dur.dabble), brain: { swimming: true } },
];
export const DUCK_CLIPS = DUCK_BAKES.map((p) => p.name);
// #3193: whole simulation steps per sample, each at most DUCKS.maxStep (the brains clamp a longer dt), so the simulated
// time is the day's own (a rounded 2.5 = 3 steps of 0.1 s per 0.25 s sample once ran the flock 1.2 times too fast)
const DAY = 86400, STEP = 0.25, PER = Math.ceil(STEP / DUCKS.maxStep - 1e-9), SIM = STEP / PER, WARM_FROM = 18, TOL_CM = 2, TOL_DEG = 2;

/** Which clip a bird shows (ducks.js update: resting behaviour, roost sleep, else its gait) and its play rate. A swimming
 *  bird strokes (#2943) unless it is greeting its mate: duckfigure.js holds a kissing bird's head still. */
function clipOf(b, a) {
  if (a.kind === 'dabble' && a.side < 0) return [DUCK_CLIPS.indexOf('upend'), mean(M.dur.dabble) / a.dur];
  if (a.kind === 'dabble' || a.kind === 'shake') return [DUCK_CLIPS.indexOf(a.kind), mean(M.dur[a.kind]) / a.dur];
  if (a.kind === 'preen') return [DUCK_CLIPS.indexOf(a.side < 0 ? 'preenLeft' : 'preen'), mean(M.dur.preen) / a.dur];
  if (b.sleeping) return [DUCK_CLIPS.indexOf('sleep'), 1];
  return [DUCK_CLIPS.indexOf(!b.moving ? 'idle' : !b.swimming ? 'waddle' : b.kissing ? 'swim' : 'stroke'), 1];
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

const KISS_SEED = 1846; // #2943: the bake's own seeded stream for DuckKiss's chance roll (the web's is Math.random)

/** A whole local day of the web's flock with no player near (no bread, no rush): DuckFlock.update with duckNight(hour),
 *  each bird's DuckActivity and the mates' DuckKiss greeting, as Ducks.update runs them. Starts at dusk the day before,
 *  so midnight finds the pairs on their dry-bank roosts as the end of the day does. Sampled every STEP s and reduced to
 *  the keys straight interpolation needs; a clip change is always a key, so each behaviour starts on its own key.
 *  #2943: the greeting runs as if someone sees the pair (the web's `seen` asks the local camera; the day is shared), its
 *  hearts burst at `hearts` (s, cm) on the female's row; the calls DuckFlock.update reports pass the flock's
 *  quackCooldown (Ducks.quack) and land on the calling bird's `calls` (s). */
export function duckDay(ground) {
  const habitat = bakeHabitat(ground);
  const flock = new DuckFlock(habitat);
  const acts = flock.brains.map((b) => new DuckActivity(b.seed * 31 + b.id + 2126));
  const birds = flock.brains.map(({ id, female, pair, mate }) => ({ id, female, pair, mate, s: [], calls: [], hearts: [] }));
  let now = (WARM_FROM - 24) * 3600, seed = KISS_SEED, quackCooldown = 0;
  const random = () => (seed = seed * 16807 % 2147483647) / 2147483647;
  const kiss = new DuckKiss({ config: DUCKS.kiss, bill: DUCK_MODEL.bill, habitat, seen: () => true, random, burst: (p) => {
    if (now >= 0 && now <= DAY) birds[flock.brains.indexOf(p.birds[0])].hearts.push({ t: roundCm(now), cm: webToUnrealRounded([p.point.x, p.point.y + DUCKS.kiss.heartLift, p.point.z]) });
  } });
  const tick = (hour) => {
    now = hour * 3600;
    quackCooldown = Math.max(0, quackCooldown - SIM);
    // Deep night with the whole flock asleep on its roosts: nothing moves or starts (DuckActivity waits while roosting).
    if (duckNight(hour) >= 1 && flock.brains.every((b) => b.sleeping)) return;
    flock.brains.forEach((b, i) => acts[i].update(SIM, b, { disturbed: false, asleep: false }));
    kiss.update(SIM, flock, null, false);
    for (const b of flock.update(SIM, null, (b) => !kiss.owns(b), duckNight(hour))) {
      if (quackCooldown > 0) continue;
      quackCooldown = DUCKS.quackCooldown;
      if (now >= 0 && now <= DAY) birds[flock.brains.indexOf(b)].calls.push(roundCm(now));
    }
  };
  for (let t = WARM_FROM * 3600; t < 24 * 3600; t += SIM) tick(t / 3600 - 24);
  for (let k = 0; k * STEP <= DAY; k++) {
    if (k) for (let i = 0; i < PER; i++) tick(((k - 1) * STEP + i * SIM) / 3600);
    flock.brains.forEach((b, i) => {
      if (!habitat.contains(b.x, b.z)) throw Error(`Duck ${b.id} left its river habitat at ${k * STEP} s`);
      const [clip, rate] = clipOf(b, acts[i]);
      birds[i].s.push({ t: k * STEP, cm: webToUnrealRounded([b.x, b.y, b.z]), yaw: webRotationYToUnrealYaw(b.yaw), clip, rate, water: !!b.swimming });
    });
  }
  const T = M.takeoff, K = DUCKS.kiss;
  return {
    version: 2, source: 'src/duckbrain.js DuckFlock; src/duckmotion.js DuckActivity; src/duckfigure.js; src/ducklife.js duckNight; src/ducks.js update, feed',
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
    // #2943: the greeting's hearts (src/duckkiss.js burst; src/pingping.js Hearts at DUCKS.kiss.heartScale, as the ponies'),
    // the calls (src/duckbrain.js quack clock, DUCK_LIFE.quiet at night) and the take-off's wing sound (sfx.duckWings)
    greet: { hearts: K.hearts, heartScale: K.heartScale, lifeSeconds: 1.6, staggerSeconds: 0.03,
      heartCm: roundCm(0.045 * K.heartScale * Math.tan(PLAYER.fov * Math.PI / 360) * 100) },
    wings: { ref: DUCK_LIFE.sound.ref, gain: DUCK_LIFE.sound.wingGain, ...DUCK_LIFE.sound.wing },
    // #3179: bread in the hand lures a bird off its day (src/duckbrain.js DuckBrain.update with food, duckLureNear)
    lure: lureRows(habitat),
    birds: birds.map(({ s, calls, hearts, ...bird }) => ({ ...bird, day: reduce(s), calls,
      hearts: hearts.map((h) => h.t), heartCm: hearts.map((h) => h.cm) })),
  };
}

const LURE_CELL = 0.5; // m: the habitat grid's spacing (its surface is interpolated between the points)
/** #3179: the lure's rules and the habitat as a grid in Unreal x/y (cm): each point's surface (duckHabitat.surface y, the
 *  water's level less the sink or the ground) and code (0 outside duckHabitat.contains, 1 its dry bank, 2 water), row by
 *  row along y, over the habitat's bounds (found on a 1 m scan) and one cell more. */
export function lureRows(habitat) {
  const [cx, cz] = DUCKS.habitat.at;
  let x0 = Infinity, x1 = -Infinity, z0 = Infinity, z1 = -Infinity;
  for (let x = cx - 150; x <= cx + 150; x += 1) for (let z = cz - 150; z <= cz + 150; z += 1) if (habitat.contains(x, z)) {
    x0 = Math.min(x0, x); x1 = Math.max(x1, x); z0 = Math.min(z0, z); z1 = Math.max(z1, z);
  }
  x0 -= 1 + LURE_CELL; z0 -= 1 + LURE_CELL; x1 += 1 + LURE_CELL; z1 += 1 + LURE_CELL;
  const nx = Math.ceil((x1 - x0) / LURE_CELL) + 1, ny = Math.ceil((z1 - z0) / LURE_CELL) + 1, z = [], code = [];
  for (let j = 0; j < ny; j++) for (let i = 0; i < nx; i++) {
    const x = x0 + i * LURE_CELL, w = z0 + j * LURE_CELL, s = habitat.surface(x, w);
    z.push(roundCm(s.y * 100));
    code.push(!habitat.contains(x, w) ? 0 : s.water ? 2 : 1);
  }
  return {
    source: 'src/duckbrain.js DuckBrain.update (food), bankStep; src/ducklife.js duckLureNear; src/duckbrain.js heldBread; src/duckhabitat.js surface, contains',
    reachCm: DUCKS.lureReach * 100, heightCm: DUCKS.maxFeedHeight * 100, stopCm: DUCKS.stopReach * 100,
    swimCmPerSec: DUCKS.swimSpeed * 100, walkCmPerSec: DUCKS.speed * 100,
    // DUCKS.bankTurns in Unreal yaw degrees (a web turn of +a is an Unreal turn of -a), the straight step first
    turns: [0, ...DUCKS.bankTurns.map((t) => roundCm(-t * 180 / Math.PI))],
    turnDegrees: 180, // *guess*: back on its baked place, the bird turns to the baked heading at this rate (Unreal only)
    grid: { x0Cm: roundCm(x0 * 100), y0Cm: roundCm(z0 * 100), cellCm: LURE_CELL * 100, nx, ny, z, code },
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
/** Keep a sample where the clip, rate or water (#2943) changes or straight interpolation from the last key misses it (TOL_CM, TOL_DEG). */
function reduce(s) {
  const keep = [0];
  let a = 0;
  const fits = (a, j) => {
    const A = s[a], J = s[j];
    if (J.clip !== A.clip || J.rate !== A.rate || J.water !== A.water) return false; // (every earlier sample of the run already matched)
    for (let i = a + 1; i < j; i++) {
      const k = (s[i].t - A.t) / (J.t - A.t), I = s[i];
      for (let c = 0; c < 3; c++) if (Math.abs(A.cm[c] + (J.cm[c] - A.cm[c]) * k - I.cm[c]) > TOL_CM) return false;
      if (Math.abs(wrapDeg(A.yaw + wrapDeg(J.yaw - A.yaw) * k - I.yaw)) > TOL_DEG) return false;
    }
    return true;
  };
  const same = (p, q) => p.clip === q.clip && p.rate === q.rate && p.water === q.water && p.yaw === q.yaw && p.cm.every((v, c) => v === q.cm[c]);
  let still = true; // (every sample since the key is the key's own: a long roost needs no check)
  for (let j = 1; j < s.length; j++) {
    still = still && same(s[a], s[j - 1]);
    if (still && same(s[a], s[j])) continue;
    if (!fits(a, j)) { a = j - 1 > a ? j - 1 : j; keep.push(a); still = true; }
  }
  if (keep.at(-1) !== s.length - 1) keep.push(s.length - 1);
  const ks = keep.map((i) => s[i]);
  return { times: ks.map((k) => k.t), cm: ks.map((k) => k.cm), yaw: ks.map((k) => roundCm(wrapDeg(k.yaw))),
    clip: ks.map((k) => k.clip), rate: ks.map((k) => Math.round(k.rate * 1e4) / 1e4),
    water: ks.map((k) => (k.water ? 1 : 0)) }; // #2943: on water (sfx.duckWings' splash)
}
