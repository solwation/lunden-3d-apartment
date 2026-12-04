import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { PADDOCK, PLAYER } from '../../../src/config.js';
import { fenceSegments, insideFence, stile, stileWalls } from '../../../src/paddockgeo.js';
import { stileSurface } from '../../../src/farwalk.js';
import { onParkPath, parkDeckAt } from '../../../src/riverpark.js';
import { exportPaddock } from '../export-paddock.js';
import { validate } from '../json-schema.mjs';

const schema = JSON.parse(readFileSync(new URL('../../../shared/schema/node-extras.schema.json', import.meta.url)));
const { vertexColor } = JSON.parse(readFileSync(new URL('../material-map.json', import.meta.url)));
const { root, rows } = exportPaddock(1, (material, name) => Object.assign(material, { name }));
const middle = (a, b) => a.map((value, i) => (value + b[i]) / 2);
const centerLine = ({ foot: [a, b, c, d] }) => [...middle(a, d), ...middle(b, c)];
const route = new Map(rows.route.map(point => [point.name, point.web]));

test('the exported render mesh retains vertex colors and hands collision off to the web blockers', () => {
  const mesh = root.getObjectByName(rows.mesh);
  assert.equal(mesh.userData.noCollision, true);
  assert.equal(mesh.material.vertexColors, true);
  assert.match(mesh.material.name, new RegExp(vertexColor.match));
  assert.deepEqual(mesh.userData.materialKeys, [mesh.material.name]);
  assert.equal(mesh.geometry.getAttribute('position').count, mesh.geometry.getAttribute('color').count);
  assert.equal(root.children.length, rows.blockers.length + 1);
  assert.equal(new Set(rows.blockers.map(row => row.id)).size, rows.blockers.length);
  root.traverse(node => assert.deepEqual(validate(node.userData, schema), [], node.name));
  for (const row of rows.blockers) {
    const blocker = root.getObjectByName(row.id);
    assert.equal(blocker.userData.kind, 'collision');
    assert.equal(blocker.userData.noCollision, undefined);
  }
  assert.ok(insideFence(rows.shelter.web[0], rows.shelter.web[2]));
  assert.ok(insideFence(rows.trough.web[0], rows.trough.web[2]));
});

test('the gate and fence preserve the gap and both stile sides', () => {
  const fence = rows.blockers.filter(row => row.id === 'paddock-gate' || row.id.startsWith('paddock-fence-'));
  const sides = rows.blockers.filter(row => row.id.startsWith('paddock-stile-side-'));
  assert.deepEqual(fence.map(centerLine), fenceSegments());
  assert.deepEqual(sides.map(centerLine), stileWalls());
  const gate = fence.find(row => row.id === 'paddock-gate');
  const [x0, z0, x1, z1] = centerLine(gate);
  assert.deepEqual([rows.gate.web[0], rows.gate.web[2]], middle([x0, z0], [x1, z1]));
  assert.ok(gate.top - gate.base > 1.4);
});

test('the route uses both mapped park paths and bridge before climbing inside', () => {
  const plan = name => [route.get(name)[0], route.get(name)[2]];
  assert.ok(onParkPath(...plan('north path')));
  assert.ok(onParkPath(...plan('south path approach')));
  assert.equal(parkDeckAt(...plan('timber bridge')), route.get('timber bridge')[1]);
  assert.ok(!insideFence(...plan('stile approach')));
  assert.ok(insideFence(...plan('inside paddock')));
  const treads = rows.blockers.filter(row => row.id.startsWith('paddock-stile-tread-'));
  assert.equal(treads.length, 5);
  assert.ok(PADDOCK.stile.rise < PLAYER.stepUp);
  for (const [i, row] of treads.entries()) {
    const [x, y, z] = route.get(`stile tread ${i + 1}`);
    const center = middle(row.foot[0], row.foot[2]);
    assert.ok(Math.hypot(center[0] - x, center[1] - z) < 1e-8);
    assert.equal(row.top, y);
    assert.equal(row.top, stileSurface(x, z));
    assert.ok(Math.abs((x - stile.x) * stile.tx + (z - stile.z) * stile.tz) < 1e-8);
  }
});
