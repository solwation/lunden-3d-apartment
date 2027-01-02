// #3530: one person from Foundry (src/foundry-people.js) laid on the looks' 15-bone skeleton (models/avatar-rigged.glb). The web's own
// code does the work: src/avatarhumanlook.js translates the look, src/avatarhuman.js poses the person on the figure. Here the figure stands
// at ease, and the person's skin is taken back to the bind pose through the figure's own bones. So the skeleton gives exactly the web's
// person when it stands, and close to it in other poses (the joints lie some centimetres apart). Used by avatar-person.mjs.
//
// - The figure's height scale is taken out (the person is built to the height), and its head bone's own scale too: Unreal puts both back.
// - Foundry's 56 bones become the 15: the follower gives spine, chest and upper chest .5, .8 and 1 of the torso's turn, and the neck .4 of
//   the head's, so those shares are the weights. Fingers bend by the morph targets that the earlier figure has, and the gaze is four more.
// - A skirt or a coat hangs on 72 joints that the web lays round the legs in every pose. `hung` ties each to the hips, thighs and knees so
//   that it comes as near those places as it can when the figure sits, walks and climbs.
import * as T from 'three';
import { Avatar } from '../../src/avatar.js';
import { AvatarHuman } from '../../src/avatarhuman.js';
import { humanRecipe } from '../../src/avatarhumanlook.js';
import { human, child, humanFace, skirtHanger, followPose, newTargets } from '../../src/foundry-people.js';
import { gripAngles } from '../../src/avatargrip.js';
import { HIP, NAMES, SHIN, THIGH, bindAt, poseOlof, seatedPose } from '../../src/olof.js';
import { AVATAR_GRIP } from '../../src/config.js';

const KINDS = { human, child };
export const GRIPS = ['cylinder', 'pistol', 'pinch', 'flat'];
export const EXPRESSIONS = ['smile', 'speech', 'blink', 'pucker'];
/** The ends of the eyes' reach (Foundry's gazeRange): [side, up] in radians. */
export const GAZE = { gaze_left: [.3, 0], gaze_right: [-.3, 0], gaze_up: [0, .2], gaze_down: [0, -.3] };
const TORSO = { hips: 0, spine: .5, chest: .8, upperChest: 1 };

/** A Foundry bone's share of each of the figure's. */
function shares(name) {
  if (name in TORSO) return TORSO[name] === 0 ? { hips: 1 } : TORSO[name] === 1 ? { torso: 1 } : { hips: 1 - TORSO[name], torso: TORSO[name] };
  if (name === 'neck') return { torso: .6, head: .4 };
  if (name === 'head' || /Eye/.test(name)) return { head: 1 };
  const s = name.startsWith('left') ? 'L' : 'R', part = name.replace(/^(left|right)/, '');
  if (part === 'Shoulder') return { torso: 1 };
  const own = { UpperArm: 'shoulder', LowerArm: 'elbow', UpperLeg: 'thigh', LowerLeg: 'knee', Foot: 'foot', Toes: 'foot' }[part];
  return { [(own ?? 'hand') + s]: 1 };
}

/** The free hand, bent as in avatar-parts.mjs: the relaxed grip and the mean of the uneven rest curl. */
function freeHand() {
  const a = gripAngles('relaxed'), R = AVATAR_GRIP.rest;
  for (let f = 0; f < 4; f++) for (let j = 0; j < 2; j++) a[f * 2 + j] += R.extra[f][j];
  for (let j = 0; j < 2; j++) a[8 + j] += R.thumb[j];
  return a;
}

export function dress(look, options = {}) {
  const recipe = humanRecipe(look);
  if (recipe.gaps.length) throw new Error('avatar-person: the release lacks ' + recipe.gaps);
  const avatar = new Avatar(look), person = avatar.human = new AvatarHuman(avatar, recipe);
  const { root } = KINDS[recipe.kind]({ ...recipe.options, skeleton: 'humanoid', expressions: 'live', ...options });
  if (root.userData.skirt) avatar.closeUp = true; // (its skirt is laid anew for every pose)
  avatar.handFree = [0, 0]; // the wrists exactly on the figure's own, not out of the clothes
  person.attach({ root, face: humanFace(root), skirtHanger, followPose, newTargets, lightShader() {} });
  return { avatar, person, root, recipe };
}

const curl = (avatar, side, angles) => { const u = avatar.material.userData.u.uFing.value; for (let f = 0; f < 5; f++) u[side * 5 + f].set(angles[f * 2], angles[f * 2 + 1]); };
/** Both hands free, as the meshes have them without a grip. */
export const freeHands = (avatar) => { for (const side of [0, 1]) curl(avatar, side, freeHand()); };

