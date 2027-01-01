// #2291: the web's look codes for Unreal, written to tools/unreal-engine/avatar-looks.json.
//
// A look code (src/config.js encodeAvatarLook / decodeAvatarLook) is 7, 9 or 12 digits and an extension of tagged fields
// (a letter and 1-3 digits, each tag a few fields packed in mixed radix). Unreal's look component
// (/Game/Lunden/Avatar/Looks/BPC_LundenLook, build_avatar_looks.py) keeps the code as its digits and one integer per tag,
// so decoding and encoding are exact by construction, and reads each look field through the table written here:
// a digit position or a tag, a multiplier and a radix. Everything below is derived from src/config.js at run time
// (the digit ranges from avatarCodeValid, the tag order and packing from encodeAvatarLook on test looks), and the same
// table-driven reader is checked against the web's own decodeAvatarLook for every field of thousands of random looks.
//
// Exact for the codes the web's encoder writes (every web client's code). A hand-written extension the web's decoder
// would normalise (a zero or out-of-range tag value, a `u` with one of the first ten tops) is kept as written.
//
// `samples` are fixed codes (legacy 7 and 9 digits, a chosen height, extended tags, wire tags) with the web's own
// re-encoding and field values; tests/test_avatar_looks.py checks Unreal's component against them.
//
// Run (Node, no browser):  node tools/unreal-engine/avatar-looks.mjs [--check]
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const here = path.dirname(fileURLToPath(import.meta.url)), root = path.resolve(here, '../..');
const out = path.join(here, 'avatar-looks.json');
globalThis.window ??= globalThis; globalThis.localStorage ??= { getItem: () => null, setItem() {}, removeItem() {} };
const C = await import(pathToFileURL(path.join(root, 'src/config.js')).href);
const { encodeAvatarLook: encode, decodeAvatarLook: decode, avatarCodeValid: valid } = C;
const hex = (c) => (typeof c === 'number' ? '#' + c.toString(16).padStart(6, '0') : String(c).toLowerCase());

// Digits: the largest digit avatarCodeValid accepts at each of the nine positions.
const digitNames = ['skinDigit', 'topDigit', 'pants', 'shoes', 'hair', 'style', 'sleeves', 'gender', 'facial'];
const digits = digitNames.map((name, i) => {
  let max = 0;
  for (let d = 0; d <= 9; d++) if (valid('0'.repeat(i) + d + '0'.repeat(8 - i))) max = d;
  return { name, max };
});

// Tags: their order and packing come from the web's encoder. A look with every extended field set shows the order.
const S = C.AVATAR_SHAPE, shapeNames = Object.keys(S.fields);
const full = decode('012340100');
Object.assign(full, {
  eyes: C.EYES[3], freckles: 1, skinSeed: 2, top: C.TOPS[10], skin: C.SKIN_TONES[C.SKIN.length].c, bodyBuild: 6,
  glasses: 2, earrings: 1, hat: 1, age: 2, phones: 1, shoeModel: 1, socks: 1, necklace: 1, beardCut: 0, ring: 2, metal: 1,
  bracelet: 1, watch: 1, brows: C.HAIR[1], legs: 1, lipstick: 1, cut: 1, outer: 1, pattern: 1, noseForm: 1,
});
for (const n of shapeNames) full[n] = 2;
const tagOrder = [...encode(full).replace(/^[0-9]+/, '').matchAll(/([a-z])[0-9]+/g)].map((m) => m[1]);
const tagOf = (look) => Object.fromEntries([...encode(look).replace(/^[0-9]+/, '').matchAll(/([a-z])([0-9]+)/g)].map((m) => [m[1], Number(m[2])]));

// Field table: name -> { at: digit index | 'height' | tag letter, mult, radix (0 = the rest), none (value when absent) }.
// Mults and radices are read back from the encoder: a field's mult is the tag value of the look with only that field at 1.
function mult(tag, set) {
  const lk = decode('012340100'); Object.assign(lk, set);
  return tagOf(lk)[tag];
}
const facePack = mult(S.fields.headWidth.tag, { face: 1 }) - S.mid;
const steps = Array.from({ length: S.steps }, (_, i) => i);
// Map raw slider steps to the steps actually drawn, including clipping at both ends.
const faceSteps = Object.fromEntries(shapeNames.map((key) => {
  const values = steps.map((step) => C.avatarShape(key, step));
  const table = steps.flatMap((face) => steps.map((step) => values.indexOf(C.faceShapeValue({ face, [key]: step }, key))));
  if (table.includes(-1)) throw new Error('Unrepresentable face offset for ' + key);
  return [key, table];
}));
const L = C.AVATAR_MAKEUP.lips.names.length, E = C.AVATAR_MAKEUP.eyes.names.length;
const BROW_HAIR = 9;
const ADULT = 8; // #3489: the `s` tag's value for a grown-up shorter than AVATAR_HEIGHT.adult
if (!encode(Object.assign(decode('012340100150'), { adult: true })).endsWith('s' + ADULT)) throw new Error("avatar-looks: the grown-up's mark changed");
// #3479: the age in years is an `s` of its own, 100 + years, first in the extension. The reader keeps it under the key YEARS.
const YEARS = 'years', A = C.AGE_YEARS, LAST_STEP = C.AVATAR_AGE.steps - 1;
if (!encode(C.setYears(decode('012340100182'), 45)).startsWith('012340100182s145')) throw new Error('avatar-looks: the age in years changed');
// #3470: a hairstyle beyond the digit's own is written q = 100 + hat + hats x age + pack x haircut. The reader keeps
// hat + 10 x age + mult x haircut in the map instead, so the fields stay plain; only known styles count (`counts`, per style digit).
const HAIRCUT = { tag: C.AVATAR_HAT.tag, mult: 1000, hats: C.AVATAR_HAT.names.length, counts: C.AVATAR_HAIRCUTS.map((list) => list.length) };
HAIRCUT.pack = tagOf(Object.assign(decode('012340100'), { haircut: 1 }))[HAIRCUT.tag] - 100;
if (HAIRCUT.pack !== HAIRCUT.hats * C.AVATAR_AGE.steps || digits[5].name !== 'style') throw new Error('avatar-looks: the hat tag no longer packs hat + hats x age + pack x haircut');
const hatWire = (v) => v < HAIRCUT.mult ? v : 100 + v % 10 + HAIRCUT.hats * (Math.floor(v / 10) % 100) + HAIRCUT.pack * Math.floor(v / HAIRCUT.mult);
if (tagOf(Object.assign(decode('012340100'), { grey: 1 }))[C.AVATAR_BROWS.tag] !== 10 + BROW_HAIR) throw new Error('avatar-looks: the brows tag no longer packs brows + 10 x grey');
const fields = [
  ...digits.map((d, i) => ({ name: d.name, at: i, mult: 1, radix: 10, none: 0 })),
  { name: 'height', at: 'height', mult: 1, radix: 0, none: -1 },
  { name: 'eyes', at: 'c', mult: mult('c', { eyes: C.EYES[1] }), radix: C.EYES.length, none: 0 },
  { name: 'freckles', at: 'c', mult: mult('c', { freckles: 1 }), radix: 4, none: 0 },
  { name: 'marks', at: 'c', mult: mult('c', { marks: 1 }), radix: 2, none: 0 },
  { name: 'blotch', at: 'c', mult: mult('c', { blotch: 1 }), radix: 2, none: 0 },
  { name: 'skinSeed', at: 'c', mult: mult('c', { freckles: 1, skinSeed: 1 }) - mult('c', { freckles: 1 }), radix: 0, none: 0 },
  { name: 'uTop', at: 'u', mult: 1, radix: mult('u', { top: C.TOPS[0], skin: C.SKIN_TONES[C.SKIN.length].c }), none: -1 },
  { name: 'skinExt', at: 'u', mult: mult('u', { top: C.TOPS[0], skin: C.SKIN_TONES[C.SKIN.length].c }), radix: 0, none: 0 },
  { name: 'bodyBuild', at: C.AVATAR_BUILD.tag, mult: 1, radix: 0, none: -1 },
  ...shapeNames.filter((n) => n !== 'noseSize').map((n) => ({ name: n, at: S.fields[n].tag, mult: 1, radix: n === 'headWidth' ? facePack : 0, none: S.mid })),
  { name: 'face', at: S.fields.headWidth.tag, mult: facePack, radix: 0, none: 0 },
  { name: 'noseSize', at: S.fields.noseSize.tag, mult: 1, radix: mult(S.fields.noseSize.tag, { noseForm: 1 }) - S.mid, none: S.mid },
  { name: 'noseForm', at: S.fields.noseSize.tag, mult: mult(S.fields.noseSize.tag, { noseForm: 1 }) - S.mid, radix: 0, none: 0 },
  { name: 'glasses', at: C.AVATAR_GLASSES.tag, mult: 1, radix: mult(C.AVATAR_GLASSES.tag, { earrings: 1 }), none: 0 },
  { name: 'earrings', at: C.AVATAR_GLASSES.tag, mult: mult(C.AVATAR_GLASSES.tag, { earrings: 1 }), radix: 0, none: 0 },
  { name: 'hat', at: C.AVATAR_HAT.tag, mult: 1, radix: mult(C.AVATAR_HAT.tag, { age: 1 }), none: 0 },
  { name: 'age', at: C.AVATAR_HAT.tag, mult: mult(C.AVATAR_HAT.tag, { age: 1 }), radix: 100, none: 0 },
  { name: 'haircut', at: C.AVATAR_HAT.tag, mult: HAIRCUT.mult, radix: 0, none: 0 }, // #3470: read out of the packed tag, see HAIRCUT
  { name: 'phones', at: C.AVATAR_PHONES.tag, mult: 1, radix: mult(C.AVATAR_PHONES.tag, { shoeModel: 1 }), none: 0 },
  { name: 'shoeModel', at: C.AVATAR_PHONES.tag, mult: mult(C.AVATAR_PHONES.tag, { shoeModel: 1 }), radix: mult(C.AVATAR_PHONES.tag, { socks: 1 }) / mult(C.AVATAR_PHONES.tag, { shoeModel: 1 }), none: 0 },
  { name: 'socks', at: C.AVATAR_PHONES.tag, mult: mult(C.AVATAR_PHONES.tag, { socks: 1 }), radix: 0, none: 0 },
  { name: 'necklace', at: C.AVATAR_NECKLACE.tag, mult: 1, radix: mult(C.AVATAR_NECKLACE.tag, { beardCut: 1, facial: 0 }), none: 0 },
  { name: 'beardCut', at: C.AVATAR_NECKLACE.tag, mult: mult(C.AVATAR_NECKLACE.tag, { beardCut: 1, facial: 0 }), radix: 10, none: 0 },
  // #3470: the beard's own colour, HAIR index + 1 (avatar-whiskers.mjs grows the beards, #3482)
  { name: 'beardColour', at: C.AVATAR_NECKLACE.tag, mult: mult(C.AVATAR_NECKLACE.tag, { beard: C.HAIR[0], facial: 2 }), radix: 0, none: 0 },
  { name: 'ring', at: C.AVATAR_RING.tag, mult: 1, radix: 0, none: 0 },
  { name: 'metal', at: C.AVATAR_RING.metalTag, mult: 1, radix: mult(C.AVATAR_RING.metalTag, { bracelet: 1 }), none: 0 },
  { name: 'bracelet', at: C.AVATAR_RING.metalTag, mult: mult(C.AVATAR_RING.metalTag, { bracelet: 1 }), radix: mult(C.AVATAR_RING.metalTag, { watch: 1 }) / mult(C.AVATAR_RING.metalTag, { bracelet: 1 }), none: 0 },
  { name: 'watch', at: C.AVATAR_RING.metalTag, mult: mult(C.AVATAR_RING.metalTag, { watch: 1 }), radix: 0, none: 0 },
  // #3469: the brows in the units (9 = like the hair, BROW_HAIR) and the grey hair in the tens
  { name: 'brows', at: C.AVATAR_BROWS.tag, mult: 1, radix: mult(C.AVATAR_BROWS.tag, { grey: 1, brows: C.HAIR[0] }), none: BROW_HAIR },
  { name: 'grey', at: C.AVATAR_BROWS.tag, mult: mult(C.AVATAR_BROWS.tag, { grey: 1, brows: C.HAIR[0] }), radix: 0, none: 0 },
  { name: 'legs', at: C.AVATAR_CLOTHES.legs.tag, mult: 1, radix: C.AVATAR_MAKEUP.pack, none: 0 },
  { name: 'lipstick', at: C.AVATAR_CLOTHES.legs.tag, mult: C.AVATAR_MAKEUP.pack, radix: L, none: 0 },
  { name: 'eyeMakeup', at: C.AVATAR_CLOTHES.legs.tag, mult: C.AVATAR_MAKEUP.pack * L, radix: E, none: 0 },
  { name: 'blush', at: C.AVATAR_CLOTHES.legs.tag, mult: C.AVATAR_MAKEUP.pack * L * E, radix: 0, none: 0 },
  { name: 'cut', at: C.AVATAR_CLOTHES.cut.tag, mult: 1, radix: 3, none: 0 },
  { name: 'outer', at: C.AVATAR_CLOTHES.cut.tag, mult: 3, radix: 3, none: 0 },
  { name: 'outerMode', at: C.AVATAR_CLOTHES.cut.tag, mult: 9, radix: 2, none: 0 },
  { name: 'pattern', at: C.AVATAR_CLOTHES.cut.tag, mult: C.AVATAR_PATTERN.pack, radix: 0, none: 0 },
  { name: 'years', at: YEARS, mult: 1, radix: 0, none: -1 }, // #3479
  { name: 'build', at: 'd', mult: 1, radix: 0, none: -1 },
  { name: 'tallIndex', at: 's', mult: 1, radix: 0, none: -1 },
];
// The multipliers above are read from the encoder; these packings are the decoder's own constants (#2147, #2170).
if (mult(C.AVATAR_CLOTHES.cut.tag, { cut: 0, outer: 1 }) !== 3 || mult(C.AVATAR_CLOTHES.cut.tag, { outer: 1, outerMode: 1 }) !== 12)
  throw new Error('avatar-looks: the cut tag no longer packs cut + 3 x (outer + 3 x mode)');
