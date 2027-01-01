import * as THREE from 'three';
import { CAT_MODEL as M, CAT_WALK } from './config.js';

// #3552: every cat in the game is Realism Foundry 3D's cat (src/foundry-cat.js, loaded when the first one is needed). The behaviours in
// cat.js and outdoorcats.js say what a cat does as a few numbers (how far up it stands, where the head turns, whether it licks a paw);
// this file turns them into the model's own movements, makes the model a few milliseconds at a time and keeps the ones just used.
// The model stands life-size on y = 0 and faces +z. `figurePose` is pure (tools/catfiguretest.mjs).

/** Lunden's breeds and coats → the model's. The coat's own name wins over the breed's. */
const BREED = { huskatt: 'shorthair', siames: 'siamese', 'brittiskt korthår': 'british', 'maine coon': 'maine-coon', 'norsk skogkatt': 'norwegian', perser: 'persian', sphynx: 'sphynx', Miele: 'shorthair' };
const COAT = { svartvit: ['tuxedo', 'green'], rödrandig: ['red-tabby', 'amber'], grå: ['grey-and-white', 'yellow'], svart: ['black', 'yellow'], vit: ['white', 'blue'], siames: ['sealpoint', 'blue'],
  'röd och vit': ['red-tabby-and-white', 'yellow'], blå: ['blue', 'copper'], brunrandig: ['brown-tabby-and-white', 'yellow'], gräddvit: ['cream', 'copper'], naken: ['bare', 'blue'], Miele: ['brown-tabby-and-white', 'amber'] };
export function modelOptions(breed, coat, kitten = false, detail = 'light', meshes = 'merged') {
  const [fur, eyes] = COAT[coat.name] ?? ['usual', 'usual'];
  return { breed: BREED[breed.name] ?? 'shorthair', age: kitten ? 'kitten' : 'adult', coat: fur, eyes, detail, meshes };
}

const clamp = (x, a, b) => Math.min(b, Math.max(a, x)), smooth = (t) => t * t * (3 - 2 * t);

/** What a cat (CatSpawner or an outdoor puppet) is doing → the model's numbers. `asleep` 0 … 1: how far it has curled up. */
export function figurePose(cat, { asleep = 0, run = 0 } = {}) {
  const a = cat.act, h = cat.head.rotation, k = smooth(clamp(cat.stand, 0, 1)), bow = cat.bow?.k ?? 0, held = cat.held ? 1 : 0;
  const flat = cat.mood === 'cross' ? M.flatEars : 0, curl = clamp(2 * asleep - 1, 0, 1), down = clamp(2 * asleep, 0, 1);
  return {
    hips: held ? 0 : k * (1 - down), chest: (1 - .85 * bow) * (1 - down), look: 1, turn: h.y / .9, nod: h.x, tilt: h.z / .4,
    eyes: cat.shut ? 0 : 1, jaw: a.jaw, run, strides: 1 + cat.gaitPhase / (2 * Math.PI), halt: 1 - cat.gaitAmp,
    crouch: cat.crouch * (1 - down), eat: a.eat, swat: a.swat, pounce: a.pounce, groom: a.groom, lick: a.lick, climb: a.climb, held, curl,
    wrap: cat.tailWrap * (1 - k), tail: clamp(smooth(clamp(cat.tailU, 0, 1)) + cat.tailLift + .7 * bow - .2 * cat.crouch, -1, 1), wag: (cat.tailGroup.rotation.y + cat.tailBend) * (1 - curl),
    earLeft: cat.earCur[1] + flat, earRight: -cat.earCur[0] + flat, breath: M.breath[0] * (.5 + .5 * Math.sin(cat.lifeT * M.breath[1])),
  };
}
// Phases, and what the behaviours have already eased themselves.
const DIRECT = new Set(['strides', 'halt', 'hips', 'chest', 'curl', 'crouch', 'wrap', 'tail', 'breath', 'look', 'climb']);
const QUICK = new Set(['eyes', 'swat', 'pounce', 'jaw', 'lick']);

// --- making the models -----------------------------------------------------------------------------------------------------------------
let library;
const loadLibrary = () => (library ??= import('./foundry-cat.js'));
const jobs = [], spare = new Map(); // `spare`: models nobody shows just now, newest last
let working = false, phone = false;
/** Called with each new model once it hangs in the scene (main.js: compiled before it is drawn). */
export const figureHooks = { onBuilt: null };
export function setPhone(on) { phone = !!on; }

