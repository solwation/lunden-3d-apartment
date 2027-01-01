// #3528: the flower rug is a choice for Livia's rug only, and things on the floor follow its rectangle while it lies there.
import test from 'node:test';import assert from 'node:assert/strict';import * as THREE from 'three';
import { FURNITURE, LEVELS, RESOURCE_PROFILE } from '../src/config.js';
import * as M from '../src/materialcatalog.js';
import { registerRug, rugLift } from '../src/rugs.js';
const item = FURNITURE.find((i) => i.type === 'rug' && i.print), id = M.RUG_MATERIAL_IDS.find((i) => i.startsWith(`f-rug-1-${item.x}-${item.z}-`));
test('only the rug with the print offers and accepts it', () => {
  assert.deepEqual([item.print.w, item.print.d], [1.33, 1.85]);
  for (const rug of M.RUG_MATERIAL_IDS) {
    assert.equal(M.materialChoices('matta', rug).some((c) => c.id === item.print.choice), rug === id);
    assert.equal(M.validMaterialChoice(rug, 'textile', item.print.choice), rug === id);
  }
  assert.ok(M.validMaterialChoice(id, 'textile', 'original')); assert.ok(!M.validMaterialChoice(id, 'pile', item.print.choice));
  assert.ok(RESOURCE_PROFILE.light.textures.includes(item.print.texture));
});
test('the floor under it follows the shape that lies there', () => {
  const o = new THREE.Object3D(); o.position.set(item.x, LEVELS[1].floor, item.z); registerRug(item, o);
  const lift = (dx, dz) => +rugLift(1, item.x + dx, item.z + dz).toFixed(4);
  assert.deepEqual([lift(0, 0), lift(0.75, 0), lift(0.6, 0.9)], [0.014, 0.014, 0]);
  o.userData.rugForm = item.print; o.userData.rugTop = item.print.h + 0.002;
  assert.deepEqual([lift(0, 0), lift(0.75, 0), lift(0.6, 0.9)], [0.01, 0, 0.01]);
});
