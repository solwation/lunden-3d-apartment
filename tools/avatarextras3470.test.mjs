// #3470: Foundry's further choices in the look: the code, older readers, the conditions, and that Foundry builds every one of them.
//   node --test tools/avatarextras3470.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { EXTRAS, EXTRAS_MAX, decodeExtras, encodeExtras, extraOf, extrasOptions, setExtra } from '../src/avatarextras.js';
import { avatarLook, decodeAvatarLook, defaultFaceLook, encodeAvatarLook, encodeAvatarWireLook, joinAvatarCode, splitAvatarCode } from '../src/config.js';
import { humanRecipe } from '../src/avatarhumanlook.js';
import { wornLook } from '../src/avataroutwear.js';
import { cleanState } from '../cloudflare/players.js';
import { cleanLook } from '../cloudflare/games.js';
import { child, human } from '../src/realism-foundry-3d/people.js';

const plain = (o = {}) => ({ ...avatarLook('x'), ...defaultFaceLook(), height: 178, adult: true, gender: 0, facial: 0, legs: 0, cut: 0, hat: 0, glasses: 0, phones: 0, watch: 0, style: 0, outer: 0, ...o });
const all = Object.fromEntries(EXTRAS.map((e) => [e.key, e.values.length - 1]));

test('every choice keeps its letter, and all of them fit', () => {
  // Saved looks carry these. Add last, never change one.
  assert.equal(EXTRAS.map((e) => e.tag + e.values.length).join(' '), 'A9 B9 C9 D9 E9 F9 G13 H9 J4 K2 L1 M1 N3 O2 P18 Q2 R1 S18 T2 U1 V18 W3 X18 Y2 Z18 a4 b3 c18 d9 e3 f9 g9 h5 i18 j9 k5 l6 m2 n4 o9 p18 q18 r18 s1 t3 u18 v18 w1 x18 y1');
  assert.equal(new Set(EXTRAS.map((e) => e.tag)).size, EXTRAS.length); assert.ok(EXTRAS.length * 2 <= EXTRAS_MAX);
  for (const e of EXTRAS) assert.ok(e.values.length <= 36 && (e.slider || e.names.length === e.values.length), e.key);
});

test('the code carries them, also through the room and the top lists', () => {
  const look = plain({ extras: all, skin: avatarLook('x').skin }), code = encodeAvatarLook(look);
  assert.deepEqual(decodeAvatarLook(code).extras, all);
  assert.equal(cleanLook(code), code);
  const wire = encodeAvatarWireLook(look), { av, ax, ay } = splitAvatarCode(wire);
  assert.ok(ax.length <= 60 && !ax.includes('_') && ay === encodeExtras(look));
  const state = cleanState(JSON.stringify({ p: [0, 0, 0], r: 0, av, ax, ay }));
  assert.equal(joinAvatarCode(state), wire); assert.deepEqual(decodeAvatarLook(joinAvatarCode(state)).extras, all);
  assert.equal(decodeAvatarLook(av + ax).extras, undefined); // what an older client reads is the rest of the look
  assert.equal(encodeAvatarLook(decodeAvatarLook(code)), code);
  assert.ok(!encodeAvatarLook(plain()).includes('_'));
});

test('unknown letters and values are skipped, malformed ones refused', () => {
  assert.deepEqual(decodeExtras('I1U0Jz'), { jacket: 0 });
  for (const bad of ['', 'A', 'A!', '1A', 'A3_', 'A3'.repeat(EXTRAS_MAX), null]) assert.equal(decodeExtras(bad), null);
  assert.equal(cleanState(JSON.stringify({ p: [0, 0, 0], r: 0, av: '490374011', ay: '<b>' })).ay, undefined);
  assert.equal(cleanLook('490374011_<b>'), null);
});

test('a choice without its condition is kept but not worn', () => {
  const look = plain({ extras: { tie: 0, tieColour: 8, top: 0 } });
  assert.deepEqual(extrasOptions(look), { top: 'polo', tie: 'long', tieColour: 'red' });
  look.extras = setExtra(look, 'top', null); assert.deepEqual(extrasOptions(look), {}); assert.equal(extraOf(look, 'tie'), 'long');
  assert.equal(setExtra({ extras: { tie: 0 } }, 'tie', null), undefined);
  assert.deepEqual(extrasOptions(plain({ extras: { figure: 4, top: 0 } }), true), {}); // neither is for a child
  assert.deepEqual(extrasOptions(plain({ extras: { top: 1, sleeves: 1 } }), true), { top: 'button-up', sleeves: 'long' });
});

test('the winter coat goes over the blazer, and a shoe or tights close a gap', () => {
  const blazer = { outer: 2, sleeves: 1, extras: { jacket: 0, jacketColour: 8, waistcoat: 0 } };
  assert.deepEqual([humanRecipe(plain(blazer)).options.jacket, humanRecipe(plain(blazer)).options.waistcoat], ['blazer', 'white']);
  const out = humanRecipe(wornLook(plain(blazer), true)).options; assert.deepEqual([out.jacket, out.waistcoat], ['coat', undefined]);
  assert.deepEqual(humanRecipe(plain({ shoeModel: 1, extras: { shoeStyle: 2 } })).gaps, []);
  assert.deepEqual(humanRecipe(plain({ legs: 3, socks: 1, extras: { tights: 1 } })).gaps, []);
});

test('Foundry builds every choice, alone and together', () => {
  const build = (look) => { const { kind, options } = humanRecipe(look); return (kind === 'child' ? child : human)({ ...options, detail: 'low', meshes: 'merged' }).root; };
  let s = 7; const rnd = () => (s = (s * 16807) % 2147483647) / 2147483647, pick = (n) => Math.floor(rnd() * n);
  const setting = { legs: 3, glasses: 1, watch: 1, facial: 3 };
  for (const e of EXTRAS) { // in a look where it counts
    const need = { K: { top: 1 }, N: { braces: 0 }, O: { top: 1 }, P: { top: 1, tie: 0 }, Q: { top: 1, tie: 0 }, S: { scarf: 0 }, T: { scarf: 0 }, Z: { jacket: 0, pocketSquare: 0 }, d: { tights: 0 }, f: { shoeStyle: 2 }, i: { hat: 0 }, j: { hat: 0 }, k: { hat: 2 }, v: { top: 1, waistcoat: 1 }, w: { top: 1, waistcoat: 1 }, y: { apron: 1 } }[e.tag] ?? ('VWXYau'.includes(e.tag) ? { jacket: 0 } : {});
    const look = plain({ ...setting, ...('LMN'.includes(e.tag) && { legs: 0 }), ...(e.tag === 'n' && { phones: 1 }), ...(e.tag === 't' && { facial: 2 }), extras: { ...need, [e.key]: e.values.length - 1 } });
    assert.ok(e.key in extrasOptions(look), e.key); assert.ok(build(look), e.key);
    if (!e.adult) for (const i of e.slider ? [0] : e.values.keys()) assert.ok(build({ ...look, height: 125, adult: false, facial: 0, extras: { ...look.extras, [e.key]: i } }), `child ${e.key} ${i}`);
  }
  for (let i = 0; i < 24; i++) {
    const extras = Object.fromEntries(EXTRAS.filter(() => rnd() < .5).map((e) => [e.key, pick(e.values.length)]));
    const young = i % 4 === 3;
    assert.ok(build(plain({ style: pick(5), hat: pick(5), phones: pick(3), glasses: pick(5), legs: pick(5), cut: pick(3), watch: pick(7), facial: young ? 0 : pick(4), gender: pick(2), ...(young && { height: 125, adult: false }), extras })), JSON.stringify(extras));
  }
});
