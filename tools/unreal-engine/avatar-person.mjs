// #3530: Realism Foundry 3D's shared person for Unreal, the one the web draws its players with (#3440). Three figures (man, woman, child),
// each a body (skin, eyes, lashes, mouth) and the everyday clothes (t-shirt, trousers, trainers), as GLBs on the looks' skeleton
// (models/avatar-rigged.glb, SK_LundenLook). Foundry builds every person from the same vertices, so height, build, age and the face
// sliders become morph targets: the difference to the same person built with one value changed. avatar-person-bake.mjs lays them on the skeleton.
//
//   node tools/unreal-engine/avatar-person.mjs [--out DIR] [--check]
//
// writes avatar-person.json (the morphs' rules, colours, cases and the GLBs' SHA-256) and, with --out, the GLBs and pictures (build inputs for
// build_avatar_person.py, not committed). --check fails when the JSON no longer matches the web. Foundry's files are only read.
//
// What the vertices carry. Body: UV0 the skin picture (row 0 is v = 0) or the iris picture. Skin: UV1 = (shade, flush). The rest: UV1 and UV2.x a colour
// (linear), UV2.y the share of the iris colour. Clothes: as the pieces of avatar-parts.mjs, so M_LundenLook colours them with the look's own.
import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';
import zlib from 'node:zlib';
import { fileURLToPath } from 'node:url';

globalThis.self ??= globalThis;
const T = await import('three');
const C = await import('../../src/config.js');
const { NAMES } = await import('../../src/olof.js');
const { humanRecipe } = await import('../../src/avatarhumanlook.js');
const { eyeColours, hairColours } = await import('../../src/realism-foundry-3d/human-colours.js');
const { bake, dress, EXPRESSIONS, GAZE, GRIPS } = await import('./avatar-person-bake.mjs');
const { plain, weightsOf } = await import('./avatar-person-rules.mjs');
const { jointOf, moves, writeGlb } = await import('./avatar-glb.mjs');

const OUT_JSON = fileURLToPath(new URL('./avatar-person.json', import.meta.url));
export const BODY = ['Skin', 'Instep', 'Eyes', 'Lashes', 'Mouth'], CLOTHES = ['Shirt', 'Trousers', 'Shoes', 'Soles', 'Bindings'];
export const SLOTS = ['M_LundenPersonSkin', 'M_LundenPersonEyes', 'M_LundenPersonPlain'];
const SLOT = { Skin: 0, Instep: 0, Eyes: 1, Lashes: 2, Mouth: 2 };
const REGION = { top: 1, pants: 2, fixed: 4, shoes: 5, under: 6, socks: 10 }; // src/avatar.js; the person has no use for the lips' and the leather's: the shirt under a jacket, and socks
const MID = C.AVATAR_SHAPE.mid, LAST = C.AVATAR_SHAPE.steps - 1;
// (the hair's length has no hair to move yet, and the brows are in the skin's picture)
export const SLIDERS = Object.keys(C.AVATAR_SHAPE.fields).filter((k) => !['hairLength', 'browThick', 'browY'].includes(k));
const ADULT = [{ field: 'height', at: [145, 160, null, 200] }, { field: 'bodyBuild', at: [0, null, 8] }, { field: 'years', at: [null, 50, 90] }];
export const FIGURES = {
  man: { base: { gender: 0, height: 178, adult: true, years: 25, bodyBuild: 4 }, axes: ADULT },
  woman: { base: { gender: 1, height: 166, adult: true, years: 25, bodyBuild: 4 }, axes: ADULT },
  child: { base: { gender: 0, height: 125, years: 9, bodyBuild: 4 }, axes: [{ field: 'height', at: [100, 112, null, 140, 160, 185] }, { field: 'bodyBuild', at: [0, null, 8] }, { field: 'years', at: [4, null, 14] }] },
};
const BARE = { hair: 'none', hat: 'none' };

