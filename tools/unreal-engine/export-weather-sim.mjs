// #2772: the web's simulated fallback weather (src/weather.js showersOn / rainAt / simTemp, the source fade) and the valley mist
// (src/valleymist.js mistDensity) for the Unreal port, read from the web's own modules.
// Writes tools/unreal-engine/weather-sim-params.json: the constants python/weather_sim.py builds into BP_LundenRealWeather
// (src/config.js WEATHER and VALLEY_MIST) and the web's own answers, which tests/test_weather_sim.py (folded Python),
// tests/weather_sim_check.py (the Blueprint functions) and tests/test_weather_sim_live.py (PIE) compare with:
// - `cases`: the simulated state (Weather.state without real data: rainAt now and with 0.5 h early cloud) at hours of the 1st,
//   9th, 15th, 22nd and last day of every month 2025–2028 and the days before/after a shower;
// - `series`: whole simulated days (every 15 min for 24 h) on dates with a thunderstorm and hail, spring hail, snow, rain and a
//   dry day: kind, strength, storm, overcast and the wind simWind gives with that rain;
// - `temps`: simTemp for kinds, rain, cloud and daylight; `mistCases`: mistDensity for fog codes, wind, temperature, sun and dates.
//
//   node tools/unreal-engine/export-weather-sim.mjs [--check]
//
// --check: exit 1 when the versioned file differs from what the web sources give now (stale), else 0.
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

globalThis.document ??= { createElement: () => ({ getContext: () => new Proxy({}, { get: () => () => ({ addColorStop() {} }) }) }) };
const here = path.dirname(fileURLToPath(import.meta.url)), root = path.resolve(here, '../..');
const OUT = path.join(here, 'weather-sim-params.json');
const src = (f) => pathToFileURL(path.join(root, 'src', f)).href;
const { WEATHER, VALLEY_MIST } = await import(src('config.js'));
const { showersOn, rainAt, simTemp } = await import(src('weather.js'));
const { simWind } = await import(src('windsim.js'));
const { mistDensity } = await import(src('valleymist.js'));

const KIND = { rain: 1, snow: 2, hail: 3 };
const state = (y, m, d, hour) => { // weather.js Weather.state() without real data or a forced kind
  const now = rainAt(y, m, d, hour), sky = rainAt(y, m, d, hour, 0.5);
  return { ...now, overcast: Math.min(1, sky.rain * 1.3) };
};
const row = (y, m, d, hour) => {
  const s = state(y, m, d, hour);
  return [y, m, d, hour, s.rain, KIND[s.kind] ?? 0, s.storm ? 1 : 0, s.overcast];
};

const cases = [];
const hours = [0, 2.75, 6.2, 9.5, 12, 14.4, 16.9, 19.25, 21.6, 23.9];
let n = 0;
for (let y = 2025; y <= 2028; y++) for (let m = 1; m <= 12; m++) {
  const last = new Date(y, m, 0).getDate();
  for (const d of [1, 9, 15, 22, last]) { cases.push(row(y, m, d, hours[n % hours.length])); n++; }
}
// hours inside and at the edges of showers (also those carried over from the day before)
for (const [y, m] of [[2026, 4], [2026, 8], [2027, 1], [2026, 10]]) {
  for (let d = 1; d <= 10; d++) for (const s of showersOn(y, m, d)) {
    for (const h of [s.start - 0.5, s.start, s.start + 0.2, (s.start + s.end) / 2, s.end - 0.1, s.end + 0.3]) {
      const dd = new Date(y, m - 1, d + (h >= 24 ? 1 : 0)), hh = h >= 24 ? h - 24 : h;
      if (hh >= 0) cases.push(row(dd.getFullYear(), dd.getMonth() + 1, dd.getDate(), Number(hh.toPrecision(12))));
    }
  }
}

// whole days for the PIE comparison: the first date of each kind from 2026-01-01
const pick = (test) => { for (let t = Date.UTC(2026, 0, 1); ; t += 86400000) { const d = new Date(t); const y = d.getUTCFullYear(), m = d.getUTCMonth() + 1, dd = d.getUTCDate(); if (test(showersOn(y, m, dd), m)) return [y, m, dd]; } };
const days = [
  pick((l) => l.some((s) => s.storm && s.kind === 'hail')),
  pick((l, m) => m >= 3 && m <= 5 && l.some((s) => !s.storm && s.kind === 'hail')),
  pick((l) => l.filter((s) => s.kind === 'snow').length === 2),
  pick((l, m) => m === 10 && l.filter((s) => s.kind === 'rain').length === 2),
  pick((l, m) => m === 6 && l.length === 0),
];
const series = [];
for (const [y, m, d] of days) for (let q = 0; q < 96; q++) {
  const hour = q / 4, s = state(y, m, d, hour), w = simWind(y, m, d, hour, { rain: s.rain, storm: s.storm });
  series.push([y, m, d, hour, s.rain, KIND[s.kind] ?? 0, s.storm ? 1 : 0, s.overcast, w.x, w.z]);
}