/** Where a mesh's vertices and normals are as the person stands now, in the figure's own frame before its height scale. */
export function drawn(mesh, avatar) {
  const { position, normal, skinIndex, skinWeight } = mesh.geometry.attributes, n = position.count, pos = new Float64Array(3 * n), nor = new Float64Array(3 * n);
  const to = avatar.object.matrixWorld.clone().invert(), bones = mesh.skeleton.bones.map((b, j) => new T.Matrix4().multiplyMatrices(to, b.matrixWorld).multiply(mesh.skeleton.boneInverses[j]).multiply(mesh.bindMatrix).elements);
  const P = mesh.geometry.morphAttributes.position ?? [], N = mesh.geometry.morphAttributes.normal ?? [], on = P.map((_, m) => m).filter((m) => mesh.morphTargetInfluences[m]), M = new Float64Array(12), p = [0, 0, 0], q = [0, 0, 0];
  for (let i = 0; i < n; i++) {
    for (let c = 0; c < 3; c++) {
      p[c] = position.array[3 * i + c]; q[c] = normal.array[3 * i + c];
      for (const m of on) { p[c] += mesh.morphTargetInfluences[m] * P[m].array[3 * i + c]; if (N[m]) q[c] += mesh.morphTargetInfluences[m] * N[m].array[3 * i + c]; }
    }
    M.fill(0);
    let sum = 0;
    for (let k = 0; k < 4; k++) { const w = skinWeight.getComponent(i, k), e = bones[skinIndex.getComponent(i, k)]; if (w) { sum += w; for (let c = 0; c < 4; c++) for (let r = 0; r < 3; r++) M[3 * c + r] += w * e[4 * c + r]; } }
    for (let r = 0; r < 3; r++) {
      pos[3 * i + r] = (M[r] * p[0] + M[3 + r] * p[1] + M[6 + r] * p[2] + M[9 + r]) / sum;
      q[r + 3] = M[r] * q[0] + M[3 + r] * q[1] + M[6 + r] * q[2];
    }
    const l = Math.hypot(q[3], q[4], q[5]) || 1;
    for (let r = 0; r < 3; r++) nor[3 * i + r] = q[r + 3] / l;
  }
  return { pos, nor };
}

/** The mesh's ties on the 15 bones: { joints, weights }, four each, in NAMES' order. */
export function ties(mesh, hanging = {}) {
  const { skinIndex, skinWeight } = mesh.geometry.attributes, n = skinIndex.count, joints = new Uint16Array(4 * n), weights = new Float32Array(4 * n);
  const of = mesh.skeleton.bones.map((b) => Object.entries(hanging[b.name] ?? shares(b.name)).map(([name, v]) => [NAMES.indexOf(name), v])), sum = new Float64Array(NAMES.length);
  for (let i = 0; i < n; i++) {
    sum.fill(0);
    for (let k = 0; k < 4; k++) { const w = skinWeight.getComponent(i, k); if (w) for (const [j, v] of of[skinIndex.getComponent(i, k)]) sum[j] += w * v; }
    const best = [...sum.keys()].filter((j) => sum[j] > .002).sort((a, b) => sum[b] - sum[a] || a - b).slice(0, 4), total = best.reduce((t, j) => t + sum[j], 0);
    best.forEach((j, k) => { joints[4 * i + k] = j; weights[4 * i + k] = sum[j] / total; });
  }
  return { joints, weights };
}

/** How the figure stands at ease: knees and elbows a little bent, the ankles at their bind height. [bone, turn about x in radians]. */
const EASE = { thigh: -.08, knee: .164, foot: -.084, shoulder: -.015, elbow: -.036 };
/** Every bone of the figure at its bind place, or standing at ease. */
export function stand(avatar, ease = EASE) {
  for (const name of NAMES) {
    const bone = avatar.bones[name], parent = NAMES.includes(bone.parent?.name) ? bindAt(bone.parent.name) : new T.Vector3();
    bone.position.copy(bindAt(name)).sub(parent); // (a new figure has already drawn a breath)
    bone.rotation.set(ease[name.replace(/[LR]$/, '')] ?? 0, 0, 0);
  }
  avatar.bones.hips.position.y = HIP - THIGH * (1 - Math.cos(ease.thigh ?? 0)) - SHIN * (1 - Math.cos((ease.thigh ?? 0) + (ease.knee ?? 0)));
  avatar.object.updateMatrixWorld(true);
}
/** Each bone's move from the bind pose to how the figure stands now, in its own frame. */
export const boneMoves = (avatar) => {
  const inverse = avatar.object.matrixWorld.clone().invert();
  return NAMES.map((name) => { const b = bindAt(name); return new T.Matrix4().multiplyMatrices(inverse, avatar.bones[name].matrixWorld).multiply(new T.Matrix4().makeTranslation(-b.x, -b.y, -b.z)); });
};

