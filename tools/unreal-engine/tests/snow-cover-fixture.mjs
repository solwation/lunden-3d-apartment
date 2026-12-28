// #2609: the shared snow-cover fixture and the web's own answers for it.
//   node tools/unreal-engine/tests/snow-cover-fixture.mjs [--write]
// Builds deterministic Open-Meteo `hourly` bodies for January and February 2026 (mild rain, then a cold snowfall across the
// month boundary, a frost spell, a thaw with rain on the snow, a second light snowfall and its melt), runs the web's
// src/realweather.js (parseMonth, rawAt) and src/snowcover.js (the SnowCover driver, fresh at each sample as after a load:
// the 336-hour spin-up) and writes, with --write,
//   unreal/Launcher.Tests/Fixtures/snow-2609/open-meteo-2026-01.json, open-meteo-2026-02.json  the response bodies
//   unreal/Launcher.Tests/Fixtures/snow-2609/expected.json                                     the cover at the sample hours
//   tools/unreal-engine/snow-params.json   the numbers the game's snow reads (src/config.js SNOW_COVER, SEASON.snowMonths/.snow)
// The launcher test (SnowCoverTests) compares the table's cover field and the Unreal test (tests/snow_cover_check.py) the
// game's MaterialParameterCollection against expected.json. Without --write it checks that the committed files are current.
import { readFileSync, writeFileSync, mkdirSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import path from 'node:path';

globalThis.localStorage = undefined;
const { parseMonth, RealWeather } = await import('../../../src/realweather.js');
const { SnowCover, snowState, coverOf } = await import('../../../src/snowcover.js');
const { SNOW_COVER, SEASON, SNOW_CAP } = await import('../../../src/config.js');
// #2783: src/snowcap.js snowCapOn's gain (the cap is full at a quarter of the cover); read from the source, which needs a browser
const capGain = Number(/snowState\.cover \* (\d+(?:\.\d+)?)/.exec(readFileSync(path.join(path.dirname(fileURLToPath(import.meta.url)), '../../../src/snowcap.js'), 'utf8'))?.[1]);
if (!(capGain > 0)) throw new Error('src/snowcap.js snowCapOn changed: no `snowState.cover * N`');

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../../..');
const dir = path.join(root, 'unreal/Launcher.Tests/Fixtures/snow-2609');
const Y = 2026;
const pad = (n) => String(n).padStart(2, '0');
const days = (m) => new Date(Y, m, 0).getDate();

/** The weather of one hour (day of the year from 1 January, hour): { t, p, s, c }. */
function hourOf(doy, h) {
  const k = (doy - 1) * 24 + h;
  let t = 3 + 2.5 * Math.sin(k / 9) + (k % 7) * 0.1, p = 0, s = 0, c = [0, 1, 2, 3, 3, 45][k % 6];
  const at = (d, hh) => doy === d && h === hh;
  if (doy === 20 && h >= 8 && h < 14) { p = 1.2; c = 63; t = 4.2; }                     // 20 Jan: rain on bare ground
  if (doy >= 27 && doy <= 30) t = -3 - 2 * Math.sin(k / 6);                              // 27–30 Jan: cold
  if ((doy === 28 && h >= 6) || (doy === 29 && h < 4)) { s = doy === 28 && h < 12 ? 0.6 : 0.35; p = s * 0.7; c = s > 0.5 ? 75 : 73; } // snowfall
  if (doy >= 31 && doy <= 36) t = -6 + 3 * Math.sin(k / 8);                             // 31 Jan – 5 Feb: frost, the snow lies
  if (doy >= 37 && doy <= 40) { t = 0.3 + 1.2 * Math.sin(k / 10) ** 2; }                 // 6–9 Feb: thaw
  if (doy === 38 && h >= 10 && h < 18) { p = 2.0; c = 63; t = 3.0; }                     // 7 Feb: rain on the snow
  if (doy >= 48 && doy <= 50) t = -2.5;                                                   // 17–19 Feb: cold again
  if (doy === 49 && h >= 2 && h < 7) { s = 0.4; p = 0.3; c = 71; }                        // 18 Feb: a light snowfall
  if (doy >= 51) t = 0.4 + 1.2 * Math.sin(k / 7) ** 2;                                     // from 20 Feb: slow melt
  if (at(45, 9)) t = null;                                                                  // 14 Feb 09:00: no temperature (no data)
  return { t: t == null ? null : Math.round(t * 10) / 10, p: Math.round(p * 10) / 10, s: Math.round(s * 100) / 100, c };
}

function body(m) {
  const time = [], t = [], p = [], r = [], s = [], c = [], ws = [], wd = [];
  const first = m === 1 ? 1 : 32;
  for (let d = 1; d <= days(m); d++) for (let h = 0; h < 24; h++) {
    const w = hourOf(first + d - 1, h);
    time.push(`${Y}-${pad(m)}-${pad(d)}T${pad(h)}:00`);
    t.push(w.t); p.push(w.p); r.push(w.c === 63 ? w.p : 0); s.push(w.s); c.push(w.c);
    ws.push(3); wd.push(250);
  }
  return { latitude: 55.68, longitude: 13.18, timezone: 'Europe/Stockholm', hourly_units: { time: 'iso8601', temperature_2m: '°C', wind_speed_10m: 'm/s' },
    hourly: { time, temperature_2m: t, precipitation: p, rain: r, snowfall: s, weather_code: c, wind_speed_10m: ws, wind_direction_10m: wd } };
}

const bodies = { 1: body(1), 2: body(2) };
const rw = new RealWeather({ fetchFn: () => Promise.reject(new Error('offline')), storage: { getItem: () => null, setItem() {}, length: 0, key: () => null, removeItem() {} } });
for (const m of [1, 2]) {
  const rec = parseMonth(bodies[m], Y, m);
  if (!rec) throw new Error(`fixture: parseMonth rejected month ${m}`);
  rw.months.set(`${Y}-${pad(m)}`, { rec, at: 0, final: true });
}
const real = { rawAt: (...a) => rw.rawAt(...a), version: 1 };

// The samples: every 6 hours from 18 January to the end of February, plus the edges of each change and the hour without data.
const samples = [];
for (let doy = 18; doy <= 59; doy++) for (const h of [0, 6, 12, 18]) samples.push([doy, h]);
for (const [doy, h] of [[28, 7], [28, 13], [29, 3], [29, 5], [38, 11], [38, 17], [45, 9], [49, 3], [49, 8], [32, 0], [32, 1]]) samples.push([doy, h]);
samples.sort((a, b) => a[0] - b[0] || a[1] - b[1]);
const covers = samples.map(([doy, h]) => {
  const dt = new Date(Y, 0, doy), m = dt.getMonth() + 1, d = dt.getDate();
  snowState.driven = false; snowState.source = 'calendar'; snowState.lies = false;
  const sc = new SnowCover({ real }, { year: Y, month: m, date: d, hour: h + 0.5 });
  const s = sc.update(0);
  return { y: Y, m, d, hour: h, real: s.source === 'real', cover: s.cover, depth: sc.depth };
});
const expected = { source: 'src/snowcover.js SnowCover (fresh: the 336-hour spin-up) on src/realweather.js rawAt (#2609)', snowMonths: SEASON.snowMonths,
  snowCover: { full: SNOW_COVER.full, max: SNOW_COVER.max, melt: SNOW_COVER.melt, rain: SNOW_COVER.rain, spin: SNOW_COVER.spin,
    lies: SNOW_COVER.lies, gone: SNOW_COVER.gone, ease: SNOW_COVER.ease }, covers };
if (Math.abs(coverOf(SNOW_COVER.full) - 1) > 1e-12) throw new Error('coverOf changed');

const hex = (n) => '#' + n.toString(16).padStart(6, '0');
const params = { source: 'src/config.js SNOW_COVER, SEASON.snowMonths and SEASON.snow (#2176, #2609); written by tools/unreal-engine/tests/snow-cover-fixture.mjs',
  snowMonths: SEASON.snowMonths, full: SNOW_COVER.full, lies: SNOW_COVER.lies, gone: SNOW_COVER.gone, ease: SNOW_COVER.ease,
  hold: SNOW_COVER.hold, noise: SNOW_COVER.noise, scale: SNOW_COVER.scale, up: SNOW_COVER.up, upBy: SNOW_COVER.upBy, color: hex(SNOW_COVER.color), rough: SNOW_COVER.rough,
  roof: hex(SEASON.snow.roof), ground: hex(SEASON.snow.ground), hedge: hex(SEASON.snow.hedge), shelter: SNOW_COVER.shelter, // #2782: the shelter map's lowered hold and kerb ridge
  ridge: { hold: SNOW_COVER.ridge.hold, color: hex(SNOW_COVER.ridge.color), mix: SNOW_COVER.ridge.mix },
  shelterMap: { size: SNOW_COVER.shelterMap.size, x0: SNOW_COVER.shelterMap.centre[0] - SNOW_COVER.shelterMap.extent,
    z0: SNOW_COVER.shelterMap.centre[1] - SNOW_COVER.shelterMap.extent, width: 2 * SNOW_COVER.shelterMap.extent },
  cap: { gain: capGain, up: SNOW_CAP.up, scale: SNOW_CAP.scale, patch: SNOW_CAP.patch, strength: SNOW_CAP.strength, color: hex(SNOW_CAP.color),
    rough: SNOW_CAP.rough } }; // #2783: src/snowcap.js
const files = { 'open-meteo-2026-01.json': JSON.stringify(bodies[1]) + '\n', 'open-meteo-2026-02.json': JSON.stringify(bodies[2]) + '\n',
  'expected.json': JSON.stringify(expected, null, 1) + '\n', '../../../../tools/unreal-engine/snow-params.json': JSON.stringify(params, null, 1) + '\n' };
const peak = Math.max(...covers.map((c) => c.cover)), some = covers.filter((c) => c.cover > 0 && c.cover < 1).length;
if (process.argv.includes('--write')) {
  mkdirSync(dir, { recursive: true });
  for (const [name, text] of Object.entries(files)) writeFileSync(path.join(dir, name), text);
  console.log(`wrote ${Object.keys(files).join(', ')} (${samples.length} samples, peak cover ${peak.toFixed(3)}, ${some} partial)`);
} else {
  const stale = Object.entries(files).filter(([name, text]) => { try { return readFileSync(path.join(dir, name), 'utf8').replaceAll('\r\n', '\n') !== text; } catch { return true; } });
  if (stale.length) { console.error(`stale: ${stale.map(([n]) => n).join(', ')} (run with --write)`); process.exit(1); }
  console.log(`SNOW_COVER_FIXTURE_OK ${samples.length} samples`);
}
