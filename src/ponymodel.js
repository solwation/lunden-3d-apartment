// The ponies in the paddock (#3558): Realism Foundry 3D's pony, its coats, rugs, 22 joints and walk (realism-foundry-3d/pony.js, updated only with
// Foundry's sync.js). Here are only which coat and rug each of ours has (PADDOCK.pony.animals), the home's four calm movements, and the wind
// and the flies on the shared coat (src/ponymotion.js says how much).
import * as THREE from 'three';
import { pony } from './realism-foundry-3d/pony.js';
import { PONY_MOTION as PM } from './config.js';

const AXIS = { x: new THREE.Vector3(1, 0, 0), y: new THREE.Vector3(0, 1, 0) };
const turn = (joint, axis, times, angles) => new THREE.QuaternionKeyframeTrack(`Joint_${joint}.quaternion`, times, angles.flatMap((a) => new THREE.Quaternion().setFromAxisAngle(AXIS[axis], a).toArray()));
/** What a pony does while it stands, grazes, watches or is patted. Its walk is Foundry's. */
const calm = () => [
  new THREE.AnimationClip('idle', 2, [turn('Tail_Base', 'y', [0, .5, 1, 1.5, 2], [0, .18, 0, -.18, 0]), turn('Ear_L', 'x', [0, .2, .4, 2], [0, .12, 0, 0])]),
  new THREE.AnimationClip('graze', 2.5, [turn('Neck', 'x', [0, .6, 1.2, 1.8, 2.5], [1.55, 1.58, 1.55, 1.58, 1.55]), turn('Head', 'x', [0, .6, 1.2, 1.8, 2.5], [-.85, -.87, -.85, -.87, -.85])]),
  new THREE.AnimationClip('watch', 1.5, [turn('Neck', 'x', [0, 1.5], [-.06, -.06]), turn('Head', 'y', [0, .5, 1, 1.5], [0, .14, -.14, 0])]),
  new THREE.AnimationClip('pet', 1, [turn('Neck', 'x', [0, .3, .7, 1], [.25, .2, .28, .25]), turn('Head', 'y', [0, .3, .7, 1], [.1, .16, .08, .1]), turn('Ear_R', 'x', [0, .3, .7, 1], [0, -.15, 0, 0])]),
];

/** Marks Foundry's coat for the wind and the flies: aHair = 0 coat, 1 mane, forelock, tail and points, 2 eyes, hooves, star and muzzle. Foundry paints
 *  the points in shades of one colour; `accent` is that colour. */
function marked(g, { coat, accent }) {
  const c = g.attributes.color, hair = new Float32Array(c.count), A = new THREE.Color(accent), C = new THREE.Color(coat), dark = new THREE.Color(0x151413);
  const shades = (i, of, lo, hi) => { const k = c.getY(i) / of.g; return k > lo && k < hi && Math.abs(c.getX(i) - k * of.r) < 1e-3 && Math.abs(c.getZ(i) - k * of.b) < 1e-3; };
  for (let i = 0; i < c.count; i++) hair[i] = Math.hypot(c.getX(i) - dark.r, c.getY(i) - dark.g, c.getZ(i) - dark.b) < 1e-5 ? 2 : shades(i, A, .78, 1.22) ? 1 : shades(i, C, .7, 1.22) ? 0 : 2;
  g.setAttribute('aHair', new THREE.BufferAttribute(hair, 1));
  return g;
}

/** #2127: the wind in the mane (`uPonyMane`: offset x, z in m, ripple m, seconds) and a fly's shiver (`uPonyTwitch`: place, m), both before the
 *  joints move the coat, so the mane rides on the neck. The tail and the legs have their own movement. */
export function patchPonyMotion(material) {
  const u = { uPonyMane: { value: new THREE.Vector4() }, uPonyTwitch: { value: new THREE.Vector4() } };
  material.onBeforeCompile = (sh) => {
    Object.assign(sh.uniforms, u);
    sh.vertexShader = sh.vertexShader
      .replace('#include <common>', `#include <common>
        attribute float aHair; uniform vec4 uPonyMane; uniform vec4 uPonyTwitch;`)
      .replace('#include <begin_vertex>', `#include <begin_vertex>
        {
          float hair = step(0.5, aHair) * step(aHair, 1.5) * step(1.15, position.y) * step(0.35, position.z);
          float rip = sin(uPonyMane.w * 6.3 + position.z * 15.0) , rip2 = cos(uPonyMane.w * 4.7 + position.z * 11.0 + position.y * 7.0);
          transformed.xz += hair * (uPonyMane.xy + uPonyMane.z * vec2(rip, rip2));
          transformed.y += hair * 0.25 * length(uPonyMane.xy);
          vec3 dv = position - uPonyTwitch.xyz;
          transformed += objectNormal * (step(aHair, 0.5) * uPonyTwitch.w * exp(-dot(dv, dv) / ${(PM.flies.radius ** 2).toFixed(4)}) * sin(uPonyMane.w * 55.0));
        }`);
  };
  material.customProgramCacheKey = () => 'pony-motion-2127';
  return u;
}

/** One of PADDOCK.pony.animals, standing with its nose along +z and its hooves at y = 0: { object, skinnedMesh, rug, animations, bones (by name), light, full }.
 *  `light` / `full`: Foundry's two bodies on the same joints; the full one is made the first time it is asked for. */
export function ponyFigure(animal, detail = 'light') {
  const make = (d) => pony({ coat: animal.look, blanket: animal.rug, pose: 'walk', detail: d });
  const { root: object, body: skinnedMesh, skeleton } = make(detail), rug = object.getObjectByName('WinterBlanket');
  const animations = [object.animations[0], ...calm()], bones = Object.fromEntries(skeleton.bones.map((b) => [b.name, b]));
  object.animations = []; for (const b of skeleton.bones) b.quaternion.identity(); object.updateMatrixWorld(true);
  const bodies = { [detail]: marked(skinnedMesh.geometry, animal) }, body = (d) => bodies[d] ??= marked(make(d).body.geometry, animal);
  return { object, skinnedMesh, rug, animations, bones, get light() { return body('light'); }, get full() { return body('full'); } };
}
