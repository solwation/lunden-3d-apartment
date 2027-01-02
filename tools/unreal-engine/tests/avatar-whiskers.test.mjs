// #3482: the web's beards and brows as pieces for Unreal's figures: the rules pick the web's beard, the editor offers the
// web's choices, and the hairs stay on the portrait's skin through the sliders.
// node --test tools/unreal-engine/tests/avatar-whiskers.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import * as T from 'three';

globalThis.window ??= globalThis;
globalThis.localStorage ??= { getItem: () => null, setItem() {}, removeItem() {} };
const C = await import('../../../src/config.js');
const { beardStyleOf } = await import('../../../src/avatarwhiskers.js');
const W = await import('../avatar-whiskers.mjs'), portrait = await import('../avatar-portrait.mjs');
const read = (name) => JSON.parse(fs.readFileSync(new URL('../' + name, import.meta.url)));
const parts = read('avatar-parts.json'), looks = read('avatar-looks.json');
const pieces = parts.pieces.filter((p) => p.name.startsWith('SKM_LundenWhiskers_'));
const worn = (values) => pieces.filter((p) => p.any.some((box) => Object.entries(box).every(([axis, list]) => list.includes(values[axis])))).map((p) => p.hair);

test('every beard of the web has its own piece, the brows are always on, and the fixed portrait has none', () => {
  const by = new Map();
  for (let facial = 0; facial < 4; facial++) for (let cut = 0; cut < 4; cut++) {
    const look = { facial, beardCut: cut }, style = beardStyleOf(look), got = worn({ facial, beardCut: C.beardCutOf(look), haircut: 0 });
    assert.deepEqual(got.filter((n) => n === 'brows'), ['brows']);
    const beard = got.filter((n) => n !== 'brows');
    assert.equal(beard.length, style === 'none' ? 0 : 1, `${facial} ${cut}: ${got}`);
    if (beard.length) { assert.equal(by.get(style) ?? beard[0], beard[0]); by.set(style, beard[0]); }
    assert.deepEqual(worn({ facial, beardCut: C.beardCutOf(look), haircut: parts.shown.haircut.length - 1 }), []);
  }
  assert.equal(new Set(by.values()).size, W.beards.length);
  assert.ok(!parts.pieces.some((p) => !p.hair && p.any.some((box) => box.facial)), 'the old beard shell is left out');
});

test('the figure editor offers the goatee and the colours of the beard', () => {
  const choice = (key) => looks.choices.find((c) => c.key === key).values;
  assert.deepEqual(choice('facial').map((v) => v.value), [0, 1, 2, 3, 4, 5, 6]);
  assert.equal(choice('beard').length, C.HAIR.length + 1);
});

test('the hairs keep their number and their place on the skin when the face changes', () => {
  const face = [['head_width', 'headWidth', '', 1, 1], ['face_brow_up', 'browY', '', 0, C.AVATAR_SHAPE.fields.browY.max]];
  const last = C.AVATAR_SHAPE.steps - 1;
  for (const piece of W.whiskerMeshes({ face, nose: [], joint: 0, only: ['goatee', 'brows'] })) {
    const { n, pos, index, morphs, uv2 } = piece.glb;
    assert.ok(piece.triangles > 500 && piece.triangles < 25000 && index.every((i) => i < n), piece.name);
    assert.ok(uv2.every((v, i) => i % 2 || v === W.CODE[piece.name === 'brows' ? 'brows' : 'beard']));
    assert.equal(morphs.some((m) => m.name === 'speech'), piece.name !== 'brows');
    // an old, heavy woman's face with its widest head, against the web's own skin: every hair starts on it (5 vertices a hair, the root first)
    const skin = portrait.headFor({ gender: 1, age: C.AVATAR_AGE.steps - 1, bodyBuild: C.AVATAR_BUILD.steps - 1, headWidth: last }).face.geometry;
    const old = morphs.find((m) => m.name === 'portrait_11').pos, wide = morphs.find((m) => m.name === 'head_width');
    const weight = C.avatarShape('headWidth', last) - 1, far = [], at = new T.Vector3(), near = new T.Vector3(), cell = new T.Triangle();
    for (let i = 0; i < n; i += 5 * 40) {
      at.fromArray([0, 1, 2].map((k) => pos[3 * i + k] + old[3 * i + k] + weight * wide.pos[3 * i + k])); at.y -= portrait.origin;
      let best = Infinity;
      for (let j = 0; j < skin.index.count; j += 3) {
        cell.setFromAttributeAndIndices(skin.attributes.position, ...[0, 1, 2].map((k) => skin.index.getX(j + k)));
        best = Math.min(best, cell.closestPointToPoint(at, near).distanceTo(at));
      }
      far.push(1000 * best);
    }
    assert.ok(Math.max(...far) < 2, `${piece.name}: ${Math.max(...far).toFixed(1)} mm from the skin`);
  }
});
