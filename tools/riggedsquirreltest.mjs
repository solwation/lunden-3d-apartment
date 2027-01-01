// The squirrels' looks and movements on Foundry's shared body (#3553): node --test tools/riggedsquirreltest.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import * as THREE from 'three';
import { SQUIRRELS } from '../src/config.js';
import { squirrelClips, squirrelFigure, squirrelGeometry, winterCoat } from '../src/squirrelmodel.js';
import { SQUIRREL_JOINTS } from '../src/realism-foundry-3d/squirrel-coat.js';

const looks = SQUIRRELS.animals.flatMap((spec) => [false, true].flatMap((far) => [false, true].map((winter) => [spec, far, winter])));

test('each animal has its own skeleton with every joint the movements name, and shares its coat', () => {
  const [a, b] = [squirrelFigure(SQUIRRELS.animals[0]), squirrelFigure(SQUIRRELS.animals[0])];
  assert.deepEqual(Object.keys(a.bones).sort(), [...SQUIRREL_JOINTS].sort());
  assert.notEqual(a.bones.Joint_Head, b.bones.Joint_Head); assert.equal(a.mesh.geometry, b.mesh.geometry);
  assert.deepEqual(squirrelClips().map((c) => c.name), ['idle', 'run', 'flick', 'climb', 'eat']);
  for (const clip of squirrelClips()) for (const { name } of clip.tracks) assert.ok(a.bones[name.split('.')[0]], name);
});

test('all ten looks stay within the triangle budget and stand in the pose they are bound in', () => {
  for (const [spec, far, winter] of looks) {
    const { root, mesh } = squirrelFigure(spec), g = mesh.geometry = squirrelGeometry(spec, far, winter);
    assert.ok(!Array.isArray(mesh.material), 'one draw call'); assert.ok(g.index.count / 3 <= (far ? 1700 : 7500), `${spec.name} ${g.index.count / 3}`);
    for (const list of Object.values(g.attributes)) assert.ok(list.array.every(Number.isFinite));
    root.updateMatrixWorld(true); mesh.skeleton.update();
    for (let i = 0; i < g.attributes.position.count; i += 5) { const p = new THREE.Vector3().fromBufferAttribute(g.attributes.position, i); assert.ok(p.distanceTo(mesh.applyBoneTransform(i, p.clone())) < 1e-5); }
    g.computeBoundingBox(); assert.ok(Math.abs(g.boundingBox.min.y) < .004, `${spec.name} stands on the ground: ${g.boundingBox.min.y}`);
  }
});

test('every movement keeps the animal whole', () => {
  for (const clip of squirrelClips()) for (const spec of SQUIRRELS.animals) {
    const { root, mesh } = squirrelFigure(spec), mixer = new THREE.AnimationMixer(root); mesh.geometry = squirrelGeometry(spec, true); mixer.clipAction(clip).play();
    for (let j = 0; j <= 6; j++) {
      mixer.setTime(clip.duration * j / 6); root.updateMatrixWorld(true); mesh.skeleton.update(); mesh.computeBoundingBox();
      const size = mesh.boundingBox.getSize(new THREE.Vector3()); assert.ok(size.x < .35 && size.y < .55 && size.z < .6, `${clip.name} ${spec.name} ${size.toArray()}`);
    }
  }
});

test('the winter coat is greyer, and on round the snow only', () => {
  assert.deepEqual([3, 7, 11].map(winterCoat), [true, false, true]);
  const spec = SQUIRRELS.animals[0], red = (g) => { const c = g.attributes.color; let r = 0, b = 0; for (let i = 0; i < c.count; i++) { r += c.getX(i); b += c.getZ(i); } return r / b; };
  assert.ok(red(squirrelGeometry(spec, false, true)) < red(squirrelGeometry(spec)));
});
