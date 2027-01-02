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
import { programsReady } from './programready.js'; // #3595
import { SELF_CLIP } from './avatarselfview.js';
import { HIP, SHIN, THIGH } from './olof.js'; // (read in functions only: olof.js and avatar.js import each other)

const SLICE = 5; // ms of building at a time, so that nobody's arrival holds the picture
const SKIRT = 20;
const TINT = [1.17, 1.01, 1.13], BARE = ['Skin', 'Shoulders', 'Arms', 'Legs', 'Instep']; // Olof's skin over Foundry's olive, on every mesh of bare skin
// #3563: his own head's neck is lighter than that. Measured (linear) where the two meet: `rim` of his, over the tinted body's. Each goes half the way,
// his from `head` and the body's to `body`, in m below the eyes of a head of his own size.
const MEET = { rim: [.869, .514, .38], skin: [.688, .379, .265], head: [.045, .116], body: [.11, .2], onto: [.06, .1] }; // `onto`: higher up than Foundry's own, where his neck still is whole and faces the same way (a step of 3 of 255 instead of 14)
const EARS = [.068, -.05, .02, -.03, .03]; // his ears, in m from his eyes: how far out, from and up to, behind and in front
const FACE = [0, -1, .04, -1, 1]; // stays as it is: only skin higher than 4 cm over his eyes may go in under the pressed hair
const SIDES = [['L', 'left'], ['R', 'right']];
const ARM = /^(left|right)(UpperArm|LowerArm|Hand|Thumb|Index|Middle|Ring|Little)/, HEAD = /^(head$|neck$|jaw)|Eye/, TRUNK = /^(spine|chest|upperChest|leftShoulder|rightShoulder)$/; // not seen from the person's own eyes

let modules;
const people = () => modules ??= Promise.all(['./foundry-people.js', './avatarheadskin.js'].map((name) => import(modelURL(name, import.meta.url).href))).then(([made, skin]) => ({ ...made, lightShader: skin.lightShader })).catch((e) => { modules = undefined; throw e; });

/** #3574: one repeat of a cloth's pattern as a small picture: { width, data } in RGBA, the lowest row first. Colours as numbers; `accent` undefined: Foundry's own second colour. */
export async function clothPicture(pattern, colour, accent) {
  const { fabric } = await people(), mesh = new T.Mesh(new T.BufferGeometry().setAttribute('position', new T.BufferAttribute(new Float32Array(3), 3)), new T.MeshBasicMaterial({ color: colour }));
  fabric(mesh, null, pattern, undefined, accent === undefined ? undefined : new T.Color(accent));
  const { width, data } = mesh.material.map.image; mesh.material.map.dispose(); mesh.material.dispose(); mesh.geometry.dispose();
  return { width, data };
}

