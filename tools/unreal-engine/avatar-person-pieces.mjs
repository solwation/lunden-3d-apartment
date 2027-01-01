// #3530: what Foundry's shared person wears on its head and body in Unreal: hair, brows, beards, glasses, hats, tops, legs and shoes, each a
// mesh of its own on the looks' skeleton, beside the bodies of avatar-person.mjs. Every shape is Foundry's own, dressed by the web's code.
//
//   node tools/unreal-engine/avatar-person-pieces.mjs [--out DIR] [--check]
//
// writes avatar-person-pieces.json (the pieces, who wears them, cases and the GLBs' SHA-256) and, with --out, the GLBs and the beard mask
// (build inputs for build_avatar_person.py, not committed). Takes about five minutes and 4.3 GB.
//
// Morph targets have the body's names, so one set of weights drives everything. Foundry cuts a garment and grows a beard anew for every shape, with
// other vertices each time. So a piece is built once and then follows the body's own morph targets, each vertex as the surface beside it
// (`follow`). The hair of an older person or a smaller child, the hair's length, hair under a hat and hair on a hood are grown by Foundry's own code.
//
// What the vertices carry. Hair, brows, beards: as avatar-hair.mjs and avatar-whiskers.mjs, for M_LundenHair. Clothes, glasses, hats: as the
// pieces of avatar-parts.mjs, for M_LundenLook. Bare arms and legs: as the body, for M_LundenPersonSkin.
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { Worker, isMainThread, parentPort, workerData } from 'node:worker_threads';

globalThis.self ??= globalThis;
const T = await import('three');
const C = await import('../../src/config.js');
const { NAMES, bindAt } = await import('../../src/olof.js');
const { blushes, eyeMakeups, lipstickColours } = await import('../../src/realism-foundry-3d/make-up.js');
const { humanRecipe } = await import('../../src/avatarhumanlook.js');
const { hairColours } = await import('../../src/realism-foundry-3d/human-colours.js');
const { beardStyles, growHair, hairStyles } = await import('../../src/realism-foundry-3d/hair.js');
const { byteGain, skinMap } = await import('../../src/realism-foundry-3d/skin-map.js');
const { hatSteps } = await import('../../src/realism-foundry-3d/hats.js');
const { BODY, CLOTHES, FIGURES, SLOTS, build, figure, linear, meshOf, png, r6, skinPictures, region, rgb, sha, used } = await import('./avatar-person.mjs');
const { dress } = await import('./avatar-person-bake.mjs');
const { fieldsOf, plain, wear } = await import('./avatar-person-rules.mjs');
const { writeGlb } = await import('./avatar-glb.mjs');

const OUT_JSON = fileURLToPath(new URL('./avatar-person-pieces.json', import.meta.url));
const SKIN = SLOTS[0], CLOTH = 'M_LundenLook', LENS = 'M_LundenLookLens', HAIR = 'M_LundenHair';
const FADES = { beard: 2, brow: 3 }; // UV2.x in M_LundenHair: whose colour the hairs have
const SHORT = { hair: 'short', hairDetail: 'low' };
// What of a whole person is a piece's own. `set`: the look's fields that make it.
const OUTFITS = {
  top: { tee: {}, long: { sleeves: 1 }, tank: { cut: 1 }, hoodie: { cut: 2 }, jacket: { cut: 3, outer: 1, sleeves: 1 }, coat: { cut: 4, outer: 2, sleeves: 1 } },
  // (trousers go into boots, with other points than over a shoe)
  bottom: { trousers: {}, shorts: { legs: 1 }, wide: { legs: 2 }, trousers_boots: { shoeModel: 1 }, wide_boots: { legs: 2, shoeModel: 1 }, skirt: { legs: 3 }, dress: { legs: 4 } },
  shoes: { trainers: {}, leather: { shoeModel: 2 }, boots: { shoeModel: 1, legs: 1 }, sandals: { shoeModel: 3, legs: 1 }, sandals_socks: { shoeModel: 3, legs: 1, socks: 2 } },
  socks: { socks: { socks: 2, legs: 1 }, socks_sandals: { socks: 2, legs: 1, shoeModel: 3 } }, // (in a closed shoe only the foot that shows)
  glasses: { round: { glasses: 1 }, square: { glasses: 2 }, sun: { glasses: 3 }, aviator: { glasses: 4 } },
  hat: { cap: { hat: 1 }, cap_back: { hat: 2 }, knit: { hat: 3 }, felt: { hat: 4 } },
};
const PARTS = { top: ['Shirt', 'Sleeves', 'Tailoring', 'Shoulders', 'Arms', 'Jacket', 'Fastenings', 'Coattails'], bottom: ['Trousers', 'Seams', 'Skirt', 'Briefs', 'Legs'], shoes: ['Shoes', 'Soles'], socks: ['Socks'], glasses: ['Glasses', 'Lenses'], hat: ['Hat'] };
const DYES = { top: ['top'], bottom: ['pants'], shoes: ['shoes'], socks: ['socks'], glasses: [], hat: ['top'] }, JACKETS = ['jacket', 'coat'], SKIRTS = ['skirt', 'dress']; // whose colours each can have
const CALF = .125, SOCK = .001, WHITE = 0xf2f0ec, DARK = 0x25262b; // how far a sock lies outside the skin, and Foundry's sock colours (people.js sockColours)
const BESIDE = { top: ['Shirt', 'Skin'], bottom: ['Trousers'], shoes: ['Shoes', 'Soles', 'Instep'], socks: ['Trousers', 'Instep'], glasses: ['Skin'], hat: ['Skin'], hair: ['Skin', 'Shirt'] }; // the surfaces each follows
const BEARDS = { beard: { facial: 1 }, moustache: { facial: 2 }, full: { facial: 3 }, short: { facial: 3, beardCut: 2 }, goatee: { facial: 3, beardCut: 3 } };
export const PRESS = { cap: 'cap', cap_back: 'cap-back', knit: 'knit', felt: 'felt-plain' }; // Foundry's hats, each with its own way of pressing the hair
const HEAD = /^person_(height|bodybuild|years|headwidth|headlength|jaw|ears|neck)_/;

