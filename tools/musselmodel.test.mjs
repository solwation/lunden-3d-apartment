// Foundry's blue mussel in the river's frame (#3559): node --test tools/musselmodel.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { MUSSELS as C } from '../src/config.js';
import { crackedGeometry, musselGeometry, musselMaterial } from '../src/musselmodel.js';
const near = (a, b, d = .012) => assert.ok(Math.abs(a - b) <= d, `${a} is not ${b}`), tris = (g) => (g.index ?? g.attributes.position).count / 3;
test('1 long, hinge at -x, the seam at y 0, as thick as the bed expects', () => {
  for (const light of [false, true]) { const { min, max } = musselGeometry(light).boundingBox; near(min.x, -.5); near(max.x, .5); near(max.y, -min.y, 1e-6); near(max.y - min.y, C.shape.thick); }
});
test('cracked, its lower valve lies where the closed one lay and the upper one stands open', () => {
  for (const light of [false, true]) { const shut = musselGeometry(light).boundingBox, open = crackedGeometry(light).boundingBox; near(open.min.y, shut.min.y, 1e-6); assert.ok(open.max.y > 2.5 * shut.max.y); }
});
test('the bed is cheap and one material draws them all', () => {
  assert.ok(tris(musselGeometry(true)) <= 200 && tris(musselGeometry()) <= 1600 && tris(crackedGeometry()) <= 3200); assert.ok(musselMaterial().vertexColors);
  for (const g of [musselGeometry(true), crackedGeometry()]) for (const k of ['position', 'normal', 'color']) assert.ok(g.attributes[k], k);
});
