// The cats for Unreal (#2344, #2654, #2655; #3552: Realism Foundry 3D's cat): the web's own puppet (src/cat.js createCatPuppet, its body
// from src/catfigure.js at full detail) as a skinned mesh, and its motion sampled from the web's own behaviours into clips.
import * as THREE from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { BREEDS, createCatPuppet } from '../../src/cat.js';
import { groomKind, seedOf } from '../../src/catlife.js';
import { CAT_LIFE, CAT_MODEL, CAT_WALK, OUTDOOR_CATS } from '../../src/config.js';
import { OutdoorCats } from '../../src/outdoorcats.js';
import { groundY, renderedTerrainY } from '../../src/surroundings.js';
import { webToUnrealRounded } from './coordinates.mjs';

export const COURTYARD_CAT_ZONE = 'gard-kanel';
const RATE = 30, TAIL = [1, 2, 3, 4, 5, 6].map((i) => `Tail${i}`);
const KEYS = [['position', THREE.VectorKeyframeTrack], ['quaternion', THREE.QuaternionKeyframeTrack], ['scale', THREE.VectorKeyframeTrack]];

function tag(object, id, kind, zone = COURTYARD_CAT_ZONE) {
  object.name = id;
  object.userData = { id, kind, zone };
  return object;
}

// Kanel's two clips (#2344): looking about at an ordinary stop, and a steady walk on its loop.
const KANEL_CLIPS = [
  { name: 'Walk', walk: true, activity: 'walk', st: 'route', speed: OUTDOOR_CATS.speed },
  { name: 'Rest', walk: false, activity: 'look', st: 'look' },
];