/** The morphs of one figure: { name: { set: look fields } }, and the corners where two axes together are more than their sum. */
function steps({ base, axes }) {
  const one = {};
  for (const { field, at } of axes) for (const v of at) if (v !== null) one[`person_${field.toLowerCase()}_${v}`] = { [field]: v };
  for (const k of SLIDERS) for (const [end, v] of [['min', 0], ['max', LAST]]) one[`person_${k.toLowerCase()}_${end}`] = { [k]: v };
  for (let n = 1; n < C.AVATAR_NOSE_FORMS.names.length; n++) one['person_noseform_' + n] = { noseForm: n };
  const years = axes[2].at.filter((v) => v !== null), far = base.height > 140 ? [years.at(-1)] : years, corners = [];
  for (const h of [axes[0].at[0], ...base.height > 140 ? [] : [160], axes[0].at.at(-1)]) for (const y of far) corners.push({ name: `person_height_${h}_years_${y}`, of: [`person_height_${h}`, `person_years_${y}`] });
  return { one, corners };
}

/** The mesh without the points no triangle uses (the foot inside the shoe), for its file. */
export function used(mesh) {
  const at = new Int32Array(mesh.n).fill(-1), from = [];
  for (const i of mesh.index) if (at[i] < 0) at[i] = 0;
  for (let i = 0; i < mesh.n; i++) if (at[i] === 0) { at[i] = from.length; from.push(i); }
  const take = (a, size) => a.constructor.from({ length: size * from.length }, (_, k) => a[size * from[(k / size) | 0] + k % size]);
  const three = ({ name, pos, nor }) => ({ name, pos: take(pos, 3), nor: take(nor, 3) });
  return { ...mesh, ...three(mesh), n: from.length, index: mesh.index.map((i) => at[i]), morphs: mesh.morphs.map(three).filter(moves),
    ...Object.fromEntries([['col', 4], ['uv', 2], ['uv1', 2], ['uv2', 2], ['uv3', 2], ['jo', 4], ['we', 4]].map(([k, size]) => [k, take(mesh[k], size)])) };
}

export const r6 = (v) => Math.round(v * 1e6) / 1e6, sha = (b) => crypto.createHash('sha256').update(b).digest('hex');
export const linear = (hex) => new T.Color(hex), rgb = (c) => [c.r, c.g, c.b];

/** Foundry's eyes end with a wet rim whose points follow the shape of the lids, so only the eyeballs keep their vertices. */
function keep(name, mesh) {
  const n = mesh.geometry.attributes.position.count;
  if (name !== 'Eyes') return null;
  const { skinIndex } = mesh.geometry.attributes, balls = mesh.skeleton.bones.map((b) => /^(left|right)Eye$/.test(b.name)), ids = [];
  for (let i = 0; i < n; i++) if (balls[skinIndex.getX(i)]) ids.push(i);
  return ids;
}
const taken = (array, ids, size) => ids ? Float64Array.from({ length: ids.length * size }, (_, k) => array[ids[(k / size) | 0] * size + k % size]) : array;

