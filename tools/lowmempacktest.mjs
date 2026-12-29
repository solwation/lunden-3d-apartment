// #3404: phones pack vertex colours, uv and plant-wind data before the first upload. Needs a bare-`three` resolver, as in verification.md:
//   node --import <hook registering three@0.170.0 from ~/.cache/three-0.170.0> --test tools/lowmempacktest.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
globalThis.location = { search: '?lowmem' };
const T = await import('three');
const { lowMemory, freeSceneGeometryCopies, packSceneShaderData, countBufferBytes } = await import('../src/lowmemory.js');
const F = (n, s, f) => new T.BufferAttribute(Float32Array.from({ length: n * s }, (_, i) => f(i)), s);
const make = (color = (i) => (i % 11) / 10) => {
  const g = new T.BoxGeometry(1, 1, 1), n = g.attributes.position.count;
  g.setAttribute('color', F(n, 3, color)); g.setAttribute('plantWind', F(n, 4, (i) => i * 0.13));
  return g;
};
const run = (...gs) => {
  const root = new T.Group().add(...gs.map((g) => new T.Mesh(g, new T.MeshBasicMaterial())));
  freeSceneGeometryCopies(root); packSceneShaderData(root);
};

test('values survive within the format, sizes shrink and stay 4-byte aligned', () => {
  assert.equal(lowMemory, true);
  const g = make(), before = Object.fromEntries(['color', 'uv', 'plantWind'].map((k) => [k, g.attributes[k]]));
  run(g);
  const c = g.attributes.color, uv = g.attributes.uv, w = g.attributes.plantWind;
  assert.equal(c.itemSize, 3, 'no vertex alpha'); assert.equal(c.normalized, true); assert.equal(c.data.array.byteLength / c.count, 8);
  assert.equal(uv.array.byteLength / uv.count, 4); assert.equal(uv.isFloat16BufferAttribute, true);
  assert.equal(w.array.byteLength / w.count, 8);
  for (let i = 0; i < c.count; i++) {
    for (const f of ['getX', 'getY', 'getZ']) assert.ok(Math.abs(c[f](i) - before.color[f](i)) < 1e-5);
    for (const f of ['getX', 'getY']) assert.ok(Math.abs(uv[f](i) - before.uv[f](i)) <= 2 ** -12);
    for (const f of ['getX', 'getY', 'getZ', 'getW']) assert.ok(Math.abs(w[f](i) - before.plantWind[f](i)) <= Math.max(1e-4, before.plantWind[f](i) * 2 ** -11));
  }
});
test('uv 0 and 1 stay exact, others round to the nearest half', () => {
  const g = make(); g.attributes.uv.array.set([0, 1, -1, 0.7, 0.3331, 0.9999]);
  const want = [...g.attributes.uv.array.slice(0, 6)]; run(g);
  const uv = g.attributes.uv, got = [0, 1, 2].flatMap((i) => [uv.getX(i), uv.getY(i)]);
  assert.deepEqual(got.slice(0, 3), [0, 1, -1]);
  got.forEach((v, i) => assert.ok(Math.abs(v - want[i]) <= 2 ** -12, `${v} for ${want[i]}`));
});
test('packed arrays are freed after the upload', () => {
  const g = make(); run(g);
  const c = g.attributes.color, n = c.count;
  c.data.onUploadCallback(); g.attributes.uv.onUploadCallback(); g.attributes.plantWind.onUploadCallback();
  assert.equal(c.data.array.length, 0); assert.equal(c.count, n);
  assert.equal(g.attributes.uv.array.length, 0); assert.equal(g.attributes.plantWind.array.length, 0);
});
test('left alone: tiled uv, colours over 1, keepCpu, dynamic; shared attributes stay shared', () => {
  const tiled = make((i) => (i ? 0.5 : 1.4)); tiled.attributes.uv.array[0] = 3;
  const kept = make(); kept.userData.keepCpu = true;
  const dyn = make(); dyn.attributes.position.setUsage(T.DynamicDrawUsage);
  const a = make(), b = make(); b.setAttribute('uv', a.attributes.uv); b.setAttribute('color', a.attributes.color);
  run(tiled, kept, dyn, a, b);
  for (const g of [tiled, kept, dyn]) for (const k of ['uv', 'color']) assert.ok(g.attributes[k].array instanceof Float32Array);
  assert.equal(a.attributes.uv, b.attributes.uv); assert.equal(a.attributes.color, b.attributes.color);
});
test('countBufferBytes: replaced, deleted and re-bound buffers', () => {
  const gl = { ELEMENT_ARRAY_BUFFER: 34963, bindBuffer() {}, bufferData() {}, deleteBuffer() {}, bindVertexArray() {} };
  const bytes = countBufferBytes(gl), a = {}, b = {};
  gl.bindBuffer(34962, a); gl.bufferData(34962, new Float32Array(10), 35044);
  gl.bindBuffer(34963, b); gl.bufferData(34963, new Uint16Array(6), 35044); assert.equal(bytes(), 52);
  gl.bufferData(34962, 100, 35044); assert.equal(bytes(), 112);
  gl.bindVertexArray({}); gl.bufferData(34963, 1000, 35044); assert.equal(bytes(), 112, 'no buffer bound: not counted');
  gl.deleteBuffer(a); gl.deleteBuffer(a); gl.deleteBuffer(null); assert.equal(bytes(), 12);
});