// --- following the body -------------------------------------------------------------------------------------------------
const CELL = .012, WIDE = .015;
class Cloud {
  constructor(size) { this.size = size; this.cells = new Map(); this.at = []; this.ref = []; }
  key(i, j, k) { return i + 2048 * (j + 2048 * k); }
  cell(v) { return Math.floor(v / this.size) + 1024; }
  add(p, ref) { const k = this.key(...p.map((v) => this.cell(v))); if (!this.cells.has(k)) this.cells.set(k, []); this.cells.get(k).push(this.at.length); this.at.push(p); this.ref.push(ref); }
  /** [index, distance] of the points within `spread(nearest)` of `p`. */
  near(p, spread) {
    const c = p.map((v) => this.cell(v)), found = [];
    let best = Infinity;
    for (let r = 0; r < 60; r++) {
      if (best < Infinity && (r - 1) * this.size > spread(best)) break;
      for (let i = -r; i <= r; i++) for (let j = -r; j <= r; j++) for (let k = -r; k <= r; k += Math.max(Math.abs(i), Math.abs(j)) === r || r === 0 ? 1 : 2 * r) {
        const list = this.cells.get(this.key(c[0] + i, c[1] + j, c[2] + k)); if (!list) continue;
        for (const q of list) { const a = this.at[q], d = Math.hypot(a[0] - p[0], a[1] - p[1], a[2] - p[2]); best = Math.min(best, d); found.push([q, d]); }
      }
    }
    return { best, found: found.filter(([, d]) => d <= spread(best)) };
  }
}
/** Points all over some of the figure's parts, each as [[mesh, vertex, share], …], close together (`fine`) and as means of 15 mm. */
function surfaceOf(f, parts) {
  const fine = new Cloud(CELL), wide = new Cloud(WIDE), heaps = new Map();
  for (const part of parts) {
    const { mesh, spans } = BODY.includes(part) ? f.body : f.clothes, [from, n] = spans[part], at = (i) => [mesh.pos[3 * i], mesh.pos[3 * i + 1], mesh.pos[3 * i + 2]];
    for (let i = from; i < from + n; i++) fine.add(at(i), [[mesh, i, 1]]); // (also what the everyday clothes hide)
    for (let t = 0; t < mesh.index.length; t += 3) {
      const ids = [0, 1, 2].map((k) => mesh.index[t + k]); if (ids[0] < from || ids[0] >= from + n) continue;
      const P = ids.map(at), long = Math.max(...[0, 1, 2].map((k) => Math.hypot(...P[k].map((v, c) => v - P[(k + 1) % 3][c])))), cuts = Math.max(1, Math.ceil(long / .006));
      for (let a = 0; a <= cuts; a++) for (let b = 0; a + b <= cuts; b++) {
        const w = [a / cuts, b / cuts, 1 - (a + b) / cuts], ref = ids.map((i, k) => [mesh, i, w[k]]).filter((r) => r[2] > 1e-9);
        fine.add([0, 1, 2].map((c) => P[0][c] * w[0] + P[1][c] * w[1] + P[2][c] * w[2]), ref);
      }
    }
  }
  fine.at.forEach((p, i) => { const k = wide.key(...p.map((v) => wide.cell(v))); if (!heaps.has(k)) heaps.set(k, []); heaps.get(k).push(i); });
  for (const ids of heaps.values()) wide.add([0, 1, 2].map((c) => ids.reduce((s, i) => s + fine.at[i][c] / ids.length, 0)), ids.map((i) => [i, 1 / ids.length]));
  const deltas = new Map(), nFine = fine.at.length;
  /** How far each of the points moves with a morph target (first the close ones, then the means): dx, dy, dz and the normal's change. */
  const moved = (name) => {
    if (deltas.has(name)) return deltas.get(name);
    const by = new Map([f.body.mesh, f.clothes.mesh].map((m) => [m, m.morphs.find((x) => x.name === name)])), a = new Float32Array(6 * (nFine + wide.at.length));
    fine.ref.forEach((ref, i) => { for (const [mesh, v, w] of ref) { const m = by.get(mesh); if (m) for (let c = 0; c < 3; c++) { a[6 * i + c] += w * m.pos[3 * v + c]; a[6 * i + 3 + c] += w * m.nor[3 * v + c]; } } });
    wide.ref.forEach((ref, i) => { for (const [v, w] of ref) for (let c = 0; c < 6; c++) a[6 * (nFine + i) + c] += w * a[6 * v + c]; });
    deltas.set(name, a);
    return a;
  };
  return { fine, wide, nFine, moved };
}
/** The body's morph targets for a piece's points: each moves as the surface around it, weighted by nearness. `root(i)`: whose place counts. */
function follow(surface, pos, names, root = (i) => i) {
  const n = pos.length / 3, start = new Int32Array(n + 1), ids = [], shares = [];
  const near = (cloud, p, share, from) => {
    const spread = (d) => Math.min(.002, 5 * d + 1e-4) + .35 * d, { best, found } = cloud.near(p, (d) => d + 2.5 * spread(d)), s = spread(best), w = found.map(([, d]) => Math.exp(-(((d - best) / s) ** 2) / 2)), sum = w.reduce((a, b) => a + b, 0);
    found.forEach(([q], k) => { ids.push(from + q); shares.push(share * w[k] / sum); });
    return best;
  };
  for (let i = 0; i < n; i++) {
    start[i] = ids.length;
    if (root(i) !== i) continue;
    const p = [pos[3 * i], pos[3 * i + 1], pos[3 * i + 2]], at = ids.length, best = surface.wide.near(p, (d) => d).best > .03 ? 1 : near(surface.fine, p, 1, 0);
    const far = Math.min(1, Math.max(0, (best - .008) / .006)); // the means take over from 8 to 14 mm
    if (far === 1) ids.length = shares.length = at; else for (let k = at; k < ids.length; k++) shares[k] *= 1 - far;
    if (far > 0) near(surface.wide, p, far, surface.nFine);
  }
  start[n] = ids.length;
  const id = Int32Array.from(ids), share = Float64Array.from(shares), sum = new Float64Array(6);
  return Object.fromEntries(names.map((name) => {
    const d = surface.moved(name), dp = new Float32Array(3 * n), dn = new Float32Array(3 * n);
    for (let i = 0; i < n; i++) {
      if (root(i) === i) { sum.fill(0); for (let k = start[i]; k < start[i + 1]; k++) { const q = 6 * id[k], w = share[k]; for (let c = 0; c < 6; c++) sum[c] += w * d[q + c]; } } // (a root comes before what hangs on it)
      for (let c = 0; c < 3; c++) { dp[3 * i + c] = sum[c]; dn[3 * i + c] = sum[3 + c]; }
    }
    return [name, { pos: dp, nor: dn }];
  }));
}

