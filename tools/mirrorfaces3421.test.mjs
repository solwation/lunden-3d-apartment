import test from 'node:test';
import assert from 'node:assert/strict';
import { faceChoices, chooseFace, randomFace, fixedLookFields, keepOlofFace, playerLook, sessionStartLook, saveMirrorLook, resetLook } from '../src/olofname.js';
import { faceOf, encodeAvatarWireLook, RESET_KEEP } from '../src/config.js';

const shown = look => look.olofPortrait ? 9 : faceOf(look);
test('all possible draws exclude the current face and include only permitted faces', () => {
  for (const [name, count] of [['',9], ['Liv',9], ['Ólof',9], ['OLOF W',10], ['Per-Olof',10], ['Olofsson',10]]) {
    const choices = faceChoices(name);
    assert.equal(choices.length, count);
    assert.equal(choices.indexOf('Olof'), count === 10 ? 9 : -1);
    const base = { ...resetLook(name), height: 169, glasses: 3, neck: 6, hat: 4, bodyBuild: 2 };
    for (let i = 0; i < count; i++) {
      const current = chooseFace(name, base, i);
      assert.equal(shown(current), i);
      assert.equal(!!fixedLookFields(name, current), i === 9);
      assert.equal(shown(keepOlofFace(name, current)), i);
      assert.equal(shown(playerLook(name, encodeAvatarWireLook(current), 'peer')), i);
      const results = new Set();
      for (let j = 0; j < count - 1; j++) {
        const next = randomFace(name, current, () => (j + .5) / (count - 1));
        for (const key of ['height','glasses','neck','hat','bodyBuild','top','pants','shoes']) assert.equal(next[key], base[key], key);
        results.add(shown(next));
      }
      assert.equal(results.size, count - 1);
      assert.ok(!results.has(i));
    }
  }
});

test('reject a portrait for an unrelated name at the mirror, at login and from the network', () => {
  const base = resetLook('Liv');
  for (const index of [-1, 9, 10, '9', 1.5]) assert.equal(chooseFace('Liv', base, index), base);
  const portrait = resetLook('Olof');
  const code = encodeAvatarWireLook(portrait);
  assert.ok(code.includes('s9'));
  for (const look of [keepOlofFace('Liv', portrait), playerLook('Liv', code), sessionStartLook('Liv', code)]) {
    assert.ok(!look.olofPortrait);
    assert.ok(!encodeAvatarWireLook(look).includes('s9'));
  }
});

test('explicit regular face persists for the same Olof, until portrait or reset', t => {
  const data = new Map();
  const before = Object.getOwnPropertyDescriptor(globalThis, 'localStorage');
  Object.defineProperty(globalThis, 'localStorage', { configurable: true, value: {
    getItem: key => data.get(key) ?? null, setItem: (key,v) => data.set(key,v), removeItem: key => data.delete(key)
  } });
  t.after(() => before ? Object.defineProperty(globalThis, 'localStorage', before) : delete globalThis.localStorage);
  assert.ok(RESET_KEEP.includes('lunden.avatar.faceChoice'));
  const name = 'Per-Olof', start = () => sessionStartLook(name, data.get('lunden.avatar'));
  for (let i = 0; i < 9; i++) {
    saveMirrorLook(name, chooseFace(name, { ...start(), height: 166 }, i));
    assert.equal(shown(start()), i);
    assert.equal(start().height, 166);
    assert.equal(shown(sessionStartLook('Olof', data.get('lunden.avatar'))), 9);
    assert.equal(shown(sessionStartLook(name, '012340100')), 9);
  }
  saveMirrorLook(name, chooseFace(name, start(), 9));
  assert.equal(shown(start()), 9);
  saveMirrorLook(name, chooseFace(name, start(), 4));
  saveMirrorLook(name, resetLook(name));
  assert.equal(shown(start()), 9);
  assert.ok(!data.has('lunden.avatar.faceChoice'));
  data.set('lunden.avatar.faceChoice', '{');
  assert.equal(shown(start()), 9);
});

test('leaving the portrait previews the same colours that peers and saved players see', () => {
  const name = 'wOLOFsson';
  const face = chooseFace(name, resetLook(name), 6);
  const peer = playerLook(name, encodeAvatarWireLook(face), 'peer');
  for (const k of ['skin', 'hair', 'beard']) assert.equal(face[k], peer[k], k);
  const custom = { ...face, hair: 12345, skin: 45678 };
  assert.deepEqual(chooseFace(name, custom, 8), { ...custom, faceChoice: 8, face: 8 });
});
