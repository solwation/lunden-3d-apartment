// #1765, #3556: the river's fish on Foundry's model (src/riverfishmodel.js), caught and swimming. No browser.
//   node --test tools/caughtfishtest.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import * as THREE from 'three';
import { RIVER_FISH as C } from '../src/config.js';
import { caughtFishGeometry, riverFishGeometry, RiverFishBodies } from '../src/riverfishmodel.js';

const finite = (g) => Object.values(g.attributes).every((a) => a.array.every(Number.isFinite));
test('every species has its own caught body, one long, in two levels', () => {
  const heights = {};
  for (const { name } of C.species) for (const [far, most] of [[false, 5600], [true, 520]]) {
    const g = caughtFishGeometry(name, far), b = g.boundingBox;
    assert.equal(caughtFishGeometry(name, far), g, 'shared'); assert.ok(finite(g)); assert.equal(g.groups.length, 0);
    assert.ok(g.index.count / 3 <= most, `${name}: ${g.index.count / 3} triangles`);
    assert.ok(Math.abs(b.min.z + .5) < .02 && Math.abs(b.max.z - .5) < .02, `${name}: ${b.min.z} to ${b.max.z}`);
    assert.ok(b.max.x - b.min.x < b.max.y - b.min.y, 'narrower than it is high'); assert.deepEqual(Object.keys(g.morphAttributes), []);
    assert.ok(g.userData.lum > .1 && g.userData.lum < .8, 'a mean shade for the cooking'); heights[name] = b.max.y - b.min.y;
  }
  assert.ok(heights.braxen > heights.mört && heights.ål < heights.gädda && heights.gädda < heights.öring);
});
test('a swimming fish has its species\' real length and bends its tail, not its nose', () => {
  for (const { name, len } of C.species) {
    const g = riverFishGeometry(name), p = g.attributes.position, [a] = g.morphAttributes.position; let lo = 0, hi = 0;
    for (let i = 0; i < p.count; i++) { if (p.getZ(i) < p.getZ(lo)) lo = i; if (p.getZ(i) > p.getZ(hi)) hi = i; }
    assert.ok(Math.abs(p.getZ(hi) - p.getZ(lo) - len) < .03 * len, name); assert.ok(Math.abs(a.getX(hi)) < 1e-3 * len && Math.abs(a.getX(lo)) > .05 * len, name); assert.ok(g.index.count / 3 <= 520);
  }
});
test('the river shows each fish once, in its own species, and nothing when none is there', () => {
  const r = new RiverFishBodies(), m = new THREE.Matrix4(), tint = new THREE.Color(1, 1, 1);
  for (let k = 0; k < 2; k++) {
    r.clear(); for (let i = 0; i < C.count; i++) r.put(k ? 4 : i % 2, m.makeTranslation(i, 0, 0), tint, i / C.count, i, .5); r.flush();
    assert.equal(r.count, C.count); assert.deepEqual(r.children.map((c) => c.visible), C.species.map((_, i) => k ? i === 4 : i < 2));
  }
  const last = r.children[4]; last.getMatrixAt(17, m); assert.equal(m.elements[12], 17); assert.ok(Math.abs(last.geometry.attributes.aDeep.getX(17) - 17 / C.count) < 1e-6);
  const pose = { morphTargetInfluences: [0, 0] }; last.getMorphAt(17, pose); assert.ok(Math.abs(pose.morphTargetInfluences[0] - .5 * Math.cos(17)) < 1e-6);
  r.clear(); r.flush(); assert.equal(r.count, 0); assert.ok(r.children.every((c) => !c.visible));
});