// --- hair ---------------------------------------------------------------------------------------------------------------
/** A built person's head in Foundry's own units (mm from the middle of the eyes), read back from its meshes: what people.js grows hair on. */
export function headOf(root) {
  const part = (name) => root.getObjectByName(name).geometry, skeleton = root.getObjectByName('Skin').skeleton;
  const hairs = part('Bristles').attributes.position, a = new T.Vector3(), b = new T.Vector3();
  let wide = 0; for (let i = 0; i < hairs.count; i += 5) wide += a.fromBufferAttribute(hairs, i).distanceTo(b.fromBufferAttribute(hairs, i + 1)) / (hairs.count / 5);
  const scale = wide / .00042; // (a brow hair is .42 mm wide at its root)
  const bone = (name) => a.setFromMatrixPosition(skeleton.boneInverses[skeleton.bones.findIndex((o) => o.name === name)].clone().invert()).toArray();
  const [, eyeY, eyeZ] = bone('leftEyeSocket'), local = (p, i) => [p.getX(i) / scale * 1000, (p.getY(i) - eyeY) / scale * 1000, (p.getZ(i) - eyeZ) / scale * 1000];
  const triangles = (name) => { const { attributes: { position }, index } = part(name), out = []; for (let t = 0; t < index.count; t += 3) out.push([0, 1, 2].map((k) => local(position, index.getX(t + k)))); return out; };
  return { scale, eyeY, eyeZ, skeleton, joint: Object.fromEntries(['head', 'neck'].map((n) => [n, bone(n)[1]])), bristles: Array.from({ length: hairs.count }, (_, i) => local(hairs, i)),
    skin: triangles('Skin').filter((t) => t.some((p) => p[1] > -270 && Math.abs(p[0]) < 120)), shirt: triangles('Shirt'),
    place: (p) => [p[0] / 1000 * scale, p[1] / 1000 * scale + eyeY, p[2] / 1000 * scale + eyeZ] };
}
const ease = T.MathUtils.smoothstep, LENGTHS = { hair_short: .5, hair_long: 1.3 }; // (people.js: 1 + .5 or .3 of the slider)
function grown(name, head, options, more = {}) {
  const hair = growHair(name, { skin: head.skin, shirt: head.shirt, age: options.age, figure: options.figure, seed: options.seed, detail: 'low', length: 1, grid: 1, ...more });
  return hair;
}
/** Grown hair as a mesh of the person, tied to head, neck and chest as people.js ties it. */
function hairMesh(name, hair, head, position = hair.position) {
  const n = hair.tones.length, at = new Float32Array(3 * n), joints = new Uint16Array(4 * n), weights = new Float32Array(4 * n), g = new T.BufferGeometry(), id = (bone) => head.skeleton.bones.findIndex((o) => o.name === bone);
  const [h, k, c] = ['head', 'neck', 'upperChest'].map(id);
  for (let i = 0; i < n; i++) {
    const p = head.place(position.slice(3 * i, 3 * i + 3)), y = head.place(hair.position.slice(3 * i, 3 * i + 3))[1], up = ease(y, head.joint.neck, head.joint.head), low = ease(y, head.joint.neck - .12 * head.scale, head.joint.neck);
    at.set(p, 3 * i); joints.set(up > 0 ? [h, k, 0, 0] : [k, c, 0, 0], 4 * i); weights.set(up > 0 ? [up, 1 - up, 0, 0] : [low, 1 - low, 0, 0], 4 * i);
  }
  g.setAttribute('position', new T.BufferAttribute(at, 3)); g.setIndex([...hair.index]); g.computeVertexNormals();
  g.setAttribute('uv', new T.Float32BufferAttribute(hair.uv, 2)); g.setAttribute('skinIndex', new T.BufferAttribute(joints, 4)); g.setAttribute('skinWeight', new T.BufferAttribute(weights, 4));
  const mesh = new T.SkinnedMesh(g, new T.MeshStandardMaterial()); mesh.name = name; mesh.bind(head.skeleton, new T.Matrix4());
  return mesh;
}
/** The hair as Foundry presses it under `hat`. */
function pressed(hair, head, hat, seed) {
  const back = (p) => [p[0] / 1000, p[1] / 1000, p[2] / 1000 + .09], g = (points, index) => { const b = new T.BufferGeometry(); b.setAttribute('position', new T.BufferAttribute(Float32Array.from(points.flatMap(back)), 3)); b.setIndex(index); return b; };
  const skin = head.skin.flat(), points = Array.from({ length: hair.tones.length }, (_, i) => hair.position.slice(3 * i, 3 * i + 3));
  const steps = hatSteps({ skin: g(skin, skin.map((_, i) => i)), hair: g(points, [...hair.index]), ears: skin.filter(([x, y, z]) => Math.abs(x) > 60 && y < 24 && z < -70 && z > -135).map(back),
    brows: [[0, .015, .09], ...head.bristles.filter((p) => p[1] > 0).map(back)] }, { hat, hatDetail: 'low', seed });
  let r; do r = steps.next(); while (!r.done);
  const out = r.value.hair.attributes.position;
  return Array.from(out.array, (v, i) => 1000 * (v - (i % 3 === 2 ? .09 : 0)));
}
/** The head of a look, without building its meshes twice. */
function bareHead(look, options) { const d = dress(look, { hair: 'none', hat: 'none', ...options }), head = headOf(d.root), recipe = d.recipe.options; d.avatar.dispose(); return { head, options: { age: d.recipe.kind === 'child' ? 25 : recipe.age, figure: d.recipe.kind === 'child' ? .5 : recipe.figure, seed: recipe.seed } }; }

function* hairPieces(f, surface, only) {
  const spec = FIGURES[f.id], child = f.id === 'child', look = plain(spec.base), styles = Object.keys(hairStyles).filter((n) => n !== 'none' && !(child && n === 'balding') && only('hair', n.replace(/-/g, '_')));
  if (!styles.length) return;
  const names = f.body.mesh.morphs.map((m) => m.name).filter((n) => HEAD.test(n)), base = bareHead(look), hood = bareHead({ ...look, cut: 2 }), outer = { hair_jacket: 'zip', hair_coat: 'coat' };
  const old = spec.axes[2].at.filter((v) => v !== null).map((v) => [`person_years_${v}`, plain({ ...spec.base, years: v })]);
  const hairs = Object.fromEntries(styles.map((name) => [name, grown(name, base.head, base.options)]));
  const shape = {}; // style -> morph -> the grown points
  for (const name of styles) {
    const hair = hairs[name], fall = hairStyles[name].fall;
    shape[name] = { '': hair.position, ...Object.fromEntries(Object.entries(LENGTHS).map(([m, length]) => [m, grown(name, base.head, base.options, { length }).position])),
      ...Object.fromEntries(Object.entries(PRESS).map(([m, hat]) => ['hair_' + m, pressed(hair, base.head, hat, base.options.seed)])),
      ...fall && fall.length > 100 ? { hair_hood: grown(name, base.head, base.options, { shirt: hood.head.shirt, hood: Math.max(...hood.head.shirt.flat().map((p) => p[1])) }).position, ...Object.fromEntries(Object.entries(outer).map(([m, jacket]) => [m, grown(name, base.head, base.options, { jacket }).position])) } : {} };
    for (const [m, p] of Object.entries(shape[name])) if (p.length !== hair.position.length) throw new Error(`avatar-person-pieces: ${name} ${m} changes its vertices`);
  }
  const key = (name, m) => `${name}:${m}`, list = styles.flatMap((name) => Object.keys(shape[name]).map((m) => key(name, m)));
  const place = (wanted, points) => (root) => { const head = headOf(root); for (const k of wanted) { const [name, m] = k.split(':'); root.add(hairMesh(k, points ? points[name] : hairs[name], head, points ? points[name].position : shape[name][m])); } };
  const made = build(look, list, false, { add: place(list) }).parts, aged = Object.fromEntries(old.map(([m, l]) => {
    const { head, options } = bareHead(l), points = Object.fromEntries(styles.map((name) => [name, grown(name, head, options)]));
    return [m, build(l, styles.map((n) => key(n, '')), false, { add: place(styles.map((n) => key(n, '')), points) }).parts];
  }));
  const less = (now, rest) => ({ pos: now.pos.map((v, i) => v - rest.pos[i]), nor: now.nor.map((v, i) => v - rest.nor[i]) });
  for (const name of styles) {
    const rest = made[key(name, '')], hair = hairs[name], morphs = follow(surface, rest.pos, names);
    for (const m of Object.keys(shape[name])) if (m) morphs[m] = less(made[key(name, m)], rest);
    for (const [m, parts] of Object.entries(aged)) morphs[m] = less(parts[key(name, '')], rest);
    yield piece(f.id, 'hair', name.replace(/-/g, '_'), { Hair: { ...rest, slot: 0 } }, Object.fromEntries(Object.entries(morphs).map(([m, d]) => [m, { Hair: d }])), [HAIR], (part, i, at, { uv, uv1, uv2 }) => {
      uv.set([hair.uv[2 * i], hair.uv[2 * i + 1]], 2 * at); uv1.set([hair.tones[i], hair.scalp[i]], 2 * at); uv2.set([hair.band && i >= hair.band[0] && i < hair.band[1] ? 1 : 0, 0], 2 * at);
    });
  }
}

