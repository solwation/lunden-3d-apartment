// #2706: dive-contract.json is current and says what test_river_dive.py relies on (src/swim.js, SWIM.dive, SWIM.air).
//   node --test tools/unreal-engine/tests/dive-contract.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import fs from 'node:fs';

const C = JSON.parse(fs.readFileSync(new URL('../dive-contract.json', import.meta.url), 'utf8'));
const near = (a, b, e = 1e-6) => assert.ok(Math.abs(a - b) < e, `${a} != ${b}`);

test('the contract is current', () => {
  execFileSync(process.execPath, [new URL('../dive-contract.mjs', import.meta.url).pathname, '--check'], { stdio: 'pipe' });
});

test('the air rates: still 1, stroking 1.6, straight upstream 2.4', () => {
  const rate = Object.fromEntries(C.rates.map((r) => [r.name, r.rate]));
  near(rate.still, 1); near(rate.across, C.air.swim); near(rate.downstream, C.air.swim); near(rate.upstream, C.air.upstream);
  near(rate.upstream45, C.air.swim + (C.air.upstream - C.air.swim) * Math.SQRT1_2);
});

test('the dive goes down at the rate to diveMax and back up when released', () => {
  const held = C.diveSequence.filter((s) => s.held), up = C.diveSequence.filter((s) => !s.held);
  near(held[0].depth, C.dive.rate * held[0].t / 60, 1e-9);
  near(Math.max(...held.map((s) => s.depth)), C.reach[0].diveMax, 1e-9);
  assert.ok(up.at(-1).depth < held.at(-1).depth && up.every((s, i) => i === 0 || s.depth <= up[i - 1].depth));
  for (const p of C.reach) near(p.diveMax, Math.max(0, C.swim.eye + p.depth - C.dive.eyeOverBed), 1e-9);
});

test('the air drains under, warns in its last seconds and comes back at the surface', () => {
  const s = C.airSequence;
  assert.ok(s.some((x) => x.warn > 0) && s.every((x) => x.air >= 0 && x.air <= C.air.seconds));
  assert.equal(s.at(-1).air, C.air.seconds);
  for (const x of s.filter((x) => x.phase === 'still')) near(x.air, C.air.seconds - x.t, 1e-6);
});
