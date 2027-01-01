// #3440: Foundry's shared person on a player's figure. The local skeleton (src/olof.js) stays the one that is posed: every pose, grip, seat
// and carried thing reads it. This module draws the shared person in the same pose: Foundry's `followPose` (#3519) works out its spine, arms
// and legs from where the game has the hips, wrists and ankles. The local mesh stays for combat hits,
// the Spider-Man suit, the smartphone and our own body until the person is built (#3542). A look with something Foundry lacks (src/avatarhumanlook.js
// `gaps`) keeps the local figure whole, and `?figur=lokal` keeps it for everyone.
import * as T from 'three';
import { humanRecipe } from './avatarhumanlook.js';
import { lowMemory } from './lowmemory.js';
import { modelURL } from './modelurl.js';
import { WET_DECL, wetVertex, wetColor, wetRoughness } from './avatarweather.js';
import { olofHead, updatePortrait } from './olofportrait.js';
import { patchDitherLod } from './lod.js';
import { SELF_CLIP } from './avatarselfview.js';
import { HIP, SHIN, THIGH } from './olof.js'; // (read in functions only: olof.js and avatar.js import each other)

const SLICE = 5; // ms of building at a time, so that nobody's arrival holds the picture
const SKIRT = 20;
const NAPE = -.012, JAW = [1.5, .006], TINT = [1.17, 1.01, 1.13]; // in m from the head's joint: where the person's neck ends, the slope its chin is pushed in behind (under the beard); and the skin of his neck over Foundry's olive
const SIDES = [['L', 'left'], ['R', 'right']];
const ARM = /^(left|right)(UpperArm|LowerArm|Hand|Thumb|Index|Middle|Ring|Little)/, HEAD = /^(head$|neck$|jaw)|Eye/, TRUNK = /^(spine|chest|upperChest|leftShoulder|rightShoulder)$/; // not seen from the person's own eyes

let modules;
const people = () => modules ??= Promise.all(['./foundry-people.js', './avatarheadskin.js'].map((name) => import(modelURL(name, import.meta.url).href))).then(([made, skin]) => ({ ...made, lightShader: skin.lightShader })).catch((e) => { modules = undefined; throw e; });

// One person at a time; the rest wait their turn.
let queue = Promise.resolve();
const pause = () => new Promise((resolve) => setTimeout(resolve, 0));
function build(recipe, options, gone) {
  const run = queue.then(async () => {
    if (gone()) return null;
    const { humanSteps, childSteps, humanFace, skirtHanger, followPose, newTargets, humanArms, lightShader } = await people();
    let end = 0;
    const steps = (recipe.kind === 'child' ? childSteps : humanSteps)({ ...recipe.options, ...options }, () => performance.now() > end);
    for (;;) {
      if (gone()) return null;
      end = performance.now() + SLICE;
      const { done, value } = steps.next();
      if (done) return { root: value.root, face: humanFace(value.root), skirtHanger, followPose, newTargets, humanArms, lightShader };
      await pause();
    }
  });
  queue = run.catch(() => {});
  return run;
}

/** The game's light, lamps, self shadow and rain on one of the person's materials. */
function light(material, avatar, lightShader) {
  const before = material.onBeforeCompile, key = material.customProgramCacheKey;
  material.onBeforeCompile = function (shader, renderer) {
    before.call(this, shader, renderer);
    Object.assign(shader.uniforms, avatar.material.userData.u, { uPersonSize: { value: 1 / avatar.object.scale.y } });
    lightShader(shader);
    shader.vertexShader = shader.vertexShader.replace('#include <common>', '#include <common>\nvarying float vWetUp; varying vec3 vSuitAt; uniform float uPersonSize; attribute vec3 selfPart; varying vec3 vSelfPart;').replace('#include <begin_vertex>', `#include <begin_vertex>\n${wetVertex()}\nvSuitAt = position * uPersonSize; vSelfPart = selfPart;`);
    shader.fragmentShader = shader.fragmentShader
      .replace('#include <common>', `#include <common>\n${WET_DECL}\nvarying vec3 vSuitAt;\nconst float vBare = 0.; uniform vec2 uSelfView; varying vec3 vSelfPart;`)
      .replace('#include <clipping_planes_fragment>', `#include <clipping_planes_fragment>\n${SELF_CLIP}`)
      .replace('#include <color_fragment>', `#include <color_fragment>\nfloat wetSnow = 0.;\n${wetColor(HIP)}`)
      .replace('#include <roughnessmap_fragment>', `#include <roughnessmap_fragment>\n${wetRoughness()}`);
  };
  material.customProgramCacheKey = function () { return key.call(this) + '-person3542'; };
}

