// #2608: the shared real-weather fixture and the web's own answers for it.
//   node tools/unreal-engine/tests/real-weather-fixture.mjs [--write]
// Builds a deterministic Open-Meteo `hourly` body for January 2026 (rain, snow, hail, a thunderstorm, cloud and fog codes,
// an hour without a temperature, hours without wind, km/h-free m/s units), runs the web's src/realweather.js on it
// (parseMonth → RealWeather.at, the code the game uses in the browser) and writes, with --write,
//   unreal/Launcher.Tests/Fixtures/weather-2608/open-meteo-2026-01.json  the response body
//   unreal/Launcher.Tests/Fixtures/weather-2608/expected.json             RealWeather.at at the sample hours
// The launcher test (WeatherBridgeTests) and the Unreal test (tests/real_weather_check.py) compare against expected.json.
// Without --write it checks that the committed files are what this script produces (exit 1 otherwise).
import { readFileSync, writeFileSync, mkdirSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import path from 'node:path';

globalThis.localStorage = undefined;
const { parseMonth, RealWeather, pack, unpack } = await import('../../../src/realweather.js');

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../../..');
const dir = path.join(root, 'unreal/Launcher.Tests/Fixtures/weather-2608');
const Y = 2026, M = 1, DAYS = 31;

function body() {
  const time = [], t = [], p = [], r = [], s = [], c = [], ws = [], wd = [];
  const pad = (n) => String(n).padStart(2, '0');
  for (let d = 1; d <= DAYS; d++) for (let h = 0; h < 24; h++) {
    const k = (d - 1) * 24 + h;
    time.push(`${Y}-${pad(M)}-${pad(d)}T${pad(h)}:00`);
    t.push(Math.round((-2 + 4 * Math.sin(k / 7) + (k % 5) * 0.13) * 10) / 10);
    p.push(0); r.push(0); s.push(0); c.push([0, 1, 2, 3, 45, 48][k % 6]);
    ws.push(Math.round((3 + 2.5 * Math.cos(k / 5)) * 10) / 10); wd.push((200 + k * 17) % 360);
  }
  const at = (d, h) => (d - 1) * 24 + h;
  // 14 January: a light rain, a heavier rain, a thunderstorm with hail, a dry overcast spell
  for (const [h, pp, code] of [[6, 0.4, 61], [7, 1.2, 63], [8, 3.0, 65], [9, 0.05, 80], [10, 0, 3], [11, 0, 3], [12, 0.2, 95], [13, 1.5, 96], [14, 0.8, 99], [15, 0, 2]]) {
    const k = at(14, h); p[k] = pp; r[k] = pp; c[k] = code;
  }
  // 15 January: snow (snowfall cm, codes 71–77, 85/86), then sleet that counts as rain
  for (const [h, cm, code, tt] of [[3, 0.3, 71, -3.2], [4, 1.4, 75, -4.1], [5, 0.04, 73, -4.5], [6, 0, 86, -2.0], [7, 0, 51, 0.6], [8, 0, 0, 1.1]]) {
    const k = at(15, h); s[k] = cm; p[k] = cm * 0.7; c[k] = code; t[k] = tt;
  }
  // 16 January 10:00 has no temperature (the hour falls back), 16 January 12–13 no wind
  t[at(16, 10)] = null;
  ws[at(16, 12)] = null; wd[at(16, 13)] = null;
  return { latitude: 55.68, longitude: 13.18, timezone: 'Europe/Stockholm', hourly_units: { time: 'iso8601', temperature_2m: '°C', wind_speed_10m: 'm/s' },
    hourly: { time, temperature_2m: t, precipitation: p, rain: r, snowfall: s, weather_code: c, wind_speed_10m: ws, wind_direction_10m: wd } };
}

// The samples: whole and fractional hours across every kind, both edges of each fall, the missing hour and the windless hours.
const samples = [];
for (const [d, hours] of [[14, [5.5, 6, 6.25, 7.5, 8, 8.9, 9.5, 10, 11.5, 12, 12.4, 12.9, 13, 13.7, 14.5, 15.25, 23.5]],
  [15, [2.5, 3, 3.6, 4, 4.8, 5.5, 6.2, 7, 7.75, 8.5]], [16, [9.5, 10, 10.5, 11.5, 12, 12.5, 13.5]], [31, [22.5, 23, 23.9]], [1, [0, 0.5]]]) {
  for (const hour of hours) samples.push([d, hour]);
}

const json = body();
const rec = parseMonth(json, Y, M);
if (!rec) throw new Error('fixture: parseMonth rejected the body');
const rw = new RealWeather({ fetchFn: () => Promise.reject(new Error('offline')), storage: { getItem: () => null, setItem() {}, length: 0, key: () => null, removeItem() {} } });
rw.months.set(`${Y}-01`, { rec, at: 0, final: true });
const kinds = { null: 0, rain: 1, snow: 2, hail: 3 };
const fresh = samples.map(([d, hour]) => {
  const a = rw.at(Y, M, d, hour);
  return { y: Y, m: M, d, hour, real: !!a, ...(a ? { temp: a.temp, rain: a.rain, kind: kinds[a.kind], storm: a.storm, overcast: a.overcast,
    wind: a.wind ? { x: a.wind.x, z: a.wind.z } : null } : {}) };
});
// The same samples from the cache form (pack → JSON → unpack), as after a restart.
const cached = unpack(JSON.parse(JSON.stringify(pack(rec))));
rw.months.set(`${Y}-01`, { rec: cached, at: 0, final: true });
const restart = samples.map(([d, hour]) => {
  const a = rw.at(Y, M, d, hour);
  return a ? { temp: a.temp, rain: a.rain, kind: kinds[a.kind], storm: a.storm, overcast: a.overcast, wind: a.wind ? { x: a.wind.x, z: a.wind.z } : null } : null;
});
const expected = { source: 'src/realweather.js RealWeather.at on open-meteo-2026-01.json (#2608)', kinds: 'kind: 0 none, 1 rain, 2 snow, 3 hail',
  url: rw.url.call(Object.assign(Object.create(RealWeather.prototype), rw, { now: () => Date.UTC(2026, 1, 20, 12) }), Y, M),
  fresh, restart };

const files = { 'open-meteo-2026-01.json': JSON.stringify(json) + '\n', 'expected.json': JSON.stringify(expected, null, 1) + '\n' };
if (process.argv.includes('--write')) {
  mkdirSync(dir, { recursive: true });
  for (const [name, text] of Object.entries(files)) writeFileSync(path.join(dir, name), text);
  console.log(`wrote ${Object.keys(files).join(', ')} (${samples.length} samples, ${fresh.filter((x) => x.real).length} with data)`);
} else {
  const stale = Object.entries(files).filter(([name, text]) => { try { return readFileSync(path.join(dir, name), 'utf8').replaceAll('\r\n', '\n') !== text; } catch { return true; } });
  if (stale.length) { console.error(`stale: ${stale.map(([n]) => n).join(', ')} (run with --write)`); process.exit(1); }
  console.log(`REAL_WEATHER_FIXTURE_OK ${samples.length} samples`);
}
