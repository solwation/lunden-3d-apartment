// #2945: loops of the web's small-bird and corvid flocks for Unreal, without three.js (export-small-birds.js adds the models and
// the site's perches; node tools/unreal-engine/small-birds-day-test.mjs runs it on a small synthetic site).
// Each flock is the web's own SmallFlock / CorvidFlock (src/birdflock.js, src/corvids.js) on the perch groups collectPerches finds,
// stepped with nobody near. A loop starts with the flock sitting on its first group (the constructor's start) and ends when, after at
// least LOOP.minSeconds, a calm departure is steered back to that group with every bird on its own first spot and the flock has
// landed there: the loop's last pose is its first (each bird's yaw aside, which a sitting bird turns at once on the web too). Unreal
// plays it at BP_LundenSky.Hour x 3600 mod its length, so every Windows player sees the same flock at the same place; a player who
// walks up to a sitting flock flushes it locally (the loop jumps to its next departure, small_birds.py).
import { collectPerches, SmallFlock } from '../../src/birdflock.js';
import { CorvidFlock, CORVID_KINDS, corvidCount, corvidLife } from '../../src/corvids.js';
import { BIRD_LIFE as L, CORVIDS as CV, GULL_SURFACE as S } from '../../src/config.js';
import { roundCm, webToUnrealRounded } from './coordinates.mjs';

export const BIRD_MONTH = 7; // the corvids' numbers are July's (the squirrels' baked day, #2663)
const SIM = 1 / 30, STEP = 0.1, TOL_CM = 2, TOL_DEG = 4, TOL_FOLD = 0.1;
export const LOOP = { minSeconds: 600, maxSeconds: 3600 };
const FLY = 0, SIT = 2; // (birdflock.js modes)

/** The bird's orientation as an Unreal rotator [pitch, yaw, roll] (degrees) for a static mesh imported with the web's model axes
 *  (model +z, the bill, along local +Y; up +Z): the gull shader's pose (yaw about up, then `tip` by pitch and `roll` by bank in the
 *  bird's own frame, birds.js vert), as world vectors mapped to Unreal and turned into FRotator's angles (FMatrix::Rotator). */
export function birdRotator(yaw, pitch, bank) {
  const f = [Math.sin(yaw), 0, Math.cos(yaw)], r = [-f[2], 0, f[0]], up = [0, 1, 0];
  const tip = ([x, y, z], a) => [x, y * Math.cos(a) - z * Math.sin(a), y * Math.sin(a) + z * Math.cos(a)];
  const roll = ([x, y, z], a) => [x * Math.cos(a) - y * Math.sin(a), x * Math.sin(a) + y * Math.cos(a), z];
  const world = (l) => [0, 1, 2].map((i) => r[i] * l[0] + up[i] * l[1] + f[i] * l[2]);
  const ue = ([x, y, z]) => [x, z, y];
  const N = ue(world(roll(tip([0, 0, 1], pitch), bank))), U = ue(world(roll(tip([0, 1, 0], pitch), bank)));
  const X = [N[1] * U[2] - N[2] * U[1], N[2] * U[0] - N[0] * U[2], N[0] * U[1] - N[1] * U[0]];
  const P = Math.atan2(X[2], Math.hypot(X[0], X[1])), Y = Math.atan2(X[1], X[0]);
  const Y0 = [-Math.sin(Y), Math.cos(Y), 0], dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
  const R = Math.atan2(dot(U, Y0), dot(N, Y0));
  const deg = (a) => roundCm((a * 180) / Math.PI);
  return [deg(P), deg(Y), deg(R)];
}

const angle = (a, b) => Math.abs(((a - b + 540) % 360) - 180);
/** Straight interpolation's keys: a sample is dropped while the line from the last kept key to the next sample stays within the
 *  tolerances at it (place, each rotator angle, fold) and flap and sitting do not change. */
