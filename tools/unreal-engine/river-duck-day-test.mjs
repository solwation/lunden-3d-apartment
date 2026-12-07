// #2662: the baked mallard day on the web's analytic river ground (src/riverbridge.js riverGround), as ducklifetest.mjs uses.
import assert from 'node:assert/strict';
import { riverGround } from '../../src/riverbridge.js';
import { DUCK_CLIPS, duckDay } from './river-duck-day.mjs';
import { DUCK_LIFE } from '../../src/config.js';

const t0 = Date.now();
const day = duckDay((x, z) => riverGround(x, z, 0));
const seconds = (Date.now() - t0) / 1000;
assert.equal(day.birds.length, 4);
const at = (d, hour) => { let k = 0; while (k + 1 < d.times.length && d.times[k + 1] <= hour * 3600) k++; return k; };
const share = {};
for (const b of day.birds) {
  const d = b.day;
  assert.equal(d.times[0], 0); assert.equal(d.times.at(-1), day.daySeconds);
  assert(d.times.every((t, i) => !i || t > d.times[i - 1]), 'keys strictly ascending');
  for (const h of [0, 2, 23]) assert.equal(DUCK_CLIPS[d.clip[at(d, h)]], 'sleep', `bird ${b.id} sleeps at ${h}:00`);
  assert.notEqual(DUCK_CLIPS[d.clip[at(d, 12)]], 'sleep', `bird ${b.id} is awake at noon`);
  assert(Math.hypot(...d.cm[0].map((v, c) => v - d.cm.at(-1)[c])) < 2 * DUCK_LIFE.arrive * 100, `bird ${b.id} midnight to midnight on the same roost`);
  for (let i = 0; i + 1 < d.times.length; i++) share[DUCK_CLIPS[d.clip[i]]] = (share[DUCK_CLIPS[d.clip[i]]] ?? 0) + d.times[i + 1] - d.times[i];
}
for (const name of ['sleep', 'dabble', 'preen', 'shake', 'swim', 'waddle', 'idle']) assert(share[name] > 0, `the day shows ${name}`);
const keys = day.birds.reduce((n, b) => n + b.day.times.length, 0);
console.log(`river duck day: ${keys} keys for ${day.birds.length} birds in ${seconds.toFixed(1)} s;`,
  Object.entries(share).map(([k, v]) => `${k} ${(v / 3600 / 4).toFixed(2)} h`).join(', '));
