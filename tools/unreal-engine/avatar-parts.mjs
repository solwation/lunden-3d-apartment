// #2291: the web's own figure, cut into parts for Unreal. Runs the web's figure builder (src/avatar.js
// avatarModelGeometry, three.js in Node, no browser) for many looks and keeps every part the builder adds (one `add()`
// in its `parts()`: a sleeve, a hairstyle's shell, a hat kind, a ring ...) with the attributes the builder gives it:
// bind-pose positions and normals, the 15-bone skin, the colour region and shade. A part's rule says for which looks
// the builder makes it: geometry choices (style, sleeves, gender, facial hair and its cut, trouser and top model, shoe
// model, socks) from the looks the builder was run for, and the accessory a vertex shader keeps (glasses, earrings, hat,
// headphones, necklace, ring, bracelet, watch; everything else collapses to a point) from `shownBy` below, which mirrors
// that shader's choice in src/avatar.js (`faceShape`). Parts with the same rule are one piece, written as one GLB on the
// skeleton of models/avatar-rigged.glb (same bones, same bind), so Unreal imports every piece onto SK_LundenWebAvatar.
//
//   node tools/unreal-engine/avatar-parts.mjs [--out DIR] [--check]
//
// writes tools/unreal-engine/avatar-parts.json (pieces, rules, palette regions, heights, the web's answers for the
// avatar-looks.json samples) and, with --out, the pieces' GLBs (build inputs for build_avatar_looks.py, not committed;
// the JSON records their SHA-256). --check fails when the JSON no longer matches the web.
//
// #3399: avatar-portrait.mjs samples the web head, eyes, brows and fitted attachments. It emits
// one extra skeletal mesh with two material slots and the same face shape, age and build basis as
// the pieces. The original skull remains for the suit. Its nose and gender offsets below belong
// to that skull. The common portrait takes its own nose width and form directly from assembleHead.
// Body build, finger poses and drape remain bind-space morphs. The skin tables below still drive
// spots and age on the body. The portrait also has complexion coordinates and a lid mask derived
// from the web's liner colour. The second section of a clear rim piece remains M_LundenLookLens.
//
// Fingers (#2348, src/avatargrip.js): the web bends the finger capsules in its vertex shader. Here the exported bind
// shape is the free hand (the relaxed grip with the figure's mean rest curl), and the right hand has one morph target
// per grip (`grip_cylinder`, `grip_pistol`, `grip_pinch`, `grip_flat`), which BPC_LundenLook eases by what is held.
import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';
import { register } from 'node:module';
import { fileURLToPath, pathToFileURL } from 'node:url';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../..');
const OUT_JSON = path.join(ROOT, 'tools/unreal-engine/avatar-parts.json');
const args = process.argv.slice(2), check = args.includes('--check');
const outDir = args.includes('--out') ? path.resolve(args[args.indexOf('--out') + 1]) : null;

// Record what the figure builder merges: src/avatar.js's base() merges its parts with mergeGeometries, and the
// geometry it hands out shares the merged position attribute, so that attribute finds the parts again.
const real = import.meta.resolve('three/addons/utils/BufferGeometryUtils.js');
const wrapper = `import * as real from ${JSON.stringify(real)}; export * from ${JSON.stringify(real)};
export function mergeGeometries(geos, groups) { const r = real.mergeGeometries(geos, groups);
  if (r) (globalThis.__avatarMerges ??= new Map()).set(r.attributes.position, geos); return r; }`;
// The builder also caches every variant it built (a module-private Map, several MB each); the loader hands that Map to
// this script so looks it is done with can be dropped (hundreds of variants would otherwise need ~9 GB).
const hooks = `export async function resolve(spec, ctx, next) {
  if (spec === 'three/addons/utils/BufferGeometryUtils.js' && ctx.parentURL?.endsWith('/src/avatar.js'))
    return { url: 'data:text/javascript,' + encodeURIComponent(${JSON.stringify(wrapper)}), shortCircuit: true };
  return next(spec, ctx); }
export async function load(url, ctx, next) {
  const r = await next(url, ctx);
  if (!url.endsWith('/src/avatar.js')) return r;
  const text = String(r.source), from = 'const bases = new Map();';
  if (!text.includes(from)) throw new Error('avatar-parts: src/avatar.js has no ' + from);
  // #2348: the brow height's slide along the forehead (faceShape's browSlide(headFront)), from the module's own head
  return { ...r, source: text.replace(from, 'const bases = globalThis.__avatarBases = new Map();') + '\\nexport const __browSlide = () => browSlide(headFront); export { FACE_PART };' };
}`;
register('data:text/javascript,' + encodeURIComponent(hooks), import.meta.url);
globalThis.self ??= globalThis;
const C = await import(pathToFileURL(path.join(ROOT, 'src/config.js')).href);
const A = await import(pathToFileURL(path.join(ROOT, 'src/avatar.js')).href);
const portrait = await import('./avatar-portrait.mjs');
const HAIR = await import('./avatar-hair.mjs');
const WHISKERS = await import('./avatar-whiskers.mjs');
const G = await import(pathToFileURL(path.join(ROOT, 'src/avatargrip.js')).href);
const { PHONE_PART } = await import(pathToFileURL(path.join(ROOT, 'src/avatarphone.js')).href);
const BUILD = await import(pathToFileURL(path.join(ROOT, 'src/avatarbuild.js')).href);
const AGE = await import(pathToFileURL(path.join(ROOT, 'src/avatarage.js')).href);
const OLOF = await import(pathToFileURL(path.join(ROOT, 'src/olof.js')).href);
const NOSE = await import(pathToFileURL(path.join(ROOT, 'src/avatarnose.js')).href);
const GF = await import(pathToFileURL(path.join(ROOT, 'src/avatarfacegender.js')).href);
const LOOKS = JSON.parse(fs.readFileSync(path.join(ROOT, 'tools/unreal-engine/avatar-looks.json'), 'utf8'));
const RIG = fs.readFileSync(path.join(ROOT, 'models/avatar-rigged.glb'));

// --- looks from field values (avatar-looks.json's table) --------------------------------------------------------------
const FIELDS = Object.fromEntries(LOOKS.fields.map((f) => [f.name, f]));
const BASE = '012340100'; // the samples' plain look
function codeFor(values) {
  const digits = BASE.split(''), tags = {};
  for (const [name, v] of Object.entries(values)) {
    const f = FIELDS[name];
    if (typeof f.at === 'number') digits[f.at] = String(v);
    else tags[f.at] = (tags[f.at] ?? 0) + v * f.mult;
  }
  return digits.join('') + LOOKS.tags.filter((t) => tags[t.tag]).map((t) => t.tag + tags[t.tag]).join('');
}
const lookOf = (values) => {
  const lk = C.decodeAvatarLook(codeFor({ ...values, ...(values.cut > 2 ? { cut: 0 } : {}) }), 'avatar-parts');
  return values.cut > 2 ? { ...lk, cut: values.cut, sleeves: 1 } : lk;
};

// The geometry choices: every value the web's decoder keeps (it drops a value it does not know), plus outerwear
// top models 3 (jacket) and 4 (coat) from src/avataroutwear.js wornLook (#2671).
const AXES = ['style', 'sleeves', 'gender', 'facial', 'beardCut', 'legs', 'cut', 'shoeModel', 'socks'];
const RANGE = Object.fromEntries(AXES.map((a) => [a, a === 'cut' ? [0, 1, 2, 3, 4] : [0, ...Array.from({ length: 9 }, (_, i) => i + 1).filter((v) => {
  const lk = lookOf({ [a]: v, ...(a === 'beardCut' ? { facial: 1 } : {}) });
  return lk[a] === v;
})]]));
// The accessories the vertex shader keeps or collapses (the uniform each look sets, src/avatar.js applyFaceShape).
const SHOWN = { glasses: C.AVATAR_GLASSES.names.length, earrings: C.AVATAR_EARRINGS.names.length, hat: C.AVATAR_HAT.names.length,
  phones: C.AVATAR_PHONES.names.length, necklace: C.AVATAR_NECKLACE.names.length, ring: 11, bracelet: 7, watch: 7,
  haircut: HAIR.FIXED_FACE + 1 }; // #3482: the place in the style's list of hairstyles; FIXED_FACE: none grown

const RIM_SQUARE = 9; // src/avatar.js FACE_PART.rimSquare
const LENS_PARTS = [27, 28]; // src/avatar.js FACE_PART.lensRound, lensSquare (#2348: their own material section)

/** The shader's choice for a part (src/avatar.js faceShape), as {uniform: kept values}; null = always shown. */
function shownBy(part) {
  const range = (from, to) => Array.from({ length: to - from + 1 }, (_, i) => from + i);
  const P = { rimRound: 8, rimSquare: RIM_SQUARE, specs: 10, hatDome: 12, peakFront: 13, peakBack: 14, knit: 15, hatCrown: 16, hatBrim: 17,
    phoneBand: 18, phoneCup: 19, phoneNeck: 20, studs: 21, lens: 25, lensRound: 27, lensSquare: 28, aviator: 29, chain: 30,
    pearls: 31, pendant: 32, ring: 40, braceletBase: 50 };
  if (part >= 100) return null; // fingers
  if (Object.values(PHONE_PART).includes(part)) return false; // the smartphone in the hand (#2217): only while in use
  // #2348 the clear lenses: in their rim's piece, as a second section with M_LundenLookLens (see glb below). The square lens also
  // stays for the sunglasses (3), hidden there behind the dark lens 0.4 mm in front of it, so it needs no piece of its own
  if (part === P.lensRound) return { glasses: [1] };
  if (part === P.lensSquare) return { glasses: [2, 3] };
  if (part === P.rimRound) return { glasses: [1] };
  if (part === P.rimSquare) return { glasses: [2, 3] };
  if (part === P.specs) return { glasses: range(1, SHOWN.glasses - 1) };
  if (part === P.lens) return { glasses: [3] };
  if (part === P.aviator) return { glasses: range(4, SHOWN.glasses - 1) };
  if (part > P.phoneNeck && part < P.lens) return { earrings: [part - P.studs + 1] };
  if (part >= P.braceletBase) { const grp = Math.floor(part / 10), idx = part - grp * 10; return { [grp < 6 ? 'bracelet' : 'watch']: [idx + 1] }; }
  if (part >= P.ring) return { ring: [part - P.ring + 1] };
  if (part >= P.chain) return { necklace: part === P.chain ? [1, 3] : part === P.pearls ? [2] : part === P.pendant ? [3] : [4] };
  if (part > P.hatBrim && part <= P.phoneNeck) return { phones: part > P.phoneCup ? [2] : [1] };
  if (part >= P.hatDome && part <= P.hatBrim) return { hat: part === P.hatDome ? [1, 2] : part === P.peakFront ? [1] : part === P.peakBack ? [2] : part === P.knit ? [3] : [4] };
  return null;
}