if (mult(C.AVATAR_CLOTHES.legs.tag, { legs: 0, lipstick: 1 }) !== C.AVATAR_MAKEUP.pack)
  throw new Error('avatar-looks: the legs tag no longer packs legs + pack x makeup');
const tags = [...tagOrder, 'd', 's', YEARS].map((tag) => ({ tag, encode: tagOrder.includes(tag) }));

// The reader Unreal implements: digits and one value per tag, then field = floor(value / mult) mod radix.
const sliderGroups = ['eol', 'jbr', 'tyh'];
// A brow colour alone after a packed grey keeps the grey (the web reads them one after the other).
const setBrows = (tags, v) => { tags.v = v < 10 && tags.v >= 10 ? tags.v - tags.v % 10 + v : v; };
function expand(tags, tag, value, style) {
  const packed = value - 100, group = sliderGroups.find((s) => s[0] === tag);
  if (group) {
    if (packed < 729) [...group].forEach((key, i) => { tags[key] = Math.floor(packed / 9 ** i) % 9; });
  } else if (tag === 'g') {
    if (packed < 900) {
      tags.g = packed % 5 + 10 * (Math.floor(packed / 5) % 5);
      const x = Math.floor(packed / 25);
      if (x % 10 < 5) tags.x = x;
    }
  } else if (tag === 'i') {
    if (packed >= 8 && packed < 88) { tags.i = Math.floor(packed / 8); setBrows(tags, packed % 8); }
  } else if (tag === 'k' || tag === 'a') { // #3469: the grey hair in with the build and the neck, or the neck alone
    const g = tag === 'k' ? 81 : 9;
    if (packed >= g && packed < 11 * g) {
      if (tag === 'k') tags.k = packed % 9;
      tags.a = Math.floor(packed / (g / 9)) % 9; tags.v = BROW_HAIR + 10 * Math.floor(packed / g);
    }
  } else if (tag === HAIRCUT.tag) {
    if (packed < HAIRCUT.pack) { if (value < 105) tags[tag] = value; return; } // hat and the last age step; nothing between
    const low = packed % HAIRCUT.pack, cut = Math.floor(packed / HAIRCUT.pack);
    tags[tag] = low % HAIRCUT.hats + 10 * Math.floor(low / HAIRCUT.hats) + (cut < HAIRCUT.counts[style] ? HAIRCUT.mult * cut : 0);
  } else tags[tag] = value;
}
function extension(values) {
  return tags.filter((t) => t.encode && t.tag in values).map((t) => t.tag + (t.tag === HAIRCUT.tag ? hatWire(values[t.tag]) : values[t.tag])).join('');
}
function compact(values, mark = '') {
  const v = { ...values };
  for (const [a, b, c] of sliderGroups) if (a in v && b in v && c in v) {
    v[a] = 100 + v[a] + 9 * v[b] + 81 * v[c];
    delete v[b]; delete v[c];
  }
  if ('g' in v && v.x < 36) {
    v.g = 100 + v.g % 10 + 5 * Math.floor(v.g / 10) + 25 * v.x;
    delete v.x;
  }
  const grey = Math.floor((v.v ?? 0) / 10);
  if (grey && extension(v).length + mark.length > C.AVATAR_LOOK_EXT_MAX) { // #3469 (config.js compactLookExt)
    const brows = v.v % 10, neck = v.a ?? S.mid;
    if (brows < C.HAIR.length) v.v = brows; else delete v.v;
    delete v.a;
    if ('k' in v) v.k += 100 + 9 * neck + 81 * grey; else v.a = 100 + neck + 9 * grey;
  }
  if ('i' in v && v.v < C.HAIR.length) { v.i = 100 + 8 * v.i + v.v; delete v.v; }
  return extension(v) + mark;
}
function parse(code) {
  const m = /^([0-9]+)([a-z].*)?$/.exec(code);
  if (!m || !valid(m[1])) return null;
  const ext = m[2] ?? '', tagv = {}; // (#3479: s100 … is the age, whatever other `s` follows)
  if (ext.length <= C.AVATAR_LOOK_EXT_MAX && /^(?:[a-z][0-9]{1,3}){0,28}$/.test(ext))
    for (const [, t, v] of ext.matchAll(/([a-z])([0-9]{1,3})/g)) if (tags.some((x) => x.tag === t)) {
      if (t === 's' && v >= 100) { if (v - 100 >= A.child[0] && v - 100 <= A.adult[1]) tagv[YEARS] = v - 100; }
      else if (v >= 100 && t !== 'w') expand(tagv, t, Number(v), Number(m[1][5]));
      else if (t === 'v') setBrows(tagv, Number(v));
      else if (t !== 'w') tagv[t] = Number(v);
      else if (v % facePack < S.steps && v < facePack * S.steps) {
        const face = Math.floor((v < facePack ? tagv[t] ?? 0 : v) / facePack);
        tagv[t] = face * facePack + v % facePack;
        if (tagv[t] === S.mid) delete tagv[t];
      }
    }
  for (const t of 'eoljbrtyha') if (tagv[t] === 4) delete tagv[t];
  for (const t of 'gxq') if (tagv[t] === 0) delete tagv[t];
  return { digits: m[1], tagv };
}
function field(p, f) {
  if (typeof f.at === 'number') return f.at < p.digits.length ? Number(p.digits[f.at]) : f.none;
  if (f.at === 'height') return p.digits.length === 12 ? Number(p.digits.slice(9)) : f.none;
  if (!(f.at in p.tagv)) return f.none;
  const v = Math.floor(p.tagv[f.at] / f.mult);
  return f.radix ? v % f.radix : v;
}
function unrealEncode(p) {
  const d = p.digits.length === 7 ? p.digits + '00' : p.digits;
  // #3489: the grown-up's mark comes last (config.js isAdultMark), only on a figure it can stand on
  const cm = field(p, fields.find((f) => f.name === 'height')), mark = p.tagv.s === ADULT && cm >= C.AVATAR_HEIGHT.grown && cm < C.AVATAR_HEIGHT.adult ? 's' + ADULT : '';
  const y = yearsOf(p), years = y < 0 ? '' : 's' + (100 + y), plain = extension(p.tagv) + mark, max = C.AVATAR_LOOK_EXT_MAX;
  if (years.length + plain.length <= max) return d + years + plain;
  const rest = plain.length > max ? compact(p.tagv, mark) : plain; // #3479: the years only take room that is left
  return d + (years.length + rest.length <= max ? years : '') + rest;
}
const fieldOf = Object.fromEntries(fields.map((f) => [f.name, f]));
const isChild = (p) => { const cm = field(p, fieldOf.height), H = C.AVATAR_HEIGHT; return ((p.tagv[YEARS] ?? 99) < A.adult[0]) || (cm >= 0 && cm < H.adult && !(p.tagv.s === ADULT && cm >= H.grown)); }; // (#3479: or an age under 18)
// #3479 (config.js ageRange, yearsOf, ageYears, ageAt, setYears) in whole numbers, as Unreal computes them
function yearsOf(p) { const y = p.tagv[YEARS] ?? -1, [lo, hi] = isChild(p) ? A.child : A.adult; return y >= lo && y <= hi ? y : -1; }
function ageYears(p) {
  const y = yearsOf(p); if (y >= 0) return y;
  return isChild(p) ? Math.min(Math.max(Math.floor((field(p, fieldOf.height) - A.grow[0]) / A.grow[1]), A.child[0]), A.child[1])
    : Math.floor((2 * A.young * LAST_STEP + 2 * A.span * field(p, fieldOf.age) + LAST_STEP) / (2 * LAST_STEP));
}
const stepOf = (y) => Math.min(Math.max(Math.floor((2 * (y - A.young) * LAST_STEP + A.span) / (2 * A.span)), 0), LAST_STEP);
// What the look's colours and choices resolve to (BPC_LundenLook's Apply reads the same).
function resolved(p) {
  const get = (n) => field(p, fields.find((f) => f.name === n));
  const skinExt = get('skinExt'), uTop = get('uTop');
  return {
    skin: skinExt ? C.SKIN.length - 1 + skinExt : get('skinDigit'), top: uTop >= 0 ? uTop : get('topDigit'),
    pants: get('pants'), shoes: get('shoes'), hair: get('hair'), style: get('style'), sleeves: get('sleeves'),
    gender: get('gender'), facial: get('facial'), height: get('height'),
  };
}
// The web's own answers for the same fields.
function web(code) {
  const lk = decode(code, 'avatar-looks'), idx = (arr, c) => arr.indexOf(c);
  const shape = Object.fromEntries(shapeNames.map((n) => [n, lk[n]]));
  return {
    skin: C.skinToneIndex(lk), top: idx(C.TOPS, lk.top), pants: idx(C.PANTS, lk.pants), shoes: idx(C.SHOES, lk.shoes),
    hair: idx(C.HAIR, lk.hair), style: lk.style, sleeves: lk.sleeves, gender: lk.gender, facial: lk.facial,
    height: Number.isInteger(lk.height) ? lk.height : -1, eyes: idx(C.EYES, lk.eyes),
    freckles: lk.freckles ?? 0, marks: lk.marks ?? 0, blotch: lk.blotch ?? 0, skinSeed: lk.skinSeed ?? 0,
    bodyBuild: Number.isInteger(lk.bodyBuild) ? lk.bodyBuild : -1, ...shape, face: C.faceOf(lk), noseForm: C.noseFormOf(lk),
    glasses: lk.glasses, earrings: lk.earrings, hat: lk.hat, age: C.ageStepOf(lk), ageYears: C.ageYears(lk), child: C.isChildLook(lk), haircut: C.haircutOf(lk), phones: lk.phones,
    shoeModel: C.shoeModelOf(lk), socks: C.socksOf(lk), necklace: lk.necklace, beardCut: lk.beardCut ?? 0, beardColour: lk.beard == null ? 0 : idx(C.HAIR, lk.beard) + 1, ring: lk.ring,
    metal: lk.metal, bracelet: lk.bracelet, watch: lk.watch, grey: C.greyStepOf(lk), brows: lk.brows == null ? BROW_HAIR : idx(C.HAIR, lk.brows),
    legs: lk.legs ?? 0, ...(() => { const m = C.makeupOf(lk); return { lipstick: m.lip, eyeMakeup: m.eye, blush: m.blush }; })(),
    cut: lk.cut ?? 0, outer: lk.outer ?? 0, outerMode: lk.outer ? lk.outerMode ?? 0 : 0, pattern: C.patternOf(lk),
  };
}
function compare(code) {
  const p = parse(code), w = web(code), r = p && { ...resolved(p), ageYears: ageYears(p), child: isChild(p) };
  if (!p) return valid(code.replace(/[a-z].*$/, '')) ? ['unparsed'] : [];
  const bad = [];
  for (const [k, v] of Object.entries(w)) {
    const f = fields.find((x) => x.name === k);
    const got = k in r ? r[k] : f ? field(p, f) : undefined;
    if (got !== v) bad.push(`${k}: table ${got}, web ${v}`);
  }
  const again = encode(decode(code, 'avatar-looks'));
  if (unrealEncode(p) !== again) bad.push(`encode: table ${unrealEncode(p)}, web ${again}`);
  return bad;
}

