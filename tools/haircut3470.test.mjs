// #3470: the new hairstyles in the look code. node --test tools/haircut3470.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { AVATAR_HAIRCUTS as CUTS, AVATAR_HAT, AVATAR_LOOK_EXT_MAX, AVATAR_AGE, ageStepOf, avatarCodeValid, decodeAvatarLook, encodeAvatarLook, encodeAvatarWireLook, haircutName, haircutOf, splitAvatarCode } from '../src/config.js';
import { AVATAR_NECKLACE, HAIR, beardChoiceOf, setBeardChoice } from '../src/config.js';
import { hairStyles } from '../src/realism-foundry-3d/hair.js';
import { randomAvatarLook } from '../src/customizer.js';

test('every style keeps its hat, age and length through the code', () => {
  const names = new Set();
  CUTS.forEach((cuts, style) => cuts.forEach(([name], i) => {
    assert(Object.hasOwn(hairStyles, name), name); names.add(name);
    for (let hat = 0; hat < AVATAR_HAT.names.length; hat++) for (let age = 0; age < AVATAR_AGE.steps; age++) {
      const look = { ...decodeAvatarLook('012300103175'), style, haircut: i || undefined, hat, age, hairLength: 7 }, code = encodeAvatarLook(look), back = decodeAvatarLook(code);
      assert.equal(haircutName(back), name); assert.equal(back.hat, hat); assert.equal(ageStepOf(back), age); assert.equal(back.hairLength, 7);
      assert.equal(encodeAvatarLook(back), code);
      assert.equal(code[5], String(style), 'the digit is the old style an older client draws');
    }
  }));
  assert.equal(names.size, Object.keys(hairStyles).length, 'every style in Foundry can be chosen');
});

test('codes without a new style are unchanged and a style from a newer client keeps the rest', () => {
  assert.equal(haircutOf(decodeAvatarLook('012300103175q104')), 0);
  assert.equal(encodeAvatarLook(decodeAvatarLook('012300103175q104')), '012300103175q104');
  const unknown = decodeAvatarLook(`012302103175q${100 + 3 + 5 * 6 + 55 * 8}`); // digit 2 has two
  assert.deepEqual([haircutOf(unknown), unknown.hat, unknown.age], [0, 3, 6]);
  assert.equal(haircutOf({ style: 3, haircut: 1 }), 0); assert.equal(haircutName({ style: 3 }), null);
  assert.deepEqual([0, 1, 2, 4].map((style) => haircutName({ style })), ['short', 'loose', 'chignon', 'curls']);
});

test('random looks with new styles still fit the room', () => {
  let seed = 3470, seen = 0, plain = 0; const rnd = () => (seed = seed * 16807 % 2147483647) / 2147483647;
  const base = { ...decodeAvatarLook('012300103175'), age: 10, grey: 10, hat: 4, glasses: 4, earrings: 4, phones: 2, socks: 2, shoeModel: 3, necklace: 4, beardCut: 1, ring: 10, metal: 3, bracelet: 6, watch: 6, skinSeed: 5, freckles: 3, marks: 1, blotch: 1, lipstick: 4, eyeMakeup: 3, blush: 2, outer: 2, outerMode: 1, pattern: 4 };
  for (let n = 0; n < 4000; n++) {
    const look = randomAvatarLook(base, rnd), { av, ax } = splitAvatarCode(encodeAvatarWireLook(look));
    assert(avatarCodeValid(av)); assert(ax.length <= AVATAR_LOOK_EXT_MAX, `${ax.length} ${ax}`);
    const back = decodeAvatarLook(av + ax); if (haircutOf(look)) seen++;
    for (const k of ['style', 'hat', 'age', 'grey', 'hairLength', 'bodyBuild', 'noseForm']) assert.equal(back[k] ?? 0, look[k] === 4 && k === 'hairLength' ? back[k] ?? 0 : look[k], k);
    assert.equal(haircutOf(back), haircutOf(look));
    assert.equal(beardChoiceOf(back), beardChoiceOf(look)); const beard = beardChoiceOf(look) ? look.beard ?? null : null;
    if (beard !== null && back.beard === undefined && ax.length === AVATAR_LOOK_EXT_MAX) plain++; else assert.equal(back.beard ?? null, beard); // compactLookExt's last resort in a full code assert.equal(back.necklace, 4); assert.equal(back.glasses, 4);
  }
  assert(seen > 1500); assert(plain < 40, `${plain} lost the beard's colour`);
});

test('the beard keeps its shape and colour, and an unknown one leaves the rest', () => {
  for (let shape = 0; shape < 7; shape++) for (let colour = -1; colour < HAIR.length; colour++) for (let necklace = 0; necklace < AVATAR_NECKLACE.names.length; necklace++) {
    const look = setBeardChoice({ ...decodeAvatarLook('012300103175'), necklace, beard: colour < 0 ? null : HAIR[colour] }, shape), code = encodeAvatarLook(look), back = decodeAvatarLook(code);
    assert.deepEqual([beardChoiceOf(back), back.beard ?? null, back.necklace ?? 0], [shape, shape && colour >= 0 ? HAIR[colour] : null, necklace], code);
    assert.equal(encodeAvatarLook(back), code);
  }
  assert.equal(beardChoiceOf(decodeAvatarLook('012300103175x42')), 3); assert.equal(decodeAvatarLook('012300103175x902').beard, undefined);
});