// --- run the builder ---------------------------------------------------------------------------------------------------
const partsSeen = new Map(); // signature -> { geo, face, seen: Set of variant keys }
const variants = new Map(); // key -> { values, parts: Set of signatures }
const hashOf = (g) => {
  const h = crypto.createHash('sha1');
  for (const a of ['position', 'normal', 'region', 'color', 'skinIndex', 'skinWeight', 'facePart', 'bare', 'suitRole', 'mouth']) h.update(Buffer.from(g.attributes[a].array.buffer, g.attributes[a].array.byteOffset, g.attributes[a].array.byteLength));
  return h.digest('hex').slice(0, 16);
};
const keyOf = (lk) => AXES.map((a) => a === 'beardCut' ? C.beardCutOf(lk) : a === 'shoeModel' ? C.shoeModelOf(lk) : a === 'socks' ? C.socksOf(lk) : lk[a] | 0).join('_');
const keep = new Set(LOOKS.samples.map((s) => keyOf(C.decodeAvatarLook(s.code, 'avatar-parts')))); // read again below
function run(values) {
  const lk = lookOf(values);
  const key = keyOf(lk);
  if (variants.has(key)) return key;
  const g = A.avatarModelGeometry(lk), geos = globalThis.__avatarMerges.get(g.attributes.position);
  if (!geos) throw new Error('avatar-parts: the figure builder did not merge through mergeGeometries');
  const sigs = new Set();
  for (const part of geos) {
    const sig = hashOf(part);
    if (!partsSeen.has(sig)) partsSeen.set(sig, { geo: part, face: part.attributes.facePart.array[0], seen: new Set() });
    partsSeen.get(sig).seen.add(key);
    sigs.add(sig);
  }
  variants.set(key, { values: Object.fromEntries(key.split('_').map((v, i) => [AXES[i], Number(v)])), parts: sigs });
  if (!keep.has(key)) { // done with this look: only its new parts stay (in partsSeen)
    globalThis.__avatarMerges.delete(g.attributes.position);
    for (const [k, b] of globalThis.__avatarBases) if (b.attributes.position === g.attributes.position) globalThis.__avatarBases.delete(k);
  }
  return key;
}
const pick = (list, r) => list[Math.floor(r() * list.length)];
let seed = 2291; const rand = () => ((seed = (seed * 1103515245 + 12345) % 2147483648) / 2147483648);
const plain = Object.fromEntries(AXES.map((a) => [a, 0]));
run(plain);
for (const a of AXES) for (const v of RANGE[a]) run({ ...plain, [a]: v, ...(a === 'beardCut' ? { facial: 1 } : {}) });
// Every pair of values of every two choices, the rest at random: a part that depends on any two choices shows it.
for (let i = 0; i < AXES.length; i++) for (let j = i + 1; j < AXES.length; j++) for (const vi of RANGE[AXES[i]]) for (const vj of RANGE[AXES[j]])
  run({ ...Object.fromEntries(AXES.map((a) => [a, pick(RANGE[a], rand)])), [AXES[i]]: vi, [AXES[j]]: vj });
for (let i = 0; i < 200; i++) run(Object.fromEntries(AXES.map((a) => [a, pick(RANGE[a], rand)])));
// Then ask the builder directly: for every value a part was never seen with, rerun a look it was in with that value.
for (let round = 0; round < 4; round++) {
  const before = variants.size;
  for (const p of [...partsSeen.values()]) {
    const seen = [...p.seen].map((k) => variants.get(k).values);
    for (const a of AXES) for (const v of RANGE[a]) if (!seen.some((x) => x[a] === v)) run({ ...seen[0], [a]: v, ...(a === 'beardCut' && v === 2 && ![1, 3].includes(seen[0].facial) ? { facial: 1 } : {}) });
  }
  if (variants.size === before) break;
}

// A part's rule: the looks it is built for, as alternatives (`any`), each the values of every choice. One box usually
// does; a part built for either of two choices (a long sleeve: long sleeves, or the long-sleeved top model) takes one box
// per value of the choice that splits it. Checked: the rules give exactly the builder's parts for every look it ran.
const allValues = RANGE;
const boxOf = (keys) => {
  const box = {};
  for (const a of AXES) {
    const vals = [...new Set(keys.map((k) => variants.get(k).values[a]))].sort((x, y) => x - y);
    if (vals.length < allValues[a].length) box[a] = vals;
  }
  return box;
};
const inBox = (box, values) => Object.entries(box).every(([a, vals]) => !AXES.includes(a) || vals.includes(values[a]));
const exact = (boxes, sig) => [...variants.values()].every((v) => boxes.some((b) => inBox(b, v.values)) === v.parts.has(sig));
const rules = new Map(), failures = [];
for (const [sig, p] of partsSeen) {
  const seen = [...p.seen];
  let boxes = [boxOf(seen)];
  if (!exact(boxes, sig)) {
    boxes = null;
    for (const a of AXES) {
      const split = allValues[a].map((v) => seen.filter((k) => variants.get(k).values[a] === v)).filter((ks) => ks.length).map((ks) => ({ ...boxOf(ks), [a]: [variants.get(ks[0]).values[a]] }));
      const merged = [];
      for (const b of split) { const twin = merged.find((m) => JSON.stringify({ ...m, [a]: 0 }) === JSON.stringify({ ...b, [a]: 0 })); if (twin) twin[a] = [...twin[a], ...b[a]].sort(); else merged.push(b); }
      if (exact(merged, sig)) { boxes = merged; break; }
    }
    if (!boxes) { failures.push(`part ${sig} (facePart ${p.face}): no rule of one or two choices matches the builder`); boxes = [boxOf(seen)]; }
  }
  // #3482: the body mesh's own hair stays only under the knitted cap's style; the others wear a grown piece
  if (p.face === A.FACE_PART.hair) boxes = boxes.map((b) => ({ ...b, style: (b.style ?? RANGE.style).filter((v) => !C.AVATAR_HAIRCUTS[v]?.length) })).filter((b) => b.style.length);
  // and so do the beards (avatar-whiskers.mjs): the body mesh's beard shell and its flyaways are left out
  if (p.face === A.FACE_PART.cowlHide && p.geo.attributes.region.getX(0) === 8) continue;
  if (!boxes.length) continue;
  const shown = shownBy(p.face);
  if (shown !== false) rules.set(sig, boxes.map((b) => ({ ...b, ...(shown ?? {}) })));
}

// --- pieces: parts with the same rule ---------------------------------------------------------------------------------
const groups = new Map();
for (const [sig, when] of rules) {
  const id = JSON.stringify(when.map((b) => Object.keys(b).sort().map((k) => [k, b[k]])));
  if (!groups.has(id)) groups.set(id, { when, sigs: [] });
  groups.get(id).sigs.push(sig);
}
const pieces = [...groups.values()].sort((a, b) => JSON.stringify(a.when).localeCompare(JSON.stringify(b.when)) || a.sigs[0].localeCompare(b.sigs[0]))
  .map((g, i) => ({ name: `SKM_LundenLookPiece_${String(i).padStart(3, '0')}`, any: g.when, parts: g.sigs.sort() }));

// --- fingers (#2348) ---------------------------------------------------------------------------------------------------
const FINGER_PART = 100; // src/avatar.js FACE_PART.finger: + side * 10 + finger * 2 + segment (side 0 = left)
const GRIP_MORPHS = ['cylinder', 'pistol', 'pinch', 'flat'];
/** The free hand's bend: the relaxed grip plus the mean of the web's uneven rest curl (src/avatargrip.js newRest). */
const freeAngles = (() => {
  const a = G.gripAngles('relaxed'), R = C.AVATAR_GRIP.rest;
  for (let f = 0; f < 4; f++) for (let j = 0; j < 2; j++) a[f * 2 + j] += R.extra[f][j];
  for (let j = 0; j < 2; j++) a[8 + j] += R.thumb[j];
  return a;
})();
/** The finger vertices of one part bent as src/avatargrip.js fingerGLSL bends them: {position, normal} (copies). */
function bent(part, angles) {
  const fp = part.attributes.facePart.array[0] - FINGER_PART, side = Math.floor(fp / 10), f = Math.floor((fp % 10) / 2), seg = fp % 2;
  const j = G.fingerJoints(f, side === 0 ? 1 : -1), bind = olof.bindAt(side === 0 ? 'handL' : 'handR');
  const m = j.m.clone().add(bind), p = j.p.clone().add(bind), position = part.attributes.position.array.slice(), normal = part.attributes.normal.array.slice();
  const v = new m.constructor(), turn = (array, i, centre, angle) => {
    v.fromArray(array, i);
    if (centre) v.sub(centre);
    v.applyAxisAngle(j.axis, angle);
    if (centre) v.add(centre);
    v.toArray(array, i);
  };
  for (let i = 0; i < position.length; i += 3) {
    if (seg === 1) { turn(position, i, p, angles[f * 2 + 1]); turn(normal, i, null, angles[f * 2 + 1]); }
    turn(position, i, m, angles[f * 2]); turn(normal, i, null, angles[f * 2]);
  }
  return { position, normal };
}
const isFinger = (g) => g.attributes.facePart.array[0] >= FINGER_PART;

// --- flyaway hairs (#2348, src/avatarflyaway.js) -------------------------------------------------------------------------
// The web's strands are ribbons whose two sides share the centre line (zero width) and open towards the camera in its
// vertex shader. Unreal's mesh build drops such zero-area triangles, so the exported sides stand 2 · FLY_BAKE m apart along
// the bind frame's x axis (its y where the strand runs along x; `axis` 1), M_LundenLook takes them back onto the centre
// line (UV3 / UV0.y keep it exactly) and opens them towards the camera. NORMAL keeps the web's strand tangent.
const FLY_PARTS = [7, 11]; // src/avatar.js FACE_PART hair, cowlHide (avatarflyaway.js isFly)
const FLY_BAKE = JSON.parse(fs.readFileSync(path.join(ROOT, 'tools/unreal-engine/avatar-life.json'), 'utf8')).flyaway.bake; // (avatar-life.mjs)
/** For a flyaway part: per vertex its bake offset and code (kind 1 head, 2 head below any hat, 3 beard; + 4 for the y axis); else null. */
function flyawayOf(g) {
  const at = g.attributes, anc = at.faceAnchor.array, n = at.position.count;
  if (!FLY_PARTS.includes(Math.round(at.facePart.array[0])) || !(anc[2] > 0.5)) return null;
  const offset = new Float32Array(n * 3), code = new Uint8Array(n);
  for (let i = 0; i < n; i++) {
    if (!FLY_PARTS.includes(Math.round(at.facePart.array[i])) || !(anc[i * 3 + 2] > 0.5)) throw new Error('avatar-parts: a part mixes flyaways with other hair');
    const axis = Math.abs(at.normal.array[i * 3]) > 0.9 ? 1 : 0, side = Math.sign(anc[i * 3]);
    offset[i * 3 + axis] = side * FLY_BAKE;
    code[i] = Math.round(anc[i * 3 + 2]) + 4 * axis;
  }
  return { offset, code };
}
const isRightFinger = (g) => g.attributes.facePart.array[0] >= FINGER_PART + 10;

// --- body build and hair length as morph targets (#2348) ------------------------------------------------------------------
const HEAD_BIND = OLOF.bindAt('head');
const HL = C.AVATAR_SHAPE.fields.hairLength;
const BUILD_LAST = C.AVATAR_BUILD.steps - 1;
/** The build's shapes per figure: the middle step (the base shape) and the two ends. */
const SHAPES = [['f', 1], ['m', 0]].map(([key, gender]) => ({ key, mid: BUILD.bodyShape({ gender, bodyBuild: C.AVATAR_BUILD.mid }),
  slim: BUILD.bodyShape({ gender, bodyBuild: 0 }), heavy: BUILD.bodyShape({ gender, bodyBuild: BUILD_LAST }) }));
const SPREAD = { arm: [[3, 4, 5], [6, 7, 8], 0.2], leg: [[9, 10, 13], [11, 12, 14], 0.085] }; // olof.js NAMES: left / right chain, bind |x|
/** The bind-pose offset of one vertex for a build shape: avatarbuild.js bodyOffset, plus spreadBones' shoulder / thigh shift
 * (a bone moved out by x · (spread − 1) carries every vertex weighted to it or its children). */