// Random looks through the web's own encoder: the table must agree on every field and on the re-encoding.
let rnd = 2291;
const pick = (n) => { rnd = (Math.imul(rnd, 1103515245) + 12345) >>> 0; return (rnd >>> 8) % n; };
const failures = [];
const RANDOM = 4000;
for (let i = 0; i < RANDOM; i++) {
  const lk = decode(String(pick(5)) + pick(10) + pick(6) + pick(4) + pick(8) + pick(5) + pick(2) + pick(2) + pick(4) + (pick(2) ? String(100 + pick(101)) : ''), 'x');
  const r = (n, p = 0.4) => (pick(1000) / 1000 < p ? pick(n) : undefined);
  const extra = {
    eyes: C.EYES[pick(C.EYES.length)], freckles: r(4), marks: r(2), blotch: r(2), skinSeed: r(C.AVATAR_SKIN_VARIATION.seeds),
    top: pick(3) ? undefined : C.TOPS[pick(C.TOPS.length)], skin: pick(3) ? undefined : C.SKIN_TONES[pick(C.SKIN_TONES.length)].c,
    bodyBuild: r(C.AVATAR_BUILD.steps), glasses: r(C.AVATAR_GLASSES.names.length), earrings: r(C.AVATAR_EARRINGS.names.length),
    haircut: r(9), hat: r(C.AVATAR_HAT.names.length), age: r(C.AVATAR_AGE.steps), grey: r(C.AVATAR_AGE.steps), phones: r(C.AVATAR_PHONES.names.length),
    shoeModel: r(C.AVATAR_SHOES.models.length), socks: r(C.AVATAR_SHOES.socks.length), necklace: r(C.AVATAR_NECKLACE.names.length),
    beardCut: r(C.AVATAR_BEARD_CUT.names.length), beard: pick(5) ? undefined : C.HAIR[pick(C.HAIR.length)], ring: r(11), metal: r(C.AVATAR_RING.metals.length), bracelet: r(7), watch: r(7),
    brows: pick(4) ? undefined : C.HAIR[pick(C.HAIR.length)], legs: r(C.AVATAR_CLOTHES.legs.names.length), lipstick: r(L),
    eyeMakeup: r(E), blush: r(C.AVATAR_MAKEUP.blush.names.length), cut: r(3), outer: r(3), outerMode: r(2),
    face: r(S.steps), pattern: r(C.AVATAR_PATTERN.names.length), noseForm: r(C.AVATAR_NOSE_FORMS.names.length),
    ...Object.fromEntries(shapeNames.map((n) => [n, r(S.steps)])),
  };
  for (const [k, v] of Object.entries(extra)) if (v !== undefined) lk[k] = v;
  if (!pick(3)) C.setYears(lk, pick(95)); // #3479
  const code = encode(lk), bad = compare(code);
  if (bad.length) failures.push(`${code}: ${bad.slice(0, 4).join('; ')}`);
}

