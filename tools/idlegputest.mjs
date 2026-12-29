// #3418: on phones, what has not been drawn for a while leaves the GPU and comes back in the draw that needs it.
//   node --test tools/idlegputest.mjs   (needs node_modules/three, or the resolver hook in docs/development/verification.md)
import test from 'node:test';
import assert from 'node:assert/strict';
globalThis.location = { search: '?lowmem' };
globalThis.HTMLCanvasElement = class { constructor(w, h) { this.width = w; this.height = h; } };
const T = await import('three');
const { countBufferBytes, freeCanvasAfterUpload } = await import('../src/lowmemory.js');
const { IdleGpu } = await import('../src/idlegpu.js');
const C = { bufferMs: 100, textureMs: 200, sweepMs: 10, minBytes: 64 };

function rig(on = true) {
  const alive = new Set(), gl = { ARRAY_BUFFER: 34962, ELEMENT_ARRAY_BUFFER: 34963, createBuffer: () => { const b = {}; alive.add(b); return b; }, bindBuffer() {}, bufferData() {},
    bindVertexArray() {}, deleteBuffer: (b) => alive.delete(b), isBuffer: (b) => alive.has(b), isContextLost: () => rig.lost };
  rig.lost = false;
  const bytes = countBufferBytes(gl), has = new Set(), made = new Map();
  // as three r170's WebGLAttributes.update and setTexture2D do it
  const use = (a) => { if (a.isGLBufferAttribute) return; if (!made.has(a)) { const b = gl.createBuffer(); made.set(a, b); gl.bindBuffer(gl.ARRAY_BUFFER, b); gl.bufferData(gl.ARRAY_BUFFER, a.array, a.usage); a.onUploadCallback(); } };
  const useTex = (t) => { if (t.isVideoTexture) return; if (!has.has(t)) { has.add(t); rig.uploads++; t.onUpdate?.(t); } };
  rig.uploads = 0;
  const renderer = { getContext: () => gl, properties: { has: (t) => has.has(t) }, render(list) { for (const m of list) { Object.values(m.geometry.attributes).forEach(use); if (m.material.map) useTex(m.material.map); } } };
  let t = 0;
  const idle = new IdleGpu(renderer, bytes, { now: () => t, config: C, on });
  const run = (ms, list) => { for (const end = t + ms; t < end;) { t += 10; if (list) renderer.render(list); idle.update(); } };
  const jump = (ms) => { t += ms; };
  const mesh = (tex) => { const m = new T.Mesh(new T.BoxGeometry(), new T.MeshBasicMaterial({ map: tex ?? null })); m.material.map?.addEventListener('dispose', () => has.delete(tex)); return m; };
  return { gl, bytes, renderer, idle, run, jump, mesh, made };
}
const canvasTex = (w = 8) => { const t = new T.CanvasTexture(new HTMLCanvasElement(w, w)); return t; };
const sizeOf = (m) => Object.values(m.geometry.attributes).reduce((s, a) => s + a.array.byteLength, 0);

test('parked after the idle time, back in the next draw; what is drawn stays', () => {
  const r = rig(), a = r.mesh(), b = r.mesh();
  r.idle.watch(new T.Group().add(a, b)); r.renderer.render([a, b]);
  assert.equal(r.bytes(), sizeOf(a) + sizeOf(b));
  r.run(80, [a]); assert.equal(r.bytes(), sizeOf(a) + sizeOf(b), 'not yet');
  r.run(60, [a]); assert.equal(r.bytes(), sizeOf(a));
  const buffer = r.made.get(b.geometry.attributes.position);
  r.renderer.render([a, b]); assert.equal(r.bytes(), sizeOf(a) + sizeOf(b));
  assert.equal(r.made.get(b.geometry.attributes.position), buffer, 'the same GL buffer: vertex arrays stay valid');
});
test('our own culling reading the flag neither uploads nor counts as use', () => {
  const r = rig(), a = r.mesh(), b = r.mesh();
  r.idle.watch(new T.Group().add(a, b)); r.renderer.render([a, b]);
  for (let i = 0; i < 20; i++) { r.run(10, [a]); assert.ok(!b.geometry.attributes.position.isGLBufferAttribute); }
  assert.equal(r.bytes(), sizeOf(a)); assert.equal(r.idle.stats.restored, 0);
});
test('left alone: freed arrays, dynamic, interleaved and tiny attributes', () => {
  const r = rig(), a = r.mesh(), g = a.geometry;
  const own = () => {}; g.attributes.normal.onUpload(own); g.attributes.uv.setUsage(T.DynamicDrawUsage);
  g.setAttribute('tiny', new T.BufferAttribute(new Float32Array(2), 1));
  r.idle.watch(a);
  assert.deepEqual([...r.idle.attributes.keys()], [g.attributes.position]);
  assert.equal(g.attributes.normal.onUploadCallback, own, 'freeGeometryAfterUpload keeps its hook');
});
test('a disposed geometry is forgotten; a lost context and a stall park nothing', () => {
  const r = rig(), a = r.mesh(), b = r.mesh();
  r.idle.watch(new T.Group().add(a, b)); r.renderer.render([a, b]);
  r.gl.deleteBuffer(r.made.get(b.geometry.attributes.position)); r.run(150, [a]);
  assert.equal(r.idle.attributes.get(b.geometry.attributes.position).buffer, null);
  const all = r.bytes(); r.jump(60000); r.run(20, null); assert.equal(r.bytes(), all, 'back from a hidden page');
  rig.lost = true; r.run(500, null); assert.equal(r.bytes(), all);
});
test('textures: disposed when idle and uploaded again; one-time and shared canvases stay', () => {
  const r = rig(), tex = canvasTex(), once = freeCanvasAfterUpload(canvasTex()), c = new HTMLCanvasElement(8, 8);
  const s1 = new T.CanvasTexture(c), s2 = new T.CanvasTexture(c), list = [tex, once, s1, s2].map((t) => r.mesh(t)), other = r.mesh();
  r.idle.watch(new T.Group().add(...list, other)); r.renderer.render(list); assert.equal(rig.uploads, 4);
  r.run(300, [other]); assert.equal(r.idle.stats.textures, 1);
  r.renderer.render(list); assert.equal(rig.uploads, 5, 'only the repeatable one came back');
});
test('desktops: nothing is watched or wrapped', () => {
  const r = rig(false), a = r.mesh(); r.idle.watch(a); r.renderer.render([a]); r.run(500, []);
  assert.equal(r.idle.attributes.size, 0); assert.equal(r.bytes(), sizeOf(a));
});
