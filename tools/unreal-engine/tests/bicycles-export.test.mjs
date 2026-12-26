// #2702: bicyclesMeasurements binds each parked bicycle to its web bike and leaves its rack backwards.
//   node --test tools/unreal-engine/tests/bicycles-export.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import * as THREE from 'three';
import { splitBicycleBatches } from '../export-parked-vehicles.js';
import { bicyclesMeasurements } from '../export-yard-bicycle.js';
import { BICYCLE } from '../../../src/config.js';

const bike = (id, x, z, yaw) => ({ id, yaw, position: { x, y: 0, z } });
const vehicle = (id, area, zone, x, z) => [id, { id, area, zone, feet: [x, 0, z], parts: [{ node: `parked_${id}` }, { node: `parked_${id}_2` }] }];

test('each bike leaves its rack backwards past the rack footprint', () => {
  const vehicles = new Map([vehicle('yard-bicycle-0', 'yard', 'omgivning', 10, 5), vehicle('garage-bicycle-3', 'garage', 'kvarteret', -20, 4),
    vehicle('courtyard-bicycle-1', 'courtyard', 'gard', 2, 2)]);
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

test('a storage cage bike leaves through its door and goes back (#2357)', () => {
  const vehicles = new Map([vehicle('storage-bicycle-0', 'storage', 'kvarteret', -3.9, 5.25)]);
  // a cage whose front is its north side (out = -z), the bike 0.45 m inside it, lying east-west (yaw 0)
  const stored = { ...bike('storage-cage-12', -3.9, 5.25, 0), extractDir: { x: 0, y: 0, z: -1 }, restoreOnDismount: true,
    cageDoor: { hx: -4.65, hz: 4.8 }, pick: { position: { x: -3.9, y: 0.525, z: 5.25 } }, partial: false };
  const [row] = bicyclesMeasurements([], [], { vehicles, footprints: [] }, [stored]);
  assert.equal(row.area, 'storage');
  assert.equal(row.cageDoor, 'door_garage_cage_xm465_z480');
  assert.equal(row.restore, true);
  assert.equal(row.rack, null);
  // across its own axis: 0.45 m to the front line, the radius and 0.18 m
  const out = .45 + BICYCLE.radius + .18;
  assert.ok(Math.abs(row.departure[1] - (5.25 - out) * 100) < .01 && Math.abs(row.departure[0] + 390) < .01);
  assert.deepEqual(row.pick, [-390, 525, 52.5]);
  assert.throws(() => bicyclesMeasurements([], [], { vehicles, footprints: [] }, [{ ...stored, cageDoor: null }]), /cage door/);
});

test('the bicycle contract is current', () => {
  execFileSync(process.execPath, [new URL('../bicycle-contract.mjs', import.meta.url).pathname, '--check'], { stdio: 'pipe' });
});

test('bike ranges have independent triangles and the rack keeps the unowned triangles', () => {
  const rack = new THREE.Mesh(new THREE.BufferGeometry());
  const vertices = Float32Array.from({ length: 36 }, (_, i) => i);
  rack.geometry.setAttribute('position', new THREE.BufferAttribute(vertices, 3));
  rack.geometry.setAttribute('color', new THREE.BufferAttribute(new Uint8Array(36).fill(60), 3, true));
  const root = new THREE.Group();
  root.position.set(1, 2, 3);
  root.add(rack);
  rack.position.x = 5;
  root.updateMatrixWorld(true);
  rack.userData.garageBikeLod = { hi: rack }; // the near web mesh has a circular LOD reference
  const first = { vehicle: { id: 'garage-bicycle-0', area: 'garage' }, start: 0, count: 3 };
  const second = { vehicle: { id: 'garage-bicycle-1', area: 'garage' }, start: 6, count: 3 };
  const meshes = new Map([[rack, { zone: 'kvarteret', instances: new Map([[undefined, [second, first]]]) }]]);
  splitBicycleBatches(meshes);
  assert.equal(meshes.get(rack).rackBody, first.vehicle.id);
  assert.deepEqual([...rack.geometry.attributes.position.array], [...vertices.slice(9, 18), ...vertices.slice(27)]);
  assert.equal(root.children.length, 3);
  for (const [part, row] of [[root.children[1], first], [root.children[2], second]]) {
    assert.deepEqual(meshes.get(part).instances.get(undefined), [{ ...row, start: 0 }]);
    assert.deepEqual([...part.geometry.attributes.position.array], [...vertices.slice(row.start * 3, (row.start + row.count) * 3)]);
    assert.equal(part.geometry.attributes.color.normalized, true);
    assert.equal(part.material, rack.material);
    assert.deepEqual(part.matrixWorld.elements, rack.matrixWorld.elements);
  }
});
