// #2348: lying down, getting up and real sleep (src/avatarsleep.js, src/avatarmotion.js lieKeyframes / sequenceAt,
// src/ghosts.js animate), for Unreal.
//
//   node tools/unreal-engine/avatar-sleep.mjs [--check] [out-dir]
//
// writes tools/unreal-engine/avatar-sleep.json (the web's AVATAR_SLEEP numbers, when the get-up sequence hands over to
// the standing figure and reference samples of stepSleep) and, without --check, two clips of the web's own poses in the
// bed's frame for the retargeter: AvatarSleep_lieDown.glb (sitting -> legs up -> lying) and AvatarSleep_lieUp.glb back
// (build inputs for build_avatar_rig.py, not committed). The web's first leg down starts from wherever the figure stood
// and its last leg up ends where it stands next; Unreal blends those two from / to the live figure, so the clips hold the
// sitting station there.
import fs from 'node:fs/promises';
import path from 'node:path';
import { createHash } from 'node:crypto';
import { fileURLToPath } from 'node:url';
import * as THREE from 'three';
import { GLTFExporter } from 'three/examples/jsm/exporters/GLTFExporter.js';
import { buildAvatarModel } from '../buildavatarglb.mjs';
import { facing } from './avatar-lie.mjs'; // (#3228: the retargeter's facing)
import { Avatar } from '../../src/avatar.js';
import { AVATAR_SLEEP as S } from '../../src/config.js';
import { applyRestPose } from '../../src/remote-pose.js';
import { poseOlof } from '../../src/olof.js';
import { copyPose, mixPose, lieKeyframes, sequenceAt } from '../../src/avatarmotion.js';
import { newSleep, stepSleep } from '../../src/avatarsleep.js';

const root = fileURLToPath(new URL('../..', import.meta.url));
const inputs = ['tools/unreal-engine/avatar-sleep.mjs', 'tools/unreal-engine/avatar-lie.mjs', 'tools/buildavatarglb.mjs', 'src/avatar.js', 'src/avatarmotion.js', 'src/config.js', 'src/olof.js', 'src/remote-pose.js'];
const sha = (data) => createHash('sha256').update(data).digest('hex');
const FPS = 30;
const total = (a) => Math.round(a.reduce((s, v) => s + v, 0) * 1000) / 1000;
export const CLIPS = [{ name: 'lieDown', dir: 'down', seconds: total(S.down) }, { name: 'lieUp', dir: 'up', seconds: total(S.up) }];
/** The stations of each direction, from the web's own seated and lying poses. */
function stations(fig) {
  const collect = (n) => {
    fig.collectPose = true;
    applyRestPose(fig, n);
    fig.collectPose = false;
    return copyPose({}, fig.pendingPose);
  };
  const k = lieKeyframes(collect(1), collect(2));
  return { down: [k.sit, k.sit, k.legs, k.lie], up: [k.lie, k.legs, k.sit, k.sit] };
}

export function sleepClip(spec, bones) {
  const fig = new Avatar({}), keys = stations(fig)[spec.dir], out = {};
  const frames = Math.round(spec.seconds * FPS), times = [], quats = bones.map(() => []), pos = bones.map(() => []);
  for (let f = 0; f <= frames; f++) {
    const t = f * spec.seconds / frames, q = sequenceAt(spec.dir, t);
    poseOlof(fig, mixPose(out, keys[q.a], keys[q.b], q.e));
    times.push(t);
    bones.forEach((b, i) => { const [r, p] = facing(fig.bones[b.name]); quats[i].push(...r.toArray()); pos[i].push(...p.toArray()); });
  }
  const tracks = bones.flatMap((b, i) => [new THREE.QuaternionKeyframeTrack(`${b.name}.quaternion`, times, quats[i]),
    new THREE.VectorKeyframeTrack(`${b.name}.position`, times, pos[i])]);
  return new THREE.AnimationClip(spec.name, spec.seconds, tracks);
}

/** stepSleep with the random thresholds at their lower ends: what the eyes and the breath do over time. */
function samples() {
  const low = () => 0, s = newSleep(low), rows = [];
  let t = 0;
  for (const at of [5, S.eyes.after[0] + 1, S.eyes.after[0] + S.eyes.close + 1, S.eyes.after[0] + S.ramp + 1,
    S.eyes.after[0] + S.eyes.close + S.turn.first[0] + S.turn.move + 1]) {
    for (; t < at - 1e-9; t += 0.05) stepSleep(s, 0.05, true, low);
    rows.push({ t: at, eyes: Math.round(s.eyes * 1000) / 1000, depth: Math.round(s.depth * 1000) / 1000, roll: Math.round(s.roll * 1000) / 1000 });
  }
  return rows;
}

const hashes = async () => Object.fromEntries(await Promise.all(inputs.map(async (name) => [name, sha((await fs.readFile(path.join(root, name), 'utf8')).replaceAll('\r\n', '\n'))])));

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const args = process.argv.slice(2), check = args.includes('--check');
  const file = path.join(root, 'tools/unreal-engine/avatar-sleep.json');
  const text = JSON.stringify({ formatVersion: 1, writer: 'tools/unreal-engine/avatar-sleep.mjs', sleep: S,
    clips: CLIPS, upHandover: total(S.up.slice(0, -1)), samples: samples() }, null, 1) + '\n';
  if (check) {
    const old = await fs.readFile(file, 'utf8').catch(() => '');
    if (old.replaceAll('\r\n', '\n') !== text) { console.error('avatar-sleep.json is stale: node tools/unreal-engine/avatar-sleep.mjs'); process.exit(1); }
    console.log('avatar-sleep.json is current.');
  } else {
    await fs.writeFile(file, text);
    const dir = args.find((a) => !a.startsWith('--')) ?? path.join(root, 'unreal/Lunden/Saved/avatar-sleep');
    await fs.mkdir(dir, { recursive: true });
    for (const c of CLIPS) {
      const { scene, bones } = buildAvatarModel();
      const glb = await new GLTFExporter().parseAsync(scene, { binary: true, animations: [sleepClip(c, bones)] });
      const out = path.join(dir, `AvatarSleep_${c.name}.glb`);
      await fs.writeFile(out, Buffer.from(glb));
      await fs.writeFile(`${out}.json`, JSON.stringify({ glb: sha(Buffer.from(glb)), inputs: await hashes() }, null, 2) + '\n');
    }
    console.log(`wrote avatar-sleep.json and ${CLIPS.length} clips to ${dir}`);
  }
}
