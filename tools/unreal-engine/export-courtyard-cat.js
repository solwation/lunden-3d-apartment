// Kanel's original courtyard model and motion, sampled from the production web puppet (#2344).
import * as THREE from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { BREEDS, createCatPuppet } from '../../src/cat.js';
import { bendPoint, furState } from '../../src/catfur.js';
import { groomKind, seedOf } from '../../src/catlife.js';
import { CAT_LIFE, CAT_SURFACE, CAT_WALK, OUTDOOR_CATS } from '../../src/config.js';
import { OutdoorCats } from '../../src/outdoorcats.js';
import { groundY, renderedTerrainY } from '../../src/surroundings.js';
import { webToUnrealRounded } from './coordinates.mjs';

export const COURTYARD_CAT_ZONE = 'gard-kanel';
const RATE = 30;
const KEYS = [['position', THREE.VectorKeyframeTrack], ['quaternion', THREE.QuaternionKeyframeTrack], ['scale', THREE.VectorKeyframeTrack]];

function tag(object, id, kind, zone = COURTYARD_CAT_ZONE) {
  object.name = id;
  object.userData = { id, kind, zone };
  return object;
}

function tailShape(mesh) {
  const { tubularSegments, radialSegments } = mesh.geometry.parameters;
  const stride = radialSegments + 1;
  const position = mesh.geometry.getAttribute('position');
  const bend = furState(mesh.material).uCatTail.value;
  const point = (ring, slot) => bendPoint(new THREE.Vector3().fromBufferAttribute(position, ring * stride + slot),
    bend.x, bend.y, ring / tubularSegments);
  return { stride, tubularSegments, bend, point };
}

// The web regenerates the tube and bends each ring in its shader. One rigid bone per
// ring transfers those same poses and deforms both the centreline and the cross-section.
function tailPoses(mesh) {
  const { tubularSegments, stride, point } = tailShape(mesh);
  const poses = [];
  for (let ring = 0; ring <= tubularSegments; ring++) {
    const centre = point(ring, 0).add(point(ring, (stride - 1) / 2)).multiplyScalar(0.5);
    const x = point(ring, 0).sub(centre).normalize();
    const y = point(ring, (stride - 1) / 4).sub(centre).normalize();
    const z = x.clone().cross(y).normalize();
    const local = new THREE.Matrix4().makeBasis(x, y, z).setPosition(centre);
    poses.push(mesh.matrixWorld.clone().multiply(local));
  }
  return poses;
}

