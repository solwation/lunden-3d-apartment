// #3043: sliding down steep ground in the Höje å valley (#1281, src/farwalk.js slideAt, src/player.js Player.slideStep) for
// the Unreal port (python/slope_slide.py, tests/test_slope_slide.py). From the real web code:
//   * WALK.maxSlope (the gradient the walker cannot climb), slideOut (the hysteresis), slideSpeed and slideAccel;
//   * slopeAt's sampling (a central difference 0.3 m round) and slideStep's rule (the uphill part of the step is dropped, the
//     slide eases up to slideSpeed down the fall line and runs out at twice the acceleration off the slope);
//   * where it applies: south of z 60 m, or in the upstream river zone (riverbridge.js upstreamRiverZone), written as the
//     zone's northern edge per metre of x (the zone is one band per column, checked here), on the ground (feet within
//     0.25 m of it), not on a deck.
// Unreal samples the drawn ground (the site collision: the web's terrain mesh) where the web samples groundY; `probes` are
// spots over the slide zone for the Unreal test to measure how often the two decide alike. `walkableDeg` is over the
// steepest slide ground, so Unreal's walking (CharacterMovement's walkable floor angle) carries the player on every slope the web
// slides on instead of dropping into a fall.
// Fixtures: candidate spots in three bands (steep, between the two limits, gentle) and the web's slide from each with no
// input, every 0.05 s.
// The web bodies it transcribes are hashed: a change fails --check until the port is looked at again.
//   node tools/unreal-engine/slope-contract.mjs [--check]
import fs from 'node:fs';
import { createHash } from 'node:crypto';
import { SITE, WALK, PLAYER } from '../../src/config.js';
import { slideAt, slopeAt, inWater } from '../../src/farwalk.js';
import { upstreamRiverZone, deckAt, waterYAt } from '../../src/riverbridge.js';
import { parkDeckAt } from '../../src/riverpark.js';
import { groundY } from '../../src/surroundings.js';
import { webToUnrealRounded } from './coordinates.mjs';

const read = (path) => fs.readFileSync(new URL(`../../${path}`, import.meta.url), 'utf8').replaceAll('\r\n', '\n');
const hash = (text) => createHash('sha256').update(text).digest('hex');
const body = (text, start, end) => { const i = text.indexOf(start); if (i < 0) throw new Error(`no ${start}`); return text.slice(i, text.indexOf(end, i) + end.length); };
const farwalk = read('src/farwalk.js'), player = read('src/player.js'), config = read('src/config.js'), river = read('src/riverbridge.js');
const TRANSCRIBED = {
  slopeAt: hash(body(farwalk, 'export function slopeAt', '\n}\n')),
  slideAt: hash(body(farwalk, 'export function slideAt', '\n}\n')),
  slideStep: hash(body(player, '  slideStep(dt, mx, mz) {', '\n  }\n')),
  slideCall: hash(body(player, 'this.slideStep(dt, mx, mz);', '\n')),
  noClimb: hash(body(player, 'if (this.sliding && surfaceY(', '\n')),
  follow: hash(body(player, 'if ((this.sliding || this.slideV > 0) && !this.flying', '\n')),
  WALK: hash(body(config, 'export const WALK = {', '\n  waterDepth')),
  upstreamRiverZone: hash(body(river, 'export function upstreamRiverZone', '\n')),
};
const SOURCES = ['tools/unreal-engine/slope-contract.mjs'];
const r4 = (v) => Math.round(v * 1e4) / 1e4;
const SPLIT = 60, FEET = 0.25, H = 0.3, DT = 0.05;

// the upstream zone's northern edge per metre of x (from SITE.river.upstream.open's x to WALK.x1): the smallest z of the
// zone in that column north of SPLIT, sampled every 0.05 m; the zone is one band reaching SPLIT in every column
const U = SITE.river.upstream, open = U.open[0], columns = [];
for (let x = Math.ceil(open); x <= WALK.x1; x++) {
  let first = null;
  for (let z = WALK.z0; z < SPLIT; z = r4(z + 0.05)) {
    const inside = upstreamRiverZone(x, z);
    if (inside && first === null) first = z;
    if (first !== null && !inside) throw new Error(`the upstream zone is not one band at x ${x}`);
  }
  columns.push(first === null ? SPLIT : r4(first));
}
const inZone = (x, z) => z > SPLIT || upstreamRiverZone(x, z);

// the slide zone every 0.5 m: the steepest slide ground, and every 97th spot steeper than 0.4 as a probe for the Unreal test
// (it traces its own ground there and counts how often it decides as the web does)
let steepest = 0, seen = 0;
const probes = [];
for (let x = WALK.x0; x <= WALK.x1; x += 0.5) for (let z = WALK.z0; z <= WALK.z1; z += 0.5) {
  if (!inZone(x, z) || deckAt(x, z) !== null || parkDeckAt(x, z) !== null) continue;
  const y = groundY(x, z), q = slopeAt(x, z, y);
  if (q.s > WALK.maxSlope) steepest = Math.max(steepest, Math.atan(q.s) * 180 / Math.PI);
  if (q.s > 0.4 && seen++ % 97 === 0) probes.push({ unreal: webToUnrealRounded([x, y, z]), slope: r4(q.s), slides: q.s > WALK.maxSlope });
}