/** One build of a figure as plain arrays per part, the same vertices whatever the look. */
export function build(look, wanted, live = false, { options, add, strides } = {}) {
  const made = bake(look, { names: wanted, live, strides, options: { ...BARE, ...options }, add }), names = wanted.filter((name) => made.parts[name]), out = { scale: made.scale, head: made.head, rise: made.rise, parts: {}, moves: {} };
  const ids = {};
  for (const name of names) {
    const p = made.parts[name], fake = { geometry: p.geometry, skeleton: made.skeleton };
    ids[name] = keep(name, fake);
    const color = p.geometry.attributes.color, tint = rgb(p.material.color), n = p.pos.length / 3;
    const colour = Float64Array.from({ length: 3 * n }, (_, k) => tint[k % 3] * (color ? color.getComponent((k / 3) | 0, k % 3) : 1));
    const place = ids[name] && new Map(ids[name].map((i, k) => [i, k])), index = Array.from(p.geometry.index.array);
    const kept = []; for (let t = 0; t < index.length; t += 3) { const f = index.slice(t, t + 3).map((i) => place ? place.get(i) : i); if (f.every((i) => i !== undefined)) kept.push(...f); }
    const uv = p.geometry.attributes.uv;
    out.parts[name] = { pos: taken(p.pos, ids[name], 3), nor: taken(p.nor, ids[name], 3), joints: taken(p.joints, ids[name], 4), weights: taken(p.weights, ids[name], 4),
      colour: taken(colour, ids[name], 3), uv: uv ? taken(uv.array, ids[name], 2) : new Float64Array(2 * n), index: kept, material: p.material };
  }
  for (const [move, by] of Object.entries(made.moves)) out.moves[move] = Object.fromEntries(Object.entries(by).map(([name, d]) => [name, { pos: taken(d.pos, ids[name], 3), nor: taken(d.nor, ids[name], 3) }]));
  return out;
}

// --- pictures -----------------------------------------------------------------------------------------------------------
export function png(data, width, height) {
  const rows = Buffer.alloc(height * (4 * width + 1));
  for (let y = 0; y < height; y++) Buffer.from(data.buffer, data.byteOffset + 4 * width * y, 4 * width).copy(rows, y * (4 * width + 1) + 1);
  const chunk = (type, body) => { const head = Buffer.alloc(4), tail = Buffer.alloc(4), named = Buffer.concat([Buffer.from(type), body]); head.writeUInt32BE(body.length); tail.writeUInt32BE(zlib.crc32(named) >>> 0); return Buffer.concat([head, named, tail]); };
  const header = Buffer.alloc(13); header.writeUInt32BE(width, 0); header.writeUInt32BE(height, 4); header.set([8, 6, 0, 0, 0], 8);
  return Buffer.concat([Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]), chunk('IHDR', header), chunk('IDAT', zlib.deflateSync(rows)), chunk('IEND', Buffer.alloc(0))]);
}
const light = (b) => (b /= 255) <= .04045 ? b / 12.92 : ((b + .055) / 1.055) ** 2.4, byte = (v) => Math.round(255 * ((v = Math.min(1, Math.max(0, v))) <= .0031308 ? 12.92 * v : 1.055 * v ** (1 / 2.4) - .055));

/** The skin's picture with the painted brows taken out into alpha (255 less their cover), from two brow colours. Hue of a brow over the skin: min(1.25, brow / skin). */
function bareBrows(dark, pale, skin, [darkBrow, paleBrow]) {
  const out = new Uint8Array(dark.length), hue = (brow, c) => Math.min(1.25, brow[c] / skin[c]);
  for (let i = 0; i < dark.length; i += 4) {
    // dark = bare (1 + cover (hue - 1)), and pale the same with its hue: the red channel gives the cover
    const a = light(dark[i]), b = light(pale[i]), ha = hue(darkBrow, 0) - 1, hb = hue(paleBrow, 0) - 1, q = b > 0 ? a / b : 1;
    const cover = dark[i] === pale[i] ? 0 : Math.min(1, Math.max(0, (1 - q) / (q * hb - ha)));
    for (let c = 0; c < 3; c++) out[i + c] = cover ? byte(light(dark[i + c]) / (1 + cover * (hue(darkBrow, c) - 1))) : dark[i + c];
    out[i + 3] = 255 - Math.round(255 * cover);
  }
  return out;
}

