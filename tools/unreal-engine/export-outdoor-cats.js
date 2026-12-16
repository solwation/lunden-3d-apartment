// The web's other outdoor cats (#2654, part of #2344): each cat's production model with the clips of its everyday
// activities, and a day of its own schedule baked from the web's brain (src/outdoorcatbrain.js schedulePose, the same pure
// function of the wall clock every web client runs). Kanel keeps its own courtyard patrol (export-courtyard-cat.js).
import { OutdoorCatBrain } from '../../src/outdoorcatbrain.js';
import { OutdoorCats } from '../../src/outdoorcats.js';
import { OUTDOOR_CATS, SEASON } from '../../src/config.js';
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

/** A cat's day sampled every STEP s with schedulePose(near) and reduced to the keys linear interpolation needs. */
export function bakeDay(spec, id, { ground, walkable, free, trees }, day) {
  let now = day.start;
  const env = { now: () => now, hour: () => (now - day.start) / 3600, month: () => day.month, ground, prey: null, perched: null, free, trees,
    clear: (ax, az, bx, bz) => OutdoorCats.prototype.clearWay.call({ ground, walkable }, ax, az, bx, bz) };
  const brain = new OutdoorCatBrain(spec, id, env);
  const samples = [];
  for (let k = 0; k * STEP <= DAY; k++) {
    now = day.start + k * STEP;
    const p = brain.schedulePose(true);
    const g = ground(p.x, p.z);
    const y = (Number.isFinite(g) ? g : 0) + (p.h ?? 0);
    samples.push({ t: k * STEP, cm: webToUnrealRounded([p.x, y, p.z]), yaw: webRotationYToUnrealYaw(p.yaw ?? 0) - 90,
      roll: ((p.pitch ?? 0) * 180) / Math.PI, clip: clipOf(p.walking, p.activity) });
  }
  return reduce(samples);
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
    const days = Object.fromEntries(Object.entries(BAKE_DAYS).map(([k, d]) => [k, bakeDay(spec, id, env, d)]));
    cats.push({ name: spec.name, zone, breed: spec.breed, coat: spec.coat, area: spec.zone, kind: spec.kind, explores: !!spec.explore,
      clips, days, fur: rig.fur });
  });
  return { models, rows: {
    version: 1, source: 'src/config.js OUTDOOR_CATS.cats; src/outdoorcatbrain.js schedulePose; src/outdoorcats.js animate; src/cat.js createCatPuppet',
    clipNames: CAT_CLIPS.map((c) => c.name), stepSeconds: STEP, toleranceCm: TOL_CM, daySeconds: DAY,
    summerMonths: [...B.butterflyMonths], snowMonths: [...SEASON.snowMonths], dryWeatherMax: C.rain, drawDistanceCm: C.drawDist * 100,
    bakeDays: Object.fromEntries(Object.entries(BAKE_DAYS).map(([k, d]) => [k, { start: new Date(d.start * 1000).toISOString(), month: d.month }])),
    cats,
  } };
}
