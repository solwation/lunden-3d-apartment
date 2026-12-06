// #2612: the web's simulated wind (src/windsim.js simWind) for the Unreal port, read from the web's own modules.
// Writes tools/unreal-engine/wind-params.json: src/config.js WIND (the constants python/wind_sim.py builds into
// BP_LundenRealWeather's SimWind) and simWind's own answers, which tests/wind_sim_check.py compares the Blueprint with:
// - `series`: one afternoon and night, every 10 s of game time for two hours, then every 10 min for three days (a date
//   change, regime and step boundaries), no rain;
// - `cases`: the 1st, 15th and last day of every month 2024–2031 at varied hours with rain 0…1.5 (clamped) and storms,
//   a leap day, a regime boundary and dates far from today.
//
//   node tools/unreal-engine/export-wind.mjs [--check]
//
// --check: exit 1 when the versioned file differs from what the web sources give now (stale), else 0.
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const here = path.dirname(fileURLToPath(import.meta.url)), root = path.resolve(here, '../..');
const OUT = path.join(here, 'wind-params.json');
const { WIND } = await import(pathToFileURL(path.join(root, 'src/config.js')).href);
const { simWind } = await import(pathToFileURL(path.join(root, 'src/windsim.js')).href);

const row = (y, m, d, hour0, rain, storm) => {
  const hour = Number(hour0.toPrecision(15)), w = simWind(y, m, d, hour, { rain, storm });
  return [y, m, d, hour, rain, storm ? 1 : 0, w.x, w.z];
};
// game time t (s) from a start date/hour → the calendar date and fractional hour the game's clock shows
const at = (y, m, d, hour, t) => {
  const ms = Date.UTC(y, m - 1, d) + hour * 3600000 + t * 1000, day = new Date(Math.floor(ms / 86400000) * 86400000);
  return [day.getUTCFullYear(), day.getUTCMonth() + 1, day.getUTCDate(), (ms - day.getTime()) / 3600000];
};
const series = [];
for (let t = 0; t <= 7200; t += 10) series.push(row(...at(2026, 12, 6, 13, t), 0, false));
for (let t = 7800; t <= 7200 + 3 * 86400; t += 600) series.push(row(...at(2026, 12, 6, 13, t), 0, false));

const cases = [];
let n = 0;
const rains = [0, 0, 0.3, 1, 1.5], hours = [0, 3.25, 7.5, 11.9, 14, 17.75, 21.4, 23.99];
for (let y = 2024; y <= 2031; y++) for (let m = 1; m <= 12; m++) {
  const last = new Date(Date.UTC(y, m, 0)).getUTCDate();
  for (const d of [1, 15, last]) { cases.push(row(y, m, d, hours[n % hours.length], rains[n % rains.length], n % 7 === 3)); n++; }
}
cases.push(row(2024, 2, 29, 12.5, 0, false), row(2028, 2, 29, 6, 0.6, true), row(1999, 12, 31, 23.5, 0, false), row(2099, 7, 4, 9, 0, false));
cases.push(row(1970, 1, 2, 12, 0, false), row(2026, 1, 1, 0, 0, false), row(2026, 1, 2, 12, 1, true)); // (hour 36·k: a regime boundary)

const r = (v) => (typeof v === 'number' ? Number(v.toPrecision(15)) : v);
const params = JSON.parse(JSON.stringify({
  formatVersion: 1,
  kind: 'lunden-wind',
  generator: 'tools/unreal-engine/export-wind.mjs',
  source: 'src/config.js WIND; src/windsim.js simWind (the seeded wind when the hour has no real wind)',
  units: { speed: 'm/s', vector: 'web scene x east, z south, downwind' },
  wind: WIND,
  columns: ['year', 'month', 'day', 'hour', 'rain', 'storm', 'x', 'z'],
  series,
  cases,
}, (_, v) => r(v)));

const text = JSON.stringify(params, null, 0).replace(/\],\[/g, '],\n[') + '\n';
if (process.argv.includes('--check')) {
  const have = fs.existsSync(OUT) ? fs.readFileSync(OUT, 'utf8').replace(/\r\n/g, '\n') : '';
  if (have !== text) { console.error(`export-wind: ${path.relative(root, OUT)} is stale; run without --check`); process.exit(1); }
  console.log('export-wind: wind-params.json is current');
} else {
  fs.writeFileSync(OUT, text);
  console.log(`export-wind: wrote ${path.relative(root, OUT)} (${series.length} series, ${cases.length} cases)`);
}