// --- colours ------------------------------------------------------------------------------------------------------------
const failures = [];
const luma = ([r, g, b]) => r * .21 + g * .72 + b * .07;
/** Foundry paints its skin as tone · shade · (1 + .05 f, 1 − 1.3 f fade, 1 − .64 f fade) for a flush f (people.js): shade and f back. */
function shadeAndFlush(colour, tone, name) {
  const fade = 1 - .45 * luma(tone), out = new Float64Array(colour.length / 3 * 2);
  let worst = 0;
  for (let i = 0; i < colour.length / 3; i++) {
    const [r, g, b] = [0, 1, 2].map((c) => colour[3 * i + c] / tone[c]), q = g / r, flush = Math.max(0, (1 - q) / (1.3 * fade + .05 * q)), shade = r / (1 + .05 * flush);
    worst = Math.max(worst, Math.abs(shade * (1 - .64 * flush * fade) - b));
    out.set([shade, flush], 2 * i);
  }
  if (worst > .004) failures.push(`${name}: the skin's colours are not tone, shade and flush (${worst})`);
  return out;
}
/** A colour as fixed + share · iris, from two irises. */
function irisShare(a, b, [ia, ib]) {
  const out = new Float64Array(a.length / 3 * 4), c = [0, 1, 2].reduce((m, k) => Math.abs(ia[k] - ib[k]) > Math.abs(ia[m] - ib[m]) ? k : m, 0);
  for (let i = 0; i < a.length / 3; i++) { const s = (a[3 * i + c] - b[3 * i + c]) / (ia[c] - ib[c]); out.set([...[0, 1, 2].map((k) => Math.max(0, a[3 * i + k] - s * ia[k])), s], 4 * i); }
  return out;
}
/** Which of the look's colours a garment's vertex takes, and how much of it. `dyed`: the same build in other colours, one at a time. */
export function region(colour, dyed, i, least = .5) {
  const at = (p) => [0, 1, 2].map((c) => p[3 * i + c]), now = at(colour);
  for (const [name, { to, from, colour: other }] of Object.entries(dyed)) {
    const moved = at(other).map((v, c) => (v - now[c]) / (to[c] - from[c])), share = moved.reduce((s, v) => s + v, 0) / 3;
    if (share > least) return [REGION[name], share, 0, 0];
  }
  return [REGION.fixed, ...now];
}

// --- the figures --------------------------------------------------------------------------------------------------------
export function meshOf(name, parts, base, morphs, fill, slotOf) {
  const order = [...parts].sort((a, b) => slotOf(a) - slotOf(b)), n = parts.reduce((t, p) => t + base.parts[p].pos.length / 3, 0);
  const pos = new Float32Array(3 * n), nor = new Float32Array(3 * n), col = new Float32Array(4 * n), uv = new Float32Array(2 * n), uv1 = new Float32Array(2 * n), uv2 = new Float32Array(2 * n), uv3 = new Float32Array(2 * n), jo = new Uint16Array(4 * n), we = new Float32Array(4 * n);
  const index = [], cuts = [], spans = {}, shaped = Object.keys(morphs).map((m) => ({ name: m, pos: new Float32Array(3 * n), nor: new Float32Array(3 * n) }));
  let o = 0, slot = 0;
  for (const part of order) {
    const p = base.parts[part], k = p.pos.length / 3;
    while (slot < slotOf(part)) { cuts.push(index.length); slot++; }
    pos.set(Float32Array.from(p.pos, r6), 3 * o); nor.set(Float32Array.from(p.nor, r6), 3 * o); we.set(p.weights, 4 * o);
    for (let i = 0; i < 4 * k; i++) jo[4 * o + i] = jointOf[NAMES[p.joints[i]]];
    for (let i = 0; i < k; i++) { uv3.set([pos[3 * (o + i)], pos[3 * (o + i) + 1]], 2 * (o + i)); fill(part, i, o + i, { pos, col, uv, uv1, uv2 }); }
    for (const t of shaped) { const d = morphs[t.name][part]; if (!d) continue; t.pos.set(Float32Array.from(d.pos, (v) => Math.abs(v) < 2e-5 ? 0 : r6(v)), 3 * o); t.nor.set(Float32Array.from(d.nor, (v) => Math.abs(v) < 2e-3 ? 0 : r6(v)), 3 * o); }
    for (const i of p.index) index.push(o + i);
    spans[part] = [o, k]; o += k;
  }
  return { spans, mesh: { name, n, pos, nor, col, uv, uv1, uv2, uv3, jo, we, lensFrom: index.length, morphs: shaped.filter(moves), index: Uint32Array.from(index), cuts } };
}

