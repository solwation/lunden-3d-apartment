// The cats' butterflies and the wand's (#1925, Realism Foundry 3D's since #3559): node --test tools/butterflymodel.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import * as T from 'three';
import { BUTTERFLY } from '../src/config.js';
import { butterflyMesh, foldButterfly, butterflyFold, magicButterflies, magicScale } from '../src/butterflymodel.js';
globalThis.window ??= globalThis; globalThis.self ??= globalThis; globalThis.localStorage ??= { getItem: () => null, setItem() {}, removeItem() {} }; globalThis.addEventListener ??= () => {};

const shown = (m) => { const p = m.geometry.attributes.position; return Array.from({ length: p.count }, (_, i) => m.getVertexPosition(i, new T.Vector3()).multiplyScalar(m.scale.x)); };
const tris = (g) => g.attributes.position.count / 3;

test('both kinds are as wide as before, one draw each, and share their geometry', () => {
  for (const kind of ['yellow', 'orange']) {
    const a = butterflyMesh(kind), b = butterflyMesh(kind), size = new T.Box3().setFromObject(a).getSize(new T.Vector3());
    assert.equal(a.geometry, b.geometry); assert.ok(!Array.isArray(a.material)); assert.ok(Math.abs(size.x - BUTTERFLY.width) < 1e-6 && size.y < .02, `${size.toArray()}`); assert.ok(tris(a.geometry) <= 800);
    foldButterfly(a, .8); assert.notEqual(a.morphTargetInfluences[1], b.morphTargetInfluences[1], 'each folds its own wings');
  }
});

test('the wings beat between almost flat and almost shut while the body stays still', () => {
  const m = butterflyMesh('orange'), flat = shown(foldButterfly(m, 0)), shut = shown(foldButterfly(m, BUTTERFLY.fold.max)), still = flat.filter((v, i) => v.distanceTo(shut[i]) < 1e-9).length, wide = (l) => Math.max(...l.map((v) => v.x));
  assert.ok(still > 100 && still < flat.length / 2, `${still}`); assert.ok(wide(shut) < wide(flat) * .5 && Math.max(...shut.map((v) => v.y)) > .06);
  const beat = Array.from({ length: 200 }, (_, i) => butterflyFold(i / 200)); assert.ok(Math.min(...beat) >= BUTTERFLY.fold.min - 1e-9 && Math.max(...beat) <= BUTTERFLY.fold.max && Math.min(...beat) < .1 && Math.max(...beat) > .7);
});

test('the wand\'s are greys in one draw, each with its own fold, the size they had', () => {
  const mesh = magicButterflies(new T.MeshBasicMaterial(), 12), one = Object.assign(new T.Mesh(mesh.geometry, mesh.material), { userData: mesh.userData }), c = mesh.geometry.attributes.color, got = new T.Mesh(mesh.geometry, mesh.material);
  for (let i = 0; i < c.count; i++) assert.ok(c.getX(i) === c.getY(i) && c.getY(i) === c.getZ(i) && c.getX(i) <= 1);
  mesh.setMorphAt(0, foldButterfly(one, 0)); mesh.setMorphAt(1, foldButterfly(one, .8)); mesh.getMorphAt(1, got); assert.ok(Math.abs(got.morphTargetInfluences[1] - one.morphTargetInfluences[1]) < 1e-6);
  assert.ok(tris(mesh.geometry) <= 400 && Math.abs(magicScale(.09) * mesh.geometry.boundingBox.max.x * 2 - .09) < 1e-6);
});

test('Unreal\'s hinge (cat_butterflies.py) turns the exported wings as the web does', async () => {
  const { butterflyHinge } = await import('./unreal-engine/export-outdoor-cats.js'), { hingeCm, riseCm, fold } = butterflyHinge(), m = butterflyMesh('yellow'), wings = m.geometry.morphAttributes.position[0];
  for (const [amount, angle] of [[BUTTERFLY.fold.min, fold.min], [BUTTERFLY.fold.max, fold.max]]) {
    const flat = shown(foldButterfly(m, 0)), web = shown(foldButterfly(m, amount)), h = hingeCm / 100, r = riseCm / 100;
    flat.forEach((v, i) => { if (!wings.getX(i) && !wings.getY(i)) return; const s = Math.sign(v.x) || 1, a = s * angle, x = v.x - s * h, y = v.y - r; // HINGE
      assert.ok(Math.hypot(Math.cos(a) * x - Math.sin(a) * y + s * h - web[i].x, Math.sin(a) * x + Math.cos(a) * y + r - web[i].y) < 1e-4, `${i}`); });
  }
});