function reduce(s) {
  const keep = [0];
  for (let i = 1; i < s.length - 1; i++) {
    const a = s[keep[keep.length - 1]], b = s[i], c = s[i + 1];
    if (b.flap !== a.flap || b.sit !== a.sit || c.flap !== b.flap || c.sit !== b.sit) { keep.push(i); continue; }
    const k = (b.t - a.t) / (c.t - a.t), lerp = (p, q) => p + (q - p) * k;
    const off = Math.hypot(...[0, 1, 2].map((j) => lerp(a.cm[j], c.cm[j]) - b.cm[j]));
    const turn = Math.max(...[0, 1, 2].map((j) => angle(a.rot[j] + ((((c.rot[j] - a.rot[j] + 540) % 360) - 180) * k), b.rot[j])));
    if (off > TOL_CM || turn > TOL_DEG || Math.abs(lerp(a.fold, c.fold) - b.fold) > TOL_FOLD) keep.push(i);
  }
  keep.push(s.length - 1);
  const rows = keep.map((i) => s[i]);
  return { times: rows.map((r) => r.t), cm: rows.map((r) => r.cm), rot: rows.map((r) => r.rot), flap: rows.map((r) => r.flap),
    fold: rows.map((r) => roundCm(r.fold)), sit: rows.map((r) => r.sit) };
}

/** One flock's loop (see the header). `make(groups)` builds the web's flock. Returns null when the flock never comes back. */
export function flockLoop(flock, { standY, spec }) {
  const g0 = flock.group, home = flock.birds.map((b) => b.spot), samples = flock.birds.map(() => []);
  const stays = []; // each stay at a group: from the departure towards it to the next departure
  let stay = { from: 0, settled: 0, kind: g0.kind, group: g0 }, closing = false, done = null;
  const depart = flock.depart.bind(flock);
  flock.depart = (away = null) => {
    const leaving = flock.time;
    depart(away);
    if (!closing && flock.time >= LOOP.minSeconds && stay.group !== g0) { // steer this departure home, each bird to its first spot
      closing = true;
      flock.group = g0;
      flock.birds.forEach((b, i) => {
        b.spot = home[i];
        const top = flock.topAt ? flock.topAt((b.x + b.spot.x) / 2, (b.z + b.spot.z) / 2) : -Infinity;
        b.cruise = Math.max(b.y, b.spot.y, Number.isFinite(top) ? top : -Infinity) + flock.C.lift + 0.5;
      });
      // a landed bird keeps still on its spot until the last one is down (no hop, walk or peck carries it off before the seam)
      flock.sit = (b) => { b.flap = 0; b.fold = 1; b.bank = 0; b.pitch = 0; };
    }
    stays.push({ ...stay, until: leaving });
    stay = { from: leaving, settled: null, kind: flock.group.kind, group: flock.group };
  };
  const sample = (t) => flock.birds.forEach((b, i) => samples[i].push({
    t: Math.round(t * 10) / 10, cm: webToUnrealRounded([b.x, b.y + standY, b.z]), rot: birdRotator(b.yaw, b.pitch, b.bank),
    flap: b.flap ? 1 : 0, fold: b.fold, sit: b.mode === SIT && !b.from ? 1 : 0,
  }));
  sample(0);
  const per = Math.round(STEP / SIM);
  for (let k = 1; k * STEP <= LOOP.maxSeconds; k++) {
    for (let i = 0; i < per; i++) {
      flock.step(SIM, []);
      if (stay.settled === null && flock.settled) stay.settled = flock.time;
    }
    flock.time = k * STEP; // (no float drift)
    sample(k * STEP);
    if (closing && flock.settled && flock.group === g0 && flock.birds.every((b, i) => b.mode === SIT && b.spot === home[i] && Math.hypot(b.x - home[i].x, b.y - home[i].y, b.z - home[i].z) < 1e-6)) { done = Math.round(k * STEP * 10) / 10; break; }
  }
  if (done === null) return null;
  stays.push({ ...stay, until: done }); // (the last stay continues into the loop's first one)
  const flush = (kind) => ({ cm: spec.flush[kind] * 100, upCm: (spec.flushUp + (kind === 'tree' ? 3 : 0)) * 100 });
  return {
    length: done,
    // flush windows: the flock sits on its group from `settled` until `until` (its next departure); a threat within the spots'
    // reach then sends it off (the loop jumps to `until`)
    stays: stays.filter((s) => s.settled !== null && Math.round(s.settled * 10) < Math.round(s.until * 10)).map((s) => {
      const spots = s.group.spots, c = [0, 1, 2].map((j) => spots.reduce((a, p) => a + [p.x, p.y, p.z][j], 0) / spots.length);
      const spread = Math.max(...spots.map((p) => Math.hypot(p.x - c[0], p.z - c[2])));
      return { settled: Math.round(s.settled * 10) / 10, until: Math.round(s.until * 10) / 10, kind: s.kind,
        cm: webToUnrealRounded([c[0], c[1] + standY, c[2]]), reachCm: roundCm(spread * 100 + flush(s.kind).cm), upCm: flush(s.kind).upCm };
    }),
    birds: samples.map((s) => reduce(s)),
  };
}