/** The joints of a skirt or a coat's tails as shares of the figure's bones: { Skirt0_0: { hips: 1 }, … }, by least squares over some poses. The
 * web's cloth goes round whichever leg is foremost, which no fixed share can. So each side goes with its own leg, and looks at the poses in which
 * that leg presses on it: in front when it is lifted, behind when it is stretched back. */
function hung(avatar, person, root) {
  const joints = []; root.traverse((o) => { if (o.isBone && /^Skirt\d/.test(o.name)) joints.push(o); });
  if (!joints.length) return {};
  const k = avatar.object.scale.y, rise = person.follow.taller / k, bones = avatar.bones, v = new T.Vector3(), legs = (side, thigh, knee) => () => { stand(avatar); bones['thigh' + side].rotation.x = thigh; bones['knee' + side].rotation.x = knee; };
  const poses = [() => stand(avatar), () => poseOlof(avatar, seatedPose(.45 / k)), legs('L', -.45, .15), legs('L', -1, 1), legs('L', .35, .45), legs('R', -.45, .15), legs('R', -1, 1), legs('R', .35, .45)], FRONT = { L: [2, 3], R: [5, 6] }, BACK = { L: [4], R: [7] };
  const seen = poses.map((pose, at) => {
    pose(); avatar.object.updateMatrixWorld(true); person.sync(); avatar.object.updateMatrixWorld(true);
    const to = avatar.object.matrixWorld.clone().invert(), moves = boneMoves(avatar);
    // (Unreal lowers a seated figure by `rise`, so there the cloth has to be that much higher)
    return { moves: Object.fromEntries(NAMES.map((n, j) => [n, moves[j]])), at: joints.map((o) => { v.setFromMatrixPosition(o.matrixWorld).applyMatrix4(to); return v.clone().setY(v.y + (at === 1 ? rise : 0)); }) };
  });
  const out = {}, M = new T.Matrix4(), columns = 1 + Math.max(...joints.map((o) => +o.name.split('_')[1]));
  for (const [n, joint] of joints.entries()) {
    const turn = 2 * Math.PI * joint.name.split('_')[1] / columns, aside = Math.sin(turn), ahead = -Math.cos(turn), left = T.MathUtils.smoothstep(aside, -.5, .5), side = aside > 0 ? 'L' : 'R';
    const own = [0, 1, ...Math.abs(aside) < .1 ? [] : [...ahead > -.1 ? FRONT[side] : [], ...ahead < .1 ? BACK[side] : []]].map((q) => seen[q]);
    const both = (part, moves) => { const e = new T.Matrix4(); for (let c = 0; c < 16; c++) e.elements[c] = left * moves[part + 'L'].elements[c] + (1 - left) * moves[part + 'R'].elements[c]; return e; }, carry = own.map(({ moves }) => [moves.hips, both('thigh', moves), both('knee', moves)]);
    let w = [1, 0, 0];
    for (let round = 0; round < 12; round++) {
      const e = M.elements.fill(0); w.forEach((share, j) => { for (let c = 0; c < 16; c++) e[c] += share * carry[0][j].elements[c]; });
      const p = own[0].at[n].clone().applyMatrix4(M.invert()), A = carry.map((row) => row.map((m) => p.clone().applyMatrix4(m))), G = [0, 1, 2].map((a) => [0, 1, 2].map((b) => A.reduce((s, row) => s + row[a].dot(row[b]), a === b ? 1e-4 : 0))), h = [0, 1, 2].map((a) => A.reduce((s, row, q) => s + row[a].dot(own[q].at[n]), 0));
      // shares from 0 up that add to 1: two at a time give to each other whatever helps
      for (let pass = 0; pass < 100; pass++) for (let a = 0; a < 3; a++) for (let b = 0; b < a; b++) {
        const slope = (q) => G[q].reduce((s, g, j) => s + g * w[j], 0) - h[q], d = Math.min(w[b], Math.max(-w[a], (slope(b) - slope(a)) / (G[a][a] + G[b][b] - 2 * G[a][b]))); w[a] += d; w[b] -= d;
      }
    }
    out[joint.name] = Object.fromEntries([['hips', w[0]], ['thighL', left * w[1]], ['thighR', (1 - left) * w[1]], ['kneeL', left * w[2]], ['kneeR', (1 - left) * w[2]]].filter(([, share]) => share > .01));
  }
  return out;
}

