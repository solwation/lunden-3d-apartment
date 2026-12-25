// #3321 (evaluation only, nothing here is used by the app): a trial figure from MakeHuman's CC0 base mesh, targets, rig joints and
// skin weights (makehumancommunity/makehuman a8bc2d54, LICENSE.md section C; no AGPL code), re-bound to the web figure's 15-bone
// skeleton (src/olof.js) so today's IK and poses drive it. Data is read from /mh/ (served from a local cache, not committed).
import * as T from 'three';
import { NAMES, attachSkeleton, bindAt } from '../src/olof.js';
import * as A from '../src/avatar.js';
import { AVATAR_FACE as FACE } from '../src/config.js';

const get = async (f) => { const r = await fetch('/mh/' + f); if (!r.ok) throw new Error(f + ' ' + r.status); return r.text(); };
let data = null;
export async function loadData() {
  if (data) return data;
  const obj = await get('base.obj'), pos = [], faces = {};
  let group = null;
  for (const line of obj.split('\n')) {
    if (line.startsWith('v ')) pos.push(...line.slice(2).trim().split(/\s+/).map(Number));
    else if (line.startsWith('g ')) group = line.slice(2).trim();
    else if (line.startsWith('f ')) (faces[group] ??= []).push(line.slice(2).trim().split(/\s+/).map((s) => parseInt(s, 10) - 1));
  }
  const skel = JSON.parse(await get('default.mhskel')), weights = JSON.parse(await get('default_weights.mhw')).weights;
  return (data = { pos: Float32Array.from(pos), faces, skel, weights, targets: new Map() });
}
async function target(name) {
  let t = data.targets.get(name);
  if (!t) {
    t = (await get(name + '.target')).split('\n').filter((l) => l && l[0] !== '#').map((l) => l.trim().split(/\s+/).map(Number));
    data.targets.set(name, t);
  }
  return t;
}
/** A profile { male 0…1, old 0…1 (25 → 90 years), muscle 0…1, weight 0…1 (0.5 = average) } as target weights. */
export function mix({ male, old = 0, muscle = 0.5, weight = 0.5 }) {
  const out = [], three = (v) => [['min', Math.max(0, 1 - 2 * v)], ['average', 1 - Math.abs(2 * v - 1)], ['max', Math.max(0, 2 * v - 1)]];
  for (const [g, wg] of [['female', 1 - male], ['male', male]]) for (const [a, wa] of [['young', 1 - old], ['old', old]]) {
    if (!(wg * wa)) continue;
    out.push([`caucasian-${g}-${a}`, wg * wa]);
    for (const [m, wm] of three(muscle)) for (const [w, ww] of three(weight)) if (wg * wa * wm * ww > 1e-4) out.push([`universal-${g}-${a}-${m}muscle-${w}weight`, wg * wa * wm * ww]);
  }
  return out;
}

const BONE_OF = (n) => {
  const s = n.endsWith('.L') ? 'L' : 'R';
  if (/^(upperarm)/.test(n)) return 'shoulder' + s;
  if (/^lowerarm/.test(n)) return 'elbow' + s;
  if (/^(wrist|metacarpal|finger)/.test(n)) return 'hand' + s;
  if (/^upperleg/.test(n)) return 'thigh' + s;
  if (/^lowerleg/.test(n)) return 'knee' + s;
  if (/^(foot|toe)/.test(n)) return 'foot' + s;
  if (/^(root|pelvis)/.test(n)) return 'hips';
  if (/^(spine|clavicle|shoulder|breast|neck01)/.test(n)) return 'torso';
  return 'head'; // neck02/03, head, jaw, face
};