/** The skin's picture of a look without its brows, with their cover in alpha, and its relief. */
export function skinPictures(base) {
  const brows = [0, 4].map((i) => C.HAIR[i]), colour = brows.map((hair) => rgb(linear(hairColours[humanRecipe(plain({ hair })).options.hairColour])));
  const made = brows.map((hair) => dress(plain({ ...base, hair }), BARE)), [a, b] = made.map((d) => d.root.getObjectByName('Skin').material), tone = rgb(made[0].root.getObjectByName('Instep').material.color), { width, height } = a.map.image;
  for (const d of made) d.avatar.dispose();
  return { skin: { data: bareBrows(a.map.image.data, b.map.image.data, tone, colour), width, height }, relief: a.normalMap.image };
}

export function figure(id) {
  const spec = FIGURES[id], all = [...BODY, ...CLOTHES], look = plain(spec.base), base = build(look, all, true), { one, corners } = steps(spec), morphs = { ...base.moves }, rise = {};
  const less = (now, ...from) => Object.fromEntries(all.map((p) => {
    if (now.parts[p].pos.length !== base.parts[p].pos.length) throw new Error(`avatar-person: ${id} ${p} changes its vertices`);
    return [p, Object.fromEntries(['pos', 'nor'].map((k) => [k, now.parts[p][k].map((v, i) => v - base.parts[p][k][i] - from.reduce((s, f) => s + morphs[f][p][k][i], 0))]))];
  }));
  const shape = (name, set, from = []) => { const now = build(plain({ ...spec.base, ...set }), all); morphs[name] = less(now, ...from); rise[name] = now.rise - base.rise - from.reduce((s, f) => s + rise[f], 0); };
  for (const [name, set] of Object.entries(one)) shape(name, set);
  for (const { name, of } of corners) shape(name, { ...one[of[0]], ...one[of[1]] }, of);

  // a long sleeve hides the arm in it on the web (dropHidden), so here that much of the arm draws in, a little over half way to its own middle (*guess*)
  const skin = base.parts.Skin, thin = new Float64Array(skin.pos.length), sleeved = [{ sleeves: 1 }, { cut: 2 }].map((set) => new Set(build(plain({ ...spec.base, ...set }), ['Skin']).parts.Skin.index)), arm = ['shoulder', 'elbow', 'hand'].flatMap((n) => ['L', 'R'].map((s) => NAMES.indexOf(n + s)));
  const rings = new Map(), ring = (i) => `${skin.pos[3 * i] > 0} ${Math.round(skin.pos[3 * i + 1] / .02)}`, hidden = [...new Set(skin.index)].filter((i) => !sleeved.some((seen) => seen.has(i)) && arm.includes(skin.joints[4 * i]));
  for (const i of hidden) { const r = rings.get(ring(i)) ?? [9, -9, 9, -9]; [0, 2].forEach((c, k) => { const v = skin.pos[3 * i + c]; r[2 * k] = Math.min(r[2 * k], v); r[2 * k + 1] = Math.max(r[2 * k + 1], v); }); rings.set(ring(i), r); }
  for (const i of hidden) { const r = rings.get(ring(i)); [0, 2].forEach((c, k) => { thin[3 * i + c] = ((r[2 * k] + r[2 * k + 1]) / 2 - skin.pos[3 * i + c]) * .6; }); }
  morphs.under_sleeves = { Skin: { pos: thin, nor: new Float64Array(thin.length) } };

  if (id !== 'child') { // longer, thicker lashes
    const made = build(plain({ ...spec.base, eyeMakeup: 1 }), ['Lashes']).parts.Lashes, { Lashes } = base.parts; if (made.pos.length !== Lashes.pos.length) throw new Error('avatar-person: mascara changes the lashes');
    morphs.mascara = { Lashes: { pos: made.pos.map((v, i) => v - Lashes.pos[i]), nor: made.nor.map((v, i) => v - Lashes.nor[i]) } };
  }

  // colours: the skin's shade and flush, the iris's share, and which of the look's colours each garment takes
  const tone = base.parts.Instep.colour.slice(0, 3), flush = shadeAndFlush(base.parts.Skin.colour, tone, id);
  const eyes = [0, 5].map((i) => C.EYES[i]), iris = eyes.map((e) => rgb(linear(eyeColours[humanRecipe(plain({ eyes: e })).options.eyes]).multiplyScalar(1.5)));
  const other = build(plain({ ...spec.base, eyes: eyes[1] }), ['Eyes']), share = irisShare(base.parts.Eyes.colour, other.parts.Eyes.colour, iris);
  const dyed = Object.fromEntries([['top', 'top'], ['pants', 'pants'], ['shoes', 'shoes']].map(([name, field]) => {
    const to = 0x808080; return [name, { from: rgb(linear(look[field])), to: rgb(linear(to)), made: build(plain({ ...spec.base, [field]: to }), CLOTHES) }]; }));
  const body = meshOf(`SKM_LundenPerson_${id}_body`, BODY, base, morphs, (part, i, at, { uv, uv1, uv2, col }) => {
    const p = base.parts[part]; col.set([1, 1, 1, 1], 4 * at);
    uv.set(part === 'Instep' ? [0, 0] : [p.uv[2 * i], p.uv[2 * i + 1]], 2 * at); // (the picture's rim is plain skin)
    if (SLOT[part] === 0) uv1.set(part === 'Skin' ? [flush[2 * i], flush[2 * i + 1]] : [1, 0], 2 * at);
    else { const c = part === 'Eyes' ? share.slice(4 * i, 4 * i + 4) : [...p.colour.slice(3 * i, 3 * i + 3), 0]; uv1.set([c[0], c[1]], 2 * at); uv2.set([c[2], c[3]], 2 * at); }
  }, (part) => SLOT[part]);
  const clothes = meshOf(`SKM_LundenPerson_${id}_clothes`, CLOTHES, base, morphs, (part, i, at, { col, uv, uv1, uv2 }) => {
    const [r, a, b, c] = region(base.parts[part].colour, Object.fromEntries(Object.entries(dyed).map(([name, d]) => [name, { ...d, colour: d.made.parts[part].colour }])), i);
    col.set([0, 0, 0, 1], 4 * at); uv.set([r, base.parts[part].pos[3 * i + 2]], 2 * at); uv1.set([a, b], 2 * at); uv2.set([c, 0], 2 * at);
  }, () => 0);
  const pictures = skinPictures(spec.base);
  const axes = spec.axes.map(({ field, at }) => ({ field, at: at.map((v) => ({ v: v ?? spec.base[field], morph: v === null ? null : `person_${field.toLowerCase()}_${v}` })) }));
  const has = new Set([...body.mesh.morphs, ...clothes.mesh.morphs].map((m) => m.name)), named = (m) => has.has(m) ? m : null;
  return { id, base, body, clothes, tone,
    rules: { base: spec.base, axes, corners, sliders: SLIDERS.map((field) => ({ field, min: named(`person_${field.toLowerCase()}_min`), max: named(`person_${field.toLowerCase()}_max`) })),
      noseForms: [null, ...C.AVATAR_NOSE_FORMS.names.slice(1).map((_, n) => named('person_noseform_' + (n + 1)))],
      // how much higher Foundry's hips stand than the game's, in metres before the height scale: a seated figure comes down by it
      rise: { base: r6(base.rise), ...Object.fromEntries(Object.entries(rise).filter(([, v]) => Math.abs(v) > 1e-4).map(([k, v]) => [k, r6(v)])) } },
    ...pictures, iris: base.parts.Eyes.material.map.image };
}

