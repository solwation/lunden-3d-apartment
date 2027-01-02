// The squirrel (#3553): Realism Foundry 3D's body, coat and 25 joints (realism-foundry-3d/squirrel.js, updated only with Foundry's sync.js).
// Here are only what the home chooses: each animal's own colours and width (SQUIRRELS.animals), its winter coat, and the five movements.
import * as THREE from 'three';
import * as SkeletonUtils from 'three/addons/utils/SkeletonUtils.js';
import { squirrel } from './realism-foundry-3d/squirrel.js';
import { squirrelRigGeometry } from './realism-foundry-3d/squirrel-coat.js';
import { SQUIRREL_COAT as W } from './config.js';

const looks = new Map(), C0 = new THREE.Color(), C1 = new THREE.Color();
const towards = (hex, to) => C0.setHex(hex).lerp(C1.setHex(to), W.share).getHex();
/** The winter coat is on in the months round the snow (the squirrels stay in while it lies). */
export const winterCoat = (month) => W.months.includes(month);
/** One animal's coat, near or `far`, shared by everyone with the same look. */
export function squirrelGeometry(spec, far = false, winter = false) {
  const look = winter ? { ...spec, color: towards(spec.color, W.color), tail: towards(spec.tail, W.tail), winter: true } : spec;
  const key = [look.color, look.belly, look.tail, look.tip, look.width, far, winter].join();
  if (!looks.has(key)) looks.set(key, squirrelRigGeometry(look, far));
  return looks.get(key);
}

let figure, clips;
/** A squirrel of its own on a skeleton, standing at the ground with its nose along +z: { root, mesh, bones } (by name). */
export function squirrelFigure(spec) {
  if (!figure) { figure = squirrel({ detail: 'light' }); figure.mesh.geometry.dispose(); figure.root.position.set(0, 0, 0); }
  figure.mesh.geometry = squirrelGeometry(spec);
  const root = SkeletonUtils.clone(figure.root), bones = {}; let mesh;
  root.traverse((o) => { if (o.isBone) bones[o.name] = o; else if (o.isSkinnedMesh) mesh = o; });
  mesh.material = new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.85, metalness: 0.05 });
  return { root, mesh, bones };
}

/** The movements: idle, run, flick, climb and eat. The life on top of them is in squirrellife.js. */
export function squirrelClips() {
  if (clips) return clips;
  const axes = { x: new THREE.Vector3(1, 0, 0), y: new THREE.Vector3(0, 1, 0) };
  const rotate = (name, axis, times, angles) => new THREE.QuaternionKeyframeTrack('Joint_' + name + '.quaternion', times,
    angles.flatMap((a) => new THREE.Quaternion().setFromAxisAngle(axes[axis], a).toArray()));
  const gait = (name, duration, strength) => {
    const times = Array.from({ length: 9 }, (_, i) => i * duration / 8), at = (phase, k) => times.map((t) => Math.sin(t / duration * Math.PI * 2 + phase) * k);
    return new THREE.AnimationClip(name, duration, [...[['Arm_L', 0], ['Arm_R', .3], ['Thigh_L', Math.PI], ['Thigh_R', Math.PI + .3]].map(([limb, phase]) => rotate(limb, 'x', times, at(phase, strength))),
      rotate('Tail_1', 'x', times, at(0, .08))]);
  };
  // (the game sits the whole animal up round its haunch, and the nut is its own: eating only lifts the paws and nods the head)
  const nibble = [0, .3, .6, .9, 1.2], lift = [-1.7, -1.78, -1.7, -1.78, -1.7];
  return clips = [
    new THREE.AnimationClip('idle', 2, [rotate('Tail_0', 'y', [0, .5, 1, 1.5, 2], [0, .06, 0, -.06, 0])]),
    gait('run', .4, .4),
    new THREE.AnimationClip('flick', .6, [rotate('Tail_0', 'x', [0, .15, .3, .6], [0, -.12, .08, 0]), rotate('Tail_3', 'x', [0, .15, .3, .6], [0, -.18, .10, 0])]),
    gait('climb', .35, .5),
    new THREE.AnimationClip('eat', 1.2, [rotate('Arm_L', 'x', nibble, lift), rotate('Arm_R', 'x', nibble, lift), rotate('Head', 'x', nibble, [.04, .08, .04, .08, .04])]),
  ];
}