function buildOffset(p, index, weight, sh) {
  const o = BUILD.bodyOffset(p, BUILD.classWeights(index, weight, p[1]), sh);
  for (const [kind, [left, right, x]] of Object.entries(SPREAD)) {
    const f = (kind === 'arm' ? sh.spread.shoulder : sh.spread.hip) - 1;
    let wl = 0, wr = 0;
    for (let c = 0; c < 4; c++) { if (left.includes(index[c])) wl += weight[c]; if (right.includes(index[c])) wr += weight[c]; }
    o[0] += x * f * (wl - wr);
  }
  return o;
}
// #2348 the skirt / dress on the lap (src/avatarskirt.js skirtGLSL, before skinning): with a thigh's forward swing the cloth
// narrows towards its drape target (faceAnchor), a fully flexed thigh shortens the front and, with both thighs flexed and
// apart, the back's lower rows stay behind (hemTuck). Linear in the drape amount, so morphs: per side the front's drape
// (weight: the thigh's swing), the back's (min(1, swing · backBoost)) and the sag (smooth(sag.from, sag.to, swing)), each
// already split by the vertex's left share (leftShare; the web mixes the two thighs' swings by it first, the same where it
// is 0 or 1, the middle line's 2 × split m between), plus one tuck (smooth(sag.from, sag.to, the smaller swing) · the
// smaller spread). BPC_LundenLook.StepSkirt sets the weights from the pose as src/avatarcloth.js clothSignal.
const SKIRT_MORPHS = ['skirt_drape_l', 'skirt_drape_r', 'skirt_back_l', 'skirt_back_r', 'skirt_sag_l', 'skirt_sag_r', 'skirt_tuck'];
const HIP_Y = OLOF.bindAt('hips').y;
function skirtOffsets(out, i, p, anc) {
  const K = C.AVATAR_SKIRT, sh = HIP_Y, [x, y, z] = p;
  const kL = smoothstep(-K.split, K.split, x), kFront = 0.5 + 0.5 * z / Math.max(Math.hypot(x, z), 0.0001);
  const kS = 1 - smoothstep(sh + K.ramp.back + (K.ramp.front - K.ramp.back) * kFront, sh + K.ramp.start, y);
  const kB = 1 - smoothstep(-0.5, 0.15, 2 * kFront - 1);
  const d = [anc[0] - x, anc[1] - y, anc[2] - z];
  const put = (name, v, k) => { for (let c = 0; c < 3; c++) out[name][i * 3 + c] = v[c] * k; };
  put('skirt_drape_l', d, kS * (1 - kB) * kL); put('skirt_drape_r', d, kS * (1 - kB) * (1 - kL));
  put('skirt_back_l', d, kS * kB * kL); put('skirt_back_r', d, kS * kB * (1 - kL));
  const sag = K.sag.drop * smoothstep(K.sag.rowFrom, K.sag.rowTo, sh - y) * (1 - kB);
  put('skirt_sag_l', [0, sag, 0], kL); put('skirt_sag_r', [0, sag, 0], 1 - kL);
  put('skirt_tuck', [0, K.tuck.drop * smoothstep(K.tuck.rowFrom, K.tuck.rowTo, sh - y) * kB, 0], 1);
}
// checked against the web's own drapePoint (hips-local) where the vertex is wholly on one side
const SKIRT_JS = await import(pathToFileURL(path.join(ROOT, 'src/avatarskirt.js')).href);
let skirtChecked = 0;
function checkSkirt(out, i, p, anc) {
  const K = C.AVATAR_SKIRT, kL = smoothstep(-K.split, K.split, p[0]);
  if (kL > 1e-6 && kL < 1 - 1e-6) return;
  for (const sw of [0.2, 0.6, 1]) {
    const want = SKIRT_JS.drapePoint([p[0], p[1] - HIP_Y, p[2]], [anc[0], anc[1] - HIP_Y, anc[2]], sw, sw);
    const wb = Math.min(1, sw * K.drape.backBoost);
    for (let c = 0; c < 3; c++) {
      const got = p[c] - (c === 1 ? HIP_Y : 0) + sw * (out.skirt_drape_l[i * 3 + c] + out.skirt_drape_r[i * 3 + c]) + wb * (out.skirt_back_l[i * 3 + c] + out.skirt_back_r[i * 3 + c]);
      if (Math.abs(got - want[c]) > 1e-6) { failures.push(`skirt: the drape differs from drapePoint at ${p.map((v) => v.toFixed(3))} (${got} vs ${want[c]})`); return; }
    }
  }
  skirtChecked++;
}
function smoothstep(e0, e1, x) { const t = Math.min(1, Math.max(0, (x - e0) / (e1 - e0))); return t * t * (3 - 2 * t); }
// --- the face and head sliders as morph targets (#2348, src/avatar.js faceShape) ---------------------------------------
const FP = { head: 1, neck: 2, eye: 3, nose: 4, ear: 5, brow: 6, phoneNeck: 20, studs: 21, pearlStuds: 24, iris: 26, chain: 30 }; // src/avatar.js FACE_PART
const WARP = C.AVATAR_FACE.warp, RJ = C.PVP_RIFLE_HEAD.jaw;
const CHIN_Y = RJ.centre[1] - RJ.radius * RJ.scale[1]; // (faceShape's CHIN_Y: the head lengthens from its chin)
const BROW_SLIDE = A.__browSlide(), SF = C.AVATAR_SHAPE.fields, BROW_UNIT = SF.browY.max, NECK_UNIT = SF.neck.max;
const smooth = (e0, e1, x) => { const t = Math.min(1, Math.max(0, (x - e0) / (e1 - e0))); return t * t * (3 - 2 * t); };
/** One morph per direction: [name, field a, field b or '', minus, divisor]; the weight is (a · (b or 1) − minus) / divisor
 * with the fields' values (config.js avatarShape), as faceShape uses them: uEye = (eyeSize, eyeSize · eyeShape, 1),
 * separate noseWidth and noseSize, uEar, uBrow = (browThick, browY), uHead = (headWidth, headLength,
 * jaw) with the lower face widened by headWidth · jaw, uNeck. */
// #2348 the nose's form (src/avatarnose.js noseFormOffset, #2049) and the gender's face form (src/avatarfacegender.js, #2142):
// both are linear in their weights, so one morph per variant: nose_<form> for a one-unit variant,
// gender_m / gender_f the field at g 0 / 1 (weights 1 − g and g).
// The nose forms carry the web's turned normal (noseNormalTurn) as their normal delta; the gender's form turns none, as on the web.
const NOSE_FORMS = [['nose_convex', 1], ['nose_upturned', 2], ['nose_broad', 3]], GENDER_MORPHS = ['gender_m', 'gender_f'];
const NF = C.AVATAR_NOSE_FORMS, NM = C.AVATAR_NOSE.mask, NW_ = C.AVATAR_NOSE_WIDTH;
const NOSE_NORMAL_BOX = [Math.max(NF.box[0], NM.x[1], NM.x[2], ...NW_.reach), Math.min(NF.box[1], NM.y[0]), Math.max(NF.box[2], NM.y[3])]; // noseNormalGLSL's
const GENDER_KIND = { [1]: 'head', [11]: 'lip', [6]: 'brow' }; // src/avatar.js faceShape: head 0, cowlHide (lips, beard) 1, brow 2
if (NOSE_FORMS.some(([, k]) => !NF.names[k]) || NF.names.length !== NOSE_FORMS.length + 1) throw new Error('avatar-parts: the nose forms changed');
const FACE_MORPHS = [['face_eye_x', 'eyeSize', '', 1, 1], ['face_eye_y', 'eyeSize', 'eyeShape', 1, 1], ['face_nose_x', 'noseWidth', '', 1, 1],
  ['face_nose_yz', 'noseSize', '', 1, 1], ['face_ears', 'ears', '', 1, 1], ['face_brow_size', 'browThick', '', 1, 1], ['face_brow_up', 'browY', '', 0, BROW_UNIT],
  ['head_width', 'headWidth', '', 1, 1], ['head_jaw', 'headWidth', 'jaw', 0, 1], ['head_length', 'headLength', '', 1, 1], ['neck', 'neck', '', 0, NECK_UNIT]];
/** The face morphs' deltas of one vertex (bind position `p`, anchor `anc`, rounded facePart `fp`, the nose's height
 * `nose` 0 … 1) into `out` at `i`. */
function faceOffsets(out, i, p, anc, fp, nose, n, outN) {
  const put = (name, x, y, z) => { const o = out[name]; o[i * 3] = x; o[i * 3 + 1] = y; o[i * 3 + 2] = z; };
  const d = [p[0] - anc[0], p[1] - anc[1], p[2] - anc[2]];
  if (fp === FP.head) { // the nose is the head's own skin: src/avatarnose.js noseVertexGLSL (its slide's JS twin, one unit of each)
    const q = [p[0] - HEAD_BIND.x, p[1] - HEAD_BIND.y, p[2] - HEAD_BIND.z];
    const x = q[2] > 0 ? NOSE.noseSlideOffset(q[0], q[1], 0, [2, 1, 1]) : [0, 0, 0], yz = q[2] > 0 ? NOSE.noseSlideOffset(q[0], q[1], 0, [1, 2, 2]) : [0, 0, 0];
    put('face_nose_x', ...x); put('face_nose_yz', yz[0], yz[1], yz[2] + nose * C.AVATAR_NOSE.maxProjection);
    put('suit_nose', 0, 0, -nose * C.AVATAR_NOSE.maxProjection); // #3233: under the Spider mask the nose lies flat (noseVertexGLSL's `- uSuit`)
    if (q[2] > 0) { // #2348 the nose's forms (noseVertexGLSL's noseFormAt at the middle sliders) and their turned normals (noseNormalGLSL)
      const H = nose * C.AVATAR_NOSE.maxProjection, [bx, y0, y1] = NOSE_NORMAL_BOX, turn = Math.abs(q[0]) < bx && q[1] > y0 && q[1] < y1;
      for (const [name, k] of NOSE_FORMS) {
        const w = [k === 1 ? 1 : 0, k === 2 ? 1 : 0, k === 3 ? 1 : 0];
        put(name, ...NOSE.noseFormOffset(q[0], q[1], H, w));
        if (turn) { const t = NOSE.noseNormalTurn(q[0], q[1], H, n, [1, 1, 1], w), o = outN[name]; for (let c = 0; c < 3; c++) o[i * 3 + c] = t[c] - n[c]; }
      }
    }
  }
  const kind = GENDER_KIND[fp]; // #2348 the gender's face form at the bind pose (the sliders' warp in the middle)
  if (kind) {
    const q = [p[0] - HEAD_BIND.x, p[1] - HEAD_BIND.y, p[2] - HEAD_BIND.z];
    put('gender_m', ...GF.genderFaceOffset(q[0], q[1], q[2], 0, kind)); put('gender_f', ...GF.genderFaceOffset(q[0], q[1], q[2], 1, kind));
  }
  else if (fp === FP.eye || fp === FP.iris) { put('face_eye_x', d[0], 0, 0); put('face_eye_y', 0, d[1], 0); }
  else if (fp === FP.nose) { put('face_nose_x', d[0], 0, 0); put('face_nose_yz', 0, d[1], d[2]); }
  else if (fp === FP.ear || (fp >= FP.studs && fp <= FP.pearlStuds)) put('face_ears', ...d); // (earrings follow the ear's size)
  else if (fp === FP.brow) { put('face_brow_size', ...d); put('face_brow_up', 0, BROW_UNIT, BROW_UNIT * BROW_SLIDE); }
  // the head's width, length and jaw and the neck: every head part but the neck and what sits on the torso
  // (headphones round the neck, necklaces, rings, bracelets, watches; the fingers and the phone have their own branch)
  if (fp < 1 || fp >= FP.chain - 0.5 || fp === FP.phoneNeck) return;
  const hb = HEAD_BIND, q = [p[0] - hb.x, p[1] - hb.y, p[2] - hb.z];
  if (fp === FP.neck) { put('neck', 0, NECK_UNIT * Math.min(1, Math.max(0, (q[1] + 0.04) / 0.12)), 0); return; }
  const low = (1 - smooth(WARP.y[1], WARP.y[0], q[1])) * smooth(WARP.z[0], WARP.z[1], q[2]);
  put('head_width', q[0], 0, 0); put('head_jaw', q[0] * low, 0, 0); put('head_length', 0, q[1] - CHIN_Y, 0); put('neck', 0, NECK_UNIT, 0);
}
const NORMALS = Symbol('normals');
const SHAPE_MORPHS = [...SHAPES.flatMap((s) => [`build_${s.key}`, `build_${s.key}_slim`, `build_${s.key}_heavy`]), 'hair_long', 'hair_short', 'hair_hat', ...SKIRT_MORPHS,
  ...FACE_MORPHS.map((m) => m[0]), ...NOSE_FORMS.map((m) => m[0]), ...GENDER_MORPHS, 'suit_nose'];