/** The trial figure in the web's bind pose: { geometry, height (MH metres before fitting), ms }. */
export async function build(profile, look, opts = {}) {
  await loadData();
  const t0 = performance.now();
  const p = Float32Array.from(data.pos);
  for (const [name, w] of mix(profile)) for (const [i, x, y, z] of await target(name)) { p[i * 3] += x * w; p[i * 3 + 1] += y * w; p[i * 3 + 2] += z * w; }
  for (let i = 0; i < p.length; i++) p[i] *= 0.1; // decimetres → m
  const V = (i) => new T.Vector3(p[i * 3], p[i * 3 + 1], p[i * 3 + 2]);
  const joint = (bone, end = 'head') => { const ids = data.skel.joints[data.skel.bones[bone][end]], c = new T.Vector3(); for (const i of ids) c.add(V(i)); return c.divideScalar(ids.length); };
  const n = p.length / 3, w = Array.from({ length: n }, () => ({}));
  const lipW = new Float32Array(n);
  for (const [bone, list] of Object.entries(data.weights)) {
    const to = BONE_OF(bone), arm = /^shoulder01/.test(bone) ? 'shoulder' + bone.slice(-1) : null;
    for (const [i, x] of list) { if (arm) { w[i][arm] = (w[i][arm] ?? 0) + x / 2; w[i][to] = (w[i][to] ?? 0) + x / 2; } else w[i][to] = (w[i][to] ?? 0) + x; if (/^oris/.test(bone)) lipW[i] += x; }
  }
  // the body's own extent
  const body = data.faces.body, used = new Set(body.flat());
  let top = -1e9, floor = 1e9; for (const i of used) { top = Math.max(top, p[i * 3 + 1]); floor = Math.min(floor, p[i * 3 + 1]); }
  const k = 1.75 / (top - floor);
  // segment transforms: MH joints A→B onto the web bind joints A'→B' (rotate the direction, stretch along it, k across it)
  const seg = (A0, B0, A1, B1) => {
    const d0 = B0.clone().sub(A0), d1 = B1.clone().sub(A1), len = d1.length() / d0.length();
    const q = new T.Quaternion().setFromUnitVectors(d0.clone().normalize(), d1.clone().normalize()), u = d1.clone().normalize();
    return (v) => { const r = v.clone().sub(A0).applyQuaternion(q), along = r.dot(u); return r.addScaledVector(u, -along).multiplyScalar(k).addScaledVector(u, along * len).add(A1); };
  };
  const M = {}, ARM = {};
  const hipY = joint('upperleg01.L').y, neck = joint('neck01'), hipX = joint('upperleg01.L').x, sh = joint('upperarm01.L'), shX = sh.x;
  const torsoY = (1.45 - 0.9) / (sh.y - hipY), NECK_Y = 1.45 + (neck.y - sh.y) * k; // the MH shoulder joint lands on the web's
  // the body keeps its own shoulder and hip width: the skeleton's joints move to it (poseOlof's `spread`, as the build does, #2141)
  const spread = { shoulder: shX * k / 0.2, hip: hipX * k / 0.085 };
  M.hips = M.torso = (v) => new T.Vector3(v.x * k, v.y < sh.y ? 0.9 + (v.y - hipY) * torsoY : 1.45 + (v.y - sh.y) * k, (v.z - joint('spine05').z) * k);
  const zc = (neck.z - joint('spine05').z) * k, kh = (1.75 - NECK_Y) / (top - neck.y);
  M.head = (v) => new T.Vector3((v.x - neck.x) * kh, NECK_Y + (v.y - neck.y) * kh, (v.z - neck.z) * kh + zc);
  for (const [s, sx] of [['L', 1], ['R', -1]]) {
    const S = joint('upperarm01.' + s), E = joint('lowerarm01.' + s), W = joint('wrist.' + s), H = joint('upperleg01.' + s), K = joint('lowerleg01.' + s), F = joint('foot.' + s);
    const b = (name) => { const at = bindAt(name); at.x *= /^(shoulder|elbow)/.test(name) ? spread.shoulder : spread.hip; return at; };
    const upper = seg(S, E, b('shoulder' + s), b('elbow' + s)), turn = new T.Quaternion().setFromUnitVectors(E.clone().sub(S).normalize(), new T.Vector3(0, -1, 0));
    M['shoulder' + s] = upper; ARM['shoulder' + s] = { S, turn, at: b('shoulder' + s) };
    const wrist = b('elbow' + s).add(new T.Vector3(0, -0.25, 0));
    M['elbow' + s] = seg(E, W, b('elbow' + s), wrist);
    const q = new T.Quaternion().setFromUnitVectors(W.clone().sub(E).normalize(), new T.Vector3(0, -1, 0));
    M['hand' + s] = (v) => v.clone().sub(W).applyQuaternion(q).multiplyScalar(k).add(wrist);
    M['thigh' + s] = seg(H, K, b('thigh' + s), b('knee' + s));
    M['knee' + s] = seg(K, F, b('knee' + s), b('foot' + s));
    M['foot' + s] = (v) => new T.Vector3(sx * 0.085 * spread.hip + (v.x - F.x) * k, Math.max(0, (v.y - floor) * k * (0.05 / ((F.y - floor) * k))), (v.z - F.z) * k);
  }
  const out = new Float32Array(n * 3), si = new Uint16Array(n * 4), sw = new Float32Array(n * 4), dom = new Array(n);
  for (let i = 0; i < n; i++) {
    let list = Object.entries(w[i]).sort((a, b) => b[1] - a[1]).slice(0, 4);
    if (!list.length) list = [['head', 1]]; // eyeballs
    const sum = list.reduce((s, x) => s + x[1], 0), v = V(i), r = new T.Vector3();
    list.forEach(([bone, x], j) => { r.addScaledVector(M[bone](v), x / sum); si[i * 4 + j] = NAMES.indexOf(bone); sw[i * 4 + j] = x / sum; });
    // round the shoulder: a vertex shared between torso and upper arm turns part of the way (a blend of positions would pinch it)
    const arm = list.find(([b]) => ARM[b]);
    if (arm && list.every(([b]) => ARM[b] || b === 'torso')) {
      const { S, turn, at } = ARM[arm[0]], t = arm[1] / sum, part = new T.Quaternion().slerp(turn, t);
      r.copy(v).sub(S).applyQuaternion(part).multiplyScalar(k).add(M.torso(S).lerp(at, t));
    }
    // the A-pose's raised shoulders let down (the trial's crude re-pose has no collar bone)
    const slope = T.MathUtils.clamp((Math.abs(r.x) - 0.05) / 0.13, 0, 1) * T.MathUtils.clamp((r.y - 1.34) / 0.1, 0, 1);
    r.y -= 0.05 * slope; r.x *= 1 - 0.07 * slope;
    out.set([r.x, r.y, r.z], i * 3); dom[i] = list[0][0];
  }
  // ---- faces → triangles with a region each (today's palette: skin, top, trousers, shoes), split where regions meet
  const tri = [];
  for (const g of ['body', 'helper-l-eye', 'helper-r-eye']) for (const f of data.faces[g]) for (let j = 2; j < f.length; j++) tri.push([g === 'body' ? '' : 'eye', f[0], f[j - 1], f[j]]);
  const full = new T.BufferGeometry(); full.setAttribute('position', new T.BufferAttribute(out, 3)); full.setIndex(tri.flatMap((t) => t.slice(1))); full.computeVertexNormals();
  const nor = full.attributes.normal.array;
  // trousers / top drape a little off the skin (no garment meshes in MakeHuman's core)
  const ankle = 0.09, waist = 1.02, neckline = NECK_Y - 0.01, sleeveEnd = bindAt('elbowL').y + (look.sleeves ? -0.22 : 0.1);
  const regionOf = (ids) => {
    const c = [0, 1, 2].map((a) => ids.reduce((s, i) => s + out[i * 3 + a], 0) / 3), b = dom[ids[0]];
    if (/^foot/.test(b) || c[1] < ankle) return 'shoes'; // (inside today's shoes)
    if (/^(thigh|knee)/.test(b)) return 'pants';
    if (/^hand/.test(b)) return 'skin';
    if (/^(shoulder|elbow)/.test(b)) return c[1] > sleeveEnd ? 'top' : 'skin';
    if (b === 'head') return 'skin';
    if (c[1] > neckline && Math.hypot(c[0], c[2]) < 0.14) return 'skin'; // the neck opening
    return c[1] > waist ? 'top' : 'pants';
  };
  // the covered torso relaxed (a garment does not follow the chest's every form), then the hems pulled straight
  const near = Array.from({ length: n }, () => new Set());
  for (const [kind, ...f] of tri) if (!kind) for (let a = 0; a < 3; a++) { near[f[a]].add(f[(a + 1) % 3]); near[f[(a + 1) % 3]].add(f[a]); }
  const covered = []; for (let i = 0; i < n; i++) if (near[i].size && dom[i] === 'torso' && out[i * 3 + 1] > waist && out[i * 3 + 1] < 1.43) covered.push(i);
  for (let pass = 0; pass < 12; pass++) {
    const next = covered.map((i) => [0, 1, 2].map((a) => [...near[i]].reduce((s, j) => s + out[j * 3 + a], 0) / near[i].size));
    covered.forEach((i, at) => out.set(next[at], i * 3));
  }
  full.computeVertexNormals();
  const regions = tri.map(([kind, ...ids]) => kind || regionOf(ids)), of = Array.from({ length: n }, () => new Set());
  tri.forEach(([, ...ids], t) => ids.forEach((i) => of[i].add(regions[t])));
  for (let i = 0; i < n; i++) {
    const r = of[i]; if (r.size < 2 || !r.has('top')) continue;
    if (r.has('pants')) out[i * 3 + 1] = waist;
    else if (r.has('skin') && Math.abs(out[i * 3 + 1] - neckline) < 0.035) out[i * 3 + 1] = neckline;
    else if (r.has('skin') && Math.abs(out[i * 3 + 1] - sleeveEnd) < 0.035) out[i * 3 + 1] = sleeveEnd;
  }
  const col = (hex) => new T.Color(hex), iris = col(0x3d5a70), PAL = { skin: col(look.skin), top: col(look.top), pants: col(look.pants), shoes: col(look.shoes), lips: col(look.skin).lerp(col(0x8a3b3b), 0.4) };
  const eyeC = [data.faces['helper-l-eye'], data.faces['helper-r-eye']].map((f) => { const b = new T.Box3(); for (const i of f.flat()) b.expandByPoint(new T.Vector3(out[i * 3], out[i * 3 + 1], out[i * 3 + 2])); return b; });
  const key = new Map(), P = [], N = [], C = [], I = [], J = [], Wt = [];
  for (const [t, [kind, ...ids]] of tri.entries()) {
    let region = regions[t];
    if (region === 'skin' && ids.reduce((s, i) => s + lipW[i], 0) / 3 > 0.72) region = 'lips';
    for (const i of ids) {
      const id = i + ':' + region;
      let at = key.get(id);
      if (at === undefined) {
        at = P.length / 3; key.set(id, at);
        const off = region === 'top' ? 0.009 : region === 'pants' ? 0.007 : region === 'shoes' ? 0.006 : 0;
        for (let a = 0; a < 3; a++) { P.push(out[i * 3 + a] + nor[i * 3 + a] * off); N.push(nor[i * 3 + a]); }
        let c = PAL[region];
        if (kind) { const e = eyeC[out[i * 3] > 0 ? 0 : 1], m = e.getCenter(new T.Vector3()); c = Math.hypot(out[i * 3] - m.x, out[i * 3 + 1] - m.y) < 0.0062 && out[i * 3 + 2] > m.z ? iris : col(0xd9d5cf); }
        C.push(c.r, c.g, c.b);
        for (let j = 0; j < 4; j++) { J.push(si[i * 4 + j]); Wt.push(sw[i * 4 + j]); }
      }
      I.push(at);
    }
  }
  const geometry = new T.BufferGeometry();
  geometry.setAttribute('position', new T.Float32BufferAttribute(P, 3)); geometry.setAttribute('normal', new T.Float32BufferAttribute(N, 3));
  geometry.setAttribute('color', new T.Float32BufferAttribute(C, 3)); geometry.setAttribute('skinIndex', new T.Uint16BufferAttribute(J, 4));
  geometry.setAttribute('skinWeight', new T.Float32BufferAttribute(Wt, 4)); geometry.setIndex(I);
  const skull = headBox([...used].filter((i) => dom[i] === 'head').map((i) => [out[i * 3], out[i * 3 + 1], out[i * 3 + 2]]));
  const skinTris = data.faces.body.reduce((s, f) => s + f.length - 2, 0);
  return { geometry, spread, skull, eyeY: eyeC[0].getCenter(new T.Vector3()).y, mhHeight: top - floor, ms: performance.now() - t0, bodyTris: skinTris, eyeTris: tri.length - skinTris };
}

