// #2610: the shared hoar-frost fixture and the web's own answers for it.
//   node tools/unreal-engine/tests/frost-cover-fixture.mjs [--write]
// 1. `grid`: deterministic weather/sun states sweeping every term of src/frost.js frostCover (temperature, cloud cover, wind,
//    rain, lying snow, the sun's height, the slow build-up after sunset) one at a time from a frosty night, plus seeded
//    random combinations, each with the web's cover.
// 2. `series`: the #2609 fixture months (unreal/Launcher.Tests/Fixtures/snow-2609: the launcher's weather.csv and the web's snow
//    cover at its sample hours) through the web's chain: src/realweather.js RealWeather.at (temperature, rain, cloud cover,
//    wind at hour + 0.5), the snow cover of snow-2609/expected.json, src/daycycle.js sunDirection().y and the clock's
//    evening (hour ≥ 12), and frostCover's answer.
// With --write it writes tools/unreal-engine/tests/fixtures/frost-2610.json and tools/unreal-engine/frost-params.json (the
// numbers the game's frost step reads, src/config.js FROST). tests/frost_cover_check.py compares BP_LundenRealWeather's
// FrostTarget (grid), its UpdateFrost on the launcher table (series) and MPC_LundenVegetation's FrostCover with these
// answers. Without --write it checks that the committed files are current.
import { readFileSync, writeFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import path from 'node:path';

globalThis.localStorage = undefined;
const { parseMonth, RealWeather } = await import('../../../src/realweather.js');
const { frostCover } = await import('../../../src/frost.js');
const { sunDirection } = await import('../../../src/daycycle.js');
const { FROST } = await import('../../../src/config.js');

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../../..');
const snowDir = path.join(root, 'unreal/Launcher.Tests/Fixtures/snow-2609');
const r6 = (x) => Math.round(x * 1e6) / 1e6;

// 1. the grid
const night = { temp: -4, overcast: 0.1, wind: 1, rain: 0, snow: 0, sunY: -0.3, evening: false };
const sweeps = {
  temp: [-6, -2.5, -2, -1, 0, 0.5, 1, 1.4, 1.5, 3], overcast: [0, 0.35, 0.4, 0.5, 0.6, 0.7, 0.8, 0.85, 1],
  wind: [0, 3, 3.5, 4, 5, 6, 6.5, 9], rain: [0, 0.03, 0.05, 0.051, 0.3], snow: [0, 0.05, 0.1, 0.2, 0.25, 0.3, 1],
  sunY: [-0.5, -0.1, -0.02, 0, 0.02, 0.05, 0.08, 0.1, 0.4],
};
const states = [];
for (const [key, values] of Object.entries(sweeps)) for (const v of values) states.push({ ...night, [key]: v });
for (const sunY of [0.1, 0, -0.02, -0.05, -0.1, -0.15, -0.2, -0.3, -0.5]) states.push({ ...night, sunY, evening: true }); // after sunset it grows
let seed = 2610;
const rnd = () => ((seed = (seed * 1103515245 + 12345) % 2147483648) / 2147483648);
for (let i = 0; i < 120; i++) {
  states.push({ temp: r6(-5 + 8 * rnd()), overcast: r6(rnd()), wind: r6(8 * rnd()), rain: rnd() < 0.85 ? 0 : r6(0.12 * rnd()),
    snow: rnd() < 0.7 ? 0 : r6(0.4 * rnd()), sunY: r6(-0.5 + 0.7 * rnd()), evening: rnd() < 0.5 });
}
const grid = states.map((s) => ({ ...s, cover: frostCover(s) }));

// 2. the series on the #2609 months
const snowExpected = JSON.parse(readFileSync(path.join(snowDir, 'expected.json'), 'utf8'));
const rw = new RealWeather({ fetchFn: () => Promise.reject(new Error('offline')), storage: { getItem: () => null, setItem() {}, length: 0, key: () => null, removeItem() {} } });
for (const m of [1, 2]) {
  const body = JSON.parse(readFileSync(path.join(snowDir, `open-meteo-2026-0${m}.json`), 'utf8'));
  rw.months.set(`2026-0${m}`, { rec: parseMonth(body, 2026, m), at: 0, final: true });
}
const doyOf = (y, m, d) => Math.round((Date.UTC(y, m - 1, d) - Date.UTC(y, 0, 1)) / 864e5) + 1;
const series = [];
for (const e of snowExpected.covers) {
  const hour = e.hour + 0.5, w = rw.at(e.y, e.m, e.d, hour);
  if (!w) continue; // (the hour without data: no real weather, the web's simulated temperature is not ported)
  const s = { temp: w.temp, overcast: w.overcast, wind: w.wind ? Math.hypot(w.wind.x, w.wind.z) : 0, rain: w.rain, snow: e.cover,
    sunY: sunDirection(hour, doyOf(e.y, e.m, e.d)).y, evening: hour >= 12 };
  series.push({ y: e.y, m: e.m, d: e.d, hour: e.hour, ...Object.fromEntries(Object.entries(s).map(([k, v]) => [k, typeof v === 'number' ? r6(v) : v])),
    cover: frostCover(s) });
}

const hex = (n) => '#' + n.toString(16).padStart(6, '0');
const params = { source: 'src/config.js FROST (#2195, #2610); written by tools/unreal-engine/tests/frost-cover-fixture.mjs',
  temp: FROST.temp, overcast: FROST.overcast, wind: FROST.wind, rain: FROST.rain, snow: FROST.snow, sun: FROST.sun, grow: FROST.grow,
  ease: FROST.ease, color: hex(FROST.color), noise: FROST.noise, shelter: FROST.shelter, scale: FROST.scale, grain: FROST.grain, kinds: FROST.kinds };
const fixture = { source: 'src/frost.js frostCover; series: src/realweather.js at + snow-2609 covers + src/daycycle.js sunDirection (#2610)',
  grid, series };
const files = { [path.join(root, 'tools/unreal-engine/tests/fixtures/frost-2610.json')]: JSON.stringify(fixture, null, 1) + '\n',
  [path.join(root, 'tools/unreal-engine/frost-params.json')]: JSON.stringify(params, null, 1) + '\n' };
const frosty = series.filter((s) => s.cover > 0.5).length, partial = [...grid, ...series].filter((s) => s.cover > 0 && s.cover < 1).length;
if (process.argv.includes('--write')) {
  for (const [file, text] of Object.entries(files)) writeFileSync(file, text);
  console.log(`wrote frost-2610.json and frost-params.json (${grid.length} grid states, ${series.length} series hours, ${frosty} frosty, ${partial} partial)`);
} else {
  const stale = Object.entries(files).filter(([file, text]) => { try { return readFileSync(file, 'utf8').replaceAll('\r\n', '\n') !== text; } catch { return true; } });
  if (stale.length) { console.error(`stale: ${stale.map(([f]) => path.relative(root, f)).join(', ')} (run with --write)`); process.exit(1); }
  console.log(`FROST_COVER_FIXTURE_OK grid=${grid.length} series=${series.length} frosty=${frosty} partial=${partial}`);
}