/** Per vertex of a part (bind positions `pos`, bind normals `nor`): the delta of every shape morph (name -> Float32Array k · 3);
 * `.normals` the normal deltas (zero but for the nose's forms). */
function shapeMorphs(g, pos, nor) {
  const at = g.attributes, k = at.position.count, out = Object.fromEntries(SHAPE_MORPHS.map((n) => [n, new Float32Array(k * 3)]));
  const outN = Object.fromEntries(SHAPE_MORPHS.map((n) => [n, new Float32Array(k * 3)]));
  const index = [0, 0, 0, 0], weight = [0, 0, 0, 0];
  for (let i = 0; i < k; i++) {
    const p = [pos[i * 3], pos[i * 3 + 1], pos[i * 3 + 2]];
    for (let c = 0; c < 4; c++) { index[c] = at.skinIndex.array[i * 4 + c]; weight[c] = at.skinWeight.array[i * 4 + c]; }
    for (const s of SHAPES) {
      const mid = buildOffset(p, index, weight, s.mid), slim = buildOffset(p, index, weight, s.slim), heavy = buildOffset(p, index, weight, s.heavy);
      for (let c = 0; c < 3; c++) {
        out[`build_${s.key}`][i * 3 + c] = mid[c];
        out[`build_${s.key}_slim`][i * 3 + c] = slim[c] - mid[c];
        out[`build_${s.key}_heavy`][i * 3 + c] = heavy[c] - mid[c];
      }
    }
    const fp = Math.round(at.facePart.array[i]), anc = [at.faceAnchor.array[i * 3], at.faceAnchor.array[i * 3 + 1], at.faceAnchor.array[i * 3 + 2]];
    if (fp === 0 && anc[0] ** 2 + anc[1] ** 2 + anc[2] ** 2 > 0) { skirtOffsets(out, i, p, anc); checkSkirt(out, i, p, anc); } // #2348 (the skirt's vertices: a drape target)
    faceOffsets(out, i, p, anc, fp, at.noseBlend ? at.noseBlend.getX(i) : 0, [nor[i * 3], nor[i * 3 + 1], nor[i * 3 + 2]], outN); // #2348
  }
  return Object.assign(out, { [NORMALS]: outN });
}
/** The morph weights per slider step, for BPC_LundenLook: the build's (slim, heavy) by avatarBuildWidth's gain, the hair's
 * (long, short) by avatarShape, and age's material values by avatarage.js ageParams. */
const gainOf = (k) => C.avatarBuildWidth({ bodyBuild: k }) - 1, G_SLIM = gainOf(0), G_HEAVY = gainOf(BUILD_LAST);
const r6 = (v) => Math.round(v * 1e6) / 1e6 + 0;
const shapeTable = {
  what: '#2348: morph weights per slider step (body build: build_<f|m> 1 on its figure plus _slim / _heavy; hair length: hair_long / hair_short) and age\'s material values per step',
  build: { steps: C.AVATAR_BUILD.steps, mid: C.AVATAR_BUILD.mid, seeded: C.AVATAR_BUILD.seeded,
    slim: Array.from({ length: C.AVATAR_BUILD.steps }, (_, k) => r6(gainOf(k) < 0 ? gainOf(k) / G_SLIM : 0)),
    heavy: Array.from({ length: C.AVATAR_BUILD.steps }, (_, k) => r6(gainOf(k) > 0 ? gainOf(k) / G_HEAVY : 0)) },
  hair: { steps: C.AVATAR_SHAPE.steps, mid: C.AVATAR_SHAPE.mid,
    long: Array.from({ length: C.AVATAR_SHAPE.steps }, (_, k) => { const h = C.avatarShape('hairLength', k); return r6(h > 1 ? (h - 1) / (HL.max - 1) : 0); }),
    short: Array.from({ length: C.AVATAR_SHAPE.steps }, (_, k) => { const h = C.avatarShape('hairLength', k); return r6(h < 1 ? (1 - h) / (1 - HL.min) : 0); }) },
  // #2348: the face and head sliders: every field's value per step (config.js avatarShape) and each morph's rule (FACE_MORPHS)
  face: { steps: C.AVATAR_SHAPE.steps, mid: C.AVATAR_SHAPE.mid,
    fields: [...new Set(FACE_MORPHS.flatMap((m) => [m[1], m[2]]).filter(Boolean))].map((f) => ({ field: f, values: Array.from({ length: C.AVATAR_SHAPE.steps }, (_, k) => r6(f === 'neck' ? C.avatarVisualShape(f, k) : C.avatarShape(f, k))) })),
    morphs: FACE_MORPHS.map(([name, a, b, minus, div]) => ({ name, a, b, minus, div })) },
  // #3399: the nose's form (one full morph for the chosen variant) and
  // the gender's face form (gender_m 1 − g, gender_f g, g the gender field clamped to 0 … 1, as applyFaceShape's uGender)
  forms: { nose: { field: 'noseForm', scale: null, morphs: NOSE_FORMS.map(([name, value]) => ({ name, value })) }, gender: { field: 'gender', morphs: GENDER_MORPHS },
    // #2348 the hair tucked under headwear: hair_hat 1 with any hat (1 … count − 1, as applyFaceShape's uHat)
    hat: { field: 'hat', count: C.AVATAR_HAT.names.length, morph: 'hair_hat' },
    // #2348 the skirt on the lap: the pose signal (src/avatarcloth.js clothSignal: the knee's offset from the thigh in the hips'
    // frame; swing = smooth(hip, atan2(dz, -dy)), spread = smooth(spread, outward x / length)) and the morphs' weights (SKIRT_MORPHS)
    skirt: { hip: C.AVATAR_CLOTH.hip, spread: C.AVATAR_CLOTH.spread, sag: [C.AVATAR_SKIRT.sag.from, C.AVATAR_SKIRT.sag.to], backBoost: C.AVATAR_SKIRT.drape.backBoost,
      morphs: SKIRT_MORPHS, checked: skirtChecked } },
  // per step: fold, grey, matte, bag, white, temple (src/avatarage.js ageParams; #3469: fold, matte and bag by the age's step, grey,
  // white and temple by the grey hair's); the shader's constants are config.js AVATAR_AGE
  age: Array.from({ length: C.AVATAR_AGE.steps }, (_, k) => { const a = AGE.ageParams(k, k); return [a.fold, a.grey, a.matte, a.bag, a.white, a.temple].map(r6); }),
  // #3479: the age's own three are smooth between the steps: fold = ((age − from) / (last − from)) ^ power, matte × fold, bag = (age − 1) / (last − 1)
  ageCurve: { last: C.AVATAR_AGE.steps - 1, from: C.AVATAR_AGE.fold.from, power: C.AVATAR_AGE.fold.power, matte: C.AVATAR_AGE.matte },
  ageLook: { cell: C.AVATAR_AGE.cell, stretch: C.AVATAR_AGE.stretch, temple: C.AVATAR_AGE.temple, tone: C.AVATAR_AGE.tone, warm: C.AVATAR_AGE.warm,
    strength: C.AVATAR_AGE.strength, brow: C.AVATAR_AGE.brow, mouth: C.AVATAR_AGE.mouth, bag: C.AVATAR_AGE.bag, bagTint: C.AVATAR_AGE.bagTint, bagK: C.AVATAR_AGE.bagK,
    // #2348 the face's folds (src/avatarsculpt.js scAge, its ageHeight): the forms [depth, ax, ay, bx, by, σ, smile gain, σ left] with
    // their defaults filled in, the groove's darkening (avatarage.js ageColor), and the sculpt's normal fade, front, cavity and the
    // head's width warp that scLocal undoes
    forms: Object.values(C.AVATAR_AGE.forms).map(([d, ax, ay, bx, by, s, gain = 0, s2 = s]) => [d, ax, ay, bx, by, s, gain, s2]),
    shade: C.AVATAR_AGE.shade, shadeDepth: C.AVATAR_AGE.shadeDepth, fadeFine: C.AVATAR_SCULPT.fade.fine, front: C.AVATAR_SURFACE.face.front,
    cavity: C.AVATAR_SCULPT.cavity, warp: C.AVATAR_FACE.warp,
    // #2348 the face's other fine forms (src/avatarsculpt.js scHeight): the cheekbone forms (faded by fade.form) and the fine ones
    // (nasolabial fold, philtrum, mouth corners; faded by fade.fine), the lip border's roll and the lip outline's colour blend
    sculpt: { form: Object.values(C.AVATAR_SCULPT.form).map(([d, ax, ay, bx, by, s, gain = 0, s2 = s]) => [d, ax, ay, bx, by, s, gain, s2]),
      fine: Object.values(C.AVATAR_SCULPT.fine).map(([d, ax, ay, bx, by, s, gain = 0, s2 = s]) => [d, ax, ay, bx, by, s, gain, s2]),
      fadeForm: C.AVATAR_SCULPT.fade.form, lip: C.AVATAR_SCULPT.lip, mouth: C.AVATAR_FACE.mouth } },
};

// --- #2348 the skin's details: freckles, birthmarks, uneven tone (src/avatarskinvar.js), blush, mascara and eyeliner --------
// (src/avatarmakeup.js). The spots' placement is the web's own skinVarSpots per skin seed and skin tone: one row each, in
// M_LundenLook as a constant table. A row holds the most freckles (a smaller amount is their first ones, as the web's list),
// the birthmarks and the flush zones, each [x, y, r, k] in the head bone's bind frame (r 0: an empty slot). Checked below
// against the web's own uniforms (applySkinVarLook) for every seed, tone and choice.
const REGIONS_SKIN = 0; // src/avatar.js REGION.skin
const SV = await import(pathToFileURL(path.join(ROOT, 'src/avatarskinvar.js')).href);
const MK = await import(pathToFileURL(path.join(ROOT, 'src/avatarmakeup.js')).href);
const SVC = C.AVATAR_SKIN_VARIATION, TONES = C.SKIN_TONES.length;
const SLOTS = { freckles: SVC.counts[SVC.counts.length - 1], marks: SVC.mark[1], flush: SVC.flush[0] };
if (SLOTS.freckles + SLOTS.marks + SLOTS.flush > SVC.max) failures.push('skin: the spots no longer fit the web\'s uniform array (it would cut some)');
const spotLook = (seed, tone, freckles, marks, blotch) => ({ skin: C.SKIN_TONES[tone].c, skinSeed: seed, freckles, marks, blotch });
const spotRows = [];
for (let seed = 0; seed < SVC.seeds; seed++) for (let tone = 0; tone < TONES; tone++) {
  const s = SV.skinVarSpots(spotLook(seed, tone, SVC.counts.length - 1, 1, 1)), row = [];
  for (const [list, n] of [[s.freckles, SLOTS.freckles], [s.marks, SLOTS.marks], [s.flush, SLOTS.flush]])
    for (let i = 0; i < n; i++) row.push(...(list[i] ? [list[i].x, list[i].y, list[i].r, list[i].k].map(r6) : [0, 0, 0, 0]));
  spotRows.push(row);
}
/** The uniforms M_LundenLook derives from a row and the choices (its LundenAvatarColor reads the table the same way). */
function spotsFromRow(row, freckles, marks, blotch) {
  const at = (i) => row.slice(i * 4, i * 4 + 4), out = [];
  for (let i = 0; i < Math.min(SVC.counts[freckles], SLOTS.freckles); i++) if (at(i)[2] > 0) out.push(at(i));
  if (marks) for (let i = 0; i < SLOTS.marks; i++) { const p = at(SLOTS.freckles + i); if (p[2] > 0) out.push([p[0], p[1], p[2], 1 + p[3]]); }
  if (blotch) for (let i = 0; i < SLOTS.flush; i++) { const p = at(SLOTS.freckles + SLOTS.marks + i); if (p[2] > 0) out.push([p[0], p[1], p[2], -p[3]]); }
  return out;
}
let spotLooks = 0;
for (let seed = 0; seed < SVC.seeds; seed++) for (let tone = 0; tone < TONES; tone++)
  for (let f = 0; f < SVC.counts.length; f++) for (let m = 0; m < 2; m++) for (let b = 0; b < 2; b++) {
    const u = SV.skinVarUniforms(), n = SV.applySkinVarLook(u, spotLook(seed, tone, f, m, b)), mine = spotsFromRow(spotRows[seed * TONES + tone], f, m, b);
    const web = u.uSkinSpot.value.slice(0, n).map((v) => [v.x, v.y, v.z, v.w]);
    spotLooks++;
    if (web.length !== mine.length || web.some((w, i) => w.some((c, j) => Math.abs(c - mine[i][j]) > 2e-6)))
      failures.push(`skin: spots of seed ${seed}, tone ${tone}, freckles ${f}, marks ${m}, blotch ${b} differ from the web's`);
    if (Math.abs(u.uSkinVar.value.y - (b ? SVC.under[4] : 0)) > 1e-9) failures.push('skin: the under-eye strength is no longer blotch ? under[4] : 0');
  }
