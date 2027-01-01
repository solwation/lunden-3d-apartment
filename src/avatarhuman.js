// #3440: Foundry's shared person on a player's figure. The local skeleton (src/olof.js) stays the one that is posed: every pose, grip, seat
// and carried thing reads it. This module draws the shared person in the same pose: the trunk's turns are spread over its spine, and each arm
// and leg is solved again with its own lengths, so the wrists and soles are where the game put them. The local mesh stays for combat hits,
// the first-person body, the Spider-Man suit, a pumped arm and the smartphone. A look with something Foundry lacks (src/avatarhumanlook.js
// `gaps`) keeps the local figure whole, and `?figur=lokal` keeps it for everyone.
import * as T from 'three';
import { humanRecipe } from './avatarhumanlook.js';
import { lowMemory } from './lowmemory.js';
import { modelURL } from './modelurl.js';
import { WET_DECL, wetVertex, wetColor, wetRoughness } from './avatarweather.js';
import { showPortrait, olofHead, updatePortrait } from './olofportrait.js';
import { patchDitherLod } from './lod.js';
import { HIP, SHIN, THIGH } from './olof.js'; // (read in functions only: olof.js and avatar.js import each other)

const SLICE = 5; // ms of building at a time, so that nobody's arrival holds the picture
const SKIRT = 20;
const NAPE = -.012, JAW = [1.5, .006], TINT = [1.17, 1.01, 1.13]; // in m from the head's joint: where the person's neck ends, the slope its chin is pushed in behind (under the beard); and the skin of his neck over Foundry's olive
const FINGERS = ['Little', 'Ring', 'Middle', 'Index', 'Thumb'], SIDES = [['L', 'left', 1], ['R', 'right', -1]];
const ONE = new T.Quaternion();

let modules;
const people = () => modules ??= Promise.all(['./foundry-people.js', './avatarheadskin.js'].map((name) => import(modelURL(name, import.meta.url).href))).then(([made, skin]) => ({ ...made, lightShader: skin.lightShader })).catch((e) => { modules = undefined; throw e; });

