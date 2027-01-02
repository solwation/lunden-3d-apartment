// #3595: one round over the scene's places a picture, and a fresh one for a mirror's: node --test tools/matricesonce3595test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import * as T from 'three';
import { installTightFrustum } from '../src/tightfrustum.js';
import { installSiteInstanceBatch } from '../src/siteinstancebatch.js';

function setup() {
  const scene = new T.Scene(), camera = new T.PerspectiveCamera(60, 1, .1, 100), at = new T.Group(); scene.add(at);
  let rounds = 0; const own = at.updateMatrixWorld; at.updateMatrixWorld = function (f) { rounds++; own.call(this, f); };
  const f = { scene, camera, at, hook: null, seen: [], get rounds() { return rounds; } };
  f.renderer = { getRenderTarget: () => f.target ?? null, shadowMap: { render() {} }, render(s, c) { // as three.js does
    if (s.matrixWorldAutoUpdate) s.updateMatrixWorld();
    if (c.parent === null && c.matrixWorldAutoUpdate) c.updateMatrixWorld();
    f.seen.push(at.matrixWorld.elements[12]); const h = f.hook; f.hook = null; h?.();
  } };
  installTightFrustum(f.renderer, () => []); installSiteInstanceBatch(f.renderer, scene);
  return f;
}
test('both wrappers and the renderer share one round, each picture', () => {
  const f = setup(); f.at.position.x = 3; f.renderer.render(f.scene, f.camera); assert.equal(f.rounds, 1);
  f.at.position.x = 4; f.renderer.render(f.scene, f.camera); assert.equal(f.rounds, 2); assert.deepEqual(f.seen, [3, 4]); assert.ok(f.scene.matrixWorldAutoUpdate);
});
test('a mirror sees what moved for it, and the picture around it does not start over', () => {
  const f = setup(); f.hook = () => { f.at.position.x = 7; f.target = {}; f.renderer.render(f.scene, f.camera.clone()); f.target = null; assert.equal(f.scene.matrixWorldAutoUpdate, false); };
  f.renderer.render(f.scene, f.camera); assert.deepEqual(f.seen, [0, 7]); assert.equal(f.rounds, 2); assert.ok(f.scene.matrixWorldAutoUpdate);
});
test('an exception gives the round back, and a scene somebody else holds still stays so', () => {
  const f = setup(); f.hook = () => { throw new Error('x'); }; assert.throws(() => f.renderer.render(f.scene, f.camera)); assert.ok(f.scene.matrixWorldAutoUpdate);
  f.scene.matrixWorldAutoUpdate = false; f.renderer.render(f.scene, f.camera); assert.equal(f.rounds, 1); assert.equal(f.scene.matrixWorldAutoUpdate, false);
});