const temps = [];
const kinds = [null, 'rain', 'snow', 'hail'];
n = 0;
for (let y = 2025; y <= 2027; y++) for (let m = 1; m <= 12; m++) for (const d of [1, 14, 15, 16, new Date(y, m, 0).getDate()]) {
  const hour = hours[n % hours.length], kind = kinds[n % 4], rain = kind ? [0.2, 0.6, 1][n % 3] : 0, overcast = [0, 0.3, 1][n % 3], daylight = [0, 0.4, 1][(n >> 1) % 3];
  temps.push([y, m, d, hour, KIND[kind] ?? 0, rain, overcast, daylight, simTemp(y, m, d, hour, { kind, rain, overcast, daylight })]);
  n++;
}

const mistCases = [];
n = 0;
for (const fog of [0, 1]) for (const wind of [0.5, 2.5, 5, 8, 12]) for (const temp of [3, 12, 16]) for (const m of [3, 6, 9, 10, 12]) {
  const sunY = [-0.1, 0.05, 0.15, 0.4][n % 4], rain = [0, 0, 0.25, 0.6][(n >> 1) % 4], overcast = [0, 0.6, 0.9][n % 3], morning = n % 5 !== 0;
  const date = { year: 2026 + (n % 2), month: m, date: 1 + (n * 7) % 28 };
  mistCases.push([fog, temp, wind, rain, overcast, sunY, morning ? 1 : 0, date.year, date.month, date.date,
    mistDensity({ fog, temp, wind, rain, overcast, sunY, morning, date })]);
  n++;
}

const W = WEATHER, VM = VALLEY_MIST;
const r = (v) => (typeof v === 'number' ? Number(v.toPrecision(15)) : v);
const params = JSON.parse(JSON.stringify({
  formatVersion: 1,
  kind: 'lunden-weather-sim',
  generator: 'tools/unreal-engine/export-weather-sim.mjs',
  source: 'src/config.js WEATHER, VALLEY_MIST; src/weather.js showersOn/rainAt/simTemp/Weather.state/ease; src/valleymist.js mistDensity',
  kinds: { 0: null, 1: 'rain', 2: 'snow', 3: 'hail' },
  weather: { rain: W.rain, second: W.second, showers: W.showers, thunder: W.thunder, snow: { chance: W.snow.chance, len: W.snow.len },
    hail: { months: W.hail.months, chance: W.hail.chance, len: W.hail.len, storm: W.hail.storm }, climate: W.climate, fogFar: W.fogFar },
  mist: { fog: VM.fog, fogOvercast: VM.fogOvercast, colour: VM.colour, tint: VM.tint, calm: VM.calm, warm: VM.warm, sun: VM.sun, max: VM.max,
    ease: VM.ease, windFog: VM.windFog, chance: VM.chance },
  columns: { cases: ['year', 'month', 'day', 'hour', 'rain', 'kind', 'storm', 'overcast'],
    series: ['year', 'month', 'day', 'hour', 'rain', 'kind', 'storm', 'overcast', 'windX', 'windZ'],
    temps: ['year', 'month', 'day', 'hour', 'kind', 'rain', 'overcast', 'daylight', 'temp'],
    mistCases: ['fog', 'temp', 'wind', 'rain', 'overcast', 'sunY', 'morning', 'year', 'month', 'day', 'density'] },
  days, cases, series, temps, mistCases,
}, (_, v) => r(v)));

const text = JSON.stringify(params, null, 0).replace(/\],\[/g, '],\n[') + '\n';
if (process.argv.includes('--check')) {
  const have = fs.existsSync(OUT) ? fs.readFileSync(OUT, 'utf8').replace(/\r\n/g, '\n') : '';
  if (have !== text) { console.error(`export-weather-sim: ${path.relative(root, OUT)} is stale; run without --check`); process.exit(1); }
  console.log('export-weather-sim: weather-sim-params.json is current');
} else {
  fs.writeFileSync(OUT, text);
  console.log(`export-weather-sim: wrote ${path.relative(root, OUT)} (${cases.length} cases, ${series.length} series rows on ${days.map((d) => d.join('-')).join(', ')}, ${temps.length} temps, ${mistCases.length} mist)`);
}