// Fixed samples: legacy, height, extended, wire (d / s are read and not re-encoded, as encodeAvatarLook).
const sampleLooks = [
  ['legacy 7 digits', '1234567'.replace(/./g, (d, i) => String(Math.min(Number(d), digits[i].max)))],
  ['legacy 9 digits', '012340100'], ['9 digits, all maxima', digits.map((d) => d.max).join('')],
  ['chosen height 188', '310231011188'], ['chosen height 100', '000000000100'], ['chosen height 200', '444321113200'],
];
const extended = [
  ['eyes and freckles', { eyes: C.EYES[5], freckles: 2, marks: 1, skinSeed: 3 }],
  ['extended skin tone and red top', { skin: C.SKIN_TONES[C.SKIN_TONES.length - 1].c, top: C.TOPS[10] }],
  ['body build and face sliders', { bodyBuild: 7, eyeSize: 6, noseSize: 2, noseForm: 2 }],
  ['grey hair without and with a brow colour', { grey: 6 }], ['grey hair and brow colour', { grey: 10, brows: C.HAIR[6] }], // #3469
  ['glasses, earrings, hat, age', { glasses: 4, earrings: 3, hat: 3, age: 5 }],
  ['an age in years', { years: 45, age: 3 }], // #3479
  ['a hairstyle, alone', { haircut: 5 }], ['a hairstyle with hat and age', { haircut: 2, hat: 4, age: 10 }], // #3470
  ['headphones, boots and socks', { phones: 2, shoeModel: 1, socks: 2 }],
  ['necklace, ring, bracelet, watch', { necklace: 3, ring: 7, metal: 2, bracelet: 3, watch: 4 }],
  ['brows, skirt and makeup', { brows: C.HAIR[6], legs: 3, lipstick: 2, eyeMakeup: 1, blush: 1 }],
  ['hoodie, open jacket, stripes', { cut: 2, outer: 1, outerMode: 1, pattern: 1 }],
  ['everything at once', full],
];
const samples = sampleLooks.map(([what, code]) => ({ what, code }));
for (const [what, set] of extended) {
  const lk = decode('310231011177'); Object.assign(lk, set);
  samples.push({ what, code: encode(lk) });
}
samples.push({ what: 'wire code with build and seeded scale', code: C.encodeAvatarWireLook(Object.assign(decode('012340100', 'w'), { build: 2, tall: C.AVATAR_SEEDED_TALL[4] })) });
for (const s of samples) {
  const bad = compare(s.code);
  if (bad.length) failures.push(`sample ${s.what} ${s.code}: ${bad.join('; ')}`);
  const p = parse(s.code);
  s.encoded = encode(decode(s.code, 'avatar-looks'));
  s.fields = Object.fromEntries(fields.map((f) => [f.name, field(p, f)]));
  s.resolved = resolved(p);
}
// Malformed codes and extensions: the web refuses the whole code (its seed look) or drops only the extension.
const faceCases = steps.flatMap((face) => steps.map((headWidth) => {
  const code = encode({ ...decode('012340100'), face, headWidth });
  if (compare(code).length) failures.push('face case ' + code);
  return code;
}));
const freshLooks = Object.fromEntries(['', 'Klara', 'Arne', 'Östen', 'Åsa', '☕🌲'].map((name) => [name, encode(C.newPlayerLook(name))]));
// Exercise all five packed groups together, missing groups, and a wire-only overflow.
const { keepOlofFace, faceChoices } = await import(pathToFileURL(path.join(root, 'src/olofname.js')).href);
const dense = { ...decode('312340103177c473u74k8n38g44q102f132x24i10z193v7p330m4'), face: 8,
  ...Object.fromEntries(shapeNames.map((name) => [name, 8])) };
const densest = { skin: C.SKIN_TONES.at(-1).c, top: C.TOPS.at(-1), eyes: C.EYES[7], skinSeed: 5, freckles: 3, marks: 1, blotch: 1, age: 10, hat: 4, glasses: 4, earrings: 4,
  phones: 2, shoeModel: 3, socks: 2, necklace: 4, beardCut: 1, facial: 0, ring: 10, metal: 3, bracelet: 6, watch: 6, legs: 4, lipstick: 4, eyeMakeup: 3, blush: 2,
  cut: 2, outer: 2, outerMode: 1, pattern: 4, bodyBuild: 8, noseForm: 3, noseSize: 8 };
const compactCases = [];
for (const changes of [{}, { eyeSize: 1, eyeShape: 2, headLength: 3, jaw: 5, noseWidth: 6, ears: 7,
  browThick: 0, browY: 3, hairLength: 5, earrings: 2, glasses: 3, ring: 7 }, { eyeSize: 4 }, { ring: 0 }, { necklace: 0, beardCut: 0 }, { jaw: 4, browY: 4 },
  { grey: 10 }, { grey: 4, brows: undefined }, { grey: 7, neck: undefined }, { grey: 3, bodyBuild: undefined }, { grey: 1, bodyBuild: undefined, neck: undefined, brows: undefined }, // #3469
  { haircut: 8 }, { ...densest, grey: 10, haircut: 1 }, { ...densest, grey: 10 }, // #3470 first { ...densest, grey: 7, brows: undefined }, { ...densest, grey: 3, neck: undefined }, { ...densest, grey: 1, bodyBuild: undefined }, // the grey packed in k (without k no look is long enough to need `a`)
  { height: undefined, eyeShape: 4, noseWidth: 4, hairLength: 4, hat: 0, age: 0, cut: 0, outer: 0, pattern: 0 }]) {
  const lk = { ...dense, ...changes };
  for (const code of new Set([encode(lk), C.encodeAvatarWireLook(lk)])) {
    const p = parse(code), encoded = encode(decode(code)), expanded = extension(p.tagv);
    const bad = compare(code);
    if (bad.length) failures.push('compact ' + code + ': ' + bad.join(', '));
    const selected = fields.filter((f) => typeof f.at === 'string' && 'eoljbrtyhgxivka'.includes(f.at));
    compactCases.push({ code, encoded, expandedLength: expanded.length, edited: webSet(code, 'jaw', 4),
      fields: Object.fromEntries(selected.map((f) => [f.name, field(p, f)])),
      kept: encode(keepOlofFace('Olof', decode(code))) + 's9' });
  }
}
if (!compactCases.some((c) => /k[1-9][0-9]{2}/.test(c.code))) throw new Error('No look with the grey hair packed in with the build (#3469)');
if (compactCases[0].expandedLength <= C.AVATAR_LOOK_EXT_MAX) throw new Error('Missing long look fixture');
for (const group of sliderGroups) for (let i = 0; i < 729; i++) {
  const code = '012340100' + group[0] + (100 + i);
  if (compare(code).length) failures.push('packed slider ' + code);
}
for (let i = 108; i < 188; i++) {
  const code = '012340100i' + i;
  if (compare(code).length) failures.push('packed ring ' + code);
}
for (let g = 0; g < 25; g++) for (const x of [0, 1, 2, 3, 4, 10, 11, 12, 13, 14, 20, 21, 22, 23, 24, 30, 31, 32, 33, 34]) {
  const code = (x >= 20 ? '012340103' : '012340100') + 'g' + (100 + g + 25 * x);
  if (compare(code).length) failures.push('packed glasses ' + code);
}
const edgeCodes = ['q104', 'q105', 'q154', 'q155', 'q209', 'q595', 'q650', 'q999', 'g249', 'e829', 'j999', 't900', 'g725', 'i107', 'i188', 'e464', 'g100', 'i108', 'w4', 'w9', 'w19', 'w89', 'w90', 'w999', 'w62w3', 'w62w90'].map((tag) => '012340100' + tag).concat(['', '12345', '1234567890', '512340100', '0123401001', '012340100099', '012340100201', 'abc', '01234a100',
  '012340100,c1', '0123-0100', 'O12340100', '012340100C1', '012340100c1234', '012340100c', '012340100c1x']);
const edgeCases = edgeCodes.map((code) => {
  const m = /^([0-9]+)([a-z].*)?$/.exec(code), ok = !!m && valid(m[1]);
  const p = parse(code);
  if (!!p !== ok || (p && unrealEncode(p) !== encode(decode(code, 'avatar-looks')))) failures.push(`edge case ${JSON.stringify(code)}`);
  return { code, valid: ok, encoded: ok ? encode(decode(code, 'avatar-looks')) : '' };
});
if (failures.length) {
  console.error(`avatar-looks: the table disagrees with the web for ${failures.length} codes:\n  ${failures.slice(0, 12).join('\n  ')}`);
  process.exit(1);
}