const a = new T.Vector3();

/** Hands the game's figure over to Foundry's `followPose`, which works out the person's joints: where the hips, wrists and ankles are and how each
 * part is turned. All in the figure's own frame, in metres. */
class Follower {
  constructor(root, scale, { followPose, newTargets }) {
    this.scale = scale; this.to = newTargets(); this.to.hips.follow = 1; // the game's hips stay level when the trunk leans or lies down
    this.live = followPose(root, { stands: { hips: HIP * scale, ankles: (HIP - THIGH - SHIN) * scale } });
    const B = this.bones = {}, at = this.at = {};
    root.updateMatrixWorld(true);
    root.traverse((o) => { if (o.isBone) { B[o.name] = o; at[o.name] = root.worldToLocal(o.getWorldPosition(new T.Vector3())); } });
    this.taller = at.leftUpperLeg.y - HIP * scale; // its hip joints over the game's
  }

  /** Where a bone of the game's figure is, and how it is turned, in the figure's frame. */
  read(bones) {
    const P = this.place ??= {}, Q = this.turned ??= {};
    for (const [name, o] of Object.entries(bones)) {
      if (!o.isBone) continue;
      const parent = bones[o.parent?.name], p = P[name] ??= new T.Vector3(), w = Q[name] ??= new T.Quaternion();
      p.copy(o.position).multiplyScalar(this.scale);
      w.copy(o.quaternion);
      if (parent) { p.applyQuaternion(Q[parent.name]).add(P[parent.name]); w.premultiply(Q[parent.name]); }
    }
  }

  /** `grips` [L, R]: the fingers' curls. `free` [L, R]: 1 for an empty hand, which keeps out of the body and the clothes. */
  pose(bones, grips, free) {
    this.read(bones);
    const P = this.place, Q = this.turned, { to } = this;
    to.hips.at.copy(P.hips); to.hips.turn.copy(Q.hips); to.trunk.copy(Q.torso); to.head.copy(Q.head);
    const lies = 1 - T.MathUtils.smoothstep(a.set(0, 1, 0).applyQuaternion(Q.torso).y, .45, .6); // in bed or in the water the feet stand on nothing
    for (const [i, [s, side]] of SIDES.entries()) {
      const foot = to.feet[side], hand = to.hands[side];
      foot.at.copy(P['foot' + s]); foot.turn.copy(Q['foot' + s]); foot.free = lies;
      hand.at.copy(P['hand' + s]); hand.turn.copy(Q['hand' + s]); hand.curls = this.curls(i, grips[i]); hand.free = free[i];
      for (const [pole, from, middle, end] of [[foot.knee, 'thigh', 'knee', 'foot'], [hand.elbow, 'shoulder', 'elbow', 'hand']])
        pole.copy(P[middle + s]).sub(a.copy(P[from + s]).add(P[end + s]).multiplyScalar(.5)).normalize();
      if (!foot.knee.lengthSq()) foot.knee.set(0, 0, 1);
      if (!hand.elbow.lengthSq()) hand.elbow.set(0, 0, -1);
    }
    this.live.pose(to);
  }