function preview(puppet, spec, seed = 'Kanel') {
  // Sample the live outdoor renderer (outdoorcats.js animate) in one activity. `spec.clock`: the shared clock runs with
  // the clip (grooming); `spec.hop(t)`: the brain's hop for a leap or chase (outdoorcatbrain.js poseAt).
  // #2937 `spec.play`: a kitten's game on the spot (src/cat.js updatePlay: 'pounce', 'spin' or 'bat'), run by the CatSpawner's
  // own updatePlay on top of the sitting look pose, so its head, paws, hop and turn are the web's.
  // #2938 (the indoor cat's small motions, src/cat.js): `stretch` the stretch on getting up (stretchPose over the clip, as the
  // renderer's end of a rest), `wrap` sitting with the tail round the paws (sitLook's wantWrap), `tailUp` the tail held straight
  // up (tailU, #262), `flank` the washing clock started at this cat's first flank cycle (catlife groomKind).
  // #2956 (the indoor cat petted and carried, src/cat.js): `pet` updatePetting at full strength with the visitor straight ahead
  // (the head tipped up into the hand, rubbing side to side), `held` heldBehave (in the arms, the front paws over the arm,
  // looking up), `stand` releasedBehave's wantStand (up on its feet, looking ahead), `shut` the eyes shut the whole clip or 'blink'
  // (heldBehave's, t % 4 < 0.15). `climbing` (#3552): upright against a wall, as outdoorcats.js shows a cat on its way up a trunk.
  // #3097 (the outdoor cats' visitor layer): `lookUp` the head raised at a bird (chattering, after the leap), `chatter(t)` the brain's
  // bursts (outdoorcatprey.js chatterAt), `rub` the nose-to-nose head rub (catnuzzlepose.js poseCatNuzzle, its numbers).
  const { walk, activity, st = 'route', speed = 0, clock = false, hop = null, up = false, play = null, stretch = false, wrap = false,
    tailUp = false, flank = false, pet = false, held = false, stand = false, shut = false, climbing = 0,
    lookUp, chatter = null, rub = null } = spec;
  const lead = leadOf(spec, puppet); // s already gone when the clip starts: one that goes round starts as it ends
  const cat = { puppet, t: -lead, st, h: 0, restLeft: 70, restDone: 0, eatT: spec.eatT ?? 0, climbing, lookUp }; // (#2938 `eatT`: the head down to the fish)
  puppet.initLife(seedOf(seed));
  let from = 0;
  if (clock) { from = 6; while ((groomKind(puppet.lifeSeed, from + 1) === 'flank') !== flank) from += 6; }
  const scene = { now: () => OUTDOOR_CATS.epoch + (clock ? from + cat.t : 0), camera: { position: new THREE.Vector3(0, 0, 1e4) }, still: 1 };
  puppet.stand = puppet.wantStand = Number(walk || up);
  puppet.gaitAmp = Number(walk);
  puppet.gaitPhase = 0;
  puppet.held = held;
  Object.assign(puppet.figure, { pose: null, asleep: 0, run: 0 });
  if (play) {
    // (updatePlay waits until the kitten stands for 'pounce' and 'spin': the clip starts on its feet; the rand only picks
    // the next wait once the game is over, past the clip's end)
    Object.assign(puppet, { rand: () => 0.5, play: null, playKind: play, playWait: 0, hopY: 0 });
    puppet.object.rotation.y = 0;
    const pose = puppet.pose;
    puppet.pose = function (dt) { this.updatePlay(dt); pose.call(this, dt); };
    return dt => {
      OutdoorCats.prototype.animate.call(scene, cat, dt, false, 0, 'look');
      puppet.object.updateMatrixWorld(true);
    };
  }
  if (Object.hasOwn(puppet, 'pose')) { delete puppet.pose; puppet.object.rotation.y = 0; } // (after a kitten's game on this puppet)
  puppet.tailU = tailUp ? 1 : 0;
  if (stretch || wrap || tailUp || flank) puppet.tailWrap = wrap ? 1 : 0; // (each of these clips starts as it loops)
  if (wrap || tailUp) {
    const pose = puppet.pose;
    puppet.pose = function (dt) { if (wrap) this.wantWrap = 1; if (tailUp) this.tailU = 1; if (up) this.wantStand = this.stand = 1; pose.call(this, dt); };
  }
  if (pet || held || stand || shut) {
    const pose = puppet.pose;
    let t = -lead;
    puppet.pose = function (dt) {
      t += dt;
      if (stand) { this.wantStand = 1; this.stand = 1; this.head.rotation.set(0, 0, 0); }
      if (pet) {
        const rub = Math.sin(t * 2.6);
        this.head.rotation.set(-0.3, 0.25 * rub, 0.35 * rub);
        this.tailGroup.rotation.y = 0.15 * Math.sin(t * 1.3);
      }
      if (held) {
        this.head.rotation.set(-0.4 + 0.05 * Math.sin(t * 0.9), 0.18 * Math.sin(t * 0.5), 0.08 * Math.sin(t * 0.7));
        this.tailGroup.rotation.y = 0.15 * Math.sin(t * 1.7);
      }
      if (shut) this.shut = shut !== 'blink' || (t + 8) % 4 < 0.15;
      pose.call(this, dt);
    };
  }
  if (rub) {
    const pose = puppet.pose;
    let t = -lead;
    puppet.pose = function (dt) { t += dt; this.head.rotation.set(0, rub.rub * Math.sin(t * rub.rubHz[0]), rub.rub * Math.sin(t * rub.rubHz[1])); pose.call(this, dt); };
  }
  return dt => {
    if (hop) cat.hop = hop(cat.t + dt);
    if (chatter) cat.chatterK = chatter(cat.t + dt + lead).k; // (from the lead's start, a whole number of loops before the clip)
    if (stretch) Object.assign(cat, { st: 'route', h: 0, restDone: CAT_LIFE.stretch.after, restLeft: Math.max(0, CAT_LIFE.stretch.secs - cat.t - dt) });
    OutdoorCats.prototype.animate.call(scene, cat, dt, walk, dt * speed, activity);
    puppet.object.updateMatrixWorld(true);
  };
}

const loops = (spec) => !spec.play && !spec.stretch && spec.name !== 'Pounce';
/** A clip's length: three strides for a gait (Foundry's own stride at that speed), its own cycle otherwise. */
export function clipSeconds(spec, puppet) {
  if (!spec.walk) return spec.seconds ?? 2 * Math.PI / 2.3;
  const run = Math.min(1, Math.max(0, (spec.speed - CAT_MODEL.run[0]) / (CAT_MODEL.run[1] - CAT_MODEL.run[0])));
  return 3 * puppet.figure.current.stride(run) / spec.speed;
}
function leadOf(spec, puppet) {
  if (!loops(spec)) return 0;
  const one = clipSeconds(spec, puppet);
  return one * Math.max(1, Math.ceil(2 / one)); // (two seconds and more: everything that eases has arrived)
}

