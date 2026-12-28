// #2611: the shared wet-ground fixture and the web's own answers for it.
//   node tools/unreal-engine/tests/wet-ground-fixture.mjs [--write]
// `steps`: one deterministic timeline through src/wetground.js wetStep (the film `wet` and the puddles `pool`, integrated on the
// game clock): a downpour that soaks the ground and fills the puddles, light rain, drying at night, in the sun and in warmth,
// a short shower on half-dried ground, then seeded random weather; each row is one step of `dh` game hours with the web's
// state after it. With --write it writes tools/unreal-engine/tests/fixtures/wet-2611.json and tools/unreal-engine/wet-params.json
// (the numbers BP_LundenSky's StepWet and the LundenWet material steps read: src/config.js WET_GROUND, WET_SURFACE, daycycle.js
// skyGradientPalette, and #2799's RAIN_RIPPLES). `ripple`: #2799's steps through rippleStep (the rain that rings the puddles,
// eased over RAIN_RIPPLES.fade real seconds: rain in, rain out, hail, snow, nothing to ring, no time).
// `jump`: #2800's catch-up after a clock jump through the web's own GroundWetness.update on the shared real-weather month
// (unreal/Launcher.Tests/Fixtures/weather-2608, src/realweather.js RealWeather.at via Weather.fallAt): the first update, a jump
// of more than WET_GROUND.jump h or one backwards integrates the last spinUp hours of that history, a shorter one is one
// wetStep with the weather now. 3 h of rain on 14 January 2026, then jumps of 2, 3, 6, 12 and 20 h, back 5 h, from
// before the rain to after it and the player's own clear or rainy weather (forced: the same as now for the whole history).
// Run in UTC (TZ), so the fixture's absolute history hours match Unreal's GameHours. The web derives
// the spin-up sunlight from its local game clock (#2851).
// tests/wet_ground_check.py runs the sky's StepWet, StepRipple and WetClock over the same steps. Without --write it checks that
// the files are current.
process.env.TZ = 'UTC'; // (before any Date: gameHours and dayShape on whole local days, see `jump`)
import { readFileSync, writeFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { isDeepStrictEqual } from 'node:util';
import path from 'node:path';

globalThis.localStorage = undefined;
const { wetStep, rippleStep, GroundWetness, gameHours } = await import('../../../src/wetground.js');
const { Weather } = await import('../../../src/weather.js');
const { parseMonth, RealWeather } = await import('../../../src/realweather.js');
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

// #2800: the catch-up after a clock jump, through GroundWetness.update itself. The weather each hour is the real month's
// (RealWeather.at, as weather.js state() hands it on: rain, kind, overcast, temperature); the history is Weather.fallAt on it.
const month = parseMonth(JSON.parse(readFileSync(path.join(root, 'unreal/Launcher.Tests/Fixtures/weather-2608/open-meteo-2026-01.json'), 'utf8')), 2026, 1);
const real = new RealWeather({ fetchFn: () => Promise.reject(new Error('offline')), storage: { getItem: () => null, setItem() {}, length: 0, key: () => null, removeItem() {} } });
real.months.set('2026-01', { rec: month, at: 0, final: true });
const weather = { force: null, real, rain: 0, kind: null, overcast: 0, temp: 10, fallAt(...a) { return Weather.prototype.fallAt.apply(this, a); } };
const day = { year: 2026, month: 1, date: 14, hour: 5, daylight: 0 };
const gw = new GroundWetness(weather, day, WET_GROUND);
const jump = [];
const KIND = { null: 0, rain: 1, snow: 2, hail: 3 };
// one update at `d` (date) `hour`, from the state `from` ('prev' = the last row's); `force` = the player's own weather
function at(d, hour, from = 'prev', force = null) {
  if (from !== 'prev') Object.assign(gw, saved[from]);
  Object.assign(day, { date: d, hour, daylight: r6(Math.max(0, Math.min(1, Math.sin(((hour - 8) / 8) * Math.PI)))) }); // (a winter day's light, any value will do)
  weather.force = force;
  const s = force === 'clear' ? { rain: 0, kind: null, overcast: 0, temp: 10 } : force === 'rain' ? { rain: 0.8, kind: 'rain', overcast: 1, temp: 10 }
    : real.at(2026, 1, d, hour);
  Object.assign(weather, { rain: s.rain, kind: s.kind, overcast: s.overcast, temp: s.temp });
  const dh = gw.t === null ? null : gameHours(day) - gw.t, spun = dh === null || dh < 0 || dh > WET_GROUND.jump;
  gw.update(0);
  jump.push({ from, d, hour: r6(hour), force, rain: r6(s.rain), kind: KIND[s.kind], overcast: r6(s.overcast), temp: r6(s.temp),
    daylight: day.daylight, spun, wet: r6(gw.wet), pool: r6(gw.pool) });
}
const saved = {};
at(14, 5); // the first update: the dry night before
saved.start = { wet: gw.wet, pool: gw.pool, t: gw.t };
for (let i = 1; i <= 80; i++) at(14, 5 + i * 0.05); // three hours of rain, light to heavy, step by step
saved.rained = { wet: gw.wet, pool: gw.pool, t: gw.t };
for (const [d, hour] of [[14, 11], [14, 12], [14, 15], [14, 21], [15, 5], [14, 4], [14, 9.5]]) at(d, hour, 'rained'); // +2, +3, +6, +12, +20, −5, +0.5 h
for (let i = 1; i <= 12; i++) at(14, 15 + i * 0.25, i === 1 ? 'rained' : 'prev'); // a jump to 15:15, then on in quarter hours
at(14, 11, 'start'); // from before the rain straight to 11:00 (+6 h): the shower and two dry hours from the history
at(14, 15, 'rained', 'clear'); at(14, 15, 'rained', 'rain'); // the player's own weather: the whole history is the same as now

const params = { source: 'src/config.js WET_GROUND and WET_SURFACE (#2099, #2175, #2611); written by tools/unreal-engine/tests/wet-ground-fixture.mjs',
  wetUp: WET_GROUND.wetUp, poolUp: WET_GROUND.poolUp, dry: WET_GROUND.dry, poolDry: WET_GROUND.poolDry, sun: WET_GROUND.sun,
  warm: WET_GROUND.warm, spinUp: WET_GROUND.spinUp, step: WET_GROUND.step, jump: WET_GROUND.jump, /* #2800: the catch-up */ sky: WET_GROUND.sky,
  kinds: WET_GROUND.kinds, puddle: WET_GROUND.puddle,
  surface: { brick: WET_SURFACE.kinds.brick, render: WET_SURFACE.kinds.render, roof: WET_SURFACE.kinds.roof }, streak: WET_SURFACE.streak,
  palette: skyGradientPalette(), // (the sky the film and the puddles reflect: daycycle.js uHorizon / uZenith, bindWetSky)
  ripples: RAIN_RIPPLES }; // #2799: the rain rings and splashes (#2119)
const fixture = { source: 'src/wetground.js wetStep (#2099, #2611), rippleStep (#2119, #2799) and GroundWetness.update after a clock jump (#2800)',
  course, steps, ripple, jump };
const paramsFile = path.join(root, 'tools/unreal-engine/wet-params.json');
// #2798: the wetSurface kinds on the imported glTF copies (car paint, wood, metal; python/wet_surface.py) and the car paint's
// beads. A file of its own, so wet-params.json (hashed into the lighting receipt) stays as it is.
const surfaceParams = { source: 'src/config.js WET_SURFACE (#2175, #2798); written by tools/unreal-engine/tests/wet-ground-fixture.mjs',
  kinds: WET_SURFACE.kinds, drops: WET_SURFACE.drops };
const files = { [path.join(root, 'tools/unreal-engine/tests/fixtures/wet-2611.json')]: JSON.stringify(fixture, null, 1) + '\n',
  [paramsFile]: JSON.stringify(params, null, 1) + '\n',
  [path.join(root, 'tools/unreal-engine/wet-surface-params.json')]: JSON.stringify(surfaceParams, null, 1) + '\n' };

function paramsMatch(text) {
  const { palette: actualPalette, ...actualParams } = JSON.parse(text);
  const { palette: expectedPalette, ...expectedParams } = params;
  if (!isDeepStrictEqual(actualParams, expectedParams)) return false;
  if (!actualPalette || !isDeepStrictEqual(Object.keys(actualPalette).sort(), Object.keys(expectedPalette).sort())) return false;
  // RGB components are normalized. Allow roundoff from Math.pow across runtimes and architectures.
  const tolerance = 1e-12;
  return Object.entries(expectedPalette).every(([key, expected]) => {
    const actual = actualPalette[key];
    return Array.isArray(actual) && actual.length === expected.length &&
      expected.every((value, i) => Number.isFinite(actual[i]) && Math.abs(actual[i] - value) <= tolerance);
  });
}
const pooled = steps.filter((x) => x.pool > 0).length, damp = steps.filter((x) => x.wet > 0 && x.wet < 1).length;
if (process.argv.includes('--write')) {
  for (const [file, text] of Object.entries(files)) writeFileSync(file, text);
  console.log(`wrote wet-2611.json, wet-params.json and wet-surface-params.json (${steps.length} steps, ${pooled} with puddles, ${damp} damp; dry in ${course.sunHours} h sun / ${course.nightHours} h night; ${jump.length} jump rows)`);
} else {
  const stale = Object.entries(files).filter(([file, expected]) => {
    try {
      const actual = readFileSync(file, 'utf8');
      return file === paramsFile ? !paramsMatch(actual) : actual !== expected;
    } catch { return true; }
  });
  if (stale.length) { console.error(`stale: ${stale.map(([f]) => path.relative(root, f)).join(', ')} (run with --write)`); process.exit(1); }
  console.log(`WET_GROUND_FIXTURE_OK steps=${steps.length} pooled=${pooled} damp=${damp} sun=${course.sunHours}h night=${course.nightHours}h ripple=${ripple.length} jump=${jump.length} spun=${jump.filter((x) => x.spun).length}`);
}
