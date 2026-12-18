// Compare the real lookup with a Git baseline, including its joined upstream
// segment, station ties, fall, banks and normals. Node 24, Three r170.
import assert from 'node:assert/strict';
import { registerHooks } from 'node:module';
import { execFileSync } from 'node:child_process';
import { SITE } from '../src/config.js';
import { riverPath, riverAt } from '../src/riverbridge.js';
import { finishStartupCaches } from '../src/startupcache.js';

const rev = process.argv[2] ?? 'ceba27cf8515db4c793b21a21d0773e4191dfac7';
const source = execFileSync('git', ['show', rev + ':src/riverbridge.js'], { encoding: 'utf8' });
const reference = new URL('../src/riverbridge.js?reference', import.meta.url).href;
const hook = registerHooks({
  load(url, context, next) {
    return url === reference ? { format: 'module', source, shortCircuit: true } : next(url, context);
  },
});
const { riverAt: original } = await import(reference);
hook.deregister();

const points = [];
for (const [x, z] of [SITE.river.upstream.boundary, ...riverPath]) {
  for (const dx of [-1e-8, 0, 1e-8]) for (const dz of [-1e-8, 0, 1e-8]) points.push([x + dx, z + dz]);
}
for (let j = 0; j < 32000; j++) points.push([((j * 373) % 16729) * .05 - 415, ((j * 751) % 19727) * .04 - 262]);
for (const mode of ['startup', 'live']) {
  if (mode === 'live') finishStartupCaches();
  for (const [x, z] of points) assert.deepEqual(riverAt(x, z), original(x, z));
  console.log(mode, points.length, 'identical records');
}

// Alternate order and omit the first pair. Timing is diagnostic only.
const times = new Map([[original, []], [riverAt, []]]);
for (let round = 0; round < 8; round++) {
  for (const sample of round % 2 ? [riverAt, original] : [original, riverAt]) {
    const start = performance.now();
    let sum = 0;
    for (const [x, z] of points) sum += sample(x, z).distance;
    const elapsed = performance.now() - start;
    assert(Number.isFinite(sum));
    if (round) times.get(sample).push(elapsed);
  }
}
for (const [sample, runs] of times) {
  console.log(sample === original ? rev : 'candidate', runs.sort((a, b) => a - b)[3].toFixed(2), 'ms median');
}