// The eyeliner: the web darkens the lid margin's vertex colours (avatarModelGeometry, linerWeight in each eye's frame about its
// faceAnchor); M_LundenLook computes the same weight per vertex (a vertex interpolator) from the bind position about `anchor`.
const SKN = C.AVATAR_SKIN, THREE_ = await import('three');
const ML = C.AVATAR_MAKEUP, LIFE = JSON.parse(fs.readFileSync(path.join(ROOT, 'tools/unreal-engine/avatar-life.json'), 'utf8'));
const LINER = { ...ML.eyes.liner, r: C.AVATAR_FACE.eye.r, upperEdge: C.AVATAR_SURFACE.eye.upper, lowerEdge: C.AVATAR_SURFACE.eye.lower,
  warpWidth: C.AVATAR_FACE.warp.width, anchor: [r6(C.AVATAR_FACE.eye.at[0] * C.AVATAR_FACE.warp.width), r6(HEAD_BIND.y + C.AVATAR_FACE.eye.at[1])] };
const smooth01 = (a, b, x) => { const t = Math.min(1, Math.max(0, (x - a) / (b - a))); return t * t * (3 - 2 * t); };
/** M_LundenLook's liner weight (its HLSL is this, line by line) at bind (x, y) of a skin vertex of the eye part. */
function linerAt(px, py) {
  // (the anchor as the shader's float constants: a vertex on the eye's middle line then lies exactly on it, as on the web)
  const Z = LINER, side = px >= HEAD_BIND.x ? 1 : -1, x = (px - side * Math.fround(Z.anchor[0])) / Z.warpWidth * side, y = py - Math.fround(Z.anchor[1]);
  const open = Math.max(0, 1 - (x / Z.r) ** 2), inner = smooth01(-Z.r, -Z.r * Z.inner, x);
  if (y >= 0) {
    const wing = x > Z.r ? x - Z.r : 0, d = y - Z.upperEdge * open - Z.rise * wing;
    return inner * (1 - smooth01(0, Z.wing, wing)) * (1 - smooth01(Z.upper[0], Z.upper[1], d));
  }
  if (x > Z.r) return 0;
  return inner * Z.lowerK * (1 - smooth01(Z.lower[0], Z.lower[1], -y - Z.lowerEdge * open));
}
let linerVertices = 0;
{
  const lk = C.decodeAvatarLook('012340100', 'avatar-parts'), plain = A.avatarModelGeometry(lk), lined = A.avatarModelGeometry({ ...lk, eyeMakeup: 2 });
  const pos = plain.attributes.position.array, reg = plain.attributes.region.array, part = plain.attributes.facePart.array;
  const c0 = plain.attributes.color.array, c2 = lined.attributes.color.array;
  if (LIFE.bind.faceParts.eye !== FP.eye) failures.push('skin: the eye part differs from avatar-life.json');
  for (let i = 0; i < reg.length; i++) {
    const mine = reg[i] === REGIONS_SKIN && part[i] === FP.eye ? MK.linerShade(linerAt(pos[i * 3], pos[i * 3 + 1])) : 1;
    if (c0[i * 3] > 0 && Math.abs(c2[i * 3] / c0[i * 3] - mine) > 1e-4) { failures.push(`skin: the eyeliner at vertex ${i} is ${c2[i * 3] / c0[i * 3]} on the web, ${mine} here`); break; }
    if (mine < 1) linerVertices++;
  }
  if (!linerVertices) failures.push('skin: no eyeliner found');
}
const blushU = MK.makeupUniforms();
MK.applyMakeupLook(blushU, { blush: 1 });
const skinTable = {
  what: '#2348: freckles, birthmarks and uneven tone (src/avatarskinvar.js), blush, mascara and eyeliner (src/avatarmakeup.js) for M_LundenLook',
  seeds: SVC.seeds, tones: TONES, counts: SVC.counts, slots: SLOTS, spotLooksChecked: spotLooks, linerVertices,
  // row seed · tones + tone: the slots' [x, y, r, k], flattened
  spots: spotRows,
  freckleTint: SVC.freckleTint, markTint: SVC.markTint, flushTint: SVC.flushTint, underTint: SVC.underTint, under: SVC.under,
  blush: { strength: ML.blush.strength, at: ML.blush.area.at, r: ML.blush.area.r, z: ML.blush.area.z, mul: ML.blush.mul, tint: ML.blush.tint,
    linear: [blushU.uBlush.value.x, blushU.uBlush.value.y, blushU.uBlush.value.z].map(r6) },
  mascara: { lash: ML.eyes.lash, dark: ML.eyes.dark },
  liner: LINER,
  // #2348 the skin's base shading (src/avatar.js skinShading, config.js AVATAR_SKIN): warm cheeks, nose tip, lip surround and
  // ears in the tone's undertone (avatartone.js uSkBlush, per skin tone: SKIN_TONES[i].u), the eye sockets, the shadow under
  // the jaw and in the ears, the hands' and limbs' tint, and the nostrils' hollow (src/avatarnose.js noseFragmentGLSL)
  shading: { cheek: SKN.cheek, nose: SKN.nose, lipRim: SKN.lipRim, eye: SKN.eye, socket: SKN.socket, under: SKN.under, underTint: SKN.underTint,
    ear: SKN.ear, hand: SKN.hand, limb: SKN.limb, blush: C.SKIN_TONES.map((t) => C.AVATAR_UNDERTONES[t.u].blush),
    lipTint: (({ r, g, b }) => [r, g, b].map(r6))(new THREE_.Color(C.AVATAR_FACE.lipTint)), // (avatarsculpt.js's lip edge blend, linear as three's)
    nostril: { ala: C.AVATAR_NOSE.ala, nostril: C.AVATAR_NOSE.nostril, crease: C.AVATAR_NOSE.crease, shade: C.AVATAR_NOSE.shade } },
};

// #2348 the top's pattern (src/avatarpattern.js), the metal of rings, bracelets and watch cases (src/avatar.js uRingColor,
// facePart ring .. watchStrap - 1) and the clear lenses (src/avatarenv.js envShade): M_LundenLook's and M_LundenLookLens's constants
const srgbLinear = (h) => [h >> 16 & 255, h >> 8 & 255, h & 255].map((c) => { c /= 255; return r6(c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4); });
const PAT = C.AVATAR_PATTERN, ENVC = C.AVATAR_ENV;
const lookTable = {
  pattern: { names: PAT.names, stripe: PAT.stripe, check: { ...PAT.check, mean: r6(2 * PAT.check.duty - PAT.check.duty ** 2) }, marl: PAT.marl, alt: PAT.alt,
    fade: PAT.fade, radius: PAT.radius, shoulderX: r6(OLOF.bindAt('shoulderL').x) },
  metal: { names: C.AVATAR_RING.metals, linear: C.AVATAR_RING.colours.map(srgbLinear), metalness: C.AVATAR_SURFACE.finish.metalness,
    roughness: C.AVATAR_SURFACE.finish.metalRoughness, parts: [40, 69] },
  lens: { head: ENVC.lens.head, graze: ENVC.lens.graze, power: ENVC.lens.power, tint: ENVC.lens.tint },
};
if (C.AVATAR_RING.colours.length !== 4 || PAT.names.length !== 5) failures.push('look: the metals or patterns changed; M_LundenLook\'s tables need them');
// the pattern's maths: the web's own patternAt against the GLSL's formulas as M_LundenLook writes them (avatar_life.py pattern_code)
{
  const PM = await import(pathToFileURL(path.join(ROOT, 'src/avatarpattern.js')).href);
  const sm = (e0, e1, x) => { const t = Math.min(1, Math.max(0, (x - e0) / (e1 - e0))); return t * t * (3 - 2 * t); };
  const band = (x, duty, soft) => { const t0 = Math.cos(Math.PI * duty); return sm(t0 - soft, t0 + soft, Math.cos(2 * Math.PI * x)); };
  const soft = (fp, per) => Math.min(0.8, Math.max(0, 0.06 + 1.2 * fp / per)), fade = (fp, per) => 1 - sm(PAT.fade[0], PAT.fade[1], fp / per);
  const T = lookTable.pattern;
  const mine = (pat, p, torso, fp) => {
    const sx = p.x >= 0 ? 1 : -1, r = torso ? T.radius.torso : T.radius.sleeve, cx = torso ? 0 : sx * T.shoulderX, ang = Math.atan2(p.x - cx, p.z);
    if (pat === 1) { const fd = fade(fp, T.stripe.period), a = band(p.y / T.stripe.period, T.stripe.duty, soft(fp, T.stripe.period)); return [(T.stripe.duty + (a - T.stripe.duty) * fd) * T.stripe.strength, 1]; }
    if (pat === 2) { const K = T.check, nn = Math.max(1, Math.floor(2 * Math.PI * r / K.period + 0.5)), fd = fade(fp, K.period), sf = soft(fp, K.period);
      const a = band(p.y / K.period, K.duty, sf), b = band(ang * nn / (2 * Math.PI), K.duty, sf); return [(K.mean + (Math.max(a, b) - K.mean) * fd) * K.strength, 1 - K.cross * a * b * fd]; }
    if (pat === 3) { const M = T.marl, aa = Math.sin(M.freq[0][0] * (0.8 * p.x + 0.6 * p.z) + 1.3) * Math.sin(M.freq[0][1] * p.y + 0.4), bb = Math.sin(M.freq[1][0] * (0.6 * p.x - 0.8 * p.z) + 2.1) * Math.sin(M.freq[1][1] * p.y + 1.1);
      return [0, 1 + M.contrast * Math.min(1, Math.max(-1, M.gain * (0.6 * aa + 0.4 * bb))) * (1 - sm(M.fade[0], M.fade[1], fp * Math.max(...M.freq[1]) / (2 * Math.PI)))]; }
    return [torso ? 0 : 1, 1];
  };
  let worst = 0;
  for (let i = 0; i < 4000; i++) {
    const pat = 1 + (i % 4), p = { x: Math.sin(i * 1.7) * 0.3, y: 0.9 + Math.sin(i * 0.37) * 0.5, z: Math.cos(i * 2.3) * 0.15 }, torso = i % 3 ? 1 : 0, fp = (i % 7) * 0.004;
    const w = PM.patternAt(pat, p, torso, fp), m = mine(pat, p, torso, fp);
    worst = Math.max(worst, Math.abs(w.w - m[0]), Math.abs(w.k - m[1]));
  }
  if (worst > 1e-9) failures.push(`look: the pattern's formulas differ from src/avatarpattern.js by ${worst}`);
  const alt = [[0.6, 0.5, 0.4], [0.05, 0.04, 0.1]];
  for (const c of alt) { const A = T.alt, l = 0.3 * c[0] + 0.55 * c[1] + 0.15 * c[2], m = l > A.split ? c.map((v) => v * A.darker) : c.map((v, i) => v + (A.light[i] - v) * A.lightMix);
    if (PM.altOf(c).some((v, i) => Math.abs(v - m[i]) > 1e-12)) failures.push('look: the pattern\'s second colour differs from src/avatarpattern.js altOf'); }
}