// --- brows and beards ---------------------------------------------------------------------------------------------------
const BLADE = 5;
/** Some of a build's hairs as a part. `rows`: which of a blade's five points are kept (root, middle, tip). `every`: one of so many, as much wider as Foundry makes its lower detail. */
function hairsOf(p, from, to, rows, every = 1) {
  const ids = []; for (let h = from; h < to; h += every) for (const r of rows) ids.push(BLADE * h + r);
  const take = (a, size) => Float64Array.from({ length: ids.length * size }, (_, k) => a[ids[(k / size) | 0] * size + k % size]), index = [], pos = take(p.pos, 3);
  for (let h = 0; every > 1 && h < ids.length / rows.length; h++) for (let c = 0; c < 3; c++) { const a = 3 * rows.length * h + c, half = (pos[a + 3] - pos[a]) / 2 * (Math.sqrt(every) - 1); pos[a] -= half; pos[a + 3] += half; }
  for (let h = 0; h < ids.length / rows.length; h++) index.push(...(rows.length === 3 ? [0, 1, 2] : [0, 1, 2, 1, 3, 2, 2, 3, 4]).map((k) => rows.length * h + k));
  return { pos, nor: take(p.nor, 3), joints: take(p.joints, 4), weights: take(p.weights, 4), colour: take(p.colour, 3), index };
}
function* whiskers(f, surface, only) {
  const spec = FIGURES[f.id], names = f.body.mesh.morphs.map((m) => m.name).filter((n) => !/^(gaze|grip)_/.test(n)), dye = rgb(linear(hairColours[humanRecipe(plain({})).options.hairColour]));
  const make = (set) => build(plain({ ...spec.base, ...set }), ['Bristles']).parts.Bristles, hairs = (p) => p.pos.length / 3 / BLADE, base = make({}), count = hairs(base);
  const out = (kind, name, p, morphs) => piece(f.id, kind, name, { Hair: { ...p, slot: 0 } }, Object.fromEntries(Object.entries(morphs).map(([m, d]) => [m, { Hair: d }])), [HAIR], (part, i, at, { uv, uv1, uv2 }) => {
    // the place about the head for the grey hairs, in the earlier head's frame as far as it matters (UV0, UV2.y), and the hair's own tone with Foundry's lift
    uv.set([p.pos[3 * i], p.pos[3 * i + 1]], 2 * at); uv1.set([p.colour[3 * i + 1] / dye[1], 0], 2 * at); uv2.set([FADES[kind === 'brows' ? 'brow' : 'beard'], p.pos[3 * i + 2]], 2 * at);
  });
  const rooted = (width) => (i) => i - i % width, brows = hairsOf(base, 0, count, [0, 1, 2, 3, 4]), morphs = follow(surface, brows.pos, names, rooted(5));
  for (const [end, v] of [['min', 0], ['max', 8]]) {
    const now = make({ browY: v }); if (hairs(now) !== count) throw new Error('avatar-person-pieces: the brows change with their height');
    morphs['person_browy_' + end] = { pos: now.pos.map((x, i) => x - base.pos[i]), nor: now.nor.map((x, i) => x - base.nor[i]) };
    // Foundry's thickness is 45 % of the brow's height either way (people.js browAt): the hairs close up on or spread from its middle line
    const d = new Float64Array(base.pos.length), bins = new Map(), bin = (h) => Math.round(base.pos[15 * h] / .005), by = (v - 4) / 4 * .45;
    for (let h = 0; h < count; h++) { const k = bin(h); bins.set(k, [...bins.get(k) ?? [], base.pos[15 * h + 1]]); }
    for (let h = 0; h < count; h++) { const ys = bins.get(bin(h)), mid = ys.reduce((s, y) => s + y, 0) / ys.length; for (let k = 0; k < 5; k++) d[15 * h + 3 * k + 1] = by * (base.pos[15 * h + 1] - mid); }
    morphs['person_browthick_' + end] = { pos: d, nor: new Float64Array(d.length) };
  }
  if (only('brows', 'brows')) yield out('brows', 'brows', brows, morphs);
  if (f.id !== 'child') for (const [name, set] of Object.entries(BEARDS)) if (only('beard', name)) {
    const p = make(set), beard = hairsOf(p, 0, hairs(p) - count, [0, 1, 4], 2); // (the brows are grown last)
    yield out('beard', name, beard, follow(surface, beard.pos, names, rooted(3)));
  }
}

