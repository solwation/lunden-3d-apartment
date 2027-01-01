// #3479: the age in whole years in the figure's code, its rule for children, and older codes and readers. node --test tools/avatarage3479.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { AGE_YEARS, AVATAR_LOOK_EXT_MAX, ageAt, ageRange, ageStepOf, ageYears, chooseKind, decodeAvatarLook, encodeAvatarLook, encodeAvatarWireLook, isChildLook, setHeight, setYears, splitAvatarCode, avatarCodeValid } from '../src/config.js';
import { childCode } from '../src/conversationwire.js';
import { cleanAvatarExt } from '../cloudflare/players.js';
import { ageParams } from '../src/avatarage.js';
import { inRange } from '../src/numberfield.js';

const again = (look) => decodeAvatarLook(encodeAvatarLook(look), 'x'), wire = (look) => splitAvatarCode(encodeAvatarWireLook(look));
// what a reader from before the years makes of it: it skips a scale of 10 or more
const old = (code) => code.replace(/s1\d\d/, '');

test('every age of a grown-up and a child survives the code and the room', () => {
  for (const [child, cms] of [[true, [100, 130, 159]], [false, [145, 159, 160, 182]]]) for (const cm of cms) {
    const [lo, hi] = ageRange(child);
    for (let y = lo; y <= hi; y++) {
      const look = decodeAvatarLook('310231011182c2', 'x'); setHeight(look, cm, child); setYears(look, y);
      const code = encodeAvatarLook(look), back = decodeAvatarLook(code, 'x'), { av, ax } = wire(look);
      assert.equal(ageYears(back), y, code); assert.equal(encodeAvatarLook(back), code);
      assert.equal(isChildLook(back), child); assert.equal(childCode(av, ax), child);
      assert.ok(avatarCodeValid(av)); assert.equal(cleanAvatarExt(ax), ax, 'the room passes it on');
      assert.equal(childCode(av, old(ax)), child, 'an older client sees the same kind');
      assert.ok(Math.abs(ageStepOf(decodeAvatarLook(old(code), 'x')) - ageAt(back)) <= .5, 'and the nearest step');
    }
  }
});

test('the old steps keep their face and get an age', () => {
  const years = Array.from({ length: 11 }, (_, k) => { const look = decodeAvatarLook(`310231011182${k ? 'q' + 10 * k : ''}`, 'x'); assert.equal(ageAt(look), k); assert.equal(encodeAvatarLook(look), `310231011182${k ? 'q' + 10 * k : ''}`); return ageYears(look); });
  assert.deepEqual(years, [25, 32, 38, 45, 51, 58, 64, 71, 77, 84, 90]);
  assert.deepEqual([100, 120, 130, 150, 159].map((cm) => ageYears(decodeAvatarLook(`310231011${cm}`, 'x'))), [4, 7, 9, 12, 14]);
});

test('the face ages a little every year', () => {
  const look = decodeAvatarLook('310231011182', 'x'); let last = -1;
  for (let y = 26; y <= 90; y++) { const p = ageParams(ageAt(setYears(look, y))); assert.ok(p.age > last); last = p.age; if (y > 32) assert.ok(p.fold > 0); }
  assert.equal(ageAt(setYears(look, 18)), 0); assert.equal(ageAt(setYears(look, 90)), 10);
});

test('a child and a high age cannot meet', () => {
  const look = decodeAvatarLook('310231011182', 'x'), before = {};
  setYears(look, 61); chooseKind(look, true, before); assert.ok(isChildLook(look)); assert.ok(ageYears(look) < 18);
  setYears(look, 61); assert.equal(ageYears(look), 17, 'the age stops at the kind\'s limit');
  setYears(look, 8); chooseKind(look, false, before); assert.equal(isChildLook(look), false); assert.equal(ageYears(look), 61);
  setYears(look, 5); assert.equal(ageYears(look), 18);
  chooseKind(look, true, before); assert.equal(ageYears(look), 8);
  // codes nobody's editor writes: an old age on a child's figure does not count, a child's age at a grown-up's height does
  const small = decodeAvatarLook('310231011120s145', 'x'); assert.ok(isChildLook(small)); assert.equal(ageYears(small), 7); assert.ok(childCode('310231011120', 's145'));
  const tall = decodeAvatarLook('310231011182s112', 'x'); assert.ok(isChildLook(tall)); assert.ok(childCode('310231011182', 's112')); assert.equal(childCode('310231011182', 's145'), false);
  for (const bad of ['s100', 's102', 's191', 's999']) assert.equal(decodeAvatarLook('310231011182' + bad, 'x').years, undefined);
});

test('a code with no room left keeps the step', () => {
  const look = decodeAvatarLook('310231011182c127u100k7e1o2l3j1b2r3t1y2h3w81n18g44q154m150x842p10z195v104i79f169', 'x');
  setYears(look, 47); const code = encodeAvatarLook(look), ext = splitAvatarCode(code).ax;
  assert.ok(ext.length <= AVATAR_LOOK_EXT_MAX, ext); assert.equal(ageStepOf(decodeAvatarLook(code, 'x')), 3);
  assert.ok(splitAvatarCode(encodeAvatarWireLook(look)).ax.length <= AVATAR_LOOK_EXT_MAX);
});

test('typed numbers', () => {
  assert.deepEqual([' 45 ', '45,4', '7', '200', '', 'x', '-3'].map((t) => inRange(t, 18, 90)), [45, 45, 18, 90, null, null, 18]);
});