// --- GLB writer on the rig's own skeleton -----------------------------------------------------------------------------
const rigJson = JSON.parse(RIG.subarray(20, 20 + RIG.readUInt32LE(12)).toString('utf8'));
const rigBin = RIG.subarray(28 + RIG.readUInt32LE(12));
const skin = rigJson.skins[0], ibmAcc = rigJson.accessors[skin.inverseBindMatrices], ibmView = rigJson.bufferViews[ibmAcc.bufferView];
const ibm = rigBin.subarray((ibmView.byteOffset ?? 0) + (ibmAcc.byteOffset ?? 0), (ibmView.byteOffset ?? 0) + (ibmAcc.byteOffset ?? 0) + 64 * skin.joints.length);
const jointOf = Object.fromEntries(skin.joints.map((n, j) => [rigJson.nodes[n].name, j]));
const NAMES = ['hips', 'torso', 'head', 'shoulderL', 'elbowL', 'handL', 'shoulderR', 'elbowR', 'handR', 'thighL', 'kneeL', 'thighR', 'kneeR', 'footL', 'footR']; // src/olof.js NAMES (checked below)
function glb(piece) {
  const geos = piece.parts.map((s) => partsSeen.get(s).geo), n = geos.reduce((t, g) => t + g.attributes.position.count, 0);
  const pos = new Float32Array(n * 3), nor = new Float32Array(n * 3), col = new Float32Array(n * 4), uv = new Float32Array(n * 2), uv1 = new Float32Array(n * 2), uv2 = new Float32Array(n * 2), uv3 = new Float32Array(n * 2), jo = new Uint16Array(n * 4), we = new Float32Array(n * 4);
  // The two square rims can have different internal geometry signatures across V8 versions (#2368).
  // Keep the exported vertex order left-to-right regardless of how those signatures sort.
  // #2348: the clear lenses come last, as the piece's second primitive (material 1, M_LundenLookLens)
  const isLens = (g) => LENS_PARTS.includes(Math.round(g.attributes.facePart.getX(0)));
  const squareRims = geos.some((g) => g.attributes.facePart.getX(0) === RIM_SQUARE);
  const lensFirst = geos.length - geos.filter(isLens).length;
  if (squareRims || lensFirst < geos.length) geos.sort((a, b) => isLens(a) - isLens(b) || (squareRims ? a.attributes.position.getX(0) - b.attributes.position.getX(0) : 0));
  const lensFrom = geos.slice(0, lensFirst).reduce((t, g) => t + g.attributes.position.count, 0);
  const gripped = geos.some(isRightFinger) ? GRIP_MORPHS.map((name) => ({ name: `grip_${name}`, angles: G.gripAngles(name), pos: new Float32Array(n * 3), nor: new Float32Array(n * 3) })) : [];
  const names = new Set(SHAPE_MORPHS);
  for (const g of geos) for (const key of Object.keys(fits.get(g) ?? {})) if (key !== 'portrait_0') names.add(key);
  const shaped = [...names].map((name) => ({ name, pos: new Float32Array(n * 3), nor: new Float32Array(n * 3) })); // #2348 (kept only where they move something)
  let o = 0;
  for (const g of geos) {
    const k = g.attributes.position.count, at = g.attributes;
    const free = isFinger(g) ? bent(g, freeAngles) : { position: at.position.array, normal: at.normal.array };
    const fit = fits.get(g);
    pos.set(fit?.portrait_0 ?? free.position, o * 3);
    const fly = flyawayOf(g);
    if (fly) for (let i = 0; i < k; i++) for (let c = 0; c < 3; c++) pos[(o + i) * 3 + c] += fly.offset[i * 3 + c]; nor.set(free.normal, o * 3); we.set(at.skinWeight.array, o * 4);
    const sm = fit ?? shapeMorphs(g, free.position, free.normal);
    for (const t of shaped) {
      if (!sm[t.name]) continue;
      t.pos.set(sm[t.name], o * 3);
      if (!fit) t.nor.set(sm[NORMALS][t.name], o * 3);
    }
    if (isRightFinger(g)) for (const t of gripped) {
      const to = bent(g, t.angles);
      for (let i = 0; i < k * 3; i++) { t.pos[o * 3 + i] = to.position[i] - free.position[i]; t.nor[o * 3 + i] = to.normal[i] - free.normal[i]; }
    }
    for (let i = 0; i < k; i++) {
      for (let c = 0; c < 4; c++) jo[(o + i) * 4 + c] = jointOf[NAMES[at.skinIndex.array[i * 4 + c]]];
      const r = at.region.array[i];
      const fp = Math.round(at.facePart.array[i]);
      const bare = at.bare.array[i] > 0.5 ? 1 : 0;
      const headRole = Math.round(at.suitRole.array[i]) === 2 ? 1 : 0;
      // COLOR_0.a: #3207 one less the kiss's pout weight (src/avatar.js `pucker`, 8 bits as the web's): 1 where nothing pouts,
      // so every piece without lips keeps its bytes; M_LundenLook narrows and pushes the lips by 1 - a at the kiss cue
      // COLOR_0.rg: #3233 the web's suit role of this triangle (src/avatar.js suitRole) as two flags, 0 or 1 so no colour
      // space can move them: r the torso (1, the printed atlas), g red all over (3 knees and feet, 4 hands). The head (2)
      // is UV2.y's headRole, everything else is blue. M_LundenLook reads only the alpha; the colour itself is in UV1 / UV2.
      const role = Math.round(at.suitRole.array[i]);
      // b: #2348 the torso garment (skinned wholly to the torso, region top): its hem stirs in the wind (swayGLSL), 1;
      // the skirt / dress (src/avatarskirt.js: facePart 0 with a drape target in faceAnchor) flares with the same spring
      // (skirtGLSL), 0.5. M_LundenLook tells them apart by b > 0.9 / 0.2 < b < 0.9, so 0.5 read as linear or sRGB works.
      const anc = at.faceAnchor.array, skirt = fp === 0 && anc[i * 3] ** 2 + anc[i * 3 + 1] ** 2 + anc[i * 3 + 2] ** 2 > 0;
      const hem = r === 1 && NAMES[at.skinIndex.array[i * 4]] === 'torso' && at.skinWeight.array[i * 4] > 0.99 ? 1 : skirt ? 0.5 : 0;
      col.set([role === 1 ? 1 : 0, role === 3 || role === 4 ? 1 : 0, hem, 1 - (at.pucker ? at.pucker.array[i] / 255 : 0)], (o + i) * 4);
      // #3100: four UV sets at most (a skeletal mesh keeps MAX_TEXCOORDS = 4); the shade is the colour's red (UV1.x).
      uv.set([r, at.position.array[i * 3 + 2]], (o + i) * 2); // UV0: the colour region (src/avatar.js REGION), #2671 bind pos z
      uv1.set([at.color.array[i * 3], at.color.array[i * 3 + 1]], (o + i) * 2); // UV1, UV2.x: a fixed colour (linear), exact where
      // UV2.y: #2671 packed facePart + bare + headRole (an integer) plus half the talking jaw weight (0..1)
      uv2.set([at.color.array[i * 3 + 2], fp + 256 * bare + 512 * headRole + 0.5 * Math.min(1, Math.max(0, at.mouth.array[i]))], (o + i) * 2);
      // #2348 a flyaway (hair / beard region: the fixed colour's green and blue are free there): UV1.y = 8 · (kind + 4 · axis)
      // + the web's faceAnchor.x (side ±(1 + width jitter)), UV2.x = faceAnchor.y (t + 2 · strand index)
      if (fly) { uv1[(o + i) * 2 + 1] = 8 * fly.code[i] + anc[i * 3]; uv2[(o + i) * 2] = anc[i * 3 + 1]; }
      uv3.set([at.position.array[i * 3], at.position.array[i * 3 + 1]], (o + i) * 2); // UV3: #2671 bind pos (x, y) in web metres
    }
    o += k;
  }
  // squareRim's superellipse Math.pow can differ by one double ULP, leaving tiny components in otherwise
  // axial spline normals. Write positive zero there; positions and all other parts keep their original bytes.
  if (squareRims) {
    for (let i = 0; i < nor.length; i++) if (Math.abs(nor[i]) < 1e-10) nor[i] = 0;
  }
  const morphs = [...gripped, ...shaped.filter(moves)];
  return writeGlb({ name: piece.name, n, pos, nor, col, uv, uv1, uv2, uv3, jo, we, lensFrom, morphs });
}

// InterchangeGenericMeshPipeline.MorphThresholdPosition = 0.015 cm.
// Keep the manifest in sync with what Unreal actually imports (#3399).
function moves({ pos }) {
  for (let i = 0; i < pos.length; i += 3) if (pos[i] ** 2 + pos[i+1] ** 2 + pos[i+2] ** 2 > .00015 ** 2) return true;
  return false;
}