// --- clothes, glasses, hats ---------------------------------------------------------------------------------------------
const LEGS = new Set(['thigh', 'knee', 'foot'].flatMap((n) => ['L', 'R'].map((s) => NAMES.indexOf(n + s)))), ARMS = new Set(['shoulder', 'elbow', 'hand'].flatMap((n) => ['L', 'R'].map((s) => NAMES.indexOf(n + s))));
/** A part's triangles that `wanted(vertex)` keeps, without the other vertices. */
function some(p, index) {
  const ids = [...new Set(index)].sort((a, b) => a - b), at = new Map(ids.map((i, k) => [i, k])), take = (a, size) => Float64Array.from({ length: ids.length * size }, (_, k) => a[ids[(k / size) | 0] * size + k % size]);
  return { ...p, pos: take(p.pos, 3), nor: take(p.nor, 3), joints: take(p.joints, 4), weights: take(p.weights, 4), colour: take(p.colour, 3), uv: take(p.uv, 2), index: index.map((i) => at.get(i)), from: ids };
}
const triangles = (index) => Array.from({ length: index.length / 3 }, (_, t) => index.slice(3 * t, 3 * t + 3));
/** A skirt with every other of its 96 upright rows: closer than that nobody sees them. */
function halved(p) {
  const wide = 97, rows = p.pos.length / 3 / wide, index = []; if (rows % 1) throw new Error('avatar-person-pieces: the skirt is cut another way');
  for (let r = 1; r < rows; r++) for (let s = 0; s < wide - 1; s += 2) { const i = r * wide + s, a = i - wide; index.push(a, a + 2, i, a + 2, i + 2, i); }
  return index;
}
/** The edgings (Foundry's `Bindings`) of the trousers or of the top: whole rings, by the bones they hang on. */
function edgings(p, legs) {
  const root = Int32Array.from({ length: p.pos.length / 3 }, (_, i) => i), find = (i) => { while (root[i] !== i) i = root[i] = root[root[i]]; return i; }, same = new Map();
  for (let i = 0; i < root.length; i++) { const k = [0, 1, 2].map((c) => Math.round(p.pos[3 * i + c] * 1e5)).join(); if (same.has(k)) root[find(i)] = find(same.get(k)); else same.set(k, i); }
  for (const t of triangles(p.index)) { root[find(t[1])] = find(t[0]); root[find(t[2])] = find(t[0]); }
  const share = new Map();
  for (let i = 0; i < root.length; i++) { const k = find(i), s = share.get(k) ?? [0, 0]; s[1]++; for (let c = 0; c < 4; c++) if (LEGS.has(p.joints[4 * i + c])) s[0] += p.weights[4 * i + c]; share.set(k, s); }
  return some(p, triangles(p.index).filter((t) => { const [l, n] = share.get(find(t[0])); return (l / n > .5) === legs; }).flat());
}
/** How the clothes give way to each other: a morph target for `part` that takes the points for which `to(point, i)` gives a place there. */
function giving(p, to) {
  const pos = new Float64Array(p.pos.length), at = [0, 0, 0];
  for (let i = 0; i < pos.length / 3; i++) { for (let c = 0; c < 3; c++) at[c] = p.pos[3 * i + c]; const go = to(at, i); if (go) for (let c = 0; c < 3; c++) pos[3 * i + c] = go[c] - at[c]; }
  return { pos, nor: new Float64Array(pos.length) };
}
const shareOf = (p, i, bones) => { let s = 0; for (let k = 0; k < 4; k++) if (bones.has(p.joints[4 * i + k])) s += p.weights[4 * i + k]; return s; };
/** The ring of a skirt's waist, for the shirt that goes into it: [height, middle x, middle z, half width, half depth]. */
function waistOf({ pos }) {
  const at = (c) => Array.from({ length: pos.length / 3 }, (_, i) => pos[3 * i + c]), y = Math.max(...at(1)), ring = [0, 2].map((c) => at(c).filter((_, i) => pos[3 * i + 1] > y - .004)), span = (v) => [(Math.min(...v) + Math.max(...v)) / 2, (Math.max(...v) - Math.min(...v)) / 2], [[x, wide], [z, deep]] = ring.map(span);
  return [y, x, z, wide, deep];
}
function* garments(f, surfaces, only) {
  const spec = FIGURES[f.id], all = f.body.mesh.morphs.map((m) => m.name).filter((n) => /^person_/.test(n)); // (a longer head makes a shorter body too)
  const names = [...new Set([...Object.values(PARTS).flat(), 'Bindings', 'Skin', 'Instep'])], to = 0x808080, waist = only('top', 'tee') || only('top', 'long') || only('top', 'tank') || only('top', 'hoodie') || only('top', 'jacket') || only('top', 'coat') ? waistOf(build(plain({ ...spec.base, legs: 3 }), ['Skirt']).parts.Skirt) : null, shown = new Set(triangles(f.base.parts.Skin.index).map((t) => t.join()));
  for (const [kind, by] of Object.entries(OUTFITS)) for (const [name, set] of Object.entries(by)) if (only(kind, name)) {
    const look = plain({ ...spec.base, ...set }), options = kind === 'glasses' || kind === 'hat' ? SHORT : {}, options2 = kind === 'hat' ? { ...options, hat: PRESS[name] } : options;
    const hex = (c) => '#' + c.toString(16).padStart(6, '0'), jacket = JACKETS.includes(name), skirt = SKIRTS.includes(name), foot = kind === 'socks' || kind === 'shoes' && !['trainers', 'boots', 'sandals_socks'].includes(name);
    const wanted = (set2, more) => build({ ...look, ...set2 }, names, false, { options: { ...options2, ...kind === 'hat' ? { hatColour: hex(set2?.top ?? look.top) } : jacket ? { jacketColour: hex(DARK) } : {}, ...more } }), made = wanted(), parts = {};
    // (a jacket takes the region of the top, as on the earlier figure, and the shirt under it one of its own)
    const dyed = jacket ? { top: { from: rgb(linear(DARK)), to: rgb(linear(to)), made: wanted({}, { jacketColour: hex(to) }) }, under: { from: rgb(linear(look.top)), to: rgb(linear(to)), made: wanted({ top: to }) } }
      : kind === 'socks' ? { socks: { from: rgb(linear(DARK)), to: rgb(linear(WHITE)), made: wanted({ socks: 1 }) } }
      : Object.fromEntries((name === 'dress' ? ['top'] : DYES[kind]).map((k) => [k, { from: rgb(linear(look[k])), to: rgb(linear(to)), made: wanted({ [k]: to }) }]));
    const put = (key, p, slot, source = key) => { if (p.index.length) parts[key] = { ...p, slot, source }; };
    for (const part of PARTS[kind]) { const p = made.parts[part]; if (p) put(part, some(p, part === 'Skirt' ? halved(p) : p.index), ['Shoulders', 'Arms', 'Legs'].includes(part) || part === 'Lenses' && /round|square/.test(name) ? 1 : 0); }
    if ((kind === 'top' || kind === 'bottom') && made.parts.Bindings) put('Bindings', edgings(made.parts.Bindings, kind === 'bottom'), 0);
    if (kind === 'top') put('Skin', some(made.parts.Skin, triangles(made.parts.Skin.index).filter((t) => !shown.has(t.join())).flat()), 1); // what a wider neck shows
    if (foot) { // the foot beside what the body has, or all that shows of it in a sock
      const all = kind === 'socks' && name === 'socks' ? [...made.parts.Instep.index, ...build(plain({ ...spec.base, shoeModel: 2 }), ['Instep']).parts.Instep.index] : made.parts.Instep.index, seen = new Set(kind === 'socks' ? [] : f.instep);
      put('Instep', some(made.parts.Instep, triangles([...all]).filter((t) => !seen.has(t.join()) && seen.add(t.join())).flat()), kind === 'socks' ? 0 : 1);
    }
    if (kind === 'socks') for (const p of Object.values(parts)) p.pos = p.pos.map((v, i) => v + SOCK * p.nor[i]);
    const slots = [CLOTH, ...Object.values(parts).some((p) => p.slot) ? [kind === 'glasses' ? LENS : SKIN] : []], pos = Object.values(parts).flatMap((p) => [...p.pos]), moves = follow(surfaces[kind], pos, kind === 'hat' ? all.filter((n) => HEAD.test(n)) : all), morphs = {};
    for (const [m, d] of Object.entries(moves)) { let o = 0; morphs[m] = Object.fromEntries(Object.entries(parts).map(([k, p]) => { const n = p.pos.length; o += n; return [k, { pos: d.pos.slice(o - n, o), nor: d.nor.slice(o - n, o) }]; })); }
    for (const part of ['Skin', 'Instep']) if (parts[part]) for (const m of f.body.mesh.morphs) if (morphs[m.name]) { // these are points of the body itself
      const at = (a) => Float32Array.from({ length: 3 * parts[part].from.length }, (_, k) => a[3 * (f.body.spans[part][0] + parts[part].from[(k / 3) | 0]) + k % 3]); morphs[m.name][part] = { pos: at(m.pos), nor: at(m.nor) };
    }
    if (waist && kind === 'top') { // into the skirt, also a shirt under a jacket
      const [y, x, z, wide, deep] = waist;
      morphs.tucked = Object.fromEntries(Object.entries(parts).filter(([k]) => !jacket || k === 'Shirt' || k === 'Bindings').map(([k, p]) => [k, giving(p, (at, i) => {
        if (at[1] > y - .01 || shareOf(p, i, ARMS) > .3) return null;
        const l = Math.hypot((at[0] - x) / wide, (at[2] - z) / deep), s = Math.min(1, .66 / l); return [x + s * (at[0] - x), y - .03, z + s * (at[2] - z)];
      })]));
    }
    if (kind === 'bottom' && parts.Legs) { // into the boots
      const inside = build({ ...look, shoeModel: 1 }, ['Legs']).parts.Legs; if (inside.pos.length !== made.parts.Legs.pos.length) throw new Error('avatar-person-pieces: boots change the legs');
      const at = (a) => Float64Array.from({ length: 3 * parts.Legs.from.length }, (_, k) => { const i = 3 * parts.Legs.from[(k / 3) | 0] + k % 3; return inside[a][i] - made.parts.Legs[a][i]; }); morphs.under_boots = { Legs: { pos: at('pos'), nor: at('nor') } };
      const { nor } = parts.Legs, top = bindAt('footL').y + CALF * spec.base.height / 175 / f.base.scale; // the sock is the same skin a little further out, and no shape may bring the two together
      morphs.under_socks = { Legs: giving(parts.Legs, (p, i) => p[1] < top ? [0, 1, 2].map((c) => p[c] - .003 * nor[3 * i + c]) : null) };
    }
    if (skirt || name === 'coat') { // a long step: the cloth goes round both legs, as the web hangs it (PersonFace in python/person_look.py weighs them)
      const long = build({ ...look }, names, false, { options: { ...options2, ...jacket ? { jacketColour: hex(DARK) } : {} }, strides: true });
      for (const m of ['stride_l', 'stride_r']) morphs[m] = Object.fromEntries(Object.entries(parts).filter(([k]) => long.moves[m][k]).map(([k, p]) => { const at = (a) => Float64Array.from({ length: 3 * p.from.length }, (_, j) => a[3 * p.from[(j / 3) | 0] + j % 3]), d = long.moves[m][k]; return [k, { pos: at(d.pos), nor: at(d.nor) }]; }).filter(([, d]) => d.pos.some((v) => Math.abs(v) > 1e-4)));
    }
    if (skirt && parts.Trousers) for (const [m, high] of [['under_boots', .2], ['under_socks', .15]]) { // a child's leggings, into boots and socks
      const top = bindAt('footL').y + high, side = (s) => bindAt('foot' + s);
      morphs[m] = Object.fromEntries(['Trousers', 'Bindings'].filter((p) => parts[p]).map((p) => [p, giving(parts[p], (at) => { if (at[1] > top) return null; const c = side(at[0] > 0 ? 'L' : 'R'), s = .55; return [c.x + s * (at[0] - c.x), at[1], c.z + s * (at[2] - c.z)]; })]));
    }
    const tone = f.tone, fade = 1 - .45 * (tone[0] * .21 + tone[1] * .72 + tone[2] * .07);
    yield piece(f.id, kind, name, parts, morphs, slots, (part, i, at, { col, uv, uv1, uv2 }) => {
      const p = parts[part], from = p.from[i];
      if (p.slot && kind !== 'glasses') {
        const [r, g] = [0, 1].map((c) => p.colour[3 * i + c] / tone[c]), q = g / r, flush = part === 'Skin' ? Math.max(0, (1 - q) / (1.3 * fade + .05 * q)) : 0;
        col.set([1, 1, 1, 1], 4 * at); uv.set(part === 'Skin' ? [p.uv[2 * i], p.uv[2 * i + 1]] : [0, 0], 2 * at); uv1.set(part === 'Skin' ? [r / (1 + .05 * flush), flush] : [1, 0], 2 * at); return;
      }
      const source = made.parts[p.source], [r, a, b, c] = region(source.colour, Object.fromEntries(Object.entries(dyed).map(([k, d]) => [k, { ...d, colour: d.made.parts[p.source].colour }])), from, .03);
      let arm = 0; for (let k = 0; k < 4; k++) if (ARMS.has(p.joints[4 * i + k])) arm += p.weights[4 * i + k];
      col.set([kind === 'top' && part !== 'Sleeves' && arm < .5 || name === 'dress' && part === 'Skirt' ? 1 : 0, 0, 0, 1], 4 * at); // (red: the trunk, for the patterns of M_LundenLook)
      uv.set([r, p.pos[3 * i + 2]], 2 * at); uv1.set([a, b], 2 * at); uv2.set([c, 0], 2 * at);
    });
  }
}