/** The clip's keys: each bone in its parent's frame, the hips in the cat's. Only what moves gets place and size keys. */
function clip(puppet, bones, rest, spec, label = 'Kanel', seed = 'Kanel') {
  const cycle = clipSeconds(spec, puppet), steps = Math.ceil(cycle * RATE), step = cycle / steps;
  // A gait's length follows the cat's stride, and Unreal refuses a clip that is not a whole number of frames (1.932 s, the blue British shorthair's
  // walk): its keys lie on the frames, the same strides at most a frame slower.
  const duration = spec.walk ? steps / RATE : cycle;
  const times = Array.from({ length: steps + 1 }, (_, frame) => duration * frame / steps);
  const data = bones.map(() => [[], [], []]), m = new THREE.Matrix4();
  const p = new THREE.Vector3(), q = new THREE.Quaternion(), s = new THREE.Vector3(), previous = bones.map(() => new THREE.Quaternion());
  const animate = preview(puppet, spec, seed), lead = Math.round(leadOf(spec, puppet) / step);
  animate(0);
  for (let i = 0; i < lead; i++) animate(step);
  for (let frame = 0; frame < steps; frame++) {
    if (frame) animate(step);
    bones.forEach((bone, i) => {
      if (bone.name === 'Hips') m.copy(bone.matrixWorld).decompose(p, q, s); // (with the body's lift and the turn of a kitten's game)
      else { p.copy(bone.position); q.copy(bone.quaternion); s.copy(bone.scale); }
      if (frame && q.dot(previous[i]) < 0) q.set(-q.x, -q.y, -q.z, -q.w);
      previous[i].copy(q);
      data[i][0].push(...p.toArray()); data[i][1].push(...q.toArray()); data[i][2].push(...s.toArray());
    });
  }
  if (Object.hasOwn(puppet, 'pose')) delete puppet.pose;
  puppet.object.rotation.y = 0;
  const tracks = bones.flatMap((bone, i) => KEYS.flatMap(([name, Track], k) => {
    const size = k === 1 ? 4 : 3, values = data[i][k];
    if (k !== 1 && values.every((v, j) => Math.abs(v - rest[i][k][j % size]) < 1e-6)) return [];
    const last = values.slice(0, size);
    if (k === 1 && last.reduce((sum, v, j) => sum + v * values[values.length - 4 + j], 0) < 0) last.forEach((v, j) => { last[j] = -v; }); // (the last key is the first, the short way)
    values.push(...last);
    return [{ bone, name, Track, values }];
  }));
  return { name: `${label}_${spec.name}`, duration, times, tracks };
}

/** How a sideways bend spreads over the tail's bones (four-legs-rig.js `wag`, sitting or standing). */
export const TAIL_BEND = TAIL.map((_, i) => 0.25 + 0.75 * i / 5);
/** How far the lifted tail turns each of its bones at `lift` 1 (radians, up). */
function tailLift(figure) {
  const model = figure.current, at = new THREE.Vector3(), to = new THREE.Vector3();
  const steep = (tail) => {
    model.setPose({ hips: 1, chest: 1, look: 1, halt: 1, strides: 1, tail });
    model.root.updateMatrixWorld(true);
    return TAIL.map((name, i) => {
      const next = TAIL[i + 1]; if (!next) return null;
      to.setFromMatrixPosition(model.joints[next].matrixWorld).sub(at.setFromMatrixPosition(model.joints[name].matrixWorld));
      return Math.atan2(to.y, -to.z);
    });
  };
  const low = steep(0), high = steep(1), turned = low.map((v, i) => (v === null ? null : high[i] - v));
  turned[5] = turned[4];
  return turned.map((v) => Math.round(v * 1e4) / 1e4);
}

