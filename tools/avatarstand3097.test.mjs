// #3097: a figure standing still has straight legs under an upright body, both soles down, and blends into and out of the walk.
// node --test tools/avatarstand3097.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import * as THREE from 'three';
import { Avatar } from '../src/avatar.js';
import { AVATAR_GAIT, avatarLook } from '../src/config.js';

const ORIGIN = new THREE.Quaternion(), deg = THREE.MathUtils.radToDeg;
const made = (look) => new Avatar({ ...avatarLook('3097'), ...look });
/** Knee bends (degrees), the joints in the figure's frame (m, adult scale) and the worst distance of an ankle from its place on the floor. */
function read(av) {
  av.object.updateMatrixWorld(true);
  const at = (n) => av.mesh.worldToLocal(av.bones[n].getWorldPosition(new THREE.Vector3())), feet = ['footL', 'footR'].map(at);
  return { knees: ['kneeL', 'kneeR'].map((n) => deg(av.bones[n].quaternion.angleTo(ORIGIN))), hips: at('hips'), head: at('head'), feet, off: Math.max(...feet.map((f) => Math.abs(f.y - 0.05))) };
}

test('standing: straight knees, the head over the hips over the ankles, at every height and build', () => {
  for (const look of [{ height: 175 }, { height: 200, build: 8 }, { height: 145, build: 1 }, { height: 130 }, { height: 100 }]) {
    const av = made(look); av.update(0, {});
    const p = read(av), name = JSON.stringify(look);
    for (const k of p.knees) assert(k > 2 && k < 13, `${name}: knee ${k.toFixed(1)}`);
    assert(Math.abs(p.hips.z - p.feet[0].z) < 0.011 && Math.abs(p.head.z - p.hips.z) < 0.02, name);
    assert(p.off < 0.001, `${name}: ankle ${p.off}`);
  }
});

test('the living rest keeps both soles down and never locks a knee', () => {
  const av = made({ height: 175 }); av.idleSeed = 'a'; let worst = 0, least = 99, most = 0;
  for (let t = 0; t < 40; t += 1 / 60) { av.update(1 / 60, {}); const p = read(av); worst = Math.max(worst, p.off); least = Math.min(least, ...p.knees); most = Math.max(most, Math.min(...p.knees)); }
  assert(worst < 0.002, `ankle ${worst}`); assert(least > 2, `knee ${least}`); assert(most < 16, `the straighter knee ${most}`);
});

test('the walk is untouched and the hips move evenly between standing and walking', () => {
  const av = made({ height: 175 }); let last = null, jump = 0; const walk = [];
  for (let i = 0; i < 420; i++) {
    av.update(1 / 60, { speed: i > 60 && i < 300 ? 1.4 : 0 });
    const y = av.bones.hips.position.y; if (last !== null) jump = Math.max(jump, Math.abs(y - last)); last = y;
    if (i > 200 && i < 300) walk.push(av.bones.hips.position.y);
  }
  assert(Math.max(...walk) < 0.885, `walking hips ${Math.max(...walk)}`); assert(AVATAR_GAIT.reach < 1);
  assert(jump < 0.012, `hips jump ${jump}`);
});