/** One piece as a mesh for writeGlb. `parts`: { name: { pos, nor, joints, weights, index, slot } }. */
function piece(figureId, kind, name, parts, morphs, slots, fill) {
  const { mesh } = meshOf(`SKM_LundenPerson_${figureId}_${kind === name ? kind : kind + '_' + name}`, Object.keys(parts), { parts }, morphs, fill, (p) => parts[p].slot);
  return { figure: figureId, kind, name, slots, mesh: used(mesh) };
}

/** A figure and its pieces, one at a time: { f, list }. `only(kind, name)`: which. */
export function pieces(id, only = () => true) {
  const f = figure(id), made = {}, surfaces = new Proxy({}, { get: (_, kind) => made[BESIDE[kind].join()] ??= surfaceOf(f, BESIDE[kind]) });
  f.instep = new Set(triangles(f.base.parts.Instep.index).map((t) => t.join()));
  return { f, list: (function* () { yield* hairPieces(f, surfaces.hair, only); delete made[BESIDE.hair.join()]; yield* whiskers(f, surfaces.hat, only); yield* garments(f, surfaces, only); })() };
}

if (!isMainThread && workerData?.person) {
  for (const { figure: of, kind, name, slots, mesh } of pieces(workerData.person).list) {
    const { buf } = writeGlb({ ...mesh, slots }), row = { figure: of, kind, name, mesh: mesh.name, slots, vertices: mesh.n, triangles: mesh.index.length / 3, morphs: mesh.morphs.map((m) => m.name), sha256: sha(buf) };
    if (workerData.outDir) fs.writeFileSync(path.join(workerData.outDir, mesh.name + '.glb'), buf);
    parentPort.postMessage(row);
  }
}

