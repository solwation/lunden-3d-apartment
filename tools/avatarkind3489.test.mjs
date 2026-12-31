// #3489: Barn or Vuxen in the figure's code, the editor's rules, the room and the flirt lock. node tools/avatarkind3489.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { AVATAR_HEIGHT as H, AVATAR_LOOK_EXT_MAX, HAIR, avatarCodeValid, avatarHeightCm, chooseKind, decodeAvatarLook, encodeAvatarLook, encodeAvatarWireLook, heightRange, isChildLook, newPlayerLook, splitAvatarCode } from '../src/config.js';
import { childCode, childHeight } from '../src/conversationwire.js';
import { randomAvatarLook } from '../src/customizer.js';
import { RoomConversation } from '../cloudflare/roomconversation.js';

const again = (look) => decodeAvatarLook(encodeAvatarLook(look), 'x');
const wire = (look) => { const { av, ax } = splitAvatarCode(encodeAvatarWireLook(look)); return childCode(av, ax); };
let seed = 11; const rnd = () => (seed = (seed * 1664525 + 1013904223) >>> 0) / 4294967296;

test('an older code keeps its kind by the height, and its text', () => {
  for (let cm = H.min; cm <= H.max; cm++) {
    const code = `310231011${cm}c2k6`, look = decodeAvatarLook(code, 'x');
    assert.equal(isChildLook(look), childHeight(cm), `${cm}`);
    assert.equal(encodeAvatarLook(look), code);
    assert.equal(wire(look), childHeight(cm));
  }
  assert.equal(isChildLook(newPlayerLook('Kim')), false, 'a new player without a chosen height is a grown-up');
});

test('only the choice Vuxen makes a short figure a grown-up, from 145 cm', () => {
  for (let cm = H.min; cm <= H.max; cm++) {
    const look = { ...decodeAvatarLook(`310231011${cm}`, 'x'), adult: true }, short = cm >= H.grown && cm < H.adult;
    const code = encodeAvatarLook(look);
    assert.equal(code.endsWith('s8'), short, code);
    assert.equal(isChildLook(again(look)), cm < H.grown);
    assert.equal(wire(look), cm < H.grown);
  }
  // a mark on a figure that is too short, a mark that is not one, and the portrait
  assert.equal(childCode('310231011120', 's8'), true); assert.equal(isChildLook(decodeAvatarLook('310231011120s8', 'x')), true);
  assert.equal(childCode('310231011150', 's80'), true); assert.equal(childCode('310231011150', 'k6s8d1'), false); assert.equal(childCode('310231011150', null), true);
  const portrait = { ...decodeAvatarLook('310231011150s8', 'x'), olofPortrait: true };
  assert.match(encodeAvatarWireLook(portrait), /s9/); assert.doesNotMatch(encodeAvatarWireLook(portrait), /s8/);
  assert.equal(encodeAvatarLook(decodeAvatarLook('310231011s8', 'x')).includes('s8'), false, 'nothing to mark without a height');
});

test('Barn and Vuxen in the editor: heights, and what a child does not have comes back', () => {
  assert.deepEqual([heightRange(true), heightRange(false)], [[100, 159], [145, 200]]);
  const look = { ...newPlayerLook('Kim'), height: 182, age: 7, grey: 4, facial: 1, beardCut: 2, beard: HAIR[2] };
  const before = {};
  chooseKind(look, true, before);
  assert.ok(isChildLook(look) && isChildLook(again(look)) && !look.age && !look.grey && !look.facial && look.beard === null);
  look.height = 118;
  chooseKind(look, false, before);
  assert.deepEqual([look.height, look.age, look.grey, look.facial, look.beardCut, look.beard], [182, 7, 4, 1, 2, HAIR[2]]);
  assert.equal(isChildLook(look), false);
  chooseKind(look, true, before); assert.equal(look.height, 118);
  for (const child of [true, false]) for (let i = 0; i < 300; i++) {
    const r = randomAvatarLook(chooseKind({ ...newPlayerLook('a' + i) }, child), rnd), [lo, hi] = heightRange(child);
    assert.equal(isChildLook(again(r)), child); assert.equal(wire(r), child);
    assert.ok(r.height >= lo && r.height <= hi && (!child || !(r.age || r.grey || r.facial)));
  }
});

test('the room: a flirt reaches a short grown-up, never a child', () => {
  const said = (av, ax) => {
    const sent = [], peers = [['a', '310231011180', ''], ['b', av, ax]].map(([i, v, x], n) => ({ ws: { n, serializeAttachment() {} }, a: { i, s: { p: [n, 0, 0], av: v, ax: x } } }));
    new RoomConversation(() => peers, (ws, text) => sent.push(JSON.parse(text))).handle(peers[0].ws, peers[0].a, { to: 'b', q: 1, k: 'flirt' }, 1e6);
    return sent.length;
  };
  assert.ok(said('310231011150', 's8') > 0);
  for (const [av, ax] of [['310231011150', undefined], ['310231011120', 's8'], ['310231011150', 'k3']]) assert.equal(said(av, ax), 0);
});

test('the fullest short grown-up still fits the room, with the mark', () => {
  let longest = 0;
  for (let i = 0; i < 4000; i++) {
    const r = randomAvatarLook(newPlayerLook('b' + i), rnd);
    Object.assign(r, { height: 150, adult: true, glasses: 2, earrings: 3, hat: 2, age: 8, grey: 5, phones: 1, shoeModel: 2, socks: 1, necklace: 2, ring: 7, metal: 2, bracelet: 3, watch: 4, freckles: 2, marks: 1, skinSeed: 9, outer: 2, outerMode: 1, pattern: 3, lipstick: 2, blush: 1, eyeMakeup: 1 });
    const { av, ax } = splitAvatarCode(encodeAvatarWireLook(r)); longest = Math.max(longest, ax.length);
    assert.ok(avatarCodeValid(av) && ax.length <= AVATAR_LOOK_EXT_MAX, `${ax.length} ${ax}`);
    assert.equal(childCode(av, ax), false); assert.equal(isChildLook(decodeAvatarLook(av + ax, 'x')), false); assert.equal(avatarHeightCm(decodeAvatarLook(av + ax, 'x')), 150);
  }
  assert.ok(longest > 55, 'the test reaches the limit');
});
