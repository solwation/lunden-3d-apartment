// #2662: the baked mallard day on the web's analytic river ground (src/riverbridge.js riverGround), as ducklifetest.mjs uses.
import assert from 'node:assert/strict';
import { riverGround } from '../../src/riverbridge.js';
import { DUCK_CLIPS, duckDay } from './river-duck-day.mjs';
import { DUCK_LIFE, DUCKS } from '../../src/config.js';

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
for (const name of ['sleep', 'dabble', 'upend', 'preen', 'shake', 'stroke', 'waddle', 'idle']) assert(share[name] > 0, `the day shows ${name}`);
// #2943: the mates greet each other (hearts on the female's row), the birds call by day and are quiet at night
const hearts = day.birds.reduce((n, b) => n + b.hearts.length, 0), calls = day.birds.map((b) => b.calls);
assert(hearts > 0, 'the pairs greet each other during the day');
for (const b of day.birds) {
  assert.equal(b.hearts.length, b.heartCm.length);
  if (!b.female) assert.equal(b.hearts.length, 0, 'the female carries the pair\'s hearts');
}
const all = calls.flat().sort((a, b) => a - b);
assert(all.length > 0 && all.every((t, i) => !i || t - all[i - 1] >= 2.99), 'calls keep the flock quack cooldown');
const night = all.filter((t) => t < 4 * 3600).length, noon = all.filter((t) => t >= 11 * 3600 && t < 15 * 3600).length;
assert(noon > 5 * night, `quiet at night (${night} calls 0-4, ${noon} calls 11-15)`);
// #3193: the baked day runs at the web's own pace: a swimming bird covers no more than DUCKS.swimSpeed m/s, a catching-up
// mate DUCKS.social.catchup times that (1.15 m/s; 1.2 times too fast was 1.38)
let fastest = 0;
for (const b of day.birds) {
  const d = b.day;
  for (let i = 0; i + 1 < d.times.length; i++) {
    if (DUCK_CLIPS[d.clip[i]] !== 'stroke' || d.times[i + 1] - d.times[i] < 2) continue;
    const [a, c] = [d.cm[i], d.cm[i + 1]];
    fastest = Math.max(fastest, Math.hypot(c[0] - a[0], c[1] - a[1]) / 100 / (d.times[i + 1] - d.times[i]));
  }
}
assert(fastest > 0.5 * DUCKS.swimSpeed && fastest <= DUCKS.swimSpeed * DUCKS.social.catchup * 1.01, `swims at ${fastest.toFixed(3)} m/s, the web ${DUCKS.swimSpeed}`);
// #3179: the lure's habitat grid holds every baked place of the birds (inside, and on the surface the bird stands on)
const G = day.lure.grid, codeAt = ([x, y]) => G.code[Math.round((x - G.x0Cm) / G.cellCm) + Math.round((y - G.y0Cm) / G.cellCm) * G.nx];
assert.equal(G.z.length, G.nx * G.ny); assert.equal(G.code.length, G.nx * G.ny);
let outside = 0, places = 0;
for (const b of day.birds) for (const cm of b.day.cm) { places++; if (!codeAt(cm)) outside++; }
assert(outside / places < 0.02, `the habitat grid misses ${outside} of ${places} baked places`);
assert(G.code.includes(1) && G.code.includes(2), 'the grid has bank and water');
const keys = day.birds.reduce((n, b) => n + b.day.times.length, 0);
console.log(`river duck day: ${keys} keys for ${day.birds.length} birds in ${seconds.toFixed(1)} s, ${hearts} greetings, ${all.length} calls, swims at most ${fastest.toFixed(3)} m/s, lure grid ${G.nx} x ${G.ny} (${outside} of ${places} places off it);`,
  Object.entries(share).map(([k, v]) => `${k} ${(v / 3600 / 4).toFixed(2)} h`).join(', '));