/** Player.slideStep with no input (mx = mz = 0) on the web's ground, every DT s: the feet follow the ground (#1281). Ends
 * 0.2 s after the slide has come to rest, or at `seconds`. */
function slide(x, z, seconds) {
  const p = { x, z, y: groundY(x, z) }, out = [];
  let v = 0, sliding = false, dir = null, still = 0;
  for (let t = 0; t <= seconds + 1e-9 && still < 4; t = r4(t + DT)) {
    out.push({ t, at: [r4(p.x), r4(p.y), r4(p.z)], unreal: webToUnrealRounded([p.x, p.y, p.z]), v: r4(v), sliding });
    const sl = inZone(p.x, p.z) ? slideAt(p.x, p.z, p.y, sliding) : null;
    sliding = !!sl;
    let dx = 0, dz = 0;
    if (!sl) { if (v > 0 && dir) { v = Math.max(0, v - WALK.slideAccel * 2 * DT); dx = dir.dx * v * DT; dz = dir.dz * v * DT; } else v = 0; }
    else { dir = sl; v = Math.min(WALK.slideSpeed, v + WALK.slideAccel * DT); dx = sl.dx * v * DT; dz = sl.dz * v * DT; }
    still = !sliding && v === 0 && t > 0 ? still + 1 : 0;
    p.x += dx; p.z += dz; p.y = groundY(p.x, p.z);
  }
  return out;
}

// the fixtures: for each band of gradient, up to COUNT spots (scanning the valley south of the block every 2 m) whose slide
// stays dry, off decks and in the zone, comes to rest within 4 s and runs `travel` m or more (none for the gentle band).
// The Unreal test runs the first whose drawn ground is the web's along the whole path (the drawn terrain departs from
// groundY in places, by up to some decimetres).
const COUNT = 40;
function find(name, lo, hi, travel) {
  const list = [];
  for (let z = 100; z <= 440 && list.length < COUNT; z += 1) for (let x = -280; x <= 318 && list.length < COUNT; x += 1) {
    if (!inZone(x, z) || deckAt(x, z) !== null || parkDeckAt(x, z) !== null) continue;
    const y = groundY(x, z), web = slopeAt(x, z, y);
    if (web.s < lo || web.s > hi) continue;
    const run = slide(x, z, 4), last = run.at(-1);
    const dry = run.every((s) => !inWater(s.at[0], s.at[2], s.at[1]) && s.at[1] > waterYAt(s.at[0], s.at[2]) + 0.5
      && deckAt(s.at[0], s.at[2]) === null && parkDeckAt(s.at[0], s.at[2]) === null);
    const moved = Math.hypot(last.at[0] - x, last.at[2] - z);
    if (!dry || last.v > 0 || (travel > 0 ? moved < travel : moved > 0)) continue;
    list.push({ start: [x, r4(y), z], startUnreal: webToUnrealRounded([x, y, z]), webSlope: r4(web.s),
      downhill: [r4(-web.gx / web.s), r4(-web.gz / web.s)], degrees: r4(Math.atan(web.s) * 180 / Math.PI),
      travel: r4(moved), stopsAt: run.find((s, i) => i > 0 && s.v === 0 && !s.sliding)?.t ?? null, samples: travel > 0 ? run : run.slice(0, 1) });
  }
  if (!list.length) throw new Error(`no ${name} fixture`);
  return { name, candidates: list };
}
const fixtures = [find('steep', 1.02, 1.5, 1.2), find('between', 0.76, 0.95, 1.0), find('gentle', 0.45, 0.62, 0)];

const contract = {
  issue: 3043,
  sources: Object.fromEntries(SOURCES.map((p) => [p, hash(read(p))])),
  transcribed: TRANSCRIBED,
  walk: { maxSlope: WALK.maxSlope, slideOut: WALK.slideOut, slideSpeed: WALK.slideSpeed, slideAccel: WALK.slideAccel },
  // Unreal cm (coordinates.mjs: X = x, Y = z, Z = y)
  unreal: { slideSpeedCm: WALK.slideSpeed * 100, slideAccelCm: WALK.slideAccel * 100, sampleCm: H * 100, feetCm: FEET * 100,
    splitY: SPLIT * 100, openX: Math.ceil(open) * 100, columnCm: 100, zoneEdgeY: columns.map((z) => r4(z * 100)),
    walkableDeg: Math.ceil(steepest) + 2 },
  player: { radius: PLAYER.radius, stepUp: PLAYER.stepUp },
  steepestDeg: r4(steepest),
  probes,
  fixtures,
};
const json = JSON.stringify(contract, null, 1) + '\n';
const file = new URL('./slope-contract.json', import.meta.url);
if (process.argv.includes('--check')) {
  if (!fs.existsSync(file) || fs.readFileSync(file, 'utf8').replaceAll('\r\n', '\n') !== json) { console.error('slope-contract.json is stale: node tools/unreal-engine/slope-contract.mjs'); process.exit(1); }
  console.log('slope-contract.json is current');
} else {
  fs.writeFileSync(file, json);
  console.log(`wrote slope-contract.json: steepest ${r4(steepest)}°, walkable ${contract.unreal.walkableDeg}°, ${probes.length} probes; `
    + fixtures.map((f) => `${f.name} ${f.candidates.length} spots`).join('; '));
}