/** The whole body as one skinned mesh with a material slot each for the coat, the fur, the skin, the eyes and the small parts (lids, teeth, tongue,
 *  whiskers, claws): the importer makes one skeletal mesh of it. A part that only hangs on a bone follows that bone alone. */
function oneSkin(model, skeleton, name) {
  const { root, meshes } = model, colour = new THREE.Color(), groups = new Map();
  for (const mesh of meshes) {
    const key = mesh.name.match(/^(Coat|Fur|Skin|Eye(?!lid))/)?.[0] ?? 'Small';
    groups.set(key, [...groups.get(key) ?? [], mesh]);
  }
  const plain = (mesh) => {
    const from = mesh.geometry, g = new THREE.BufferGeometry(), count = from.attributes.position.count, own = from.attributes.color;
    const four = (Type, read) => Type.from({ length: 4 * count }, (_, i) => read(Math.floor(i / 4), i % 4)), colours = new Float32Array(3 * count);
    for (const key of ['position', 'normal']) g.setAttribute(key, from.attributes[key].clone());
    for (let i = 0; i < count; i++) { if (own) colour.fromBufferAttribute(own, i); else colour.set(1, 1, 1); colour.multiply(mesh.material.color).toArray(colours, 3 * i); }
    let bone = mesh.parent; while (!mesh.skeleton && !skeleton.bones.includes(bone)) bone = bone.parent;
    const { skinIndex, skinWeight } = from.attributes, at = skeleton.bones.indexOf(bone);
    if (!mesh.skeleton) g.applyMatrix4(mesh.matrixWorld);
    g.setAttribute('color', new THREE.Float32BufferAttribute(colours, 3));
    g.setAttribute('skinIndex', new THREE.Uint16BufferAttribute(four(Uint16Array, (i, k) => (mesh.skeleton ? skinIndex.getComponent(i, k) : k ? 0 : at)), 4));
    g.setAttribute('skinWeight', new THREE.Float32BufferAttribute(four(Float32Array, (i, k) => (mesh.skeleton ? skinWeight.getComponent(i, k) : k ? 0 : 1)), 4));
    g.setIndex(from.index ? [...from.index.array] : Array.from({ length: count }, (_, i) => i));
    return g;
  };
  const slots = [...groups.keys()], geometry = mergeGeometries(slots.map((key) => mergeGeometries(groups.get(key).map(plain))), true);
  if (!geometry) throw Error(`${name}: the parts do not fit in one mesh`);
  const materials = slots.map((key) => {
    const { roughness, specularIntensity = 1 } = groups.get(key)[0].material;
    return Object.assign(new THREE.MeshPhysicalMaterial({ roughness: key === 'Small' ? 0.45 : roughness, specularIntensity, vertexColors: true }), { slot: key.toLowerCase() });
  });
  for (const part of meshes) part.removeFromParent();
  const mesh = new THREE.SkinnedMesh(geometry, materials);
  root.add(mesh);
  mesh.bind(skeleton, new THREE.Matrix4());
  return mesh;
}

/** Every bone back to where it was when the skin was bound. */
function bindPose(root, { bones, boneInverses }) {
  root.position.set(0, 0, 0);
  root.updateMatrixWorld(true);
  const bound = new Map(bones.map((bone, i) => [bone, root.matrixWorld.clone().multiply(boneInverses[i].clone().invert())]));
  for (const bone of bones) (bound.get(bone.parent) ?? bone.parent.matrixWorld).clone().invert().multiply(bound.get(bone)).decompose(bone.position, bone.quaternion, bone.scale);
  root.updateMatrixWorld(true);
}

/** One cat as a skinned mesh with `clips` sampled from the web's puppet (#2344, #2654, #3552).
 *  `zone`: its export zone; `prefix`: its node names; `label`: the clip prefix (ASCII); `kitten` (#2937): the same cat as a kitten. */