// The mirror (#2291): the hall's IKEA NISSEDAL (src/config.js HALL_WALL.tall, src/keycabinet.js nissedal()), whose glass
// the web renders with a Reflector. Its glass is T.w − 2·frame by T.h − 2·frame, T.depth − 2 mm out from the wall along the
// mirror's local +z; Unreal's glass sits 1 mm in front of the imported one. A camera for the picture pair stands 0.8 m
// in front of it at the web's standing eye height.
const { webToUnreal, webYawToUnrealYaw } = await import(pathToFileURL(path.join(here, 'coordinates.mjs')).href);
const T = C.HALL_WALL.tall, nWeb = [Math.sin(T.rotY), 0, Math.cos(T.rotY)], out1 = T.depth - 0.002 + 0.001;
const centreWeb = [T.x + nWeb[0] * out1, T.y, T.z + nWeb[2] * out1];
const nU = webToUnreal(nWeb).map((v) => Math.round(v / 100 * 1e6) / 1e6), round = (v) => Math.round(v * 1000) / 1000;
const viewWeb = [T.x + nWeb[0] * 0.8, T.z + nWeb[2] * 0.8], viewYawWeb = Math.round(Math.atan2(nWeb[0], nWeb[2]) * 180 / Math.PI) + 0; // facing −n: web yaw 0 = north, 90 = west
const mirror = {
  what: 'the hall mirror (src/config.js HALL_WALL.tall): glass centre and outward normal in Unreal cm, glass size in cm',
  centre: webToUnreal(centreWeb).map(round), normal: nU, yaw: round(Math.atan2(nU[1], nU[0]) * 180 / Math.PI),
  width: round((T.w - 2 * T.frame) * 100), height: round((T.h - 2 * T.frame) * 100),
  view: { webAt: `${round(viewWeb[0])},${round(viewWeb[1])},${viewYawWeb}`, unreal: webToUnreal([viewWeb[0], 0, viewWeb[1]]).map(round),
    unrealYaw: round(webYawToUnrealYaw(viewYawWeb)), eyeCm: round(C.PLAYER.eye * 100) },
  // #2669: the own standing body is rooted this far behind the eye (m before avatar scaling; src/avatarselfview.js standRoot)
  selfStand: { back: C.SELF_STAND.back, crouchBack: C.SELF_STAND.crouchBack },
};

