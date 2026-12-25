// #3320: desktops free the shader-only CPU copies after upload like phones (#628), but keep float normals (no packing).
import test from 'node:test';
import assert from 'node:assert/strict';
globalThis.location = { search: '' };
const T = await import('three');
const { lowMemory, freeSceneGeometryCopies } = await import('../src/lowmemory.js');

test('desktop: normals stay float, normal/uv are freed on upload, position stays', () => {
  assert.equal(lowMemory, false);
  const geo = new T.BoxGeometry(1, 1, 1), normal = geo.attributes.normal;
  assert.equal(freeSceneGeometryCopies(new T.Mesh(geo, new T.MeshBasicMaterial())), 1);
  assert.equal(geo.attributes.normal, normal, 'not packed');
  assert.ok(normal.array instanceof Float32Array);
  for (const n of ['normal', 'uv', 'position']) geo.attributes[n].onUploadCallback();
  assert.equal(geo.attributes.normal.array.length, 0);
  assert.equal(geo.attributes.uv.array.length, 0);
  assert.equal(geo.attributes.position.array.length, 24 * 3);
});

test('keepCpu and dynamic geometry are left alone on desktop', () => {
  const kept = new T.BoxGeometry(); kept.userData.keepCpu = true;
  const dyn = new T.BoxGeometry(); dyn.attributes.position.setUsage(T.DynamicDrawUsage);
  freeSceneGeometryCopies(new T.Group().add(new T.Mesh(kept), new T.Mesh(dyn)));
  for (const g of [kept, dyn]) { g.attributes.normal.onUploadCallback(); assert.equal(g.attributes.normal.array.length, 24 * 3); }
});