/** A figure's vertices for morph weights: { part: positions }, in the bind pose. */
export function shaped({ body, clothes }, weights) {
  return Object.assign({}, ...[body, clothes].map(({ mesh, spans }) => {
    const pos = Float64Array.from(mesh.pos);
    for (const m of mesh.morphs) { const w = weights[m.name]; if (w) for (let i = 0; i < pos.length; i++) pos[i] += w * m.pos[i]; }
    return Object.fromEntries(Object.entries(spans).map(([name, [from, n]]) => [name, pos.subarray(3 * from, 3 * (from + n))]));
  }));
}

// Looks with everything at once: what the morphs give against the same person built whole.
const CASES = [['man', { height: 192, bodyBuild: 6, years: 47, jaw: 7, noseSize: 1, headWidth: 6 }], ['man', { height: 165, bodyBuild: 1, years: 70, noseForm: 1, ears: 8 }], ['man', { height: 200, bodyBuild: 2, years: 90, neck: 2 }],
  ['woman', { height: 172, bodyBuild: 5, years: 33, eyeSize: 7, eyeShape: 2 }], ['woman', { height: 150, bodyBuild: 7, years: 81, noseForm: 2, jaw: 1 }],
  ['child', { height: 104, bodyBuild: 4, years: 4, headLength: 6 }], ['child', { height: 133, bodyBuild: 2, years: 10, noseWidth: 7 }], ['child', { height: 158, bodyBuild: 6, years: 14, neck: 6 }], ['child', { height: 176, bodyBuild: 3, years: 16, jaw: 6 }]];