function bindGeometry(mesh, firstBone, tail) {
  const shape = tail ? tailShape(mesh) : null;
  const geometry = mesh.geometry.clone();
  const position = geometry.getAttribute('position'), count = position.count;
  const normal = geometry.getAttribute('normal');
  const bones = new Uint16Array(count * 4), weights = new Float32Array(count * 4);
  if (!geometry.hasAttribute('color')) {
    geometry.setAttribute('color', new THREE.Float32BufferAttribute(new Float32Array(count * 3).fill(1), 3));
  }
  for (let i = 0; i < count; i++) {
    const ring = shape ? Math.floor(i / shape.stride) : 0;
    if (shape) {
      const p = shape.point(ring, i % shape.stride);
      const n = bendPoint(new THREE.Vector3().fromBufferAttribute(normal, i), shape.bend.x, shape.bend.y, ring / shape.tubularSegments);
      position.setXYZ(i, p.x, p.y, p.z);
      normal.setXYZ(i, n.x, n.y, n.z);
    }
    bones[i * 4] = firstBone + ring;
    weights[i * 4] = 1;
  }
  geometry.setAttribute('skinIndex', new THREE.Uint16BufferAttribute(bones, 4));
  geometry.setAttribute('skinWeight', new THREE.Float32BufferAttribute(weights, 4));
  return geometry.applyMatrix4(mesh.matrixWorld);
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
  // looking up), `stand` releasedBehave's wantStand (up on its feet, looking ahead). The eyes are clip()'s `shut`.
  const { walk, activity, st = 'route', speed = 0, clock = false, hop = null, up = false, play = null, stretch = false, wrap = false,
    tailUp = false, flank = false, pet = false, held = false, stand = false } = spec;
  const cat = { puppet, t: 0, st, h: 0, restLeft: 70, restDone: 0, eatT: spec.eatT ?? 0 }; // (#2938 `eatT`: the head down to the fish)
  puppet.initLife(seedOf(seed));
  let from = 0;
  if (flank) { from = 6; while (groomKind(puppet.lifeSeed, from + 1) !== 'flank') from += 6; }
  const scene = { now: () => OUTDOOR_CATS.epoch + (clock ? from + cat.t : 0), camera: { position: new THREE.Vector3() }, still: 1 };
  puppet.stand = puppet.wantStand = Number(walk || up);
  puppet.gaitAmp = Number(walk);
  puppet.gaitPhase = 0;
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
    puppet.pose = function (dt) { if (wrap) this.wantWrap = 1; if (tailUp) this.tailU = 1; pose.call(this, dt); };
  }
  if (pet || held || stand) {
    const pose = puppet.pose;
    let t = 0;
    puppet.pose = function (dt) {
      t += dt;
      if (stand) { this.wantStand = 1; this.stand = 1; this.head.rotation.set(0, 0, 0); }
      if (pet) {
        const rub = Math.sin(t * 2.6);
        this.head.rotation.set(-0.3, 0.25 * rub, 0.35 * rub);
        this.shoulder.rotation.set(0, 0, 0);
        this.tailGroup.rotation.y = 0.15 * Math.sin(t * 1.3);
      }
      if (held) {
        this.head.rotation.set(-0.4 + 0.05 * Math.sin(t * 0.9), 0.18 * Math.sin(t * 0.5), 0.08 * Math.sin(t * 0.7));
        this.shoulder.rotation.set(-1.15, 0, 0.12);
        this.leftShoulder.rotation.set(-1.15, 0, -0.12);
        this.tailGroup.rotation.y = 0.15 * Math.sin(t * 1.7);
      }
      pose.call(this, dt);
    };
  }
  return dt => {
    if (hop) cat.hop = hop(cat.t + dt);
    if (stretch) Object.assign(cat, { st: 'route', h: 0, restDone: CAT_LIFE.stretch.after, restLeft: Math.max(0, CAT_LIFE.stretch.secs - cat.t - dt) });
    OutdoorCats.prototype.animate.call(scene, cat, dt, walk, dt * speed, activity);
    puppet.object.updateMatrixWorld(true);
  };
}

/** A clip's length: three strides for a gait, its own cycle otherwise. */
export function clipSeconds(spec, size) {
  return spec.walk ? 3 * CAT_WALK.stride * size / spec.speed : spec.seconds ?? 2 * Math.PI / 2.3;
}

// #2956: a shut eye (src/cat.js: the eye and pupil hidden, the thin dark `shut` line shown; the rig has only the bones of the
// parts visible at bind time): the eye's lid pivot flattened to the line's height and the pupil stretched across the eye
const SHUT = CAT_SURFACE.shut.scale[1] / CAT_SURFACE.eye[1];

function shutEyes(puppet) {
  const kept = puppet.eyes.map(({ eye }) => [eye.scale.y, eye.children[1].scale.x]);
  for (const { eye } of puppet.eyes) { eye.scale.y *= SHUT; eye.children[1].scale.x = eye.children[0].scale.x; }
  puppet.object.updateMatrixWorld(true);
  return () => {
    puppet.eyes.forEach(({ eye }, i) => { eye.scale.y = kept[i][0]; eye.children[1].scale.x = kept[i][1]; });
    puppet.object.updateMatrixWorld(true);
  };
}

