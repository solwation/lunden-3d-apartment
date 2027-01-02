// #1958: node --test tools/lodtest.mjs  (the distance-LOD helper's level/zone math, its shader edit and its per-frame updaters; no browser)
import test from 'node:test';
import assert from 'node:assert/strict';
import * as T from 'three';
import { lodFade, lodMembership, ditherThreshold, ditherKeeps, patchDitherLod, lodRange, lodDepthMaterial, onLodUpdate, updateInstanceLods } from '../src/lod.js';

test('fade is 0 before the zone, 1 after it, linear inside and monotonic', () => {
  assert.equal(lodFade(10, 46, 54), 0); assert.equal(lodFade(46, 46, 54), 0);
  assert.equal(lodFade(50, 46, 54), 0.5); assert.equal(lodFade(54, 46, 54), 1); assert.equal(lodFade(200, 46, 54), 1);
  let last = 0; for (let d = 40; d < 60; d += 0.25) { const f = lodFade(d, 46, 54); assert.ok(f >= last); last = f; }
});
test('membership: near buffer until end + margin, far buffer from start - margin; a zone instance is in both', () => {
  assert.deepEqual(lodMembership(20, 46, 54, 2), { near: true, far: false });
  assert.deepEqual(lodMembership(50, 46, 54, 2), { near: true, far: true });
  assert.deepEqual(lodMembership(56.1, 46, 54, 2), { near: false, far: true });
  assert.deepEqual(lodMembership(44.1, 46, 54, 2), { near: true, far: true });
  assert.deepEqual(lodMembership(43.9, 46, 54, 2), { near: true, far: false });
  // the shader's exact fade never needs an instance outside its buffer while the camera moved less than the margin
  for (let d = 0; d < 100; d += 0.5) { const f = lodFade(d, 46, 54), m = lodMembership(d + 1.9, 46, 54, 2), m2 = lodMembership(d - 1.9, 46, 54, 2); if (f < 1) assert.ok(m.near && m2.near); if (f > 0) assert.ok(m.far && m2.far); }
});
test('dither: near and far keep complementary pixels, every pixel drawn once, the share follows the fade', () => {
  for (const f of [0, 0.1, 0.25, 0.5, 0.8, 1]) {
    let near = 0;
    for (let y = 0; y < 4; y++) for (let x = 0; x < 4; x++) {
      const t = ditherThreshold(x, y), a = ditherKeeps(false, f, t), b = ditherKeeps(true, f, t);
      assert.notEqual(a, b); if (a) near++;
    }
    assert.ok(Math.abs(near / 16 - (1 - f)) <= 1 / 16 + 1e-9, `fade ${f}: near share ${near / 16}`);
  }
  assert.equal(new Set(Array.from({ length: 16 }, (_, i) => ditherThreshold(i & 3, i >> 2))).size, 16);
});
test('centre modes (#1966, #1967): a uniform, each mesh\'s origin or a per-vertex attribute; distinct programs; updaters run', () => {
  const compile = (m) => { const s = { uniforms: {}, vertexShader: '#include <common>\n#include <begin_vertex>', fragmentShader: '#include <common>\n#include <clipping_planes_fragment>' }; m.onBeforeCompile(s, {}); return s; };
  const range = lodRange(10, 20), centre = { value: new T.Vector3(1, 2, 3) }, keys = new Set();
  for (const [c, define] of [[null, null], [centre, 'LOD_CENTRE'], ['origin', 'LOD_ORIGIN'], ['attribute', 'LOD_CENTRE_ATTRIBUTE']]) {
    for (const m of [patchDitherLod(new T.MeshStandardMaterial(), { range, centre: c }), lodDepthMaterial({ far: true, range, centre: c })]) {
      const defs = Object.keys(m.defines ?? {}).filter((k) => k.startsWith('LOD_'));
      assert.deepEqual(defs, define ? [define] : []);
      const s = compile(m); assert.equal(s.uniforms.uLodCentre.value === centre.value, c === centre); assert.equal(s.uniforms.uLodRange, range);
      assert.match(s.vertexShader, /attribute vec3 lodCentre;/); // (declared only under LOD_CENTRE_ATTRIBUTE by the preprocessor)
      keys.add(m.customProgramCacheKey() + m.name);
    }
  }
  assert.equal(keys.size, 8);
  const seen = []; onLodUpdate((cam, view) => seen.push([cam.x, !!view.frustum]));
  const camera = new T.PerspectiveCamera(); camera.position.set(4, 0, 0); camera.updateMatrixWorld(true); updateInstanceLods(camera);
  assert.deepEqual(seen.at(-1), [4, true]);
});
