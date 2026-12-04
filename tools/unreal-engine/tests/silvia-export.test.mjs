import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import * as THREE from 'three';
import { LIGHTING } from '../../../src/config.js';
import { ceilingAt, Pendant } from '../../../src/pendants.js';
import { silviaBackFaces, silviaReflection, silviaSource } from '../export-silvia.js';
import { validate } from '../json-schema.mjs';

// Let roomEnv create its same Three texture without allocating a browser or canvas renderer.
const gradient = () => ({ addColorStop() {} });
const paint = new Proxy({ createLinearGradient: gradient, createRadialGradient: gradient,
  getImageData: (_x, _y, w, h) => ({ data: new Uint8ClampedArray(w * h * 4) }) }, {
  get: (target, key) => target[key] ?? (() => {}),
});
globalThis.document = { createElement: () => ({ getContext: () => paint }) };
const { Lights } = await import('../../../src/lights.js');
const spec = LIGHTING.pendants.find(item => item.style === 'silvia');
const room = { mats: [], lamps: [] }, source = { copper: [] };
const hold = new THREE.Group();
Lights.prototype.silviaPendant.call(source, hold, room, spec, ceilingAt(spec.level, spec.x, spec.z));
const pendant = new Pendant(spec, room, hold, room.lamps, {});
const group = new THREE.Group();
group.add(pendant.object);
assert.equal(group.children.some(mesh => mesh.name === 'silvialampan'), false);
const outsider = { material: new THREE.MeshStandardMaterial(), room: { lamps: [] } };
assert.equal(silviaSource([outsider, ...source.copper], group), source.copper[0]);

const outer = pendant.parts.find(({ mesh }) => mesh.material === source.copper[0].material).mesh;
const inner = pendant.parts.find(({ mesh }) => mesh.material.side === THREE.BackSide).mesh;
assert.equal(inner.geometry, outer.geometry);
const random = Math.random;
const flipped = silviaBackFaces(inner.geometry);
assert.equal(Math.random, random);
assert.deepEqual(flipped.attributes.position.array, inner.geometry.attributes.position.array);
for (let i = 0; i < flipped.index.count; i += 3) {
  const original = inner.geometry.index.array;
  assert.deepEqual([...flipped.index.array.subarray(i, i + 3)], [original[i], original[i + 2], original[i + 1]]);
}
const originalNormals = outer.geometry.attributes.normal;
for (let i = 0; i < originalNormals.count; i++) {
  const x = originalNormals.getX(i), y = originalNormals.getY(i), z = originalNormals.getZ(i);
  assert.equal(flipped.attributes.normal.getX(i), x || y || z ? -x : -1);
  assert.equal(flipped.attributes.normal.getY(i), -y);
  assert.equal(flipped.attributes.normal.getZ(i), -z);
}

const material = outer.material;
const lights = { silvia: silviaSource(source.copper, group),
  materialNodes: new Map([[material, ['silvia-copper']]]), materialKeys: new Map([[material, ['silvia-pbr']]]),
  exportedPoolLamps: new Map([[room.lamps[0], { id: 'silvia-room-lamp' }]]) };
const row = silviaReflection(lights);
const { node, materialKey, lamp } = row;
assert.deepEqual([node, materialKey, lamp], ['silvia-copper', 'silvia-pbr', 'silvia-room-lamp']);
const schema = JSON.parse(readFileSync(new URL('../../../shared/schema/measurements.schema.json', import.meta.url)));
assert.deepEqual(validate(row, schema.properties.site.properties.silviaReflection, schema), []);
assert.throws(() => silviaReflection({ ...lights, materialNodes: new Map([[material, ['a', 'b']]]) }), /Missing unique Silvia/);
console.log('Silvia: actual shade geometry and nested pendant source binding PASS');