function clip(puppet, bones, matrices, spec, label = 'Kanel', seed = 'Kanel') {
  const duration = clipSeconds(spec, puppet.shape.size);
  const steps = Math.ceil(duration * RATE);
  const times = Array.from({ length: steps + 1 }, (_, frame) => duration * frame / steps);
  const data = bones.map(() => [[], [], []]);
  const p = new THREE.Vector3(), q = new THREE.Quaternion(), s = new THREE.Vector3();
  const previous = bones.map(() => new THREE.Quaternion());
  const animate = preview(puppet, spec, seed);
  // #2956 `shut`: true, the eyes shut the whole clip (asleep, hugged, petted); 'blink', heldBehave's blink (t % 4 < 0.15)
  const shutAt = spec.shut === 'blink' ? (t) => t % 4 < 0.15 : () => !!spec.shut;
  for (let frame = 0; frame < steps; frame++) {
    animate(frame ? duration / steps : 0);
    const open = shutAt(times[frame]) ? shutEyes(puppet) : null;
    matrices().forEach((value, i) => {
      value.decompose(p, q, s);
      if (frame && q.dot(previous[i]) < 0) q.set(-q.x, -q.y, -q.z, -q.w);
      previous[i].copy(q);
      data[i][0].push(...p.toArray()); data[i][1].push(...q.toArray()); data[i][2].push(...s.toArray());
    });
    open?.();
  }
  const tracks = bones.flatMap((bone, i) => KEYS.map(([name, Track], k) => {
    const dataSize = k === 1 ? 4 : 3;
    const values = data[i][k];
    values.push(...values.slice(0, dataSize));
    return new Track(`${bone.name}.${name}`, times, values);
  }));
  return new THREE.AnimationClip(`${label}_${spec.name}`, duration, tracks);
}

/** One outdoor cat of OUTDOOR_CATS.cats as a skinned mesh with `clips` sampled from the production puppet (#2344, #2654).
 *  `zone`: its export zone; `prefix`: its node names; `label`: the clip prefix (ASCII). */
export function catRig(catalogue, { zone, prefix, label, clips, formatVersion, nameMaterial, kitten = false }) {
  const breed = BREEDS.find(item => item.name === catalogue.breed);
  const coat = breed.coats.find(item => item.name === catalogue.coat);
  // The installed neutral GLB and this stock production fallback share the same validated primitive buffers.
  // #2937: `kitten` = the same cat re-proportioned (src/cat.js shapeOf(breed, true)); Miele keeps her painted tabby maps
  // (src/cat.js tabbyTextures) on the cloned coat and tail materials, so the GLB carries them with the vertex colours.
  const puppet = createCatPuppet(breed, coat, kitten, { loadModel: false });
  puppet.parts.hand.removeFromParent();
  preview(puppet, clips.find(c => !c.walk) ?? clips[0], catalogue.name)(0);
  const parts = [];
  puppet.object.traverseVisible(mesh => { if (mesh.isMesh) parts.push(mesh); });
  const tail = puppet.parts.tail;
  const matrices = () => parts.flatMap(part => part === tail ? tailPoses(part) : [part.matrixWorld]);
  const root = tag(new THREE.Group(), zone, 'zone', zone);
  root.userData.formatVersion = formatVersion;
  const baseBone = tag(new THREE.Bone(), `${prefix}-root`, 'part', zone);
  const references = matrices();
  const boneNames = parts.flatMap(part => part === tail
    ? Array(tailShape(part).tubularSegments + 1).fill(null)
    : [part.name === 'cat-nose' ? `${prefix}-nose` : part === puppet.parts.body ? `${prefix}-body` : null]);
  const bones = references.map((matrix, index) => {
    const bone = tag(new THREE.Bone(), boneNames[index] ?? `${prefix}-bone-${index + 1}`, 'part', zone);
    matrix.decompose(bone.position, bone.quaternion, bone.scale);
    baseBone.add(bone);
    return bone;
  });
  const materials = [], materialSlots = new Map(), groups = [], furSlots = [];
  let firstBone = 1; // the skeleton's common root is index zero
  const meshes = parts.map(part => {
    if (!materialSlots.has(part.material)) {
      const material = part.material.clone();
      material.transparent = false; material.opacity = 1; material.depthWrite = true;
      // Coat markings are the actual vertex colours on the body and head.
      material.vertexColors = true;
      const index = materials.length;
      materials.push(nameMaterial(material, `${prefix}-material-${index + 1}`));
      materialSlots.set(part.material, index);
      // #2921: the slot's coat shader state (src/catfur.js): strand and sheen strength (sphynx `naked`, 0 on the bare
      // nose, eyes and pupils) and whether its strands follow the bent tail tube instead of the lie of the coat
      const state = furState(part.material);
      furSlots.push(state ? [state.uCatFur.value.x, state.uCatFur.value.y, state.uCatTail.value.z] : [0, 0, 0]);
    }
    groups.push(materialSlots.get(part.material));
    const geometry = bindGeometry(part, firstBone, part === tail);
    firstBone += part === tail ? tailShape(part).tubularSegments + 1 : 1;
    return geometry;
  });
  const geometry = mergeGeometries(meshes, true);
  if (!geometry) throw Error(`Could not combine the production ${catalogue.name} geometry for skinning`);
  geometry.groups.forEach((group, i) => { group.materialIndex = groups[i]; });
  const mesh = tag(new THREE.SkinnedMesh(geometry, materials), `${prefix}-skinned`, 'interactive', zone);
  mesh.userData.source = `src/config.js OUTDOOR_CATS.cats (${catalogue.name}); src/cat.js createCatPuppet`;
  mesh.userData.name = catalogue.name;
  mesh.add(baseBone);
  root.add(mesh);
  root.updateMatrixWorld(true);
  mesh.bind(new THREE.Skeleton([baseBone, ...bones]));
  const animations = clips.map(spec => clip(puppet, bones, matrices, spec, label, catalogue.name));
  // #3192: the bones the life layer turns (src/cat.js live): the ears (p.ears' order, side -1 then +1), the head blob (the
  // ears' stimulus is taken in its frame), the tail's rings (root to tip, u = ring / segments) and the tip
  const partBones = new Map();
  let at = 0;
  for (const part of parts) {
    const n = part === tail ? tailShape(part).tubularSegments + 1 : 1;
    partBones.set(part, bones.slice(at, at + n).map(bone => bone.name));
    at += n;
  }
  const headBlob = puppet.parts.head.children.find(child => child.isMesh);
  const life = { ears: puppet.parts.ears.map(ear => partBones.get(ear)[0]), head: partBones.get(headBlob)[0],
    tail: partBones.get(tail), tip: partBones.get(puppet.parts.tip)[0] };
  return { root, animations, triangles: geometry.index.count / 3, size: puppet.shape.size, source: mesh.userData.source,
    fur: catFur(furSlots), life };
}

