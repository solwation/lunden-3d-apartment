// #3250: the bow at home lies inside its cushion box (src/bow.js on src/patio.js dynbox), clear of the end walls, the bottom
// and the lid; Unreal takes the same pose through the export (export-bow.js).
//   node --test tools/unreal-engine/tests/bow-box.test.mjs
import * as THREE from 'three';
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { dynbox } from '../../../src/patio.js';
import { Bow } from '../../../src/bow.js';

test('the bow lies inside the box\'s walls, above its bottom and under its lid', () => {
  const box = dynbox({ type: 'dynbox', inside: 'bow' });
  box.position.set(3, 1, 2); box.rotation.y = Math.PI / 2; // (any pose: the check is in the box's frame)
  box.updateWorldMatrix(true, true);
  const bow = new Bow(new THREE.Group(), new THREE.PerspectiveCamera(), box, { fire() {} });
  bow.model.updateWorldMatrix(true, true);
  const { L, D, t, hb } = box.userData.box;
  const toBox = box.matrixWorld.clone().invert();
  for (const part of [bow.model.children[0], bow.quiver]) {
    part.updateWorldMatrix(true, false);
    const g = part.geometry.clone().applyMatrix4(new THREE.Matrix4().multiplyMatrices(toBox, part.matrixWorld));
    g.computeBoundingBox();
    const b = g.boundingBox, inner = L / 2 - t;
    assert.ok(b.min.x > -inner + 0.005 && b.max.x < inner - 0.005, `along the box: ${b.min.x.toFixed(3)}..${b.max.x.toFixed(3)} (inner ±${inner})`);
    assert.ok(b.min.z > -D / 2 + t && b.max.z < D / 2 - t, `across the box: ${b.min.z.toFixed(3)}..${b.max.z.toFixed(3)}`);
    assert.ok(b.min.y >= 0.05 - 0.001 && b.max.y < hb, `height: ${b.min.y.toFixed(3)}..${b.max.y.toFixed(3)} (bottom 0.05, lid ${hb})`);
  }
});