// One person at a time; the rest wait their turn.
let queue = Promise.resolve();
const pause = () => new Promise((resolve) => setTimeout(resolve, 0));
function build(recipe, options, gone) {
  const run = queue.then(async () => {
    if (gone()) return null;
    const { humanSteps, childSteps, humanFace, skirtHanger, followPose, newTargets, humanArms, wearHeadSteps, clothColours, lightShader } = await people();
    let end = 0;
    const steps = (recipe.kind === 'child' ? childSteps : humanSteps)({ ...recipe.options, ...options }, () => performance.now() > end);
    for (;;) {
      if (gone()) return null;
      end = performance.now() + SLICE;
      const { done, value } = steps.next();
      if (done) return { root: value.root, face: humanFace(value.root), skirtHanger, followPose, newTargets, humanArms, wearHeadSteps, clothColours, lightShader };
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

  /** Is the person what shows now? The suit is the local figure's, and so is our own body
   * in bed (`inBed`, src/ghosts.js showRestBody): the person's thighs are thicker and come up through the duvet there. */
  drawn() {
    return this.worn && !(this.inBed && this.avatar.material.userData.u.uSelfView.value.x);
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
      if (own) { made.head = await own; made.follow = new Follower(made.root, avatar.object.scale.y, made); if (!avatar.disposed) await this.wearHead(made.head, made.root, made.follow.at, made); } // (the follower measures the whole person)
      if (avatar.disposed) { free(made.root); return; }
      this.attach(made);
      await this.waits;
      avatar.portraitReady?.();
    }).catch((error) => {
      console.warn('Figuren kunde inte byggas', error);
      this.failed = true; avatar.dress();
      avatar.portraitReady?.();
    });
  }

  /** #3542: trained arms (src/gympump.js, 0 … 1) grow on the person that is there. */
  flex() { const { arms, avatar: { pump = 0 } } = this; if (arms && arms.get() !== pump) arms.set(pump); }

  attach({ root, face, skirtHanger, followPose, newTargets, humanArms, lightShader, head, follow }) {
    const { avatar } = this, k = avatar.object.scale.y;
    this.arms = humanArms?.(root) ?? null; // before the scale below
    this.face = face; this.head = head; this.follow = follow ?? new Follower(root, k, { followPose, newTargets });
    let skeleton; root.traverse((o) => { skeleton ??= o.skeleton; });
    this.skirt = skirtHanger?.(root, skeleton) ?? null; // before the follower moves a bone
    this.person = root; this.flex();
    root.name = 'person'; root.scale.setScalar(1 / k); // Foundry builds to the height; the figure's own scale is in it already
    root.traverse((o) => {
      if (!o.isMesh) return;
      o.raycast = () => {}; // hits are read from the local mesh
      o.castShadow = o.receiveShadow = false; o.userData.noDetail = true;
      if (avatar.closeUp) markSelf(o);
      if (o.isSkinnedMesh) o.boundingSphere = new T.Sphere(new T.Vector3(0, .95 * k, 0), 1.3 * k);
      if (!o.isSkinnedMesh && head) return; // his eyes, lids and mouth
      if (o === head?.worn.mesh) o.material = o.material.clone(); // his skin is shared
      light(o.material, avatar, lightShader);
      if (avatar.lodCentre) patchDitherLod(o.material, { far: false, range: avatar.lodRange, centre: avatar.lodCentre });
    });
    avatar.object.add(root);
    const parts = []; root.traverse((o) => { if (o.isMesh) parts.push(o); });
    this.waits = programsReady(parts)?.then(() => { this.waits = null; if (this.person && !avatar.disposed) this.sync(); }); // #3595: shown when the picture need not wait for it
    this.sync();
  }

  /** After every pose (src/olof.js poseOlof). */
  sync() {
    const { avatar, person } = this;
    if (!person) return;
    const u = avatar.material.userData.u, on = this.worn && !this.waits;
    if (person.visible !== on) person.visible = on;
    if (!this.worn) { this.unmask(); return; }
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

  /** Olof's own head with its eyes where the person's were. Foundry's `wearHead` runs the two necks into each other, so that no edge shows however it turns (#3563). */
  async wearHead(head, root, at, { wearHeadSteps, clothColours }) {
    const { face } = head, whole = face.parent, scale = (at.leftEye.x - at.rightEye.x) / .06, eye = at.leftEye.clone().add(at.rightEye).multiplyScalar(.5), own = new T.Box3(); // (.06 m between the eyes at his own 186 cm; the person's head grows with its height)
    head.root.updateMatrixWorld(true); for (const o of head.eyes) own.expandByObject(o);
    eye.sub(own.getCenter(a).multiplyScalar(scale));
    const kept = root.children.filter((o) => o.isSkinnedMesh && !['Skin', 'Eyes', 'Lashes', 'Mouth', 'Bristles', 'Hair'].includes(o.name)); kept.forEach((o) => o.removeFromParent()); // his glasses are the person's
    let end = performance.now() + SLICE;
    // #3565: a hat is fitted on his own head, and presses his hair down. A paper hat stands behind his fringe.
    const { surface, hairShell, locks, beard, hairline } = face.geometry.userData, { hat: wanted } = this.recipe, colour = wanted && (clothColours[wanted.colour] ?? parseInt(wanted.colour.slice(1), 16));
    const hat = wanted && { options: { ...wanted, colour, .../^(party|foil)$/.test(wanted.hat) && { setBack: .04 }, hatDetail: lowMemory ? 'low' : 'high' }, shell: hairShell, locks, beard, strands: [hairline], ears: EARS, protect: FACE };
    const sewn = hat && sew(face), steps = wearHeadSteps(root, sewn ?? face, { ...hat && { hat, surface }, scale: whole.scale.toArray().map((v) => v * scale), fit: { up: eye.y - at.head.y, ahead: eye.z - at.neck.z, onto: MEET.onto } }, () => performance.now() > end);
    let step; while (!(step = steps.next()).done) { await pause(); end = performance.now() + SLICE; }
    root.add(...kept); const { frame } = head.worn = step.value;
    sewn?.undo(head.worn.mesh.geometry);
    if (hat) root.add(skinned(head.worn, root)); // lit, hidden and freed with the rest of the person
    for (const o of [...whole.children]) if (o !== face) frame.add(o); // (`face` itself is not drawn, but holds the expressions)
    for (const name of BARE) { const o = root.getObjectByName(name); if (o) o.material.color.multiply(new T.Color(...TINT)); }
    const half = MEET.rim.map((v, i) => Math.sqrt(v / MEET.skin[i])), skin = root.getObjectByName('Skin').geometry;
    shade(head.worn.mesh.geometry, (y, z) => T.MathUtils.smoothstep(-y, ...MEET.head) * (1 - T.MathUtils.smoothstep(z, .015, .042)), half.map((v) => 1 / v)); // (not the beard)
    shade(skin, (y) => 1 - T.MathUtils.smoothstep((eye.y - y) / scale, ...MEET.body), half);
    frame.traverse((o) => { o.raycast = () => {}; });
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

  dispose() { if (this.person) { this.head?.worn.frame.removeFromParent(); // (its meshes are shared)
    if (this.head) { const { material, geometry } = this.head.worn.mesh, own = this.head.face.geometry; // what every Olof's head shares stays on the graphics card
      material.map = null; geometry.setIndex(null); for (const [name, list] of Object.entries(geometry.attributes)) if (list === own.attributes[name]) geometry.deleteAttribute(name); }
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

/** Olof's face with its seam closed. Down the back of it the picture's two edges meet, and there tools/build-olof-portrait.mjs has added a copy of each
 * point, after all the parts. To a hat that is a slit in the head. `undo` gives the copies what their points became. */
function sew(face) {
  const { geometry } = face, { position } = geometry.attributes, { surface, hairShell, locks, beard } = geometry.userData, first = Math.max(surface[1], hairShell[1], locks[1], beard[1]), at = (i) => `${position.getX(i)} ${position.getY(i)} ${position.getZ(i)}`;
  const copies = new Map(), twin = new Map(); for (let i = first; i < position.count; i++) { const k = at(i); copies.set(k, [...copies.get(k) ?? [], i]); }
  for (let i = 0; i < first; i++) for (const copy of copies.get(at(i)) ?? []) if (!twin.has(copy)) twin.set(copy, i);
  const closed = new T.BufferGeometry().setIndex(Array.from(geometry.index.array, (i) => twin.get(i) ?? i)), mesh = new T.Mesh(closed, face.material);
  for (const [name, attribute] of Object.entries(geometry.attributes)) closed.setAttribute(name, attribute); // shared, as before
  closed.morphAttributes = geometry.morphAttributes; closed.morphTargetsRelative = geometry.morphTargetsRelative; mesh.morphTargetInfluences = face.morphTargetInfluences; mesh.morphTargetDictionary = face.morphTargetDictionary;
  return Object.assign(mesh, { undo(made) {
    made.setIndex(geometry.index);
    for (const [name, list] of Object.entries(made.attributes)) if (list !== geometry.attributes[name]) for (const [copy, i] of twin) for (let c = 0; c < list.itemSize; c++) list.setComponent(copy, c, list.getComponent(i, c));
  } });
}

/** The hat that was fitted on a head of its own, as a part of the person that follows its head bone. */
function skinned({ hat, place }, root) {
  const { geometry, material } = hat, { count } = geometry.attributes.position, { skeleton, bindMatrix } = root.getObjectByName('Skin'), index = new Uint16Array(4 * count), weight = new Float32Array(4 * count), head = skeleton.bones.findIndex(({ name }) => name === 'head');
  for (let i = 0; i < count; i++) { index[4 * i] = head; weight[4 * i] = 1; }
  geometry.applyMatrix4(place); geometry.setAttribute('skinIndex', new T.BufferAttribute(index, 4)); geometry.setAttribute('skinWeight', new T.BufferAttribute(weight, 4));
  const worn = new T.SkinnedMesh(geometry, material); worn.name = 'Hat'; worn.bind(skeleton, bindMatrix); hat.removeFromParent();
  return worn;
}

/** Colours a geometry by `by`, as much as `share(y, z)` says, in a list of its own. */
function shade(geometry, share, by) {
  const { position, color } = geometry.attributes, out = new Float32Array(3 * position.count);
  for (let i = 0; i < position.count; i++) { const k = share(position.getY(i), position.getZ(i)); for (let c = 0; c < 3; c++) out[3 * i + c] = (color ? color.getComponent(i, c) : 1) * (1 + k * (by[c] - 1)); }
  geometry.setAttribute('color', new T.BufferAttribute(out, 3));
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
