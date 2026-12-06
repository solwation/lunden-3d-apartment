// #2611: the shared wet-ground fixture and the web's own answers for it.
//   node tools/unreal-engine/tests/wet-ground-fixture.mjs [--write]
// `steps`: one deterministic timeline through src/wetground.js wetStep (the film `wet` and the puddles `pool`, integrated on the
// game clock): a downpour that soaks the ground and fills the puddles, light rain, drying at night, in the sun and in warmth,
// a short shower on half-dried ground, then seeded random weather; each row is one step of `dh` game hours with the web's
// state after it. With --write it writes tools/unreal-engine/tests/fixtures/wet-2611.json and tools/unreal-engine/wet-params.json
// (the numbers BP_LundenSky's StepWet and the LundenWet material steps read: src/config.js WET_GROUND, WET_SURFACE, daycycle.js
// skyGradientPalette, and #2799's RAIN_RIPPLES). `ripple`: #2799's steps through rippleStep (the rain that rings the puddles,
// eased over RAIN_RIPPLES.fade real seconds: rain in, rain out, hail, snow, nothing to ring, no time).
// tests/wet_ground_check.py runs the sky's StepWet and StepRipple over the same steps. Without --write it checks that the files are current.
import { readFileSync, writeFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import path from 'node:path';

globalThis.localStorage = undefined;
const { wetStep, rippleStep } = await import('../../../src/wetground.js');
const { WET_GROUND, WET_SURFACE, RAIN_RIPPLES } = await import('../../../src/config.js');
const { skyGradientPalette } = await import('../../../src/daycycle.js');

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../../..');
const r6 = (x) => Math.round(x * 1e6) / 1e6;

// phases: [hours, dh, weather]
const night = { daylight: 0, overcast: 0.8, temp: 6 }, sun = { daylight: 1, overcast: 0.1, temp: 18 };
const phases = [
  [0.5, 0.05, { falling: 1, daylight: 0.4, overcast: 1, temp: 12 }], // downpour: soaked at 0.25 h, then the puddles fill
  [1, 0.1, { falling: 0.4, daylight: 0.4, overcast: 1, temp: 12 }], // light rain keeps filling them
  [3, 0.25, { falling: 0, ...night }], // drying at night: film down to the damp ring round the puddles
  [4, 0.25, { falling: 0, ...sun }], // sun and warmth dry three times faster
  [0.2, 0.05, { falling: 0.6, daylight: 0.6, overcast: 1, temp: 14 }], // a short shower on dry ground (no puddles yet)
  [2, 0.2, { falling: 0, daylight: 0.6, overcast: 0.5, temp: 2 }], // a cold grey afternoon
  [0.01, 0.01, { falling: 0, ...sun }], [0.02, 0.02, { falling: 0, ...sun }], // tiny steps
];
const steps = [];
let s = { wet: 0, pool: 0 };
const push = (dh, w) => { s = wetStep(s, w, dh, WET_GROUND); steps.push({ dh: r6(dh), ...w, wet: r6(s.wet), pool: r6(s.pool) }); };
for (const [hours, dh, w] of phases) for (let t = 0; t < hours - 1e-9; t += dh) push(Math.min(dh, hours - t), w);
let seed = 2611;
const rnd = () => ((seed = (seed * 1103515245 + 12345) % 2147483648) / 2147483648);
for (let i = 0; i < 160; i++) {
  push(r6(0.02 + 0.4 * rnd()), { falling: rnd() < 0.6 ? 0 : r6(rnd()), daylight: r6(rnd()), overcast: r6(rnd()), temp: r6(-5 + 30 * rnd()) });
}

// the time course in one line: soaked by a downpour, then how long the film and the puddles take to go in the sun and at night
function dryTime(w) {
  let x = { wet: 1, pool: 1 }, t = 0;
  while (x.wet > 0 && t < 48) { x = wetStep(x, { falling: 0, ...w }, 0.01, WET_GROUND); t += 0.01; }
  return r6(t);
}
const course = { sunHours: dryTime(sun), nightHours: dryTime(night) };

// #2799: rippleStep(cur, rain, kind, on, dt), each step from the previous answer: a shower starts, holds, eases out to exactly 0,
// light rain, hail and snow (no rings), the ground stops counting (on = false: 0 at once), dt = 0 (no change), seeded random steps
const ripple = [];
let z = 0;
const rip = (rain, kind, on, dt) => { z = rippleStep(z, rain, kind, on, dt, RAIN_RIPPLES); ripple.push({ rain, kind, on, dt, ripple: r6(z) }); };
for (let i = 0; i < 20; i++) rip(1, 'rain', true, 0.25);
for (let i = 0; i < 80; i++) rip(0, null, true, 0.25); // (snaps to exactly 0)
for (let i = 0; i < 10; i++) rip(0.4, 'rain', true, 1 / 60);
rip(0.4, 'rain', true, 0);
for (let i = 0; i < 6; i++) rip(1, 'hail', true, 0.5);
for (let i = 0; i < 6; i++) rip(0.8, 'rain', true, 0.5);
for (let i = 0; i < 3; i++) rip(1, 'snow', true, 0.5);
for (let i = 0; i < 3; i++) rip(0.8, 'rain', true, 0.5);
rip(0.8, 'rain', false, 0.5);
let seed2 = 2799;
const rnd2 = () => ((seed2 = (seed2 * 1103515245 + 12345) % 2147483648) / 2147483648);
for (let i = 0; i < 60; i++) {
  const k = rnd2();
  rip(r6(rnd2()), k < 0.6 ? 'rain' : k < 0.8 ? 'hail' : null, rnd2() > 0.1, r6(rnd2() < 0.1 ? 0 : 0.5 * rnd2()));
}

const params = { source: 'src/config.js WET_GROUND and WET_SURFACE (#2099, #2175, #2611); written by tools/unreal-engine/tests/wet-ground-fixture.mjs',
  wetUp: WET_GROUND.wetUp, poolUp: WET_GROUND.poolUp, dry: WET_GROUND.dry, poolDry: WET_GROUND.poolDry, sun: WET_GROUND.sun,
  warm: WET_GROUND.warm, sky: WET_GROUND.sky, kinds: WET_GROUND.kinds, puddle: WET_GROUND.puddle,
  surface: { brick: WET_SURFACE.kinds.brick, render: WET_SURFACE.kinds.render, roof: WET_SURFACE.kinds.roof }, streak: WET_SURFACE.streak,
  palette: skyGradientPalette(), // (the sky the film and the puddles reflect: daycycle.js uHorizon / uZenith, bindWetSky)
  ripples: RAIN_RIPPLES }; // #2799: the rain rings and splashes (#2119)
const fixture = { source: 'src/wetground.js wetStep (#2099, #2611) and rippleStep (#2119, #2799)', course, steps, ripple };
const files = { [path.join(root, 'tools/unreal-engine/tests/fixtures/wet-2611.json')]: JSON.stringify(fixture, null, 1) + '\n',
  [path.join(root, 'tools/unreal-engine/wet-params.json')]: JSON.stringify(params, null, 1) + '\n' };
const pooled = steps.filter((x) => x.pool > 0).length, damp = steps.filter((x) => x.wet > 0 && x.wet < 1).length;
if (process.argv.includes('--write')) {
  for (const [file, text] of Object.entries(files)) writeFileSync(file, text);
  console.log(`wrote wet-2611.json and wet-params.json (${steps.length} steps, ${pooled} with puddles, ${damp} damp; dry in ${course.sunHours} h sun / ${course.nightHours} h night)`);
} else {
  const stale = Object.entries(files).filter(([file, text]) => { try { return readFileSync(file, 'utf8') !== text; } catch { return true; } });
  if (stale.length) { console.error(`stale: ${stale.map(([f]) => path.relative(root, f)).join(', ')} (run with --write)`); process.exit(1); }
  console.log(`WET_GROUND_FIXTURE_OK steps=${steps.length} pooled=${pooled} damp=${damp} sun=${course.sunHours}h night=${course.nightHours}h ripple=${ripple.length}`);
}
