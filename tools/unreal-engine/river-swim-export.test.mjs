import assert from 'node:assert/strict';
import test from 'node:test';
import { FISHING, SWIM, WALK } from '../../src/config.js';
import { deckAt, riverAt, waterYAt } from '../../src/riverbridge.js';
import { slopeAt, surfaceY, swimWater } from '../../src/farwalk.js';
import { swimVelocity } from '../../src/swim.js';
import { riverSwimMeasurements } from './export-river-swim.js';
import { unrealToWeb } from './coordinates.mjs';

const rows = riverSwimMeasurements();
const points = fraction => rows.startCm.map((v, k) => v + (rows.endCm[k] - v) * fraction);
const across = (point, distance) => unrealToWeb(point.map((v, k) => v + rows.crossStream[k] * distance));

test('the existing river gives the exported centre, wet strip and a walkable dry exit on each bank', () => {
  for (let i = 0; i <= 20; i++) {
    const point = points(i / 20);
    const [x, y, z] = unrealToWeb(point);
    const current = swimVelocity(0, 0, 0, riverAt(x, z));
    assert.ok(Math.abs(y - waterYAt(x, z)) < .00015);
    assert.deepEqual(rows.downstream.map((n, k) => n * SWIM.current).slice(0, 2), [current.x, current.z]);
    for (const [k, sign] of [[0, -1], [1, 1]]) {
      const [wetX, , wetZ] = across(point, sign * (rows.wetHalfCm - 2));
      assert.ok(swimWater(wetX, wetZ));
      const [bankX, , bankZ] = across(point, sign * rows.bankOffsetCm[k]);
      assert.ok(!swimWater(bankX, bankZ));
      assert.equal(deckAt(bankX, bankZ), null);
      assert.ok(surfaceY(bankX, bankZ, y) >= y + WALK.bankDry);
      assert.ok(slopeAt(bankX, bankZ, y).s <= WALK.maxSlope * WALK.slideOut);
      assert.ok(rows.bankOffsetCm[k] - rows.wetHalfCm < rows.exitReachCm);
    }
  }
});

test('the local swim reach leaves the fishing rods and the road deck outside the swim controller', () => {
  const start = rows.startCm;
  const span = (p) => rows.downstream.reduce((sum, a, i) => sum + a * (p[i] - start[i]), 0);
  assert.ok(span([100 * FISHING.home.x, 100 * FISHING.home.z, 0]) > span(rows.endCm));
  for (const [x, z] of [[23.8, 109.4], [23.8, 121]]) {
    assert.notEqual(deckAt(x, z), null);
    assert.ok(span([x * 100, z * 100, 0]) > span(rows.endCm));
  }
  assert.equal(rows.entryDepthCm, WALK.waterDepth * 100);
  assert.equal(rows.eyeCm, SWIM.eye * 100);
  assert.equal(rows.strokeCmPerSec, SWIM.speed * 100);
});
