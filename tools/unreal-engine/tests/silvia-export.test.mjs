import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import * as THREE from 'three';
import { LIGHTING } from '../../../src/config.js';
import { ceilingAt, Pendant } from '../../../src/pendants.js';
import { isInnerShade, kitchenReflection, silviaBackFaces, silviaReflection, silviaSource } from '../export-silvia.js';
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

// #3423: the kitchen's copper pendants: one white inside on the copper's own surface, turned inwards by the export
const three = LIGHTING.pendants.find(item => item.style === 'copper3'), kitchen = new THREE.Group();
const dining = { mats: [], lamps: [{ shade: LIGHTING.shades.silvia }] };
Lights.prototype.copperPendants.call(source, kitchen, dining, three, ceilingAt(three.level, three.x, three.z), new THREE.MeshStandardMaterial());
const shades = kitchen.children.filter(mesh => isInnerShade(mesh.name, mesh.material));
assert.equal(shades.length, 1);
const back = silviaBackFaces(shades[0].geometry), at = back.attributes.position, up = back.attributes.normal;
let inward = 0, outward = 0;
for (let i = 0; i < at.count; i++) { // the shades hang in a row along z: which side of its own shade's axis does a normal point to?
  const side = Math.round((at.getZ(i) - three.z) / three.arm), dx = at.getX(i) - three.x, dz = at.getZ(i) - three.z - side * three.arm;
  const facing = dx * up.getX(i) + dz * up.getZ(i);
  if (facing < -1e-6) inward++; else if (facing > 1e-6) outward++;
}
assert.ok(inward > 200 && outward < inward * 0.05, `${inward} normals point inwards, ${outward} outwards`);
console.log('Silvia: actual shade geometry and nested pendant source binding PASS; copper pendants: insides face inwards PASS');

// #2758: find the merged outside of the three pendants even with both kinds of copper in the scene.
group.add(kitchen);
const kitchenCopper = silviaSource(source.copper, group, 'kopparlamporna');
assert.equal(kitchenCopper, source.copper[1]);
assert.equal(silviaSource(source.copper, group), source.copper[0]);
assert.equal(kitchenCopper.material.envMap, material.envMap);
assert.equal(kitchenCopper.material.side, THREE.FrontSide);
const data = { ...lights, kitchenCopper };
lights.materialNodes.set(kitchenCopper.material, ['kitchen-outside']);
lights.materialKeys.set(kitchenCopper.material, ['std_c8845e_r22_m90']);
lights.exportedPoolLamps.set(dining.lamps[1], { id: 'kitchen-lamp' });
const kitchenRow = kitchenReflection(data);
assert.deepEqual(validate(kitchenRow, schema.properties.site.properties.kitchenReflection, schema), []);
assert.equal(kitchenRow.node, 'kitchen-outside');
assert.equal(kitchenRow.lamp, 'kitchen-lamp');
assert.equal(kitchenRow.materialKey, 'std_c8845e_r22_m90');
assert.deepEqual(silviaReflection(data), row);
dining.lamps.push(dining.lamps[1]);
assert.throws(() => kitchenReflection(data), /Missing unique kitchen copper/);
console.log('Copper: both switched reflection bindings PASS');
