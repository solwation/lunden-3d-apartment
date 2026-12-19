// #2945: node tools/unreal-engine/gull-day-test.mjs — the gulls' rows on a small synthetic site (the real site needs the export
// page's world): the app's Birds give ten gulls, the low ones land on roof and bank spots through a day, and every check pose comes
// from the web's own GullRoost and circle.
import test from 'node:test';
import assert from 'node:assert/strict';
import { Roofs } from '../../src/roofs.js';
import { BIRDS } from '../../src/config.js';
import { gullRows, GULL_DAY } from './gull-day.mjs';

const roofs = new Roofs([{ id: 'hip', x0: -60, x1: -30, z0: 10, z1: 30, poly: [[-60, 10], [-30, 10], [-30, 30], [-60, 30]], y: (x, z) => 12 + 3 * (1 - Math.abs(z - 20) / 10) },
  { id: 'flat', x0: 0, x1: 20, z0: 40, z1: 60, y: 10 }], []);
const src = { crowns: [], roofs, rails: [], bank: [{ x: -20, y: 1, z: 80 }, { x: -10, y: 1, z: 85 }, { x: 5, y: 1.2, z: 90 }],
  groundY: () => 0, topAt: (x, z) => roofs.topAt(x, z), clear: () => true, groundOk: () => true, patches: () => [] };

test('the gulls circle and the low ones land through the day', () => {
  const rows = gullRows(src);
  assert.equal(rows.gulls.length, BIRDS.count);
  const low = rows.gulls.filter((g) => !g.high);
  assert.equal(low.length, BIRDS.count - BIRDS.high);
  assert.ok(rows.spots >= 3, `spots ${rows.spots}`);
  for (const g of low) {
    assert.ok(g.cycles.length > 200, `${g.cycles.length} cycles`);
    for (const c of g.cycles) assert.ok(c.t0 < c.land && c.land < c.up && c.up < c.end && c.t0 < GULL_DAY);
  }
  assert.ok(low.some((g) => g.cycles.some((c) => c.kind === 'bank')) && low.some((g) => g.cycles.some((c) => c.kind === 'roof')));
  const stand = rows.checks.find((c) => c.what === 'stand');
  assert.ok(stand.standing && stand.fold === 1);
  console.log(JSON.stringify({ spots: rows.spots, cycles: low.map((g) => g.cycles.length), checks: rows.checks.length, bytes: JSON.stringify(rows).length }));
});
