// #3482: every haircut is exported as a grown piece and selectable in the figure editor; the rules pick exactly it.
// node --test tools/unreal-engine/tests/avatar-hair.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';

globalThis.window ??= globalThis;
globalThis.localStorage ??= { getItem: () => null, setItem() {}, removeItem() {} };
const C = await import('../../../src/config.js');
const read = (name) => JSON.parse(fs.readFileSync(new URL('../' + name, import.meta.url)));
const parts = read('avatar-parts.json'), looks = read('avatar-looks.json');
const all = C.AVATAR_HAIRCUTS.flatMap((list, style) => list.map(([name, title], haircut) => ({ name, title, style, haircut })));
const grown = parts.pieces.filter((p) => p.name.startsWith('SKM_LundenHair_')); // (the beards: avatar-whiskers.test.mjs)
const worn = (values) => grown.filter((p) =>
  p.any.some((box) => Object.entries(box).every(([axis, list]) => list.includes(values[axis])))).map((p) => p.hair);

test('the look rules pick exactly the chosen haircut, none under the knitted cap or on the fixed portrait', () => {
  assert.equal(all.length, 22);
  for (const { name, style, haircut } of all)
    assert.deepEqual(worn({ style, haircut }), name === 'none' ? [] : [name], name);
  assert.deepEqual(worn({ style: 3, haircut: 0 }), []);
  for (let style = 0; style < 5; style++) assert.deepEqual(worn({ style, haircut: parts.shown.haircut.length - 1 }), []);
});

test('the figure editor offers every haircut and the knitted cap', () => {
  const choice = (key) => looks.choices.find((c) => c.key === key).values;
  assert.deepEqual(choice('haircut').map((v) => [v.value, v.name]), all.map((h) => [10 * h.style + h.haircut, h.title]));
  assert.deepEqual(choice('style').map((v) => v.value), [3]);
});

test('each grown piece follows the hat, and hanging hair the length and the body', () => {
  for (const p of grown) {
    assert.ok(p.morphs.includes('hair_hat') && p.morphs.includes('portrait_1'), p.hair + ': ' + p.morphs);
    assert.ok(p.triangles > 0 && p.triangles < 7000, p.hair + ': ' + p.triangles);
    if (p.hair === 'loose') assert.ok(p.morphs.includes('hair_long') && p.morphs.includes('hair_short'));
  }
});