/** The player's walk at its widest in Unreal (1.6 m/s, tests/capture_avatar_looks.py CODE:walk), for the cloth that hangs: [thigh, knee] of the leg in front and of the one behind, in radians. */
export const STRIDE = { ahead: [-.75, .2], behind: [.5, .6] };
export function stride(avatar, side) {
  stand(avatar);
  for (const [s, [thigh, knee]] of [[side, STRIDE.ahead], [side === 'L' ? 'R' : 'L', STRIDE.behind]]) { avatar.bones['thigh' + s].rotation.x = thigh; avatar.bones['knee' + s].rotation.x = knee; }
  avatar.object.updateMatrixWorld(true);
}

/**
 * `look` as meshes on the skeleton: { parts: { name: { pos, nor, joints, weights, geometry, material } }, moves: { morph: { name: { pos, nor } } } }.
 * `names`: the parts; `live`: also the morph targets of face, gaze and grips; `strides`: also how the hanging cloth goes round the legs in a
 * long step with the left or the right leg in front (stride_l, stride_r), which its shares of the legs cannot give.
 */
export function bake(look, { names, live = false, strides = false, options, add } = {}) {
  const { avatar, person, root, recipe } = dress(look, options), head = avatar.bones.head.scale.y;
  const hanging = hung(avatar, person, root);
  add?.(root); // more meshes on the person's own skeleton (avatar-person-pieces.mjs)
  stand(avatar);
  const meshes = Object.fromEntries(names.map((name) => [name, root.getObjectByName(name)]).filter(([, m]) => m));
  const tied = Object.fromEntries(Object.entries(meshes).map(([name, mesh]) => [name, ties(mesh, hanging)]));
  const atEase = boneMoves(avatar); // (with the head bone's own scale)
  const shape = (moved = atEase) => {
    person.sync(); avatar.object.updateMatrixWorld(true);
    return Object.fromEntries(Object.entries(meshes).map(([name, mesh]) => {
      const { pos, nor } = drawn(mesh, avatar), { joints, weights } = tied[name];
      const M = new T.Matrix4(), v = new T.Vector3(); // back to the bind pose: what the skeleton does to each vertex, undone
      for (let i = 0; i < pos.length / 3; i++) {
        const e = M.elements.fill(0);
        for (let k = 0; k < 4; k++) { const w = weights[4 * i + k]; if (w) for (let c = 0; c < 16; c++) e[c] += w * moved[joints[4 * i + k]].elements[c]; }
        M.invert(); v.fromArray(pos, 3 * i).applyMatrix4(M).toArray(pos, 3 * i); v.fromArray(nor, 3 * i).transformDirection(M).toArray(nor, 3 * i);
      }
      return [name, { pos, nor }];
    }));
  };
  const u = avatar.material.userData.u, still = () => freeHands(avatar);
  still();
  const rest = shape(), moves = {};
  const less = (now) => Object.fromEntries(Object.entries(now).map(([name, { pos, nor }]) => [name, { pos: pos.map((v, i) => v - rest[name].pos[i]), nor: nor.map((v, i) => v - rest[name].nor[i]) }]));
  if (live) {
    for (const grip of GRIPS) { curl(avatar, 1, gripAngles(grip)); moves['grip_' + grip] = less(shape()); }
    still();
    const express = person.express; person.express = () => {}; // the face is set here
    for (const name of EXPRESSIONS) { person.face.set({ [name]: 1 }); moves[name] = less(shape()); person.face.set({ [name]: 0 }); }
    for (const [name, [side, up]] of Object.entries(GAZE)) { person.face.look(side, up); moves[name] = less(shape()); }
    person.face.look(0, 0); person.express = express;
  }
  if (strides) for (const side of ['L', 'R']) {
    stride(avatar, side); const now = less(shape(boneMoves(avatar)));
    for (const [name, mesh] of Object.entries(meshes)) { // only what hangs; the rest keeps to its bones
      const { skinIndex, skinWeight } = mesh.geometry.attributes, hangs = mesh.skeleton.bones.map((b) => +/^Skirt\d/.test(b.name));
      for (let i = 0; i < skinIndex.count; i++) { let w = 0; for (let k = 0; k < 4; k++) w += skinWeight.getComponent(i, k) * hangs[skinIndex.getComponent(i, k)]; for (const d of Object.values(now[name])) for (let c = 0; c < 3; c++) d[3 * i + c] *= w; }
    }
    moves['stride_' + side.toLowerCase()] = now;
  }
  u.uBlink.value = 0;
  const parts = Object.fromEntries(Object.entries(meshes).map(([name, mesh]) => [name, { ...rest[name], ...tied[name], geometry: mesh.geometry, material: mesh.material }]));
  avatar.dispose();
  return { parts, moves, recipe, skeleton: Object.values(meshes)[0].skeleton, scale: avatar.object.scale.y, head, rise: person.follow.taller / avatar.object.scale.y };
}