// #2670: the look menu's choices (WBP_LundenLookMenu). Every choice the Unreal figure draws, in the web customizer's own
// order and words (index.html's customizer buttons, src/customizer.js's generated sections). #2348: everything the web's
// customizer offers is offered (the outer layer last, worn by the weather as on the web)
// (docs/development/unreal.md). #2348: body build, hair length (morph targets, avatar-parts.mjs), the face and head
// sliders (morph targets too) and age (M_LundenLook) are, as the web's sliders, one value per step; the skin's variation,
// eye make-up and blush are M_LundenLook's too, and so are the top's pattern and the metal; the nose's form is morph targets.
const html = fs.readFileSync(path.join(root, 'index.html'), 'utf8');
function buttons(type) {
  const rows = [...html.matchAll(new RegExp(`<button data-type="${type}" data-index="(-?\\d+)"([^>]*)>([^<]*)</button>`, 'g'))];
  if (!rows.length) throw new Error(`avatar-looks: index.html has no ${type} buttons`);
  const unescape = (t) => t.replace(/&amp;/g, '&');
  return rows.map((m) => ({ value: Number(m[1]), name: unescape(m[3] || /aria-label="([^"]*)"/.exec(m[2])?.[1] || '') }));
}
const listed = (names, none) => names.map((n, i) => ({ value: i, name: i === 0 && none ? none : n }));
const SKIN_VAR_CHOICES = [['freckles', 'Fräknar', ['Inga', 'Lite', 'Måttligt', 'Mycket']], ['marks', 'Födelsemärken', ['Inga', 'Några']], ['blotch', 'Hudton', ['Jämn', 'Lätt ojämn']]]; // src/customizer.js SKIN_VAR_CHOICES
const EYE_NAMES = ['Bruna', 'Mörkbruna', 'Hasselbruna', 'Gröna', 'Gröngrå', 'Blå', 'Ljusblå', 'Grå']; // src/customizer.js EYE_NAMES
const BROW_NAMES = ['Mörkbruna', 'Bruna', 'Ljusbruna', 'Guldbruna', 'Blonda', 'Grå', 'Röda', 'Svarta']; // src/customizer.js BROW_NAMES
const BEARD_NAMES = ['Mörkbrunt', 'Brunt', 'Ljusbrunt', 'Guldbrunt', 'Blont', 'Grått', 'Rött', 'Svart']; // src/customizer.js BEARD_NAMES
const BUILD_WORDS = ['Mycket smal', 'Smal', 'Smal', 'Ganska smal', 'Medel', 'Ganska kraftig', 'Kraftig', 'Kraftig', 'Mycket kraftig']; // src/customizer.js BUILD_WORDS
// the web's hair-length slider has no words (src/customizer.js FACE_SECTIONS): these are the menu's own (*guess*), the middle the plain length
const GREY_WORDS = ['Inget', 'Lite', 'Vid tinningarna', 'Gråsprängt', 'Gråsprängt', 'Gråsprängt', 'Ganska grått', 'Ganska grått', 'Mest grått', 'Grått', 'Gråvitt']; // #3469 src/customizer.js GREY_WORDS
const HAIR_LENGTH_WORDS = ['Mycket kort', 'Kort', 'Kortare', 'Lite kortare', 'Normal', 'Lite längre', 'Längre', 'Lång', 'Mycket lång'];
// #2348: the face and head sliders (src/customizer.js FACE_SECTIONS) have no words either: per field the menu's own (*guess*),
// from the small end through the plain middle to the large end
const sliderWords = (low, lower, higher, high) => [`Mycket ${low}`, low[0].toUpperCase() + low.slice(1), lower[0].toUpperCase() + lower.slice(1),
  `Lite ${lower}`, 'Normal', `Lite ${higher}`, higher[0].toUpperCase() + higher.slice(1), high[0].toUpperCase() + high.slice(1), `Mycket ${high}`];
const FACE_WORDS = {
  eyeSize: sliderWords('små', 'mindre', 'större', 'stora'), eyeShape: sliderWords('smala', 'smalare', 'rundare', 'runda'),
  headWidth: sliderWords('smalt', 'smalare', 'bredare', 'brett'), headLength: sliderWords('kort', 'kortare', 'längre', 'långt'),
  jaw: sliderWords('spetsig', 'spetsigare', 'kantigare', 'kantig'), neck: sliderWords('kort', 'kortare', 'längre', 'lång'),
  noseSize: sliderWords('liten', 'mindre', 'större', 'stor'), noseWidth: sliderWords('smal', 'smalare', 'bredare', 'bred'),
  ears: sliderWords('små', 'mindre', 'större', 'stora'), browThick: sliderWords('tunna', 'tunnare', 'tjockare', 'tjocka'),
  browY: sliderWords('låga', 'lägre', 'högre', 'höga'),
};
const faceChoice = (key) => ({ key, group: 'Ansikte', title: C.AVATAR_SHAPE.fields[key].label, values: listed(FACE_WORDS[key]) });
if (Object.values(FACE_WORDS).some((w) => w.length !== C.AVATAR_SHAPE.steps)) throw new Error('avatar-looks: the face slider steps changed');
if (BUILD_WORDS.length !== C.AVATAR_BUILD.steps || GREY_WORDS.length !== C.AVATAR_AGE.steps || HAIR_LENGTH_WORDS.length !== C.AVATAR_SHAPE.steps)
  throw new Error('avatar-looks: the build, grey or hair-length steps changed');
const H = C.AVATAR_HEIGHT, heights = [];
for (let cm = H.min; cm <= H.max; cm += 5) heights.push({ value: cm, name: `${cm} cm` }); // the web's slider is per cm (*guess*: 5 cm steps)
const sided = (sides, per, names) => sides.flatMap((side, si) => per.map((n, k) => ({ value: 1 + si * per.length + k, name: `${n}, ${side.toLowerCase()}` })));
const choices = [
  { key: 'gender', group: 'Kropp', title: 'Figur', values: buttons('gender') },
  { key: 'height', group: 'Kropp', title: 'Längd', values: heights },
  { key: 'bodyBuild', group: 'Kropp', title: C.AVATAR_BUILD.label, values: listed(BUILD_WORDS) }, // #2348
  { key: 'age', group: 'Kropp', title: 'Ålder', values: Array.from({ length: A.adult[1] - A.child[0] + 1 }, (_, i) => ({ value: A.child[0] + i, name: `${A.child[0] + i} år` })) }, // #3479: years, within the kind's limits
  { key: 'skin', group: 'Kropp', title: 'Hudfärg', values: buttons('skin') },
  // #3482: the web's hairstyle buttons (10 x style digit + place in AVATAR_HAIRCUTS) and its knitted cap, the one style left
  { key: 'haircut', group: 'Hår', title: 'Frisyr', values: C.AVATAR_HAIRCUTS.flatMap((list, style) => list.map(([, name], i) => ({ value: 10 * style + i, name }))) },
  { key: 'style', group: 'Hår', title: 'Huvudbonad med hår', values: buttons('style') },
  { key: 'hairLength', group: 'Hår', title: C.AVATAR_SHAPE.fields.hairLength.label, values: listed(HAIR_LENGTH_WORDS) }, // #2348
  { key: 'grey', group: 'Hår', title: 'Grått hår', values: listed(GREY_WORDS) }, // #3469
  { key: 'hair', group: 'Hår', title: 'Hårfärg', values: buttons('hair') },
  { key: 'facial', group: 'Hår', title: 'Ansiktshår', values: buttons('facial') },
  { key: 'beard', group: 'Hår', title: 'Skäggfärg', values: [{ value: 0, name: 'Som håret' }, ...BEARD_NAMES.map((name, i) => ({ value: i + 1, name }))] }, // #3470
  { key: 'brows', group: 'Ansikte', title: 'Ögonbryn', values: [{ value: BROW_HAIR, name: 'Som håret' }, ...listed(BROW_NAMES)] },
  { key: 'eyes', group: 'Ansikte', title: 'Ögon', values: listed(EYE_NAMES) },
  ...['eyeSize', 'eyeShape'].map(faceChoice),
  { key: 'face', group: 'Ansikte', title: 'Huvudform', values: listed(faceChoices('')) },
  ...['headWidth', 'headLength', 'jaw', 'neck', 'noseSize', 'noseWidth'].map(faceChoice), // #2348
  { key: 'noseForm', group: 'Ansikte', title: C.AVATAR_NOSE_FORMS.label, values: listed(C.AVATAR_NOSE_FORMS.names) }, // #2348: morph targets (avatar-parts.mjs)
  ...['ears', 'browThick', 'browY'].map(faceChoice),
  { key: 'lipstick', group: 'Ansikte', title: 'Läppfärg', values: listed(C.AVATAR_MAKEUP.lips.names, 'Ingen läppfärg') },
  // #2348: eye make-up, blush and the skin's variation (src/customizer.js addMakeupSection, SKIN_VAR_CHOICES); M_LundenLook draws them
  { key: 'eyeMakeup', group: 'Ansikte', title: 'Ögonsmink', values: listed(C.AVATAR_MAKEUP.eyes.names, 'Inget ögonsmink') },
  { key: 'blush', group: 'Ansikte', title: 'Rouge', values: listed(C.AVATAR_MAKEUP.blush.names, 'Inget rouge') },
  ...SKIN_VAR_CHOICES.map(([key, title, names]) => ({ key, group: 'Hud', title, values: listed(names) })),
  // the web's "Ny placering" steps the seed by one; here each placement is a value (the words are the menu's own, *guess*)
  { key: 'skinSeed', group: 'Hud', title: 'Placering', values: Array.from({ length: C.AVATAR_SKIN_VARIATION.seeds }, (_, i) => ({ value: i, name: `Placering ${i + 1}` })) },
  { key: 'top', group: 'Kläder', title: 'Tröja', values: buttons('top') },
  { key: 'cut', group: 'Kläder', title: 'Modell', values: buttons('cut') },
  { key: 'pattern', group: 'Kläder', title: 'Mönster', values: buttons('pattern') }, // #2348: M_LundenLook draws it
  { key: 'sleeves', group: 'Kläder', title: 'Ärmar', values: buttons('sleeves') },
  // #2348: the outer layer and when it is worn (BPC_LundenLook StepWeather's state machine, src/avataroutwear.js stepOuter)
  { key: 'outer', group: 'Kläder', title: 'Ytterplagg', values: buttons('outer') },
  { key: 'outerMode', group: 'Kläder', title: 'Ytterplagg på', values: buttons('outerMode') },
  { key: 'legs', group: 'Kläder', title: 'Byxor och kjol', values: buttons('legs') },
  { key: 'pants', group: 'Kläder', title: 'Byxfärg', values: buttons('pants') },
  { key: 'shoeModel', group: 'Kläder', title: 'Skor', values: buttons('shoeModel') },
  { key: 'shoes', group: 'Kläder', title: 'Skofärg', values: buttons('shoes') },
  { key: 'socks', group: 'Kläder', title: 'Strumpor', values: buttons('socks') },
  { key: 'hat', group: 'Tillbehör', title: 'Huvudbonad', values: listed(C.AVATAR_HAT.names, 'Ingen huvudbonad') },
  { key: 'glasses', group: 'Tillbehör', title: 'Glasögon', values: listed(C.AVATAR_GLASSES.names, 'Inga glasögon') },
  { key: 'earrings', group: 'Tillbehör', title: 'Örhängen', values: listed(C.AVATAR_EARRINGS.names, 'Inga örhängen') },
  { key: 'phones', group: 'Tillbehör', title: 'Hörlurar', values: listed(C.AVATAR_PHONES.names, 'Inga hörlurar') },
  { key: 'necklace', group: 'Tillbehör', title: 'Halsband', values: listed(C.AVATAR_NECKLACE.names, 'Inget halsband') },
  { key: 'ring', group: 'Tillbehör', title: 'Ring', values: [{ value: 0, name: 'Ingen ring' }, ...sided(C.AVATAR_RING.sides, C.AVATAR_RING.fingers)] },
  { key: 'bracelet', group: 'Tillbehör', title: 'Armband', values: [{ value: 0, name: 'Inget armband' }, ...sided(C.AVATAR_WRIST.sides, C.AVATAR_WRIST.bracelets.slice(1))] },
  { key: 'watch', group: 'Tillbehör', title: 'Klocka', values: [{ value: 0, name: 'Ingen klocka' }, ...sided(C.AVATAR_WRIST.sides, C.AVATAR_WRIST.watches.slice(1))] },
  // #2348: the metal of the ring, bracelet and watch case (M_LundenLook); without any of them the web writes none, so neither does SetChoice
  { key: 'metal', group: 'Tillbehör', title: 'Metall', values: listed(C.AVATAR_RING.metals) },
  { key: 'kind', group: 'Kropp', title: 'Barn eller vuxen', values: buttons('kind') }, // #3489
];
// The edit BPC_LundenLook.SetChoice implements: write the field into its digit or tag (a tag back at its value when
// absent is dropped, as the encoder drops it), the compound choices as the web's setters, then the `u` tag (the top
// beyond the digit's ten and the extended skin tone) and the `z` tag (no metal without a ring, bracelet or watch).
const YOUNG = ['age', 'grey', 'facial', 'beardCut', 'beardColour']; // #3489: the fields a child does not have (config.js YOUNG)
const tagBase = Object.fromEntries(tags.map(({ tag }) => {
  const fs_ = fields.filter((f) => f.at === tag);
  return [tag, fs_.some((f) => f.none < 0) ? -1 : fs_.reduce((s, f) => s + f.none * f.mult, 0)];
}));
const uTopF = fieldOf.uTop, skinExtF = fieldOf.skinExt;
const rule = { // topsSeeded: the first top the `u` tag carries
  skinNear: C.SKIN_TONES.map((t) => t.near), skinOld: C.SKIN.length, topDigit: C.TOPS.map((t) => Number(encode(Object.assign(decode('012340100'), { top: t }))[1])),
  topsSeeded: C.TOPS.findIndex((t) => 'u' in tagOf(Object.assign(decode('012340100'), { top: t }))), uPack: skinExtF.mult, beardFacial: [0, 1, 2, 3, 0, 3, 3], beardCut: [0, 0, 0, 0, 1, 2, 3],
  haircut: HAIRCUT,
  tagBase: tags.map((t) => tagBase[t.tag]), buildSeeded: C.AVATAR_BUILD.seeded, buildMid: C.AVATAR_BUILD.mid,
};
if (rule.beardFacial.some((f, i) => { const lk = C.setBeardChoice(decode('012340100'), i); return lk.facial !== f || lk.beardCut !== rule.beardCut[i]; }))
  throw new Error('avatar-looks: setBeardChoice changed');
function setField(p, name, v) {
  const f = fieldOf[name];
  const d = p.digits.length === 7 ? p.digits + '00' : p.digits;
  if (typeof f.at === 'number') { p.digits = d.slice(0, f.at) + v + d.slice(f.at + 1); return; }
  if (f.at === 'height') { p.digits = d.slice(0, 9) + (v >= 0 ? String(v) : ''); return; }
  if (f.none < 0) { if (v < 0) delete p.tagv[f.at]; else p.tagv[f.at] = v; return; }
  const base = tagBase[f.at], old = f.at in p.tagv ? p.tagv[f.at] : base;
  const cur = Math.floor(old / f.mult) % (f.radix || 1 << 30), now = old + (v - cur) * f.mult;
  if (now === base) delete p.tagv[f.at]; else p.tagv[f.at] = now;
}
function choiceValue(p, key) {
  const get = (n) => field(p, fieldOf[n]);
  if (key === 'skin') return get('skinExt') > 0 ? rule.skinOld - 1 + get('skinExt') : get('skinDigit');
  if (key === 'top') return get('uTop') >= 0 ? get('uTop') : get('topDigit');
  if (key === 'facial') return get('beardCut') > 0 ? 3 + get('beardCut') : get('facial');
  if (key === 'beard') return get('beardColour');
  // #2348: without a chosen build the web's slider shows the seed's (avatarBuildStep): the wire's old build, else the middle
  if (key === 'haircut') return 10 * get('style') + get('haircut'); // #3482
  if (key === 'kind') return isChild(p) ? 0 : 1; // #3489
  if (key === 'age') return ageYears(p); // #3479
  if (key === 'bodyBuild') return get('bodyBuild') >= 0 ? get('bodyBuild') : get('build') >= 0 && get('build') <= 2 ? rule.buildSeeded[get('build')] : rule.buildMid;
  return get(key);
}
// (the skin seed without a skin variation is not written: choosing one then changes nothing, on the web too)
const skinVarOn = (p) => ['freckles', 'marks', 'blotch'].some((n) => field(p, fieldOf[n]) > 0);
// (nor the metal without a ring, bracelet or watch: the web writes none then)
const jewelOn = (p) => ['ring', 'bracelet', 'watch'].some((n) => field(p, fieldOf[n]) > 0);
// #3489 (config.js isChildLook): a figure below AVATAR_HEIGHT.adult is a child, unless its player chose Vuxen (from `grown` cm)
// Barn, Vuxen and the height within the kind's limits (config.js chooseKind, setHeight, without the web editor's memory).
// A session portrait (s9) has no room for the mark: its grown-up is never shorter than `adult`.
function setKind(p, key, v) {
  const H = C.AVATAR_HEIGHT, child = isChild(p), cm = field(p, fieldOf.height), portrait = p.tagv.s === 9;
  const lo = child ? H.min : portrait ? H.adult : H.grown, hi = child ? H.adult - 1 : H.max;
  const now = key === 'height' ? Math.min(Math.max(v, lo), hi) : v === 0 ? (cm >= 0 && cm < H.adult ? cm : C.KIND_HEIGHT.child) : !child || (cm >= H.grown && !portrait) ? cm : C.KIND_HEIGHT.adult;
  setField(p, 'height', now);
  if (key === 'kind' && (v === 0) !== child) delete p.tagv[YEARS]; // #3479: the other kind's age
  const young = key === 'kind' ? v === 0 : child;
  if (!portrait) { if (!young && now >= H.grown && now < H.adult) p.tagv.s = ADULT; else if (p.tagv.s === ADULT) delete p.tagv.s; }
  if (key === 'kind' && v === 0 && !child && !portrait) for (const name of YOUNG) setField(p, name, 0);
}
// (nor the beard's colour without a beard, a moustache or stubble: beardChoiceOf)
const beardOn = (p) => field(p, fieldOf.facial) > 0 || field(p, fieldOf.beardCut) === 1;
function setChoice(code, key, v) {
  const p = parse(code);
  if (key === 'kind' || key === 'height') { setKind(p, key, v); return unrealEncode(p); }
  let top = choiceValue(p, 'top'), tone = field(p, skinExtF);
  const clamp = (arr) => arr[Math.min(Math.max(v, 0), arr.length - 1)];
  const [young, old] = isChild(p) ? A.child : A.adult, years = Math.min(Math.max(v, young), old); // #3479
  if (key === 'age') setField(p, 'years', years);
  const name = key === 'skin' ? 'skinDigit' : key === 'top' ? 'topDigit' : key === 'haircut' ? 'style' : key === 'beard' ? 'beardColour' : key;
  setField(p, name, key === 'skin' ? clamp(rule.skinNear) : key === 'top' ? clamp(rule.topDigit) : key === 'facial' ? clamp(rule.beardFacial) : key === 'haircut' ? Math.floor(v / 10) : key === 'age' ? stepOf(years) : v);
  if (key === 'facial') setField(p, 'beardCut', clamp(rule.beardCut));
  if (!beardOn(p)) setField(p, 'beardColour', 0); // #3470: only with a beard to colour (config.js encodeAvatarLook)
  if (key === 'top') top = v;
  if (key === 'skin') tone = Math.max(0, v - rule.skinOld + 1);
  delete p.tagv[uTopF.at];
  if (tone > 0 || top >= rule.topsSeeded) p.tagv[uTopF.at] = top + rule.uPack * tone;
  if (field(p, fieldOf.ring) === 0 && field(p, fieldOf.bracelet) === 0 && field(p, fieldOf.watch) === 0) delete p.tagv[fieldOf.metal.at];
  // #2348: the skin seed is written only with a skin variation (config.js skinVarCode)
  if (!field(p, fieldOf.freckles) && !field(p, fieldOf.marks) && !field(p, fieldOf.blotch)) setField(p, 'skinSeed', 0);
  // #2348: and the outer layer's mode only with an outer layer (config.js encodeAvatarLook: om = ow && outerMode === 1)
  if (!field(p, fieldOf.outer)) setField(p, 'outerMode', 0);
  if (key === 'style') setField(p, 'haircut', 0); // #3470: the digit's own style
  if (key === 'haircut') setField(p, 'haircut', v % 10); // #3482
  return unrealEncode(p);
}
// The web's own setter for each choice (src/customizer.js's click handler), then its encoder.
function webSet(code, key, v) {
  const lk = decode(code, 'avatar-looks');
  if (key === 'skin') lk.skin = C.SKIN_TONES[v].c;
  else if (key === 'kind') C.chooseKind(lk, v === 0); // #3489
  else if (key === 'age') C.setYears(lk, v); // #3479
  else if (key === 'height') { const child = C.isChildLook(lk), [lo, hi] = C.heightRange(child); C.setHeight(lk, Math.min(Math.max(v, lo), hi), child); }
  else if (key === 'facial') C.setBeardChoice(lk, v);
  else if (key === 'beard') lk.beard = v === 0 ? null : C.HAIR[v - 1];
  else if (key === 'brows') lk.brows = v === BROW_HAIR ? null : C.HAIR[v];
  else if (key in { top: 1, pants: 1, shoes: 1, hair: 1, eyes: 1 }) lk[key] = { top: C.TOPS, pants: C.PANTS, shoes: C.SHOES, hair: C.HAIR, eyes: C.EYES }[key][v];
  else if (key === 'haircut') { lk.style = Math.floor(v / 10); lk.haircut = v % 10 || undefined; } // #3482, src/customizer.js
  else lk[key] = v;
  if (key === 'style') delete lk.haircut; // #3470
  return encode(lk);
}
const choiceSamples = [];
let choiceEdits = 0;
for (let i = 0; i < 600; i++) {
  const base = i < samples.length ? samples[i].code : encode(decode(String(pick(5)) + pick(10) + pick(6) + pick(4) + pick(8) + pick(5) + pick(2) + pick(2) + pick(4) + (pick(2) ? String(100 + pick(101)) : ''), 'x'));
  const code = encode(decode(base, 'avatar-looks'));
  let start = i < samples.length ? code : setChoice(setChoice(setChoice(code, 'ring', pick(11)), 'top', pick(11)), 'skin', pick(10));
  if (i >= samples.length && i < samples.length + compactCases.length) start = compactCases[i - samples.length].code;
  else if (i >= samples.length) start = setChoice(setChoice(start, 'face', pick(S.steps)), 'headWidth', pick(S.steps));
  for (const c of choices) for (const { value } of c.values) {
    const got = setChoice(start, c.key, value), want = webSet(start, c.key, value);
    choiceEdits++;
    if (got !== want) failures.push(`choice ${c.key}=${value} on ${start}: table ${got}, web ${want}`);
    else if (choiceValue(parse(got), c.key) !== value && !['height', 'age'].includes(c.key) /* within the kind's limits */ && !(c.key === 'skinSeed' && !skinVarOn(parse(got))) && !(c.key === 'metal' && !jewelOn(parse(got))) && !(c.key === 'beard' && !beardOn(parse(got))) && !(c.key === 'outerMode' && !field(parse(got), fieldOf.outer))) failures.push(`choice ${c.key}=${value} on ${start}: reads back ${choiceValue(parse(got), c.key)}`);
  }
}
// Fixed edits for tests/test_avatar_looks.py: one per choice, and a chain over every choice from one look.
let chain = samples.find((s) => s.what === 'everything at once').encoded;
for (const [i, c] of choices.entries()) {
  const oldIndex = i > choices.findIndex((choice) => choice.key === 'face') ? i - 1 : i;
  const v = c.key === 'face' ? 8 : c.values[(oldIndex * 7 + 3) % c.values.length].value, result = setChoice(chain, c.key, v);
  choiceSamples.push({ code: chain, choice: c.key, value: v, result });
  chain = result;
}
// #3489: Barn, Vuxen and the heights between them, and an ordinary edit that keeps the grown-up's mark (first, so the chain stays last)
choiceSamples.unshift(...[['310231011182q52x1', 'kind', 0], ['310231011150', 'kind', 1], ['310231011120', 'kind', 1], ['310231011150s8', 'kind', 0], ['310231011182', 'kind', 1],
  ['310231011150s8', 'height', 120], ['310231011182', 'height', 150], ['310231011150s8', 'height', 190], ['310231011120', 'height', 185], ['310231011150s8', 'age', 45], ['310231011150s8', 'age', 7], ['310231011120', 'age', 7], ['310231011120', 'age', 45], ['310231011182s161q60', 'kind', 0], ['310231011120s108', 'kind', 1], ['310231011182s161q60', 'height', 170], ['310231011112s112', 'jaw', 2], ['310231011150s8', 'jaw', 2]]
  .map(([code, choice, value]) => { const result = setChoice(code, choice, value), want = webSet(code, choice, value); if (result !== want) failures.push(`choice ${choice}=${value} on ${code}: table ${result}, web ${want}`); return { code, choice, value, result }; }));
if (failures.length) {
  console.error(`avatar-looks: the menu's choices disagree with the web for ${failures.length} edits:\n  ${failures.slice(0, 12).join('\n  ')}`);
  process.exit(1);
}

// #3425: a separate presentation order for the full-screen editor. Keep the choice keys and
// their codec indices stable. tests/avatar-editor.cjs compares this projection with the DOM
// after the web's own organizeControls() has moved the sections and built the selects.
function editorData() {
  const editor = C.AVATAR_EDITOR;
  const source = fs.readFileSync(path.join(root, 'src/customizer.js'), 'utf8');
  const tabs = /const categories = \[([^;]+)\];/.exec(source)?.[1] ?? '';
  const groups = [...tabs.matchAll(/\['([^']+)',\s*'([^']+)'\]/g)];
  const order = {
    body: ['kind', 'age', 'height', 'gender', 'bodyBuild', 'skin'],
    hair: ['haircut', 'style', 'hair', 'facial', 'beard', 'hairLength', 'grey'],
    face: ['face', 'eyes', 'eyeSize', 'eyeShape', 'headWidth', 'headLength', 'jaw', 'neck',
      'noseForm', 'noseSize', 'noseWidth', 'ears', 'brows', 'browThick', 'browY',
      'freckles', 'marks', 'blotch', 'skinSeed'],
    clothes: ['top', 'sleeves', 'cut', 'pattern', 'outer', 'outerMode', 'legs', 'pants', 'shoes', 'shoeModel', 'socks'],
    // The web repeats the same metal selector after the wrist models. Both edit a single value.
    accessories: ['glasses', 'hat', 'phones', 'earrings', 'necklace', 'lipstick', 'eyeMakeup', 'blush', 'ring', 'metal', 'bracelet', 'watch'],
  };
  const sliders = new Set(['height', 'bodyBuild', 'age', 'grey', ...shapeNames]);
  // Four skin swatches in index.html differ from the actual skin materials in config.js.
  // Match the visible buttons exactly, keeping material colours and code indices independent.
  const swatches = { eyes: C.EYES.map(hex), brows: C.HAIR.map(hex), beard: [null, ...C.HAIR.map(hex)] };
  for (const [, key, index, color] of html.matchAll(/<button data-type="(\w+)" data-index="(\d+)" style="background:(#[a-f0-9]{6})"/gi)) {
    (swatches[key] ??= [])[Number(index)] = color.toLowerCase();
  }
  const titles = { face: 'Ansiktsform', skinSeed: 'Ny placering', ring: 'Finger', outerMode: 'När ytterplagget syns', shoes: 'Skor', shoeModel: 'Skomodell' };
  const headings = { headWidth: 'Huvudform', noseForm: 'Näsa & öron', freckles: 'Hud' };
  const when = { sleeves: 'cut=0', outerMode: 'outer>0', grey: 'kind=1', facial: 'kind=1', beard: 'beard' };
  const remaining = new Map(choices.map(c => [c.key, c]));
  const categories = groups.map(([, tab, title]) => {
    if (!order[tab] || !editor.views[editor.tabs[tab]]) throw Error('Unknown editor category or view: ' + tab);
    const fields = order[tab].map(key => {
      const c = remaining.get(key);
      if (!c) throw Error('Unknown or repeated editor control: ' + key);
      remaining.delete(key);
      const view = Object.keys(editor.focus).find(v => editor.focus[v].includes(key)) ?? editor.tabs[tab];
      if (view !== 'hand' && !editor.views[view]) throw Error('Unknown focus view: ' + view);
      const kind = sliders.has(key) ? 'slider' : swatches[key] ? 'colors' : key === 'face' ? 'face' : key === 'skinSeed' ? 'next'
        : tab === 'accessories' || SKIN_VAR_CHOICES.some(([k]) => k === key) ? 'select' : 'buttons';
      const field = { key, title: titles[key] ?? c.title, kind, view, heading: headings[key], when: when[key] };
      if (kind === 'slider') Object.assign(field, { min: c.values[0].value, max: c.values.at(-1).value, step: 1 });
      // Skin is displayed light to dark, not in code order. Brows start with "Som håret".
      if (kind === 'colors') field.colors = c.values.map(({ value }) => {
        if (value === (key === 'brows' ? BROW_HAIR : key === 'beard' ? 0 : NaN)) return null; // like the hair
        if (!swatches[key][value]) throw Error('Missing editor swatch: ' + key + ' ' + value);
        return swatches[key][value];
      });
      return field;
    });
    return { key: tab, title, fields };
  });
  if (remaining.size) throw Error('Missing editor controls: ' + [...remaining.keys()].join(', '));
  return { ...editor, categories };
}

const looks = {
  formatVersion: 1,
  what: '#2291: look codes for Unreal (build_avatar_looks.py, tests/test_avatar_looks.py). Generated by ' +
    'tools/unreal-engine/avatar-looks.mjs from src/config.js; never edit by hand.',
  source: 'src/config.js encodeAvatarLook, decodeAvatarLook, avatarCodeValid, SKIN_TONES, TOPS, PANTS, SHOES, HAIR, EYES, AVATAR_HEIGHT, AVATAR_EDITOR, index.html, src/customizer.js organizeControls',
  digits, height: { min: C.AVATAR_HEIGHT.min, max: C.AVATAR_HEIGHT.max, base: C.AVATAR_HEIGHT.base,
    adult: C.AVATAR_HEIGHT.adult, grown: C.AVATAR_HEIGHT.grown, mark: ADULT, first: C.KIND_HEIGHT, young: YOUNG }, // #3489
  age: { ...A, last: LAST_STEP, key: YEARS }, // #3479: config.js AGE_YEARS; a child or a grown-up's years, the youngest and the oldest face
  extMax: C.AVATAR_LOOK_EXT_MAX, extMaxTags: 28, tags, fields,
  // The digit the encoder writes for each top (an extended top writes its own digit too) and each skin tone's old tone.
  topDigit: C.TOPS.map((t) => Number(encode(Object.assign(decode('012340100'), { top: t }))[1])),
  palettes: {
    skin: C.SKIN_TONES.map((t) => ({ colour: hex(t.c), near: t.near })), top: C.TOPS.map(hex), pants: C.PANTS.map(hex),
    shoes: C.SHOES.map(hex), hair: C.HAIR.map(hex), eyes: C.EYES.map(hex),
  },
  randomLooksChecked: RANDOM,
  samples,
  edgeCases, compactCases, faceCases, faceSteps, freshLooks,
  mirror, editor: editorData(),
  choices, choiceRule: rule, choiceEditsChecked: choiceEdits, choiceSamples,
};
const text = JSON.stringify(looks, (k, v) => Array.isArray(v) && v.length === 81 ? `@@${JSON.stringify(v)}@@` : (k === 'fields' && Array.isArray(v) ? v.map((f) => `@@${JSON.stringify(f)}@@`) : v), 1)
  .replace(/"@@(.*?)@@"/g, (m, r) => JSON.parse(`"${r}"`)) + '\n';
// tests/avatar_code_test.py runs Unreal's own graphs on these: random codes, a random choice, and the web's answers
const casesAt = process.argv.indexOf('--cases');
if (casesAt > 0) {
  const code = () => encode(C.setYears(decode(samples[pick(samples.length)].code, 'x'), 3 + pick(88))), any = (list) => list[pick(list.length)];
  const rows = [];
  for (let from = code(); rows.length < Number(process.argv[casesAt + 1]); from = pick(12) ? rows.at(-1).result : pick(2) ? code() : encode(decode(any(edgeCases.filter((c) => c.valid)).code, 'x'))) {
    const c = any(choices), v = c.key === 'height' ? 100 + pick(101) : any(c.values).value;
    rows.push({ code: from, choice: c.key, now: choiceValue(parse(from), c.key), value: v, result: setChoice(from, c.key, v) });
    if (rows.at(-1).result !== webSet(from, c.key, v)) throw new Error(`avatar-looks: ${from} ${c.key}=${v} differs from the web`);
  }
  await new Promise((done) => process.stdout.write(JSON.stringify(rows), done));
  process.exit(0);
}
if (process.argv.includes('--check')) {
  const old = fs.existsSync(out) ? fs.readFileSync(out, 'utf8') : '';
  if (old !== text) { console.error(`avatar-looks: ${path.relative(root, out)} is stale; run node tools/unreal-engine/avatar-looks.mjs`); process.exit(1); }
  console.log(`avatar-looks: ${path.relative(root, out)} matches src/config.js (${RANDOM} random looks, ${samples.length} samples and ${choiceEdits} menu edits agree)`);
} else {
  fs.writeFileSync(out, text);
  console.log(`avatar-looks: wrote ${path.relative(root, out)} (${tags.length} tags, ${fields.length} fields; ${RANDOM} random looks, ${samples.length} samples and ${choiceEdits} menu edits agree with the web)`);
}