/** #2921: src/catfur.js for the Unreal coat master: CAT_LIFE.fur and, per material slot `<prefix>-material-<n>` (n - 1),
 *  [strand strength, sheen strength, tail]. `dir` stays in each part's local frame (x side, y up, z the cat's front). */
export function catFur(slots) {
  const F = CAT_LIFE.fur;
  return { source: 'src/catfur.js; src/config.js CAT_LIFE.fur', freq: F.freq, along: F.along, streak: F.streak, fade: [...F.fade],
    dir: [...F.dir], shine: F.shine, sheen: F.sheen, white: F.white, naked: F.naked, slots };
}

export function exportCourtyardCat(formatVersion, nameMaterial) {
  const catalogue = OUTDOOR_CATS.cats.find(cat => cat.name === 'Kanel');
  const { root, animations, triangles, source, fur } = catRig(catalogue, { zone: COURTYARD_CAT_ZONE, prefix: 'kanel', label: 'Kanel',
    clips: KANEL_CLIPS, formatVersion, nameMaterial });
  const route = catalogue.route.map(([x, z], i) => {
    const world = [x, Math.max(groundY(x, z), renderedTerrainY(x, z)), z];
    return { world, unreal: webToUnrealRounded(world), restSeconds: catalogue.rest[i] };
  });
  return { root, animations, triangles, rows: {
    version: 1, model: COURTYARD_CAT_ZONE, name: catalogue.name, breed: catalogue.breed, coat: catalogue.coat,
    area: catalogue.zone, speedCm: OUTDOOR_CATS.speed * 100, dryWeatherMax: OUTDOOR_CATS.rain, route,
    clips: animations.map(animation => ({ name: animation.name, seconds: animation.duration })), source, fur,
  } };
}
