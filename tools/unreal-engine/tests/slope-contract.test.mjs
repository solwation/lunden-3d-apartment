// #3043: slope-contract.json is current and says what BP_LundenSlopeSlide (python/slope_slide.py) relies on.
//   node --test tools/unreal-engine/tests/slope-contract.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import fs from 'node:fs';

const C = JSON.parse(fs.readFileSync(new URL('../slope-contract.json', import.meta.url), 'utf8'));

test('the contract is current', () => {
  execFileSync(process.execPath, [new URL('../slope-contract.mjs', import.meta.url).pathname, '--check'], { stdio: 'pipe' });
});

test('the web numbers in Unreal cm, and a walkable floor over the steepest slide ground', () => {
  assert.equal(C.unreal.slideSpeedCm, C.walk.slideSpeed * 100);
  assert.equal(C.unreal.slideAccelCm, C.walk.slideAccel * 100);
  assert.ok(C.walk.maxSlope * C.walk.slideOut < C.walk.maxSlope);
  assert.ok(C.unreal.walkableDeg > C.steepestDeg && C.unreal.walkableDeg < 90);
});

test('the upstream zone edge: one value per metre from openX, all north of the split', () => {
  assert.ok(C.unreal.zoneEdgeY.length > 100);
  for (const y of C.unreal.zoneEdgeY) assert.ok(y <= C.unreal.splitY);
});

test('fixtures: steep and between spots slide and stop, gentle spots stay; probes over the zone', () => {
  assert.deepEqual(C.fixtures.map((f) => f.name), ['steep', 'between', 'gentle']);
  const [steep, between, gentle] = C.fixtures;
  for (const f of steep.candidates) assert.ok(f.webSlope >= 1);
  for (const f of between.candidates) assert.ok(f.webSlope > C.walk.maxSlope && f.webSlope < 1);
  for (const f of gentle.candidates) assert.ok(f.webSlope < C.walk.maxSlope && f.travel === 0);
  for (const f of [...steep.candidates, ...between.candidates]) {
    assert.ok(f.travel >= 1 && f.stopsAt > 0);
    assert.equal(Math.max(...f.samples.map((s) => s.v)), C.walk.slideSpeed);
    assert.ok(f.samples.at(-1).at[1] < f.start[1], 'downhill');
  }
  assert.ok(C.probes.length > 300 && C.probes.some((p) => p.slides) && C.probes.some((p) => !p.slides));
});