export async function catRig(catalogue, { zone, prefix, label, clips, formatVersion, nameMaterial, kitten = false }) {
  const breed = BREEDS.find(item => item.name === catalogue.breed);
  const coat = breed.coats.find(item => item.name === catalogue.coat);
  const puppet = createCatPuppet(breed, coat, kitten, { meshes: 'parts' });
  await puppet.figure.want('full', { first: true, whole: true });
  const model = puppet.figure.current;
  if (!model) throw Error(`No body for ${catalogue.name}`);
  // the pose its skin is bound in (the puppet has already sat down when its body comes: its eyes, teeth and claws, bound in
  // oneSkin to the bones as they are, would stay centimetres away from the head and the paws)
  const { skeleton } = model.meshes.find((mesh) => mesh.skeleton), { bones } = skeleton;
  bindPose(model.root, skeleton);
  const rest = bones.map((bone) => [bone.position.toArray(), bone.quaternion.toArray(), bone.scale.toArray()]);
  const lift = tailLift(puppet.figure);
  const made = clips.map((spec) => clip(puppet, bones, rest, spec, label, catalogue.name));
  bones.forEach((bone, i) => { bone.position.fromArray(rest[i][0]); bone.quaternion.fromArray(rest[i][1]); bone.scale.fromArray(rest[i][2]); });
  const { root } = model;
  root.removeFromParent(); root.position.set(0, 0, 0); root.visible = true;
  root.updateMatrixWorld(true);
  const nose = new THREE.Bone(); // #2928: where two cats' noses meet
  nose.position.copy(model.joints.Head.worldToLocal(model.nose(new THREE.Vector3())));
  nose.name = 'nose';
  model.joints.Head.add(nose);
  root.updateMatrixWorld(true);
  const mesh = oneSkin(model, new THREE.Skeleton([...bones, nose], [...skeleton.boneInverses, nose.matrixWorld.clone().invert()]), catalogue.name);
  mesh.material.forEach((material) => nameMaterial(material, `${prefix}-material-${material.slot}`));
  root.traverse((node) => { if (node !== root && node !== mesh) tag(node, `${prefix}-${node.name}`, 'part', zone); });
  const source = `src/config.js OUTDOOR_CATS.cats (${catalogue.name}); src/cat.js createCatPuppet; src/foundry-cat.js`;
  Object.assign(tag(mesh, `${prefix}-skinned`, 'interactive', zone).userData, { source, name: catalogue.name });
  tag(root, zone, 'zone', zone).userData.formatVersion = formatVersion;
  const animations = made.map(({ name, duration, times, tracks }) => new THREE.AnimationClip(name, duration,
    tracks.map(({ bone, name: key, Track, values }) => new Track(`${bone.name}.${key}`, times, values))));
  // #3192: the bones the life layer turns (src/cat.js live): the ears (earCur's order: side -1, then +1), the head (the ears' stimulus is
  // taken in its frame), the tail, root to tip, and how far each of its bones turns when it is lifted
  const named = (joint) => model.joints[joint].name;
  const life = { ears: [named('EarRight'), named('EarLeft')], head: named('Head'), tail: TAIL.map(named), lift };
  return { root, animations, triangles: mesh.geometry.index.count / 3, size: puppet.shape.size, source, life };
}

export async function exportCourtyardCat(formatVersion, nameMaterial) {
  const catalogue = OUTDOOR_CATS.cats.find(cat => cat.name === 'Kanel');
  const { root, animations, triangles, source } = await catRig(catalogue, { zone: COURTYARD_CAT_ZONE, prefix: 'kanel', label: 'Kanel',
    clips: KANEL_CLIPS, formatVersion, nameMaterial });
  const route = catalogue.route.map(([x, z], i) => {
    const world = [x, Math.max(groundY(x, z), renderedTerrainY(x, z)), z];
    return { world, unreal: webToUnrealRounded(world), restSeconds: catalogue.rest[i] };
  });
  return { root, animations, triangles, rows: {
    version: 1, model: COURTYARD_CAT_ZONE, name: catalogue.name, breed: catalogue.breed, coat: catalogue.coat,
    area: catalogue.zone, speedCm: OUTDOOR_CATS.speed * 100, dryWeatherMax: OUTDOOR_CATS.rain, route,
    clips: animations.map(animation => ({ name: animation.name, seconds: animation.duration })), source,
  } };
}