// One person at a time; the rest wait their turn.
let queue = Promise.resolve();
const pause = () => new Promise((resolve) => setTimeout(resolve, 0));
function build(recipe, options, gone) {
  const run = queue.then(async () => {
    if (gone()) return null;
    const { humanSteps, childSteps, humanFace, skirtHanger, lightShader } = await people();
    let end = 0;
    const steps = (recipe.kind === 'child' ? childSteps : humanSteps)({ ...recipe.options, ...options }, () => performance.now() > end);
    for (;;) {
      if (gone()) return null;
      end = performance.now() + SLICE;
      const { done, value } = steps.next();
      if (done) return { root: value.root, face: humanFace(value.root), skirtHanger, lightShader };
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
    shader.vertexShader = shader.vertexShader.replace('#include <common>', '#include <common>\nvarying float vWetUp; varying vec3 vSuitAt; uniform float uPersonSize;').replace('#include <begin_vertex>', `#include <begin_vertex>\n${wetVertex()}\nvSuitAt = position * uPersonSize;`);
    shader.fragmentShader = shader.fragmentShader
      .replace('#include <common>', `#include <common>\n${WET_DECL}\nvarying vec3 vSuitAt;\nconst float vBare = 0.;`)
      .replace('#include <color_fragment>', `#include <color_fragment>\nfloat wetSnow = 0.;\n${wetColor(HIP)}`)
      .replace('#include <roughnessmap_fragment>', `#include <roughnessmap_fragment>\n${wetRoughness()}`);
  };
  material.customProgramCacheKey = function () { return key.call(this) + '-person3440'; };
}

const a = new T.Vector3(), b = new T.Vector3(), c = new T.Vector3(), d = new T.Vector3(), e = new T.Vector3(), q = new T.Quaternion(), r = new T.Quaternion(), t = new T.Quaternion();
const side = (name) => name.replace('Hand', '');
const DOWN = new T.Vector3(0, -1, 0);

/** The person's bones driven by the figure's. All in the figure's own frame, in metres. */
class Follower {
  constructor(root, scale) {
    this.scale = scale;
    const at = this.at = {}, B = this.bones = {};
    root.updateMatrixWorld(true);
    root.traverse((o) => { if (o.isBone) { B[o.name] = o; at[o.name] = root.worldToLocal(o.getWorldPosition(new T.Vector3())); } });
    this.rest = Object.fromEntries(Object.entries(B).map(([name, o]) => [name, o.position.clone()]));
    this.limbs = SIDES.flatMap(([s, name]) => [['shoulder' + s, 'elbow' + s, 'hand' + s, name + 'UpperArm', name + 'LowerArm', name + 'Hand', name + 'MiddleProximal'],
      ['thigh' + s, 'knee' + s, 'foot' + s, name + 'UpperLeg', name + 'LowerLeg', name + 'Foot', null]].map(([p0, p1, p2, j0, j1, j2, tip]) => ({
      p0, p1, p2, j0, j1, j2, leg: !tip, upper: at[j1].clone().sub(at[j0]), lower: at[j2].clone().sub(at[j1]),
      across: tip ? at[side(j2) + 'IndexProximal'].clone().sub(at[side(j2) + 'LittleProximal']).normalize() : null,
      // the hands hang a little turned in; the game's hang straight down
      hand: tip ? new T.Quaternion().setFromUnitVectors(at[tip].clone().sub(at[j2]).normalize(), DOWN) : ONE,
      goal: new T.Vector3(), pole: new T.Vector3(), turn: new T.Quaternion(),
    })));
    for (const l of this.limbs) { l.a = l.upper.length(); l.b = l.lower.length(); l.u = l.upper.clone().normalize(); l.v = l.lower.clone().normalize(); }
    this.taller = at.leftUpperLeg.y - HIP * scale; // its hip joints over the game's
    this.sole = at.leftFoot.y - (HIP - THIGH - SHIN) * scale;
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

  pose(bones, grips) {
    this.read(bones);
    const B = this.bones, P = this.place, Q = this.turned, { scale } = this;
    // Goals first: the ankles over soles of its own thickness, the wrists where they are.
    for (const l of this.limbs) {
      l.goal.copy(P[l.p2]);
      if (l.leg) l.goal.add(a.set(0, this.sole, 0).applyQuaternion(Q[l.p2]));
      l.pole.copy(P[l.p1]).sub(a.copy(P[l.p0]).add(P[l.p2]).multiplyScalar(.5));
    }
    // The hips as much higher as its legs are longer when it stands, the same as the game's on a seat, and never out of reach of the floor.
    const hips = B.hips, up = T.MathUtils.smoothstep(P.hips.y / scale, .55, .85);
    a.copy(this.at.leftUpperLeg).add(this.at.rightUpperLeg).multiplyScalar(.5).sub(this.at.hips).applyQuaternion(Q.hips); // from the hips' bone to between the joints
    hips.position.copy(P.hips).sub(a); hips.position.y += this.taller * up;
    hips.quaternion.copy(Q.hips);
    let drop = 0;
    if (up > 0) for (const l of this.limbs) if (l.leg) {
      b.copy(this.at[l.j0]).sub(this.at.hips).applyQuaternion(Q.hips).add(hips.position);
      const reach = .999 * (l.a + l.b), flat = Math.hypot(b.x - l.goal.x, b.z - l.goal.z), most = l.goal.y + Math.sqrt(Math.max(0, reach * reach - flat * flat));
      drop = Math.max(drop, b.y - most);
    }
    hips.position.y -= Math.min(drop, .12 * scale) * up;
    // The lean and turn of the one-piece trunk over three joints, the head's over two.
    q.copy(Q.hips).invert().multiply(Q.torso);
    B.spine.quaternion.copy(ONE).slerp(q, .5); B.chest.quaternion.copy(ONE).slerp(q, .3); B.upperChest.quaternion.copy(ONE).slerp(q, .2);
    q.copy(Q.torso).invert().multiply(Q.head);
    B.neck.quaternion.copy(ONE).slerp(q, .4); B.head.quaternion.copy(ONE).slerp(q, .6);
    const chest = this.walk(['hips', 'spine', 'chest', 'upperChest']);
    for (const l of this.limbs) this.limb(l, l.leg ? { p: hips.position, w: Q.hips, from: 'hips' } : { ...chest, from: 'upperChest' });
    for (const [s, hand, sx] of SIDES) for (const [f, name] of FINGERS.entries()) {
      const g = grips?.[s]; if (!g) break;
      const { across } = this.limbs.find((l) => l.j2 === hand + 'Hand');
      // Foundry's hand hangs half closed already: take its own curl off. The thumb closes across the palm.
      const k = f === 4 ? .5 : 1, bend = (bone, v) => B[hand + name + bone]?.quaternion.setFromAxisAngle(across, -sx * k * v);
      bend(f === 4 ? 'Metacarpal' : 'Proximal', g[2 * f] - (f === 4 ? 0 : .3)); bend(f === 4 ? 'Proximal' : 'Intermediate', g[2 * f + 1] - (f === 4 ? 0 : .3)); if (f < 4) bend('Distal', .6 * (g[2 * f + 1] - .3));
    }
  }

  /** The place and turn of the last of a chain of bones. */
  walk(names) {
    const p = this.cp ??= new T.Vector3(), w = this.cw ??= new T.Quaternion();
    names.forEach((name, i) => {
      const o = this.bones[name];
      if (i) { p.add(d.copy(this.rest[name]).applyQuaternion(w)); w.multiply(o.quaternion); } else { p.copy(o.position); w.copy(o.quaternion); }
    });
    return { p, w };
  }

  /** Two bones from their joint to the goal, bent the way the game bends its own. */
  limb(l, { p, w, from }) {
    const B = this.bones, Q = this.turned;
    a.copy(this.at[l.j0]).sub(this.at[from]).applyQuaternion(w).add(p); // the shoulder or hip joint
    b.copy(l.goal).sub(a); const far = T.MathUtils.clamp(b.length(), Math.abs(l.a - l.b) + 1e-3, l.a + l.b - 1e-4); b.normalize();
    c.copy(l.pole).addScaledVector(b, -l.pole.dot(b));
    if (c.lengthSq() < 1e-8) c.set(0, 0, l.leg ? 1 : -1).addScaledVector(b, -(l.leg ? b.z : -b.z));
    c.normalize();
    const cos = T.MathUtils.clamp((l.a * l.a + far * far - l.b * l.b) / (2 * l.a * far), -1, 1);
    d.copy(b).multiplyScalar(cos).addScaledVector(c, Math.sqrt(1 - cos * cos)); // along the upper bone
    e.copy(b).multiplyScalar(far).addScaledVector(d, -l.a).normalize(); // and the lower one
    const upper = this.aim(q, Q[l.p0], l.u, d);
    B[l.j0].quaternion.copy(t.copy(w).invert()).multiply(upper);
    const lower = this.aim(r, Q[l.p1], l.v, e);
    B[l.j1].quaternion.copy(t.copy(upper).invert()).multiply(lower);
    B[l.j2].quaternion.copy(t.copy(lower).invert()).multiply(Q[l.p2]).multiply(l.hand);
  }

  /** The game's own turn of the bone, swung the last bit so that `rest` points along `to`. */
  aim(out, turn, rest, to) {
    const now = (this.now ??= new T.Vector3()).copy(rest).applyQuaternion(turn);
    return out.setFromUnitVectors(now, to).multiply(turn);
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

  /** Is the person what shows now? The first-person body, the suit and a pumped arm are the local figure's. */
  drawn() {
    return this.worn && !this.avatar.material.userData.u.uSelfView.value.x;
  }
  get worn() { return !this.failed && !this.avatar.suit && !this.avatar.pump; }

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

  attach({ root, face, skirtHanger, lightShader, head }) {
    const { avatar } = this, k = avatar.object.scale.y;
    this.face = face; this.follow = new Follower(root, k);
    this.person = root;
    let skeleton; root.traverse((o) => { skeleton ??= o.skeleton; });
    this.skirt = skirtHanger?.(root, skeleton) ?? null; // before the follower moves a bone
    root.name = 'person'; root.scale.setScalar(1 / k); // Foundry builds to the height; the figure's own scale is in it already
    if (head) behead(root, this.follow.at.head);
    root.traverse((o) => {
      if (!o.isMesh) return;
      o.raycast = () => {}; // hits are read from the local mesh
      o.castShadow = o.receiveShadow = false; o.userData.noDetail = true;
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
    if (!on) { if (this.masked) { this.masked = false; avatar.mask.position.set(0, 0, 0); avatar.mask.scale.setScalar(1); avatar.bones.head.add(avatar.mask); } return; }
    const [l, r2] = [0, 5].map((from) => this.fingers(u.uFing.value, from));
    this.follow.pose(avatar.bones, { L: l, R: r2 });
    if (avatar.mask?.visible) this.wearMask(avatar.mask);
    person.updateMatrixWorld(true);
    if (this.skirt && this.stirred()) { this.skirt.hang(); person.updateMatrixWorld(true); } // over the thighs as they lie now
    this.express(u);
  }

  /** Have the legs moved under the skirt? Laying it costs some ms, so others' skirts follow at most `SKIRT` times a second. */
  stirred() {
    const B = this.follow.bones, legs = [B.leftUpperLeg, B.rightUpperLeg, B.leftLowerLeg, B.rightLowerLeg], was = this.legs ??= legs.map(() => new T.Quaternion(0, 0, 0, 0)), now = performance.now();
    if (!this.avatar.closeUp && now - (this.laid ?? -1e4) < 1000 / SKIRT) return false;
    if (legs.every((l, i) => Math.abs(l.quaternion.dot(was[i])) > .99999)) return false; // half a degree
    legs.forEach((l, i) => was[i].copy(l.quaternion)); this.laid = now;
    return true;
  }

  /** The suit, or a pumped arm, comes or goes: the local figure takes over, or hands back. */
  switched() { showPortrait(this.avatar); this.sync(); }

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

  dispose() { if (this.person) { this.head?.root.removeFromParent(); // (its meshes are shared)
    this.person.removeFromParent(); free(this.person); } }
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