async function main() {
  const args = process.argv.slice(2), check = args.includes('--check'), outDir = args.includes('--out') ? path.resolve(args[args.indexOf('--out') + 1]) : null;
  const figures = Object.keys(FIGURES).map(figure), files = [], textures = {};
  const picture = (name, { data, width, height }) => {
    const hash = sha(data), same = Object.entries(textures).find(([, t]) => t.pixels === hash);
    if (same) return same[0];
    textures[name] = { size: [width, height], pixels: hash }; files.push([name + '.png', () => png(data, width, height)]);
    return name;
  };
  const out = { schema: 1, what: '#3530: Foundry\'s shared person for Unreal (build_avatar_person.py). Generated by tools/unreal-engine/avatar-person.mjs; never edit by hand.',
    release: JSON.parse(fs.readFileSync(new URL('../../src/realism-foundry-3d/foundry.lock.json', import.meta.url), 'utf8')).version ?? null,
    slots: SLOTS, live: [...EXPRESSIONS, ...Object.keys(GAZE), ...GRIPS.map((g) => 'grip_' + g)], gaze: GAZE, sliderMid: MID, figures: {} };
  for (const f of figures) {
    const meshes = Object.fromEntries([['body', f.body], ['clothes', f.clothes]].map(([kind, { mesh: whole }]) => {
      const mesh = used(whole);
      const { buf } = writeGlb({ ...mesh, slots: kind === 'body' ? SLOTS : ['M_LundenLook'] });
      files.push([mesh.name + '.glb', () => buf]);
      return [kind, { name: mesh.name, vertices: mesh.n, triangles: mesh.index.length / 3, morphs: mesh.morphs.map((m) => m.name), sha256: sha(buf) }];
    }));
    const cases = CASES.filter(([id]) => id === f.id).map(([, set]) => {
      const fields = { ...FIGURES[f.id].base, ...set }, whole = build(plain(fields), [...BODY, ...CLOTHES]), weights = weightsOf(f.rules, fields), mine = shaped(f, weights);
      const off = Object.fromEntries([...BODY, ...CLOTHES].map((p) => { let sum = 0, max = 0; const a = mine[p], b = whole.parts[p].pos, n = a.length / 3; for (let i = 0; i < n; i++) { const d = 1000 * whole.scale * Math.hypot(a[3 * i] - b[3 * i], a[3 * i + 1] - b[3 * i + 1], a[3 * i + 2] - b[3 * i + 2]); sum += d; max = Math.max(max, d); } return [p, [Math.round(10 * sum / n) / 10, Math.round(max)]]; }));
      if (off.Eyes[0] > 2 || off.Skin[0] > 6 || off.Soles[1] > 3) failures.push(`${f.id} ${JSON.stringify(set)}: the morphs are too far from the person: ${JSON.stringify(off)}`);
      const code = C.encodeAvatarLook(plain(fields)), back = C.decodeAvatarLook(code, 'avatar-person'), same = weightsOf(f.rules, { ...back, years: C.ageYears(back), bodyBuild: C.avatarBuildStep(back), noseForm: C.noseFormOf(back) });
      if (JSON.stringify(Object.entries(same).sort()) !== JSON.stringify(Object.entries(weights).sort())) failures.push(`${f.id}: the code ${code} does not give the look back`);
      return { code, fields, weights: Object.fromEntries(Object.entries(weights).map(([k, v]) => [k, r6(v)])), offMm: off };
    });
    out.figures[f.id] = { ...f.rules, meshes, skin: picture(`T_LundenPersonSkin_${f.id}`, f.skin), relief: picture(`T_LundenPersonRelief_${f.id}`, f.relief), iris: picture('T_LundenPersonIris', f.iris), cases };
  }
  // the look's own palettes in Foundry's colours (linear), by our index
  const tones = C.SKIN_TONES.map(({ c }) => { const d = dress(plain({ ...FIGURES.man.base, skin: c }), { ...BARE, detail: 'low' }), v = rgb(d.root.getObjectByName('Instep').material.color).map(r6); d.avatar.dispose(); return v; });
  out.palette = { skin: tones, iris: C.EYES.map((e) => rgb(linear(eyeColours[humanRecipe(plain({ eyes: e })).options.eyes]).multiplyScalar(1.5)).map(r6)), brow: C.HAIR.map((h) => rgb(linear(hairColours[humanRecipe(plain({ hair: h })).options.hairColour])).map(r6)) };
  out.textures = textures;
  if (failures.length) { console.error(`avatar-person: ${failures.length} failures:\n  ` + failures.join('\n  ')); process.exit(1); }
  const text = JSON.stringify(out, null, 1).replace(/\n {3,}([\]}0-9"{-])/g, (m, c) => (/[\]}]/.test(c) ? c : ' ' + c)) + '\n';
  const size = `${Object.values(out.figures).map((f) => `${f.meshes.body.triangles} + ${f.meshes.clothes.triangles}`).join(', ')} triangles`;
  if (check) {
    const old = fs.existsSync(OUT_JSON) ? fs.readFileSync(OUT_JSON, 'utf8').replace(/\r\n/g, '\n') : '';
    if (old !== text) { console.error('avatar-person: tools/unreal-engine/avatar-person.json is stale; run node tools/unreal-engine/avatar-person.mjs'); process.exit(1); }
    console.log(`avatar-person: avatar-person.json matches the web (${size})`);
  } else { fs.writeFileSync(OUT_JSON, text); console.log(`avatar-person: wrote avatar-person.json (${size})`); }
  if (outDir) { fs.mkdirSync(outDir, { recursive: true }); for (const [name, data] of files) fs.writeFileSync(path.join(outDir, name), data()); console.log(`avatar-person: ${files.length} files in ${outDir}`); }
}
if (process.argv[1] && fs.realpathSync(process.argv[1]) === fileURLToPath(import.meta.url)) await main();