// The portrait and ordinary pieces share the exact rig, attribute layout,
// morph writer and two-section import path used for the glasses.
function writeGlb({ name, n, pos, nor, col, uv, uv1, uv2, uv3, jo, we, lensFrom, morphs, index, slots }) {
  const min = [0, 1, 2].map((c) => Math.min(...pos.filter((_, i) => i % 3 === c))), max = [0, 1, 2].map((c) => Math.max(...pos.filter((_, i) => i % 3 === c)));
  const chunks = [], views = [], accessors = [];
  const add = (arr, type, ctype, extra = {}) => {
    const off = chunks.reduce((t, b) => t + b.length, 0), buf = Buffer.from(arr.buffer, arr.byteOffset, arr.byteLength);
    chunks.push(buf, Buffer.alloc((4 - (buf.length % 4)) % 4));
    views.push({ buffer: 0, byteOffset: off, byteLength: buf.length });
    accessors.push({ bufferView: views.length - 1, componentType: ctype, count: arr.length / { SCALAR: 1, VEC2: 2, VEC3: 3, VEC4: 4, MAT4: 16 }[type], type, ...extra });
    return accessors.length - 1;
  };
  const attributes = { POSITION: add(pos, 'VEC3', 5126, { min, max }), NORMAL: add(nor, 'VEC3', 5126), COLOR_0: add(col, 'VEC4', 5126),
    TEXCOORD_0: add(uv, 'VEC2', 5126), TEXCOORD_1: add(uv1, 'VEC2', 5126), TEXCOORD_2: add(uv2, 'VEC2', 5126),
    TEXCOORD_3: add(uv3, 'VEC2', 5126), JOINTS_0: add(jo, 'VEC4', 5123), WEIGHTS_0: add(we, 'VEC4', 5126) };
  const bounds = (a) => ({ min: [0, 1, 2].map((c) => a.reduce((t, v, i) => i % 3 === c && v < t ? v : t, 0)), max: [0, 1, 2].map((c) => a.reduce((t, v, i) => i % 3 === c && v > t ? v : t, 0)) });
  const targets = morphs.map((t) => ({ POSITION: add(t.pos, 'VEC3', 5126, bounds(t.pos)), NORMAL: add(t.nor, 'VEC3', 5126) }));
  const inv = add(new Float32Array(ibm.buffer.slice(ibm.byteOffset, ibm.byteOffset + ibm.byteLength)), 'MAT4', 5126);
  // #2348: a piece with clear lenses has two primitives over the same vertices (the triangle list split by index); others one, unindexed
  const range = (a, b) => Uint32Array.from({ length: b - a }, (_, i) => a + i);
  const prims = index ? (lensFrom < index.length ? [index.slice(0, lensFrom), index.slice(lensFrom)] : [index]).map((ids, material) =>
    ({ indices: add(ids, 'SCALAR', 5125), material })) : lensFrom < n ? [{ indices: add(range(0, lensFrom), 'SCALAR', 5125), material: 0 }, { indices: add(range(lensFrom, n), 'SCALAR', 5125), material: 1 }] : [{ material: 0 }];
  const nodes = rigJson.nodes.map((x) => ({ name: x.name, ...(x.translation ? { translation: x.translation } : {}), ...(x.rotation ? { rotation: x.rotation } : {}), ...(x.children ? { children: x.children } : {}) }));
  const rootIdx = rigJson.scenes[0].nodes[0];
  nodes[rootIdx] = { ...nodes[rootIdx], name, mesh: 0, skin: 0 };
  const json = { asset: { version: '2.0', generator: 'lunden avatar-parts.mjs (#2291)' }, scene: 0, scenes: [{ nodes: [rootIdx] }], nodes,
    meshes: [{ name, primitives: prims.map((p) => ({ attributes, ...p, ...(targets.length ? { targets } : {}) })), ...(targets.length ? { extras: { targetNames: morphs.map((t) => t.name) }, weights: targets.map(() => 0) } : {}) }],
    materials: slots ? slots.map(name => ({ name })) : [{ name: 'M_LundenLook', pbrMetallicRoughness: { metallicFactor: 0, roughnessFactor: 0.8 } }, ...(lensFrom < n ? [{ name: 'M_LundenLookLens', pbrMetallicRoughness: { metallicFactor: 0, roughnessFactor: 0.1 } }] : [])],
    skins: [{ joints: skin.joints, inverseBindMatrices: inv, skeleton: skin.skeleton }], accessors, bufferViews: views, buffers: [{ byteLength: chunks.reduce((t, b) => t + b.length, 0) }] };
  let js = Buffer.from(JSON.stringify(json)); js = Buffer.concat([js, Buffer.alloc((4 - (js.length % 4)) % 4, 0x20)]);
  const bin = Buffer.concat(chunks), head = Buffer.alloc(12);
  head.writeUInt32LE(0x46546c67, 0); head.writeUInt32LE(2, 4); head.writeUInt32LE(12 + 8 + js.length + 8 + bin.length, 8);
  const jh = Buffer.alloc(8); jh.writeUInt32LE(js.length, 0); jh.writeUInt32LE(0x4e4f534a, 4);
  const bh = Buffer.alloc(8); bh.writeUInt32LE(bin.length, 0); bh.writeUInt32LE(0x004e4942, 4);
  return { buf: Buffer.concat([head, jh, js, bh, bin]), vertices: n, morphs: morphs.map((t) => t.name) };
}
const olof = await import(pathToFileURL(path.join(ROOT, 'src/olof.js')).href);
if (JSON.stringify(olof.NAMES) !== JSON.stringify(NAMES)) failures.push(`src/olof.js NAMES changed: ${olof.NAMES}`);
for (const name of NAMES) if (!(name in jointOf)) failures.push(`models/avatar-rigged.glb has no bone ${name}`);
for (const name of NAMES) {
  const b = olof.bindAt(name), m = ibm.subarray(jointOf[name] * 64, jointOf[name] * 64 + 64), f = new Float32Array(m.buffer.slice(m.byteOffset, m.byteOffset + 64));
  if (Math.abs(f[12] + b.x) + Math.abs(f[13] + b.y) + Math.abs(f[14] + b.z) > 1e-5) failures.push(`bind of ${name} differs from src/olof.js`);
}

// #3482: the grown hairstyles, pieces of their own (no parts of the body mesh): one per haircut, chosen by style and haircut
const hair = HAIR.hairMeshes({ face: FACE_MORPHS, bones: NAMES, jointOf,
  body: (lk) => A.avatarModelGeometry(lookOf({ gender: lk.gender, bodyBuild: lk.bodyBuild })) });
hair.push(...WHISKERS.whiskerMeshes({ face: FACE_MORPHS, nose: NOSE_FORMS, joint: jointOf.head })); // the beards and brows, dressed as the hair
function hairRule(h) { return h.any ?? [{ style: [h.style], haircut: [h.haircut] }]; }
// --- heights and the samples ------------------------------------------------------------------------------------------
/** The web figure's scale (src/avatar.js Avatar constructor): a chosen height scales it whole and its head bone, else `tall` its height. */
function scaleOf(lk) {
  if (Number.isInteger(lk.height)) { const { body, head } = C.avatarProportions(lk.height); return { x: body, y: body, head }; }
  return { x: 1, y: lk.tall ?? 1, head: 1 };
}
/** The look's pieces, by the rules (what Unreal shows). */
function piecesOf(lk) {
  const v = { style: lk.style, sleeves: lk.sleeves, gender: lk.gender ?? 0, facial: Number(lk.facial ?? 0) || 0, beardCut: C.beardCutOf(lk), legs: lk.legs | 0, cut: lk.cut | 0,
    haircut: lk.olofPortrait ? HAIR.FIXED_FACE : C.haircutOf(lk),
    shoeModel: C.shoeModelOf(lk), socks: C.socksOf(lk), glasses: lk.glasses | 0, earrings: lk.earrings | 0, hat: lk.hat | 0, phones: lk.phones | 0,
    necklace: lk.necklace | 0, ring: lk.ring | 0, bracelet: C.wristValue(lk.bracelet), watch: C.wristValue(lk.watch) };
  const worn = (any) => any.some((b) => Object.entries(b).every(([a, vals]) => vals.includes(v[a])));
  return { values: v, pieces: [...pieces.filter((p) => worn(p.any)).map((p) => p.name), ...hair.filter((h) => worn(hairRule(h))).map((h) => h.mesh)] };
}
const headY = olof.bindAt('head').y;
/** The standing height in cm (bind pose, the top of the shown geometry): what the web draws. */
function heightOf(lk, names) {
  const s = scaleOf(lk); let top = 0;
  for (const h of hair.filter((q) => names.includes(q.mesh))) {
    for (let i = 0; i < h.glb.n; i++) {
      const onHead = h.glb.we[i * 4] > 0.99, y = onHead ? headY + (h.glb.pos[i * 3 + 1] - headY) * s.head : h.glb.pos[i * 3 + 1];
      top = Math.max(top, y);
    }
  }
  for (const p of pieces.filter((q) => names.includes(q.name))) for (const sig of p.parts) {
    const g = partsSeen.get(sig).geo, pos = fits.get(g)?.portrait_0 ?? g.attributes.position.array /* a hat as fitted to the portrait's head */, sk = g.attributes.skinIndex.array, w = g.attributes.skinWeight.array;
    for (let i = 0; i < pos.length / 3; i++) {
      const onHead = NAMES[sk[i * 4]] === 'head' && w[i * 4] > 0.99, y = onHead ? headY + (pos[i * 3 + 1] - headY) * s.head : pos[i * 3 + 1];
      top = Math.max(top, y);
    }
  }
  return Math.round(top * s.y * 100 * 1000) / 1000;
}
const REGIONS = { skin: 0, top: 1, pants: 2, hair: 3, fixed: 4, shoes: 5, lips: 6, iris: 7, beard: 8, brow: 9, leather: 10 }; // src/avatar.js REGION (5 = the shoes)
const hex = (c) => '#' + c.toString(16).padStart(6, '0');
/** The colour of every region in the web's own figure for a look (src/avatar.js avatarModelGeometry: colour = palette × shade). */
function paletteOf(lk) {
  const g = A.avatarModelGeometry(lk), col = g.attributes.color.array, reg = g.attributes.region.array, out = {};
  const base = globalThis.__avatarMerges.get(g.attributes.position);
  const shade = new Float32Array(col.length / 3); let o = 0;
  for (const part of base) { const c = part.attributes.color.array; for (let i = 0; i < c.length / 3; i++) shade[o + i] = c[i * 3]; o += c.length / 3; }
  for (const [name, r] of Object.entries(REGIONS)) {
    if (r === REGIONS.fixed) continue;
    let best = -1;
    for (let i = 0; i < reg.length; i++) if (reg[i] === r && shade[i] > 0.2 && (best < 0 || shade[i] > shade[best])) best = i;
    if (best >= 0) out[name] = [0, 1, 2].map((c) => Math.round(col[best * 3 + c] / shade[best] * 1e6) / 1e6);
  }
  return out;
}
/** #2348: what the web's own helpers give a look: every shape morph's weight (avatarBuildStep, avatarShape) and age's values. */
function shapeOf(lk, buildKnown) { // (without a chosen build or the wire's d the web takes the player's seed: no build_* answer)
  const k = C.avatarBuildStep(lk), g = gainOf(k), female = BUILD.isFemaleLook(lk), h = C.avatarShape('hairLength', lk.hairLength), a = AGE.ageParams(C.ageAt(lk), C.greyStepOf(lk));
  const morphs = {};
  for (const key of ['f', 'm']) {
    const on = (key === 'f') === female;
    Object.assign(morphs, { [`build_${key}`]: on ? 1 : 0, [`build_${key}_slim`]: on && g < 0 ? r6(g / G_SLIM) : 0, [`build_${key}_heavy`]: on && g > 0 ? r6(g / G_HEAVY) : 0 });
  }
  if (!buildKnown) for (const name of Object.keys(morphs)) delete morphs[name];
  Object.assign(morphs, { hair_long: h > 1 ? r6((h - 1) / (HL.max - 1)) : 0, hair_short: h < 1 ? r6((1 - h) / (1 - HL.min)) : 0 });
  const value = k => k === 'neck' ? C.avatarVisualShape(k, lk[k]) : C.faceShapeValue(lk, k);
  for (const [name, a, b, minus, div] of FACE_MORPHS) morphs[name] = r6((value(a) * (b ? value(b) : 1) - minus) / div);
  for (const [name, k] of NOSE_FORMS) morphs[name] = Number(lk.noseForm === k);
  const gw = Math.min(1, Math.max(0, Number(lk.gender ?? lk.figure) || 0));
  Object.assign(morphs, { gender_m: r6(1 - gw), gender_f: r6(gw) });
  const hat = Number.isInteger(lk.hat) && lk.hat > 0 && lk.hat < C.AVATAR_HAT.names.length ? 1 : 0; // #2348: the tuck under a hat
  morphs.hair_hat = hat;
  const es = C.avatarShape('eyeSize', lk.eyeSize); // #2348: M_LundenLook EyeScale, faceShape's uEye
  return { morphs, age: [a.fold, a.grey, a.matte, a.bag, a.white, a.temple].map(r6), eye: [es, es * C.avatarShape('eyeShape', lk.eyeShape), 1].map(r6) };
}
const samples = LOOKS.samples.map((s) => {
  const lk = C.decodeAvatarLook(s.code, 'avatar-parts'), { values, pieces: names } = piecesOf(lk), sc = scaleOf(lk);
  // Without a chosen height (or the wire's seeded `s`) the web scales by the player's seed, which a code does not carry.
  const known = Number.isInteger(lk.height) || /s[0-9]/.test(s.code.slice(9));
  return { what: s.what, code: s.code, values, pieces: names, scale: known ? sc : null, heightCm: null /* once the hats are fitted, below */, known,
    linear: paletteOf(lk), shape: shapeOf(lk, Number.isInteger(lk.bodyBuild) || /d[0-9]/.test(s.code.slice(9))),
    colours: { skin: hex(lk.skin), top: hex(lk.top), pants: hex(lk.pants), hair: hex(lk.hair), shoes: hex(lk.shoes), iris: hex(lk.eyes), beard: hex(lk.beard ?? lk.hair), brow: hex(lk.brows ?? lk.hair) } };
});
// Every piece the samples' looks need is in the builder's output for that look (and nothing else).
for (const s of LOOKS.samples) {
  const lk = C.decodeAvatarLook(s.code, 'avatar-parts'), g = A.avatarModelGeometry(lk), built = new Set(globalThis.__avatarMerges.get(g.attributes.position).map(hashOf));
  const mine = new Set(pieces.filter((p) => piecesOf(lk).pieces.includes(p.name)).flatMap((p) => p.parts).filter((sig) => !rules.get(sig).some((b) => Object.keys(b).some((k) => !AXES.includes(k)))));
  for (const sig of mine) if (!built.has(sig)) failures.push(`${s.code}: piece part ${sig} not built by the web`);
}

