import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { COURTYARD, PLAYROOM, PLAYER } from '../../../src/config.js';
import { clubhouseLayout, clubhouseWallBoxes } from '../../../src/clubhousefinish.js';
import { clubhouseMeasurements } from '../export-clubhouse.js';
import { validate } from '../json-schema.mjs';
import { importClosure } from '../sources.mjs';

const model = clubhouseMeasurements();
const schema = JSON.parse(readFileSync(new URL('../../../shared/schema/measurements.schema.json', import.meta.url), 'utf8'));

test('the standard export measures the real clubhouse walls and keeps the existing shared-world coordinates', () => {
  assert.deepEqual(validate(model, schema.properties.interaction.properties.clubhouse, schema), []);
  assert(importClosure().includes('tools/unreal-engine/export-clubhouse.js'));
  assert(importClosure().includes('src/clubhousefinish.js'));
  assert.equal(model.boxes.filter(part => part.role === 'wall').length, clubhouseWallBoxes(clubhouseLayout()).length);
  assert.equal(model.boxes.filter(part => part.role === 'chairSeat').length,
    PLAYROOM.furniture.cinema.seat.rowX.length * PLAYROOM.furniture.cinema.seat.z.length);
  model.boxes.forEach(part => assert(part.min.every((pos, axis) => pos < part.max[axis]), part.role));
  const [outsideX, outsideY] = model.outside;
  assert.equal(outsideX, (COURTYARD.playhouse.x0 + COURTYARD.playhouse.x1) * 50);
  assert.equal(outsideY, (COURTYARD.playhouse.z0 - PLAYROOM.outside) * 100);
  assert.equal(model.entrance.center[1], Math.round((COURTYARD.playhouse.z0 - .12) * 100));
  assert.equal(model.arrived[0], PLAYROOM.x * 100);
  assert.equal(model.arrived[1], PLAYROOM.z * 100 + (PLAYROOM.d / 2 - PLAYROOM.standOff) * 100);
  assert.deepEqual(model.signs.map(s => s.text), ["LET'S PLAY!", 'BIO', 'BILJARD', 'SPEL', 'NÖDUTGÅNG']);
});

test('the measured clubhouse keeps the hall, BIO doorway and central aisle clear of blocking geometry', () => {
  const waypoints = [[0, 445], [-600, 330], [-600, 95], [-760, 95], [-760, -160], [-600, -160]];
  const obstacles = model.boxes.filter(b => b.blocks && b.min[2] < PLAYER.headroom * 100 && b.max[2] > 0);
  const playerRadius = PLAYER.radius * 100;
  const clear = (x, y) => obstacles.every(({ min, max }) => {
    const dx = Math.max(min[0] - x, 0, x - max[0]), dy = Math.max(min[1] - y, 0, y - max[1]);
    return Math.hypot(dx, dy) >= playerRadius;
  });
  for (let i = 1; i < waypoints.length; i++) {
    const [a, b] = [waypoints[i - 1], waypoints[i]];
    for (let step = 0; step <= 100; step++) {
      const t = step / 100;
      const [x, y] = a.map((v, axis) => v + (b[axis] - v) * t + [PLAYROOM.x, PLAYROOM.z][axis] * 100);
      assert(clear(x, y), `blocked walking clearance near ${x},${y}`);
    }
  }
  assert(!clear(PLAYROOM.x * 100 - 485, PLAYROOM.z * 100 + PLAYROOM.clubhouse.front * 100),
    'the route must be through the opening, not through the partition');
});