/** Every flock the web makes on `sources` (main.js birdSources) in BIRD_MONTH: per home area of BIRD_LIFE.flocks the small birds
 *  (SmallFlock, seed f.seed) and each corvid species there (CorvidFlock, seed f.seed + its own), as Birds.setupLife builds them. */
export function birdFlocks(src) {
  const out = [], R = src.roofs; // (Birds.setupLife's roof view)
  const roofs = R && { surfaces: R.surfaces, topAt: (x, z) => R.topAt(x, z), above: (x, z, y) => R.above(x, z, y), on: R.on ?? R.constructor.on, height: R.height ?? R.constructor.height };
  for (const f of L.flocks) {
    const groups = collectPerches({ home: f, crowns: src.crowns ?? [], roofs, rails: src.rails ?? [], patches: src.patches?.(f) ?? [],
      groundY: src.groundY, groundOk: src.groundOk, clear: src.clear, C: L });
    if (groups.length < 2) continue;
    const home = { name: f.name, cm: webToUnrealRounded([f.x, 0, f.z]), rCm: f.r * 100, wakeCm: L.wake * 100 };
    if (f.n) out.push({ ...home, kind: 'sparrow', node: birdNode('sparrow'), flock: new SmallFlock({ groups, n: f.n, seed: f.seed, C: L, topAt: src.topAt }),
      spec: L, size: L.size, standY: L.standY, flapHz: L.flapHz, show: 'fair', groups: groups.length });
    for (const kind of CORVID_KINDS) {
      const n = corvidCount(kind, f.name, BIRD_MONTH);
      if (!n) continue;
      const spec = CV.species[kind];
      out.push({ ...home, kind, node: birdNode(kind), flock: new CorvidFlock({ kind, groups, n, seed: f.seed + spec.seed, topAt: src.topAt }),
        spec: corvidLife(kind), size: spec.size, standY: spec.standY, flapHz: spec.flapHz, show: 'day', groups: groups.length });
    }
  }
  return out;
}

export const birdNode = (kind) => `small-bird-${kind}`;

/** The rows of measurements.json site.smallBirds (without the models). */
export function birdLoops(src) {
  const flocks = birdFlocks(src).map((f) => {
    const loop = flockLoop(f.flock, f);
    if (!loop) throw Error(`The ${f.kind} flock of ${f.name} never came back to its first group within ${LOOP.maxSeconds} s`);
    return { name: f.name, kind: f.kind, node: f.node, homeCm: f.cm, reachCm: f.rCm + f.wakeCm, sizeCm: roundCm(f.size * 100), flapHz: f.flapHz,
      show: f.show, groups: f.groups, ...loop };
  });
  return {
    version: 1, month: BIRD_MONTH, stepSeconds: STEP, toleranceCm: TOL_CM, toleranceDeg: TOL_DEG,
    source: 'src/birdflock.js collectPerches, SmallFlock; src/corvids.js CorvidFlock, corvidCount; src/birds.js Birds.setupLife, ' +
      'updateSmall, updateCorvids, vert; src/main.js birdSources; src/config.js BIRD_LIFE, CORVIDS, BIRDS, GULL_SURFACE',
    // the gull shader's wing (birds.js vert): flap angle, the wing root, far enlargement (scale x mix(1, farScale, enlarge) from
    // scaleFrom to scaleTo m); when the flocks show (BIRDS.day daylight; the small birds also only below BIRDS.rain and without snow)
    wing: { flapAngle: S.flapAngle, root: S.wingRoot, farScale: S.farScale, scaleFromCm: S.scaleFrom * 100, scaleToCm: S.scaleTo * 100,
      enlarge: L.farEnlarge },
    flocks,
  };
}