  /** Foundry counts the fingers from the index finger, the game from the little one. */
  curls(i, from) {
    const out = (this.curled ??= [0, 1].map(() => Array.from({ length: 5 }, () => [0, 0])))[i];
    for (let f = 0; f < 5; f++) { const k = f < 4 ? 3 - f : 4; out[f][0] = from[2 * k]; out[f][1] = from[2 * k + 1]; }
    return out;
  }
}

/** On in the game. `?figur=lokal` keeps the local figure; the test pages in tools/ look at that one and turn this on themselves. */
export const PEOPLE = { on: typeof location !== 'undefined' && !/\/tools\//.test(location.pathname) && new URLSearchParams(location.search).get('figur') !== 'lokal' };

/** Gives `avatar` its person if the look has everything. Before src/olofportrait.js, which asks `avatar.human` first. */
export function installHuman(avatar) {
  if (!PEOPLE.on) return;
  const recipe = humanRecipe(avatar.look);
  if (recipe.gaps.length) { avatar.humanGaps = recipe.gaps; return; }
  avatar.human = new AvatarHuman(avatar, recipe);
}

export class AvatarHuman {
  constructor(avatar, recipe) {
    this.avatar = avatar; this.recipe = recipe;
    const { mesh } = avatar, before = mesh.onBeforeRender, parts = mesh.geometry.attributes.facePart, [lo, hi] = [96, 98];
    let first = parts.count; // the smartphone is the last of the local parts (src/avatar.js `parts`)
    while (first > 0 && parts.getX(first - 1) >= lo && parts.getX(first - 1) <= hi) first--;
    this.phone = [first, parts.count - first];
    const human = this;
    mesh.onBeforeRender = function (...args) {
      before.apply(this, args);
      if (!human.failed && human.drawn()) {
        const phone = avatar.material.userData.u.uPhone?.value.x > 0 && human.person;
        mesh.geometry.setDrawRange(human.phone[0], phone ? human.phone[1] : 0);
        human.ensure();
      } else mesh.geometry.setDrawRange(0, Infinity);
    };
  }

  /** Is the person what shows now? The suit is the local figure's, and so is our own body from above until the person is built, and
   * in bed (`inBed`, src/ghosts.js showRestBody): the person's thighs are thicker and come up through the duvet there. */
  drawn() {
    return this.worn && (!this.avatar.material.userData.u.uSelfView.value.x || !!this.person && !this.inBed);
  }
  get worn() { return !this.failed && !this.avatar.suit; }

  get pending() { return !this.failed && !this.person; }

  /** Starts building, once. Resolves when it is there, or has failed and the local figure takes over. */
  ensure() {
    const { avatar } = this;
    const { portrait } = this.recipe, own = portrait && olofHead();
    own?.catch(() => {}); // (awaited below)
    return this.building ??= build(this.recipe, { skeleton: 'humanoid', expressions: 'live', ...lowMemory ? { detail: 'low', meshes: 'merged' } : avatar.closeUp ? {} : { detail: 'medium', meshes: 'merged' }, ...portrait && { meshes: 'parts' } }, () => avatar.disposed).then(async (made) => {
      if (!made) return;
      if (own) made.head = await own;
      if (avatar.disposed) { free(made.root); return; }
      this.attach(made);
      avatar.portraitReady?.();
    }).catch((error) => {
      console.warn('Figuren kunde inte byggas', error);
      this.failed = true;
      avatar.portraitReady?.();
    });
  }

  /** #3542: trained arms (src/gympump.js, 0 … 1) grow on the person that is there. */
  flex() { const { arms, avatar: { pump = 0 } } = this; if (arms && arms.get() !== pump) arms.set(pump); }

  attach({ root, face, skirtHanger, followPose, newTargets, humanArms, lightShader, head }) {
    const { avatar } = this, k = avatar.object.scale.y;
    this.arms = humanArms?.(root) ?? null; // before the scale below
    this.face = face; this.follow = new Follower(root, k, { followPose, newTargets });
    let skeleton; root.traverse((o) => { skeleton ??= o.skeleton; });
    this.skirt = skirtHanger?.(root, skeleton) ?? null; // before the follower moves a bone
    this.person = root; this.flex();
    root.name = 'person'; root.scale.setScalar(1 / k); // Foundry builds to the height; the figure's own scale is in it already
    if (head) behead(root, this.follow.at.head);
    root.traverse((o) => {
      if (!o.isMesh) return;
      o.raycast = () => {}; // hits are read from the local mesh
      o.castShadow = o.receiveShadow = false; o.userData.noDetail = true;
      if (avatar.closeUp) markSelf(o);
      if (o.isSkinnedMesh) o.boundingSphere = new T.Sphere(new T.Vector3(0, .95 * k, 0), 1.3 * k);
      light(o.material, avatar, lightShader);
      if (avatar.lodCentre) patchDitherLod(o.material, { far: false, range: avatar.lodRange, centre: avatar.lodCentre });
    });
    if (head) this.wearHead(head);
    avatar.object.add(root);
    this.sync();
  }

  /** After every pose (src/olof.js poseOlof). */
  sync() {
    const { avatar, person } = this;
    if (!person) return;
    const u = avatar.material.userData.u, on = this.worn;
    if (person.visible !== on) person.visible = on;
    if (!on) { this.unmask(); return; }
    const [l, r2] = [0, 5].map((from) => this.fingers(u.uFing.value, from));
    this.follow.pose(avatar.bones, [l, r2], avatar.handFree ?? (avatar.handsOn ? [0, 0] : [1, 1]));
    if (avatar.mask?.visible) this.wearMask(avatar.mask);
    person.updateMatrixWorld(true);
    if (this.skirt && this.stirred()) { this.skirt.hang(); person.updateMatrixWorld(true); } // over the thighs as they lie now
    this.express(u);
  }

  /** Have the legs moved under the skirt? Laying it costs some ms, so others' skirts, and our own seen from above, follow at most `SKIRT` times a second. */
  stirred() {
    const B = this.follow.bones, legs = [B.leftUpperLeg, B.rightUpperLeg, B.leftLowerLeg, B.rightLowerLeg], was = this.legs ??= legs.map(() => new T.Quaternion(0, 0, 0, 0)), now = performance.now();
    if ((!this.avatar.closeUp || this.above) && now - (this.laid ?? -1e4) < 1000 / SKIRT) return false;
    if (legs.every((l, i) => Math.abs(l.quaternion.dot(was[i])) > .99999)) return false; // half a degree
    legs.forEach((l, i) => was[i].copy(l.quaternion)); this.laid = now;
    return true;
  }

  fingers(from, start) {
    const out = (this.curl ??= [new Float32Array(10), new Float32Array(10)])[start ? 1 : 0];
    for (let i = 0; i < 5; i++) { out[2 * i] = from[start + i].x; out[2 * i + 1] = from[start + i].y; }
    return out;
  }

  /** Blink, speech, kiss, smile and gaze, as the portrait has them (src/olofportrait.js). */
  express(u) {
    if (this.head) { updatePortrait(this.avatar, this.head); return; }
    const unit = (v) => Math.min(1, Math.max(0, v || 0)), { face, avatar } = this;
    face.set({ blink: unit(u.uBlink.value), speech: unit(u.uMouth.value), pucker: unit(u.uKiss.value), smile: unit(Math.max(avatar.greetingSmile || 0, u.uExpr.value.x)) });
    const side = u.uGaze.value.x / .0144, up = u.uGaze.value.y / .0144, far = Math.hypot(side / .29, up / (up > 0 ? .19 : .29));
    face.look(side / Math.max(1, far), up / Math.max(1, far));
  }

  /** Olof's own head with its eyes where the person's were. */
  wearHead(head) {
    const { at, bones } = this.follow, eye = at.leftEye.clone().add(at.rightEye).multiplyScalar(.5), own = new T.Box3();
    head.root.scale.multiplyScalar((at.leftEye.x - at.rightEye.x) / .06); head.root.updateMatrixWorld(true); // (.06 m between the eyes at his own 186 cm; the person's head grows with its height)
    for (const o of head.eyes) own.expandByObject(o);
    head.root.position.copy(eye.sub(at.head)).sub(own.getCenter(a)); head.root.traverse((o) => { o.raycast = () => {}; });
    bones.head.add(head.root); this.head = head;
  }

  /** The diving mask from the local head to the person's eyes. */
  wearMask(mask) {
    if (this.masked) return;
    this.masked = true;
    const head = this.follow.bones.head, eyes = this.follow.at.leftEyeSocket ?? this.follow.at.leftEye, k = avatarEye(this.avatar);
    mask.position.set(0, eyes.y - this.follow.at.head.y - .1 * k, eyes.z - this.follow.at.head.z - .062 * k); mask.scale.setScalar(k);
    head.add(mask);
  }
  unmask() {
    if (!this.masked) return;
    const { mask, bones } = this.avatar; this.masked = false;
    mask.position.set(0, 0, 0); mask.scale.setScalar(1); bones.head.add(mask);
  }

  /** The bones have moved after the renderer took them (src/ghosts.js afterMirror). */
  uploadBones() { const seen = new Set(); this.person?.traverse((o) => { if (o.skeleton && !seen.has(o.skeleton)) { seen.add(o.skeleton); o.skeleton.update(); } }); }

  dispose() { if (this.person) { this.head?.root.removeFromParent(); // (its meshes are shared)
    this.person.removeFromParent(); free(this.person); } }
}

/** How much of each point belongs to the head, the arms and the trunk: the person's own eyes see neither (src/avatarselfview.js SELF_CLIP). */
function markSelf({ name, geometry, skeleton, userData }) {
  const { skinIndex, skinWeight } = geometry.attributes; if (!skinIndex) return;
  const kinds = skeleton.bones.map(({ name }) => HEAD.test(name) ? 0 : ARM.test(name) ? 1 : TRUNK.test(name) ? 2 : -1), out = new Float32Array(3 * skinIndex.count);
  for (let i = 0; i < skinIndex.count; i++) for (let k = 0; k < 4; k++) { const kind = kinds[skinIndex.getComponent(i, k)]; if (kind >= 0) out[3 * i + kind] += skinWeight.getComponent(i, k); }
  for (let i = 0; i < out.length && !userData.ownBody && name !== 'Hair'; i += 3) userData.ownBody = out[i] <= .5 && out[i + 1] <= .5; // hair (long hair lies on the shoulders), eyes and glasses need no drawing at all
  geometry.setAttribute('selfPart', new T.BufferAttribute(out, 3));
}

/** Takes the face and the skull off the person. Its neck goes on up inside Olof's own head. */
function behead(root, joint) {
  for (const name of ['Eyes', 'Lashes', 'Mouth', 'Bristles']) { const o = root.getObjectByName(name); if (o) { o.removeFromParent(); o.geometry.dispose(); } }
  const { geometry, material } = root.getObjectByName('Skin'), at = geometry.attributes.position, index = geometry.index, kept = [];
  for (let i = 0; i < (index?.count ?? at.count); i += 3) { const v = [0, 1, 2].map((k) => index ? index.getX(i + k) : i + k); if (v.every((k) => at.getY(k) - joint.y < NAPE)) kept.push(...v); }
  for (let i = 0; i < at.count; i++) { const y = at.getY(i) - joint.y; if (y > -.13 && y < NAPE) at.setZ(i, Math.min(at.getZ(i), joint.z + (JAW[1] - y) / JAW[0])); }
  geometry.setIndex(kept); material.color.setRGB(...TINT);
}

const avatarEye = (avatar) => avatar.object.scale.y * avatar.bones.head.scale.y;
function free(root) {
  root.traverse((o) => {
    if (!o.isMesh) return;
    o.geometry.dispose(); o.skeleton?.dispose();
    for (const v of Object.values(o.material)) if (v?.isTexture) v.dispose();
    o.material.dispose();
  });
}