// --- who wears what -----------------------------------------------------------------------------------------------------
const range = (n) => Array.from({ length: n }, (_, i) => i), names = Object.keys;
const FIELDS = { style: range(5), haircut: range(9), cut: range(5), sleeves: [0, 1], legs: range(5), shoeModel: range(4), glasses: range(5), hat: range(5), facial: range(4), beardCut: range(4), phones: range(3), necklace: range(5), earrings: range(5), ring: range(11), bracelet: range(7), watch: range(7), socks: range(4) };
/** What the web's recipe puts on a look, in the pieces' names; `lacks`: what the pieces do not have. */
export function webWears(look) {
  const { kind, options: o, gaps } = humanRecipe(look), lacks = [...gaps], worn = { brows: 'brows' }, need = (k, table, v) => { const name = names(table).find((n) => table[n] === v); if (name) worn[k] = name; else if (v !== 'none') lacks.push(`${k} ${v}`); };
  if (o.hair !== 'none') worn.hair = o.hair.replace(/-/g, '_');
  if (o.jacket !== 'none') need('top', { jacket: 'zip', coat: 'coat' }, o.jacket); else need('top', { tee: 't-shirt', long: 'long-sleeve', tank: 'tank-top', hoodie: 'hoodie' }, o.top);
  need('bottom', { trousers: 'trousers', shorts: 'shorts', wide: 'wide', skirt: 'skirt', dress: 'dress' }, o.bottom); need('shoes', { trainers: 'trainers', leather: 'leather', boots: 'boots', sandals: 'sandals' }, o.shoeStyle);
  if (worn.shoes === 'sandals' && o.socks !== 'none') worn.shoes = 'sandals_socks'; // (without the bare foot)
  if (o.shoeStyle === 'boots' && ['trousers', 'wide'].includes(worn.bottom)) worn.bottom += '_boots';
  if (o.socks !== 'none' && o.shoeStyle !== 'boots') worn.socks = o.shoeStyle === 'sandals' ? 'socks_sandals' : 'socks'; // (a boot covers them)
  need('glasses', { round: 'round', square: 'square', aviator: 'aviator' }, o.glasses); if (worn.glasses === 'square' && o.lenses === 'dark') worn.glasses = 'sun';
  need('hat', PRESS, o.hat); if (kind === 'human' && o.beard !== 'stubble') need('beard', { beard: 'full-no-moustache', moustache: 'moustache', full: 'full', short: 'short', goatee: 'goatee' }, o.beard);
  const sleeved = ['long-sleeve', 'hoodie'].includes(o.top); // (people.js: a long sleeve covers the wrist)
  for (const k of ['headphones', 'necklace', 'earrings', 'ring', ...sleeved ? [] : ['bracelet', 'watch']]) if (o[k] !== 'none') lacks.push(k);
  if (look.extras) lacks.push('extras');
  if (look.olofPortrait) lacks.push('portrait'); // (the web puts Olof's own head on the person since #3440; that head is not among the pieces)
  if (kind === 'child' && o.hair === 'balding') lacks.push('bald child'); // (Foundry refuses it, and the web keeps its earlier figure)
  return { worn, lacks };
}
/** The values of two fields for which `yes` holds, as boxes { a: [values], b: [values] }; a field that does not matter is left out. */
function boxes(a, b, yes) {
  const by = new Map();
  for (const v of FIELDS[a]) { const list = FIELDS[b].filter((w) => yes({ [a]: v, [b]: w })).join(); if (list) by.set(list, [...by.get(list) ?? [], v]); }
  return [...by].map(([list, vs]) => ({ [a]: vs, ...list === FIELDS[b].join() ? {} : { [b]: list.split(',').map(Number) } }));
}
function rules() {
  const at = (set) => webWears(plain({ ...FIGURES.man.base, ...set, outer: Math.max(0, (set.cut ?? 0) - 2) })), pair = { hair: ['style', 'haircut'], top: ['cut', 'sleeves'], bottom: ['legs', 'shoeModel'], shoes: ['shoeModel', 'sleeves'], glasses: ['glasses', 'sleeves'], hat: ['hat', 'style'], beard: ['facial', 'beardCut'] };
  const kinds = { hair: names(hairStyles).filter((n) => n !== 'none').map((n) => n.replace(/-/g, '_')), ...Object.fromEntries(Object.entries(OUTFITS).map(([k, v]) => [k, names(v)])), beard: names(BEARDS) };
  const gives = { top: { long: ['under_sleeves'], hoodie: ['under_sleeves', 'hair_hood'], jacket: ['under_sleeves', 'hair_jacket'], coat: ['under_sleeves', 'hair_coat'] }, bottom: { skirt: ['tucked'], dress: ['tucked'] }, shoes: { boots: ['under_boots'] }, socks: { socks: ['under_socks'], socks_sandals: ['under_socks'] } };
  const where = (kind, name) => name === 'sandals' ? [...boxes('shoeModel', 'socks', (set) => at({ ...set, legs: 1 }).worn.shoes === name), ...boxes('shoeModel', 'legs', (set) => at({ ...set, socks: 1 }).worn.shoes === name)]
    : name === 'sandals_socks' ? where('socks', 'socks_sandals') : kind === 'socks' ? boxes('legs', 'shoeModel', (set) => at({ ...set, socks: 1 }).worn.socks === name).map((box) => ({ ...box, socks: FIELDS.socks.slice(1) })) : boxes(...pair[kind], (set) => at(set).worn[kind] === name);
  const wears = [{ kind: 'brows', name: 'brows', any: [{}] }, ...Object.entries(kinds).flatMap(([kind, list]) => list.map((name) => ({ kind, name, any: where(kind, name), ...kind === 'hat' ? { morphs: ['hair_' + name] } : gives[kind]?.[name] ? { morphs: gives[kind][name] } : {} })))];
  const lacks = [], lack = (name, a, b = 'sleeves') => { const any = boxes(a, b, (set) => at(set).lacks.length > 0); if (any.length) lacks.push({ name, any }); };
  for (const [name, a] of Object.entries({ headphones: 'phones', necklace: 'necklace', earrings: 'earrings', ring: 'ring' })) lack(name, a);
  for (const k of ['bracelet', 'watch']) lacks.push({ name: k, any: [{ cut: [1], [k]: FIELDS[k].slice(1) }, { cut: [0], sleeves: [0], [k]: FIELDS[k].slice(1) }] }); // (a long sleeve hides it)
  lacks.push({ name: 'further choices', any: [{ extras: [1] }] }, { name: 'fixed portrait', any: [{ portrait: [1] }] }, { name: 'bald child', any: [{ child: [1], style: [0], haircut: [C.AVATAR_HAIRCUTS[0].findIndex(([n]) => n === 'balding')] }] }, { name: 'tall teenager', any: [], over: 185 });
  return { wears, lacks };
}
/** What the look's three make-up fields mean: a lipstick's colour (linear), and 0 to 1 of the liner, the mascara and the blush. */
function makeupRules() {
  const of = (key, field, n, value) => range(n).map((v) => value(humanRecipe(plain({ ...FIGURES.woman.base, [field]: v })).options[key])), { lips, eyes, blush } = C.AVATAR_MAKEUP;
  return { lips: of('lipstick', 'lipstick', lips.names.length, (v) => v === 'none' ? [0, 0, 0] : rgb(linear(lipstickColours[v])).map(r6)), liner: of('eyeMakeup', 'eyeMakeup', eyes.names.length, (v) => +!!eyeMakeups[v].liner), mascara: of('eyeMakeup', 'eyeMakeup', eyes.names.length, (v) => +!!eyeMakeups[v].mascara), blush: of('blush', 'blush', blush.names.length, (v) => blushes[v]) };
}
/** The colour of the look's socks, as Foundry knits them. */
function sockColour(socks) { const d = dress(plain({ ...FIGURES.man.base, legs: 1, socks }), { ...SHORT, detail: 'low' }), c = rgb(d.root.getObjectByName('Instep').material.color).map(r6); d.avatar.dispose(); return c; }
/** Looks all over the code's choices, the same ones every time: what the rules must give, from the web's own recipe. */
function lookCases(bodies, data, count = 1200) {
  let seed = 3530; const draw = (n) => { seed = Math.imul(seed ^ seed >>> 15, 0x2c1b3c6d) + 0x9e3779b9 | 0; return ((seed ^ seed >>> 13) >>> 0) % n; };
  const rare = { phones: 14, necklace: 14, earrings: 14, ring: 14, bracelet: 9, watch: 9, socks: 5 }, out = [], seen = { lacks: new Set(), worn: new Set() };
  for (let n = 0; n < count; n++) {
    const child = n % 4 === 3, look = plain({ gender: draw(2), skin: C.SKIN_TONES[draw(10)].c, hair: C.HAIR[draw(8)], eyes: C.EYES[draw(8)], top: C.TOPS[draw(C.TOPS.length)], bodyBuild: draw(9), noseForm: draw(4), grey: draw(3) ? 0 : draw(11), freckles: draw(4), marks: draw(2), pattern: draw(5),
      height: child ? 100 + draw(95) : 145 + draw(56), ...child ? {} : { adult: true }, years: child ? 3 + draw(15) : 18 + draw(73) });
    for (const [k, list] of Object.entries(FIELDS)) look[k] = rare[k] && draw(rare[k]) ? 0 : list[draw(list.length)];
        look.cut %= 3; look.lipstick = draw(5); look.eyeMakeup = draw(4); look.blush = draw(3);
    for (const k of Object.keys(C.AVATAR_SHAPE.fields)) if (!draw(3)) look[k] = draw(9);
    if (!draw(3)) look.brows = C.HAIR[draw(8)]; if (!draw(3)) look.beard = C.HAIR[draw(8)];
    const code = C.encodeAvatarLook(look), back = { ...C.decodeAvatarLook(code, 'avatar-person'), ...draw(5) ? {} : ((outer) => ({ cut: 2 + outer, outer, sleeves: 1 }))(1 + draw(2)) }, fields = fieldsOf(back, code), { worn, lacks } = webWears(back), got = wear(bodies, data, fields), file = (k, v) => data.pieces.find((p) => p.figure === got.figure && p.kind === k && p.name === v)?.mesh;
    const want = Object.entries(worn).map(([k, v]) => file(k, v) ?? `${k} ${v}`).sort();
    if (!!lacks.length !== !!got.lacks) throw new Error(`avatar-person-pieces: ${code}: the web lacks [${lacks}], the rules [${got.lacks}]`);
    if (!lacks.length && want.join() !== [...got.pieces].sort().join()) throw new Error(`avatar-person-pieces: ${code}: the web wears ${want}, the rules give ${got.pieces}`);
    (got.lacks ?? []).forEach((x) => seen.lacks.add(x)); (got.pieces ?? []).forEach((x) => seen.worn.add(x));
    if (n < 60) out.push({ code, fields, wear: got });
  }
  const unseen = [...data.lacks.map((l) => l.name).filter((x) => !seen.lacks.has(x) && !['fixed portrait', 'further choices'].includes(x)), ...new Set(data.wears.map((w) => `${w.kind} ${w.name}`).filter((k) => !data.pieces.some((p) => `${p.kind} ${p.name}` === k && seen.worn.has(p.mesh))))];
  if (unseen.length) throw new Error('avatar-person-pieces: no case has ' + unseen);
  return out;
}