// --- the Spider-Man suit on a figure (#3233, python/peer_suit.py): what the web's shader reads (src/avatar.js setSuit) -----
/** The atlas' mapping: the torso across its widest radius and the atlas height, the head's front over the projection box of
 * the skull (the same for every look, checked), the mask band as spidersuit.js draws it. */
function suitOf() {
  const src = fs.readFileSync(path.join(ROOT, 'src/avatar.js'), 'utf8'), suit = fs.readFileSync(path.join(ROOT, 'src/spidersuit.js'), 'utf8');
  const top = src.match(/const TORSO_ATLAS_TOP = ([\d.]+);/), profile = src.match(/const TORSO_PROFILE = (\[\[[^;]*\]\]);/);
  const maskH = suit.match(/const maskH = (\d+)/), height = suit.match(/c\.width = 256; c\.height = (\d+);/);
  if (!top || !profile || !maskH || !height) throw new Error('avatar-parts: the suit atlas mapping is not where expected');
  const radius = Math.max(...JSON.parse(profile[1]).map((p) => p[0]));
  const boxes = LOOKS.samples.map((s) => A.avatarModelGeometry(C.decodeAvatarLook(s.code, 'avatar-parts')).userData.headProjection);
  const round = (v) => Math.round(v * 1e6) / 1e6, key = (b) => JSON.stringify([...b.min.toArray(), ...b.max.toArray()].map(round));
  if (new Set(boxes.map(key)).size !== 1) failures.push('suit: the head projection differs between looks');
  const b = boxes[0];
  return { torsoWidth: round(2 * radius * 1.15), torsoY: round(olof.bindAt('torso').y), torsoTop: Number(top[1]), mask: round(maskH[1] / height[1]),
    headMin: b.min.toArray().map(round), headSize: b.max.clone().sub(b.min).toArray().map(round), headFront: round((b.min.z + b.max.z) / 2),
    red: hex(C.SPIDER.colors.red), blue: hex(C.SPIDER.colors.blue), roughness: C.AVATAR_SURFACE?.finish?.cloth ?? null };
}
const portraitMesh = portrait.portrait(FACE_MORPHS, NOSE_FORMS, jointOf.head);
portrait.checkPortrait(portraitMesh, shapeOf);
const head = writeGlb(portraitMesh);
const fits = portrait.fitting(pieces.map(piece => ({piece, geos: piece.parts.map(s => partsSeen.get(s).geo)})),
  A.avatarModelGeometry(lookOf({})), A.FACE_PART, FACE_MORPHS, NOSE_FORMS);
for (const s of samples) { if (s.known) s.heightCm = heightOf(C.decodeAvatarLook(s.code, 'avatar-parts'), s.pieces); delete s.known; }
const glbs = pieces.map((p) => ({ ...p, ...glb(p) }));
glbs.push(...hair.map((h) => ({ name: h.mesh, any: hairRule(h), parts: [], hair: h.name, triangles: h.triangles,
  ...writeGlb({ ...h.glb, morphs: h.glb.morphs.filter(moves) }) })));
const strands = HAIR.strandPng();
shapeTable.forms.skirt.checked = skirtChecked; // #2348
if (!skirtChecked) failures.push('skirt: no vertex checked against drapePoint');
const suit = suitOf();
const out = {
  formatVersion: 1,
  what: 'The web figure (src/avatar.js avatarModelGeometry) in pieces on the models/avatar-rigged.glb skeleton, for Unreal (#2291). Written by tools/unreal-engine/avatar-parts.mjs.',
  axes: AXES, ranges: RANGE, shown: Object.fromEntries(Object.entries(SHOWN).map(([k, n]) => [k, Array.from({ length: n }, (_, i) => i)])),
  regions: REGIONS, heightRule: { base: C.AVATAR_HEIGHT.base, pivot: C.AVATAR_HEIGHT.pivot, top: C.AVATAR_HEIGHT.top, adult: C.AVATAR_HEIGHT.adult, headPow: C.AVATAR_HEIGHT.headPow, seededTall: C.AVATAR_SEEDED_TALL },
  // The lips: the skin mixed toward FACE.lipTint and darkened (src/avatar.js avatarModelGeometry), then a chosen lipstick (src/avatarmakeup.js lipColour).
  lips: { tint: hex(C.AVATAR_FACE.lipTint), skinMix: 0.35, dark: 0.92, lipstick: C.AVATAR_MAKEUP.lips.colours.map(hex), lipstickMix: C.AVATAR_MAKEUP.lips.mix },
  brows: C.HAIR.map(hex),
  core: pieces.find((p) => p.any.length === 1 && !Object.keys(p.any[0]).length)?.name,
  looksChecked: variants.size, partsFound: partsSeen.size,
  portrait: { name: portrait.name, slots: portrait.slots, vertices: head.vertices, morphs: head.morphs,
    sha256: crypto.createHash('sha256').update(head.buf).digest('hex'), codes: portrait.codes, skin: portrait.cases() },
  shape: shapeTable,
  skin: skinTable,
  look: lookTable,
  hair: { ...HAIR.look, textureSha256: crypto.createHash('sha256').update(HAIR.strandPixels()).digest('hex'), whiskers: WHISKERS.look }, // (the pixels: deflate differs between Node builds)
  pieces: glbs.map((p) => ({ name: p.name, any: p.any, parts: p.parts.length, ...(p.hair ? { hair: p.hair, triangles: p.triangles } : {}), vertices: p.vertices, morphs: p.morphs, sha256: crypto.createHash('sha256').update(p.buf).digest('hex') })),
  suit,
  samples,
  // #2348: more body builds, hair lengths and ages with the web's answers (tests/test_avatar_looks.py)
  // (and the face and head sliders, #2348: each end of every slider, and several at once)
  shapeCases: ['310231011177k0h8q100', '012340100d0h0', '012340100k8q50', '310231011177k3h6', '410231011177d2h1q70',
    '012340100e8o0n8b8r0', '310231011177e0o8w8l0j8', '012341100177t8y0a8w0l8j0', '410231011177n0b0r8t0y8a0e8o8',
    // (and the nose's forms and the gender's face form, #2348)
    '012340100n14', '012341100177n28', '410231011177n30b8', '310231011177n24',
    // (and the hair under a hat, #2348: a cap, a knitted hat with long hair, a brimmed hat with short hair)
    '210231011177q1', '310231011177q3h8', '410231011177q4h0'].map((code) => {
    const lk = C.decodeAvatarLook(code, 'avatar-parts');
    return { code, ...shapeOf(lk, Number.isInteger(lk.bodyBuild) || /d[0-9]/.test(code.slice(9))) };
  }),
  // #2348: the skin's details with the web's answers for M_LundenLook's SkinVar / SkinMake (tests/test_avatar_looks.py)
  skinCases: [['310231011177', { freckles: 3, marks: 1, skinSeed: 4 }], ['012340100', { freckles: 1, blotch: 1, skinSeed: 6, eyeMakeup: 3, blush: 2 }],
    ['410231011177', { skin: C.SKIN_TONES[9].c, marks: 1, eyeMakeup: 2, blush: 1, age: 8 }], ['012340100', { eyeMakeup: 1 }], ['310231011177', {}]].map(([base, set]) => {
    const lk = Object.assign(C.decodeAvatarLook(base, 'avatar-parts'), set), code = C.encodeAvatarLook(lk), back = C.decodeAvatarLook(code, 'avatar-parts');
    const v = C.skinVarOf(back), m = C.makeupOf(back);
    return { code, skinVar: [v.skinSeed, C.skinToneIndex(back), v.freckles, v.marks], skinMake: [v.blotch, m.eye, m.blush] };
  }),
  // #2348: the top's pattern and the metal with the web's answers for M_LundenLook's ClothMetal (tests/test_avatar_looks.py)
  clothCases: [['310231011177', { pattern: 1, ring: 3, metal: 1 }], ['012340100', { pattern: 2, watch: 2, metal: 2 }], ['410231011177', { pattern: 3, cut: 2, bracelet: 4, metal: 3 }],
    ['012340100', { pattern: 4, ring: 7 }], ['310231011177', { pattern: 2, outer: 1, outerMode: 1 }]].map(([base, set]) => {
    const lk = Object.assign(C.decodeAvatarLook(base, 'avatar-parts'), set), code = C.encodeAvatarLook(lk), back = C.decodeAvatarLook(code, 'avatar-parts');
    return { code, pattern: C.patternOf(back), metal: Number.isInteger(back.metal) && back.metal >= 0 && back.metal < 4 ? back.metal : 0 };
  }),
};
if (failures.length) { console.error(`avatar-parts: ${failures.length} failures:\n  ` + failures.slice(0, 20).join('\n  ')); process.exit(1); }
const text = JSON.stringify(out, null, 1).replace(/\n {2,}([\]}0-9"-])/g, (m, c) => (/[\]}]/.test(c) ? c : ' ' + c)) + '\n';
if (check) {
  const old = fs.existsSync(OUT_JSON) ? fs.readFileSync(OUT_JSON, 'utf8').replace(/\r\n/g, '\n') : '';
  if (old !== text) { console.error('avatar-parts: tools/unreal-engine/avatar-parts.json is stale; run node tools/unreal-engine/avatar-parts.mjs'); process.exit(1); }
  console.log(`avatar-parts: avatar-parts.json matches the web (${pieces.length} pieces from ${partsSeen.size} parts, ${variants.size} looks)`);
} else {
  fs.writeFileSync(OUT_JSON, text);
  console.log(`avatar-parts: wrote ${path.relative(ROOT, OUT_JSON)} (${pieces.length} pieces from ${partsSeen.size} parts; rules checked on ${variants.size} looks)`);
}
if (outDir) {
  fs.mkdirSync(outDir, { recursive: true });
  fs.writeFileSync(path.join(outDir, portrait.name + '.glb'), head.buf);
  for (const p of glbs) fs.writeFileSync(path.join(outDir, p.name + '.glb'), p.buf);
  fs.writeFileSync(path.join(outDir, HAIR.TEXTURE + '.png'), strands);
  console.log(`avatar-parts: ${glbs.length} pieces and one portrait in ${outDir} (${glbs.reduce((t, p) => t + p.buf.length, head.buf.length) >> 10} KiB)`);
}