const turn = () => new Promise((done) => (typeof requestAnimationFrame === 'function' && !document.hidden ? requestAnimationFrame(() => done()) : setTimeout(done, 0)));
async function work() {
  working = true;
  for (let job; (job = jobs.shift());) {
    if (job.dropped) continue;
    try {
      const { catSteps } = await loadLibrary();
      let until = 0;
      const steps = catSteps(job.options, () => !job.whole && performance.now() > until);
      for (;;) {
        until = performance.now() + M.buildMs[phone ? 1 : 0];
        const { done, value } = steps.next();
        if (done) { job.resolve(prepare(value, job.options)); break; }
        await turn();
      }
    } catch (error) { job.reject(error); }
  }
  working = false;
}
/** A model with these options: one kept from before, or a new one. `first`: before the others that wait; `whole`: without a break. */
function make(options, { first = false, whole = false } = {}) {
  const key = JSON.stringify(options), kept = spare.get(key)?.pop();
  if (kept) { if (!spare.get(key).length) spare.delete(key); return { promise: Promise.resolve(kept), model: kept, drop() {} }; }
  const job = { options, whole };
  job.promise = new Promise((resolve, reject) => Object.assign(job, { resolve, reject }));
  job.drop = () => { job.dropped = true; };
  if (first) jobs.unshift(job); else jobs.push(job);
  if (!working) work();
  return job;
}
function keep(model) {
  model.root.removeFromParent();
  const list = spare.get(model.key) ?? [];
  spare.delete(model.key); list.push(model); spare.set(model.key, list);
  for (let n = [...spare.values()].reduce((s, l) => s + l.length, 0); n > M.spare; n--) {
    const [key, old] = spare.entries().next().value;
    discard(old.shift()); if (!old.length) spare.delete(key);
  }
}
function discard(model) {
  model.root.traverse((o) => {
    o.geometry?.dispose(); o.skeleton?.dispose();
    if (o.material) { for (const v of Object.values(o.material)) if (v?.isTexture && !v.userData.shared) v.dispose(); o.material.dispose(); }
  });
}

/** Where the hand strokes and the tail begins, measured on the skin once, in the frame of the bone it follows. */
function measure({ root, joints }) {
  const coat = root.getObjectByName('Coat'), { position, skinIndex, skinWeight } = coat.geometry.attributes, { bones, boneInverses } = coat.skeleton, v = new THREE.Vector3();
  const best = { Head: null, Chest: null, Hips: null }, tail = boneInverses[bones.indexOf(joints.Tail1)], tailY = -tail.elements[13];
  for (let i = 0; i < position.count; i++) {
    if (Math.abs(position.getX(i)) > .012) continue;
    let j = 0; for (let k = 1; k < 4; k++) if (skinWeight.getComponent(i, k) > skinWeight.getComponent(i, j)) j = k;
    const b = skinIndex.getComponent(i, j), name = bones[b].name;
    if (!(name in best)) continue;
    v.fromBufferAttribute(position, i);
    const score = name === 'Hips' ? (v.y < tailY - .012 ? -v.z : -Infinity) : v.y;
    if (Number.isFinite(score) && (!best[name] || score > best[name].score)) best[name] = { score, at: v.clone().applyMatrix4(boneInverses[b]) };
  }
  return { crown: best.Head?.at ?? new THREE.Vector3(0, .06, .03), back: best.Chest?.at ?? new THREE.Vector3(0, .05, 0), rump: best.Hips?.at ?? new THREE.Vector3(0, -.02, -.08) };
}
function prepare(made, options) {
  const model = { ...made, key: JSON.stringify(options), detail: options.detail, meshes: [] };
  made.root.updateMatrixWorld(true);
  Object.assign(model, measure(made));
  made.root.traverse((o) => { if (o.isMesh) { model.meshes.push(o); o.material.transparent = true; } }); // (a cat fades in and out; one program for both)
  return model;
}

const a = new THREE.Vector3(), b = new THREE.Vector3(), c = new THREE.Vector3(), ball = new THREE.Sphere(), hit = new THREE.Vector3();