// --- the skin's further pictures ----------------------------------------------------------------------------------------
/** The fourth channel is turned round and never 0: where a PNG's alpha is 0, Unreal and a browser lose the other three. */
const last = (out) => { for (let i = 3; i < out.length; i += 4) out[i] = 255 - Math.round(out[i] * 200 / 255); };
/** What a full-strength beard covers of the skin's picture: R cheeks and chin, G the lip, B a goatee, A stubble; and how strongly each style is painted. */
function beardMask() {
  const look = (set) => plain({ ...FIGURES.man.base, skin: C.SKIN_TONES[0].c, hair: C.HAIR[7], ...set }), picture = (set, options) => { const d = dress(look(set), { hair: 'none', hat: 'none', ...options }), m = d.root.getObjectByName('Skin').material.map.image, tone = d.root.getObjectByName('Instep').material.color; d.avatar.dispose(); return { ...m, tone }; };
  const bare = picture({}), black = linear(hairColours[humanRecipe(look({})).options.hairColour]), light = (b) => (b /= 255) <= .04045 ? b / 12.92 : ((b + .055) / 1.055) ** 2.4;
  const styles = [[{ facial: 1 }, beardStyles['full-no-moustache'].paint], [{ facial: 2 }, beardStyles.moustache.paint], [{ facial: 3, beardCut: 3 }, beardStyles.goatee.paint], [{}, beardStyles.stubble.paint * 1.25, { beard: 'stubble' }]], out = new Uint8Array(bare.data.length), by = black.g / bare.tone.g - 1;
  styles.forEach(([set, paint, options], c) => { const { data } = picture(set, options); for (let i = 0; i < data.length; i += 4) out[i + c] = Math.round(255 * Math.min(1, Math.max(0, (light(data[i + 1]) / light(bare.data[i + 1]) - 1) / by / paint))); });
  last(out);
  const P = (n) => beardStyles[n].paint;
  return { picture: { ...bare, data: out }, paint: { none: [0, 0, 0, 0], beard: [P('full-no-moustache'), 0, 0, 0], moustache: [0, P('moustache'), 0, 0], full: [P('full'), P('full'), 0, 0], short: [P('short'), P('short'), 0, 0], goatee: [0, 0, P('goatee'), 0], stubble: [0, 0, 0, P('stubble') * 1.25] } };
}
/** Freckles of the look's three steps (R, G, B) and the seven moles (A) as darkness, .5 at full (python/avatar_person.py skin_hlsl). */
function marksMask() {
  const map = (o) => skinMap({ size: 512, seed: 1, age: 25, moles: 1, blotches: .3, ...o }), bare = map({}), out = new Uint8Array(bare.data.length), dark = (m, i, k) => Math.max(0, -Math.log(byteGain(m.data[i + 1]) / byteGain(bare.data[i + 1]))) / k;
  const maps = [[{ freckles: 1 / 3 }, 1.615], [{ freckles: 2 / 3 }, 1.615], [{ freckles: 1 }, 1.615], [{ moles: 7 }, 1.395]];
  maps.forEach(([o, k], c) => { const m = map(o); for (let i = 0; i < out.length; i += 4) out[i + c] = Math.round(255 * Math.min(1, dark(m, i, k) / .5)); });
  last(out);
  return { ...bare, data: out };
}

/** Where make-up lies, and how thickly: R a lipstick, G the liner, B a strong blush, A what mascara adds at the roots of the lashes. */
function makeupMask() {
  const picture = (options) => { const d = dress(plain({ ...FIGURES.woman.base, skin: C.SKIN_TONES[0].c }), { hair: 'none', hat: 'none', ...options }), m = d.root.getObjectByName('Skin').material.map.image, tone = d.root.getObjectByName('Instep').material.color; d.avatar.dispose(); return { ...m, tone }; };
  const light = (b) => (b /= 255) <= .04045 ? b / 12.92 : ((b + .055) / 1.055) ** 2.4, bare = picture({}), out = new Uint8Array(bare.data.length), dye = linear(lipstickColours.burgundy), by = dye.g / bare.tone.g; // (darker than any skin, so nothing of it is in the vertices)
  const worn = [[{ lipstick: 'burgundy' }, (now, g, r) => (g - now) / Math.max(1e-4, g - r * by)], [{ eyeMakeup: 'liner' }, (now, g) => 1 - now / g], [{ blush: 'strong' }, (now, g) => (1 - now / g) / .3], [{ eyeMakeup: 'mascara' }, (now, g) => 1 - now / g]];
  worn.forEach(([options, share], c) => { const { data } = picture(options); for (let i = 0; i < data.length; i += 4) if (data[i + 1] !== bare.data[i + 1]) out[i + c] = Math.round(255 * Math.min(1, Math.max(0, share(light(data[i + 1]), light(bare.data[i + 1]), light(bare.data[i]))))); });
  last(out);
  return { ...bare, data: out };
}

async function main() {
  const args = process.argv.slice(2), check = args.includes('--check'), outDir = args.includes('--out') ? path.resolve(args[args.indexOf('--out') + 1]) : null, bodies = JSON.parse(fs.readFileSync(new URL('./avatar-person.json', import.meta.url), 'utf8'));
  if (outDir) fs.mkdirSync(outDir, { recursive: true });
  const rowsOf = (person) => new Promise((resolve, reject) => { const rows = [], w = new Worker(fileURLToPath(import.meta.url), { workerData: { person, outDir }, resourceLimits: { maxOldGenerationSizeMb: 1000 } }); w.on('message', (row) => rows.push(row)); w.once('error', reject); w.once('exit', (code) => code ? reject(new Error(`avatar-person-pieces: ${person} ended with ${code}`)) : resolve(rows)); });
  const [man, rest] = await Promise.all([rowsOf('man'), rowsOf('woman').then(async (rows) => [...rows, ...await rowsOf('child')])]), made = [...man, ...rest]; // (two at a time: each takes 1.5 GB)
  const mask = beardMask(), marks = marksMask(), { wears, lacks } = rules(), pictures = { T_LundenPersonBeard: mask.picture, T_LundenPersonMarks: marks, T_LundenPersonMakeup: makeupMask() };
  for (const id of ['man', 'woman']) { // the same skin at 90: M_LundenPersonSkin goes from the one to the other
    const old = skinPictures({ ...FIGURES[id].base, years: 90 }); pictures[`T_LundenPersonSkin_${id}_old`] = old.skin; if (id === 'man') pictures.T_LundenPersonRelief_old = old.relief;
  }
  const out = { schema: 1, what: '#3530: the hair, clothes and accessories of Foundry\'s shared person for Unreal (build_avatar_person.py). Generated by tools/unreal-engine/avatar-person-pieces.mjs; never edit by hand.', release: bodies.release,
    wears, lacks, sliders: [{ field: 'browThick', min: 'person_browthick_min', max: 'person_browthick_max' }, { field: 'browY', min: 'person_browy_min', max: 'person_browy_max' }, { field: 'hairLength', min: 'hair_short', max: 'hair_long' }],
    makeup: makeupRules(), sockColours: [0, 1, 2, 3].map((socks) => socks ? sockColour(socks) : [0, 0, 0]),
    beardPaint: mask.paint, silver: { picture: rgb(linear(0xb5afa6)).map(r6) }, old: [28, 85], greySteps: C.AVATAR_AGE.steps - 1,
    textures: Object.fromEntries(Object.entries(pictures).map(([name, { data, width, height }]) => [name, { size: [width, height], pixels: sha(data) }])), pieces: made };
  const text = JSON.stringify({ ...out, cases: lookCases(bodies, out) }, null, 1).replace(/\n {3,}([\]}0-9"{-])/g, (m, c) => (/[\]}]/.test(c) ? c : ' ' + c)) + '\n', size = `${made.length} pieces, ${Math.max(...made.map((row) => row.triangles))} triangles at most`;
  if (check) {
    if (!fs.existsSync(OUT_JSON) || fs.readFileSync(OUT_JSON, 'utf8').replace(/\r\n/g, '\n') !== text) { console.error('avatar-person-pieces: tools/unreal-engine/avatar-person-pieces.json is stale; run node tools/unreal-engine/avatar-person-pieces.mjs'); process.exit(1); }
    console.log(`avatar-person-pieces: avatar-person-pieces.json matches the web (${size})`);
  } else { fs.writeFileSync(OUT_JSON, text); console.log(`avatar-person-pieces: wrote avatar-person-pieces.json (${size})`); }
  if (outDir) { for (const [name, { data, width, height }] of Object.entries(pictures)) fs.writeFileSync(path.join(outDir, name + '.png'), png(data, width, height)); console.log(`avatar-person-pieces: ${made.length + names(pictures).length} files in ${outDir}`); }
}
if (isMainThread && process.argv[1] && fs.realpathSync(process.argv[1]) === fileURLToPath(import.meta.url)) await main();