/** The skull's extent: its top, and half width / back / front in the temple band under it. */
function headBox(points) {
  const top = Math.max(...points.map((q) => q[1])), band = points.filter((q) => q[1] < top - 0.04 && q[1] > top - 0.1);
  return { top, w: Math.max(...band.map((q) => Math.abs(q[0]))), back: Math.min(...band.map((q) => q[2])), front: Math.max(...band.map((q) => q[2])) };
}

/** Today's hair, brows and shoes (the reuse test): the recipe's own triangles for this look, without flyaways, moved onto the new head. */
export function todaysHair(look, trial) {
  const g = A.avatarModelGeometry(look), at = g.attributes, P = at.position.array;
  const pick = (region, keep) => { const out = []; for (let v = 0; v < at.position.count; v += 3) if (at.region.getX(v) === region && !(at.faceAnchor.getZ(v) > 0.5) && keep(v)) out.push(v, v + 1, v + 2); return out; };
  const ids = [...pick(3, () => true), ...pick(9, (v) => at.facePart.getX(v) === 6), ...pick(5, () => true), ...pick(10, () => true)]; // hair, brows, shoes
  const face = new T.BufferGeometry(), all = trial.geometry.index.array, yy = trial.geometry.attributes.position; face.setAttribute('position', yy);
  face.setIndex(Array.from(all).filter((_, i) => yy.getY(all[i - i % 3]) > 1.55)); // (the brows' rays need only the face)
  const mesh = new T.Mesh(face, new T.MeshBasicMaterial({ side: T.DoubleSide })), ray = new T.Raycaster();
  const pos = [], nor = [], col = [], si = [], sw = [], head = NAMES.indexOf('head');
  const own = []; for (let v = 0; v < at.position.count; v++) if (at.rifleSkull.getX(v)) own.push([P[v * 3], P[v * 3 + 1], P[v * 3 + 2]]);
  const a = headBox(own), b = trial.skull, wx = b.w / a.w, dz = (b.front - b.back) / (a.front - a.back);
  for (const v of ids) {
    let [x, y, z] = [P[v * 3], P[v * 3 + 1], P[v * 3 + 2]];
    if (at.region.getX(v) === 3) { x *= wx * 1.05; y += b.top - a.top + 0.006; z = (b.back + b.front) / 2 + (z - (a.back + a.front) / 2) * dz * 1.05; }
    else if (at.region.getX(v) === 9) { x *= wx; y += trial.eyeY - FACE.eye.at[1] - bindAt('head').y; }
    else x += Math.sign(x) * 0.085 * (trial.spread.hip - 1);
    if (at.region.getX(v) === 9) { ray.set(new T.Vector3(x, y, 0.6), new T.Vector3(0, 0, -1)); const h = ray.intersectObject(mesh, false)[0]; if (h) z = h.point.z + 0.0015; }
    pos.push(x, y, z); nor.push(at.normal.getX(v), at.normal.getY(v), at.normal.getZ(v)); col.push(at.color.getX(v), at.color.getY(v), at.color.getZ(v));
    if (at.region.getX(v) === 3 || at.region.getX(v) === 9) { si.push(head, 0, 0, 0); sw.push(1, 0, 0, 0); }
    else for (let j = 0; j < 4; j++) { si.push(at.skinIndex.getComponent(v, j)); sw.push(at.skinWeight.getComponent(v, j)); }
  }
  const out = new T.BufferGeometry();
  out.setAttribute('position', new T.Float32BufferAttribute(pos, 3)); out.setAttribute('normal', new T.Float32BufferAttribute(nor, 3)); out.setAttribute('color', new T.Float32BufferAttribute(col, 3));
  out.setAttribute('skinIndex', new T.Uint16BufferAttribute(si, 4)); out.setAttribute('skinWeight', new T.Float32BufferAttribute(sw, 4));
  return out;
}

/** The shoulder and hip joints at this body's width. */
export function widen(bones, spread) { for (const [s, x] of [['L', 1], ['R', -1]]) { bones['shoulder' + s].position.x = x * 0.2 * spread.shoulder; bones['thigh' + s].position.x = x * 0.085 * spread.hip; } }

/** A skinned trial figure on its own copy of the web skeleton: { object, bones, mesh, tris }. */
export function figure(geometry, hair, spread) {
  const object = new T.Group(), material = new T.MeshStandardMaterial({ vertexColors: true, roughness: 0.82 });
  const mesh = new T.SkinnedMesh(geometry, material), bones = attachSkeleton(mesh);
  widen(bones, spread); mesh.updateMatrixWorld(true); mesh.skeleton.calculateInverses();
  mesh.frustumCulled = false; object.add(mesh);
  if (hair) { const h = new T.SkinnedMesh(hair, new T.MeshStandardMaterial({ vertexColors: true, roughness: 0.7, side: T.DoubleSide })); h.frustumCulled = false; mesh.add(h); h.bind(mesh.skeleton, mesh.bindMatrix); }
  return { object, bones, mesh, spread, hairTris: hair ? hair.attributes.position.count / 3 : 0 };
}
