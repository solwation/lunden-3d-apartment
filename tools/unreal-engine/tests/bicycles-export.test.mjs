// #2702: bicyclesMeasurements binds each parked bicycle to its web bike and leaves its rack backwards.
//   node --test tools/unreal-engine/tests/bicycles-export.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { bicyclesMeasurements } from '../export-yard-bicycle.js';
import { BICYCLE } from '../../../src/config.js';

const bike = (id, x, z, yaw) => ({ id, yaw, position: { x, y: 0, z } });
const vehicle = (id, area, zone, x, z) => [id, { id, area, zone, feet: [x, 0, z], parts: [{ node: `parked_${id}` }, { node: `parked_${id}_2` }] }];

test('each bike leaves its rack backwards past the rack footprint', () => {
  const vehicles = new Map([vehicle('yard-bicycle-0', 'yard', 'omgivning', 10, 5), vehicle('garage-bicycle-3', 'garage', 'kvarteret', -20, 4),
    vehicle('courtyard-bicycle-1', 'courtyard', 'gard', 2, 2), vehicle('storage-bicycle-0', 'storage', 'kvarteret', 0, 0)]);
  const footprints = [{ id: 'parked_yard_rack_1', area: 'yard', foot: [[9.8, 4.8], [10.5, 4.8], [10.5, 5.2], [9.8, 5.2]] },
    { id: 'parked_garage_rack_2', area: 'garage', foot: [[-21, 3.5], [-19, 3.5], [-19, 4.3], [-21, 4.3]] }];
  const rows = bicyclesMeasurements([bike('yard-0-1', 10, 5, Math.PI), bike('courtyard-1', 2, 2, 0)],
    [bike('garage-2-3', -20, 4, Math.PI / 2)], { vehicles, footprints });
  assert.deepEqual(rows.map(r => [r.id, r.area, r.rack]), [['yard-bicycle-0', 'yard', 'parked_yard_rack_1'],
    ['courtyard-bicycle-1', 'courtyard', null], ['garage-bicycle-3', 'garage', 'parked_garage_rack_2']]);
  const half = Math.max(-BICYCLE.rear, BICYCLE.front) + BICYCLE.radius + .18;
  // yaw π: out is +x; the rack reaches 0.5 m past the feet
  assert.deepEqual(rows[0].departure, [(10 + .5 + half) * 100, 500, 0].map(v => +v.toFixed(3)));
  assert.equal(rows[0].yaw, -180);
  // yaw π/2: out is (−cos, sin) = (0, 1) in web x/z, i.e. Unreal +y; the rack reaches 0.3 m past the feet
  assert.ok(Math.abs(rows[2].departure[1] - (4 + .3 + half) * 100) < .01 && Math.abs(rows[2].departure[0] + 2000) < .01);
  // no rack: only the bike's own length out
  assert.ok(Math.abs(rows[1].departure[0] - (2 - half) * 100) < .01);
  assert.deepEqual(rows[1].parts, ['parked_courtyard-bicycle-1', 'parked_courtyard-bicycle-1_2']);
});

test('the bicycle contract is current', () => {
  execFileSync(process.execPath, [new URL('../bicycle-contract.mjs', import.meta.url).pathname, '--check'], { stdio: 'pipe' });
});
