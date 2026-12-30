// #3457: node --test tools/unreal-engine/tests/even-glaze.test.mjs (three 0.170.0 resolvable as 'three')
import test from 'node:test';
import assert from 'node:assert/strict';
import * as THREE from 'three';
import { mug } from '../../../src/foundry-mug.js';
import { evenGlaze } from '../even-glaze.js';

test("a mug's gloss and tint survive without the lookup strip, and a pattern is kept", () => {
  const { material } = mug({ radius: 0.04, height: 0.09, glaze: 'creamware' }).root.getObjectByName('Body');
  assert.equal(material.roughnessMap.channel, 1, 'the glaze strip moved: look at even-glaze.js');
  const plain = evenGlaze(material);
  assert.ok(plain.roughness > 0.05 && plain.roughness < 0.25, `glazed, not matt: ${plain.roughness}`);
  assert.ok(!plain.map && !plain.roughnessMap && !plain.metalnessMap && plain.metalness === material.metalness);
  assert.ok(plain.color.r <= material.color.r && plain.color.r > 0.8 * material.color.r);
  const patterned = material.clone();
  patterned.map = new THREE.Texture();
  assert.equal(evenGlaze(patterned).map, patterned.map);
  assert.equal(evenGlaze(new THREE.MeshStandardMaterial()), null);
});