/** One cat's body under `parent`. `target`: what E offers on it (main.js reads it off the mesh the ray hit). `want(detail)` makes it ready, `show(detail)` picks what is drawn: that one, or else the best there is. */
export class CatFigure {
  constructor(parent, { shadow = false, raycast = false, keepDetail = false, meshes = 'merged' } = {}) {
    Object.assign(this, { parent, shadow, raycast, target: null, keepDetail, meshes, models: {}, waiting: {}, pose: null, asleep: 0, run: 0, level: null, opacity: 1, fresh: 0 });
  }
  /** Become this cat. The models of the one before are kept for whoever needs them next. */
  become(breed, coat, kitten = false) {
    this.release();
    Object.assign(this, { breed, coat, kitten, pose: null, asleep: 0, run: 0 });
  }
  want(detail, how) {
    if (this.models[detail]) return Promise.resolve(this);
    if (this.waiting[detail]) return this.waiting[detail].promise.then(() => this);
    const job = this.waiting[detail] = make(modelOptions(this.breed, this.coat, this.kitten, detail, this.meshes), how);
    const take = (model) => {
      if (this.waiting[detail] !== job) { keep(model); return this; } // another cat by now
      delete this.waiting[detail];
      this.models[detail] = model;
      this.fresh = this.current ? 1 : 0;
      for (const m of model.meshes) {
        m.castShadow = this.shadow && detail !== 'distant'; m.receiveShadow = true;
        m.raycast = this.raycast ? (ray, hits) => this.cast(ray, hits, m) : () => {};
        m.userData.noDetail = this.keepDetail; m.userData.door = this.target; // (a model goes from cat to cat)
      }
      model.root.visible = false;
      this.parent.add(model.root);
      this.parent.updateWorldMatrix(true, true);
      figureHooks.onBuilt?.(model.root);
      if (this.pose) this.apply(model);
      this.show(this.level ?? detail);
      this.onReady?.(model);
      return this;
    };
    if (job.model) { take(job.model); return Promise.resolve(this); }
    job.promise = job.promise.then(take, (error) => { delete this.waiting[detail]; console.warn('cat model failed', error); return this; });
    return job.promise;
  }
  /** Let go of one level of detail, or of the whole body. */
  release(detail) {
    for (const d of detail ? [detail] : [...Object.keys(this.models), ...Object.keys(this.waiting)]) {
      if (this.waiting[d]) { const job = this.waiting[d]; delete this.waiting[d]; job.drop?.(); }
      if (this.models[d]) { keep(this.models[d]); delete this.models[d]; }
    }
    if (this.level) this.show(this.level);
  }
  show(detail) {
    this.level = detail;
    const order = [detail, 'light', 'full', 'distant'], best = order.find((d) => this.models[d]);
    for (const [d, m] of Object.entries(this.models)) m.root.visible = d === best;
    this.current = this.models[best] ?? null;
    if (this.current) this.fade();
  }
  setOpacity(value) { this.opacity = value; this.fade(); }
  fade() { const o = this.opacity * smooth(clamp(this.fresh, 0, 1)); for (const m of this.current?.meshes ?? []) { m.material.opacity = o; m.visible = o > .004; } }
  /** Metres in one stride, at a walk or a run. */
  stride(size = 1) { return this.current?.stride(this.run) ?? CAT_WALK.stride * size; }
  /** Move the body to what `cat` does now. `dt` 0 takes the pose at once. */
  update(cat, dt) {
    const toSleep = cat.asleep ? 1 : 0, step = dt / (toSleep ? M.curl[0] : M.curl[1]);
    this.asleep = dt > 0 ? this.asleep + clamp(toSleep - this.asleep, -step, step) : toSleep;
    const speed = dt > 0 ? cat.stepped / dt : 0;
    this.run += (clamp((speed - M.run[0]) / (M.run[1] - M.run[0]), 0, 1) - this.run) * (dt > 0 ? 1 - Math.exp(-dt * 5) : 1);
    const next = figurePose(cat, { asleep: this.asleep, run: this.run }), now = this.pose;
    if (!now || !(dt > 0)) this.pose = next;
    else for (const key in next) now[key] = DIRECT.has(key) ? next[key] : now[key] + (next[key] - now[key]) * (1 - Math.exp(-dt * (QUICK.has(key) ? M.quick : M.ease)));
    this.lift = (cat.hopY ?? 0);
    if (this.fresh < 1 && this.current) { this.fresh = dt > 0 ? Math.min(1, this.fresh + dt / M.appear) : 1; this.fade(); }
    if (this.current) this.apply(this.current);
  }
  apply(model) {
    const p = this.pose, { root, joints } = model;
    model.setPose(p);
    root.position.set(0, this.lift ?? 0, 0);
    if (p.held > 0 || p.climb > 0) { // in somebody's arms the chest lies on the arm; on a wall the middle of the body is where the cat is
      root.updateMatrixWorld(true);
      const h = this.local(joints.Chest, a.set(0, 0, 0)).y, m = this.local(joints.Hips, b.set(0, 0, 0)).y;
      root.position.y += p.held * (M.arm * this.size - h) - p.climb * (h + m) / 2;
    }
  }
  get size() { return (this.current?.withers ?? .264) / .264; } // (1: an ordinary grown cat)
  /** A point in a joint's frame, in the cat's own. */
  local(joint, out) { joint.updateWorldMatrix(true, false); return this.parent.worldToLocal(joint.localToWorld(out)); }
  /** Places on the body in the cat's frame: 'crown', 'back', 'rump', 'nose', 'head' (its middle). Null until there is a body. */
  point(name, out) {
    const m = this.current; if (!m) return null;
    if (name === 'nose') { m.nose(out); return this.parent.worldToLocal(out); }
    if (name === 'head') { m.nose(out); this.parent.worldToLocal(out); return out.add(this.local(m.joints.Head, c.set(0, 0, 0))).multiplyScalar(.5); }
    return this.local(m.joints[{ crown: 'Head', back: 'Chest', rump: 'Hips' }[name]], out.copy(m[name]));
  }
  /** A ray against a few balls along the body: quick, and a thin cat is as easy to point at as a fluffy one. */
  cast(raycaster, hits, mesh) {
    if (mesh !== this.current?.meshes[0]) return;
    const { joints } = this.current, r = M.pick * this.size; let near = null;
    joints.Hips.updateWorldMatrix(true, true);
    const add = (centre, radius) => { ball.set(centre, radius); if (raycaster.ray.intersectSphere(ball, hit)) { const d = raycaster.ray.origin.distanceTo(hit); if (d >= raycaster.near && d <= raycaster.far && (!near || d < near.distance)) near = { distance: d, point: hit.clone(), normal: hit.clone().sub(centre).normalize(), object: mesh }; } };
    a.setFromMatrixPosition(joints.Hips.matrixWorld); b.setFromMatrixPosition(joints.Chest.matrixWorld);
    for (const t of [0, .5, 1]) add(c.lerpVectors(a, b, t), r);
    add(this.current.nose(c).add(b.setFromMatrixPosition(joints.Head.matrixWorld)).multiplyScalar(.5), r * .8);
    if (near) hits.push(near);
  }
  /** The body as it is now, as still meshes that can be copied (the cat in another player's arms). */
  still() {
    const out = new THREE.Group(), m = this.current; if (!m) return out;
    this.parent.updateWorldMatrix(true, true);
    const inverse = new THREE.Matrix4().copy(this.parent.matrixWorld).invert(), v = new THREE.Vector3(), n = new THREE.Vector3(), e = new THREE.Matrix4(), part = new THREE.Matrix4();
    for (const mesh of m.meshes) {
      const g = mesh.geometry.clone(), { position, normal, skinIndex, skinWeight } = g.attributes, { bones, boneInverses } = mesh.skeleton;
      const moves = bones.map((bone, i) => new THREE.Matrix4().multiplyMatrices(inverse, bone.matrixWorld).multiply(boneInverses[i]));
      for (let i = 0; i < position.count; i++) {
        e.elements.fill(0);
        for (let k = 0; k < 4; k++) { const w = skinWeight.getComponent(i, k); if (w) { part.copy(moves[skinIndex.getComponent(i, k)]).multiplyScalar(w); for (let q = 0; q < 16; q++) e.elements[q] += part.elements[q]; } }
        v.fromBufferAttribute(position, i).applyMatrix4(e); position.setXYZ(i, v.x, v.y, v.z);
        n.fromBufferAttribute(normal, i).transformDirection(e); normal.setXYZ(i, n.x, n.y, n.z);
      }
      g.deleteAttribute('skinIndex'); g.deleteAttribute('skinWeight');
      const material = mesh.material.clone(); Object.assign(material, { transparent: false, opacity: 1 });
      const copy = new THREE.Mesh(g, material); copy.raycast = () => {}; copy.name = mesh.name;
      out.add(copy);
    }
    return out;
  }
}
/** How many models are made, waiting and kept (the performance log and the tests). */
export const figureStats = () => ({ waiting: jobs.length + (working ? 1 : 0), spare: [...spare.values()].reduce((s, l) => s + l.length, 0) });
