// #2707: the web's swimming and diving figure (src/avatar.js swimHand / swimFoot / swimLean, SWIM.avatar, SWIM.dive.avatar)
// baked into four looping clips for Unreal's existing Web-to-Mannequin retargeter (as avatar-lie.mjs bakes the lying pose):
//   tread       treading water   (stroke 0, dive 0)      stroke       crawling          (stroke 1, dive 0)
//   diveTread   still under water (stroke 0, dive 1)     diveStroke   swimming under it (stroke 1, dive 1)
// Each clip is the web's own Avatar.update run headless at that steady state, one whole period of its motions long (the
// stroke's 0.8 Hz with the kick's 2.2 Hz: 5 s; the sculling's 0.55 Hz with the slow kick's 0.88 Hz: 100/11 s), so it loops.
// ABP_LundenAvatar blends them by the eased amounts BP_LundenPeer computes like the web (swimAmt, strokeAmt, diveAmt).
// Also writes tools/unreal-engine/swim-pose.json: the clips' water lines (the web's swimLine, figure frame, metres) and the
// numbers the receiver needs (src/ghosts.js swimProbe / sink, the eases); --check fails when the web inputs changed.
// #3036: also the swim stroke with the jump button (avatar.js swimStroke / kickHand / kickMix): two one-shot clips, one stroke
// from its start (kickT 0) to SWIM.kick.avatar.time at the surface and under it, which ABP_LundenAvatar evaluates at the
// figure's KickT and mixes in by kickMix; what makes others see a stroke (ghosts.js: the jump in the speed through the water);
// the stroke tempo's clamp (swimPhase: strokeHz x clamp(speed / SWIM.speed, 0.6, 1.4)); and the diving mask (SWIM.dive.mask).
//   node tools/unreal-engine/swim-pose.mjs [--check] [out-dir]
import fs from 'node:fs/promises';
import path from 'node:path';
import { createHash } from 'node:crypto';
import { fileURLToPath } from 'node:url';
import * as THREE from 'three';
import { GLTFExporter } from 'three/examples/jsm/exporters/GLTFExporter.js';
import { buildAvatarModel } from '../buildavatarglb.mjs';
import { Avatar } from '../../src/avatar.js';
import { SWIM, WALK, PVP_RIFLE_HEAD } from '../../src/config.js';

const root = fileURLToPath(new URL('../..', import.meta.url));
const inputs = ['tools/unreal-engine/swim-pose.mjs', 'tools/buildavatarglb.mjs', 'src/avatar.js', 'src/config.js', 'src/olof.js', 'src/ghosts.js'];
const sha = (data) => createHash('sha256').update(data).digest('hex');
const SW = SWIM.avatar, DV = SWIM.dive.avatar, KA = SWIM.kick.avatar;
const FPS = 30;
const STROKE_S = 5, TREAD_S = 100 / 11; // (whole periods: see above)
export const CLIPS = [
  { name: 'tread', stroke: 0, dive: 0, seconds: TREAD_S },
  { name: 'stroke', stroke: 1, dive: 0, seconds: STROKE_S },
  { name: 'diveTread', stroke: 0, dive: 1, seconds: TREAD_S },
  { name: 'diveStroke', stroke: 1, dive: 1, seconds: STROKE_S },
];
// #3036: one swim stroke (the jump button) while crawling, at the surface and under it (one-shot, KA.time long)
export const KICKS = [
  { name: 'kick', stroke: 1, dive: 0, seconds: KA.time, kick: true },
  { name: 'diveKick', stroke: 1, dive: 1, seconds: KA.time, kick: true },
];
const RATE = [0.6, 1.4]; // (avatar.js update: swimPhase's clamp of speed / SWIM.speed)

// #3228: the retargeter measures each source bone against IK_LundenWeb's rest (models/avatar-rigged.glb), which faces the
// other way: half a turn round the vertical. A bone exported as the web has it therefore reached the Mannequin with that half
// turn on top: the pelvis and spine turned round, so the figure lay on its back with its shoulders swapped while the arms kept
// their global directions (the hands crossed). Every bone is exported as its web rotation followed by the same half turn in
// its own frame (global R -> R H): the figure stands where it did, and the retargeter's rotation against its rest is the web's.
// In local terms the hips get q H, every other bone H^-1 q H, and positions H^-1 p.
const HALF = new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(0, 1, 0), Math.PI);
const HALF_BACK = HALF.clone().invert();
function facing(fig, name) {
  const bone = fig.bones[name];
  if (name === 'hips') return [bone.quaternion.clone().multiply(HALF), bone.position.clone()];
  return [HALF_BACK.clone().multiply(bone.quaternion).multiply(HALF), bone.position.clone().applyQuaternion(HALF_BACK)];
}

/** One clip: the web figure settled at the clip's state, then one period sampled into tracks on the export skeleton. */
export function swimClip(spec, bones) {
  const fig = new Avatar({});
  const speed = spec.stroke ? SWIM.speed : 0;
  for (let i = 0; i < 6 * FPS; i++) fig.update(1 / FPS, { swim: true, speed, dive: spec.dive }); // (the eases settle)
  if (spec.kick) fig.swimStroke(); // #3036: kickT 0, the stroke's start
  const frames = Math.round(spec.seconds * FPS), times = [], quats = bones.map(() => []), pos = bones.map(() => []), lines = [];
  for (let f = 0; f <= frames; f++) {
    if (f) fig.update(spec.seconds / frames, { swim: true, speed, dive: spec.dive });
    times.push(f * spec.seconds / frames);
    bones.forEach((b, i) => { const [q, p] = facing(fig, b.name); quats[i].push(...q.toArray()); pos[i].push(...p.toArray()); });
    lines.push(fig.swimLine);
  }
  const tracks = bones.flatMap((b, i) => {
    const keys = [new THREE.QuaternionKeyframeTrack(`${b.name}.quaternion`, times, quats[i])];
    keys.push(new THREE.VectorKeyframeTrack(`${b.name}.position`, times, pos[i]));
    return keys;
  });
  const settled = { swimAmt: fig.swimAmt, strokeAmt: fig.strokeAmt, diveAmt: fig.diveAmt };
  return { clip: new THREE.AnimationClip(spec.name, spec.seconds, tracks), line: lines.reduce((a, b) => a + b, 0) / lines.length,
    lineRange: [Math.min(...lines), Math.max(...lines)], settled };
}

export async function contract() {
  const hashes = Object.fromEntries(await Promise.all(inputs.map(async (name) => [name, sha((await fs.readFile(path.join(root, name), 'utf8')).replaceAll('\r\n', '\n'))])));
  const { bones } = buildAvatarModel();
  const clips = CLIPS.map((c) => { const r = swimClip(c, bones); return { ...c, line: r.line, lineRange: r.lineRange, settled: r.settled }; });
  const M = SWIM.dive.mask;
  return {
    issue: 2707,
    sources: hashes,
    // src/ghosts.js: a figure is swimming when its feet are WALK.waterDepth or more under the river's surface where one can swim
    // (main.js `swim`); `c` (crouched) in the water is the dive; the figure sinks so its water line meets the surface, a diver's head to
    // SWIM.dive.eyeOverBed over its feet; the speed through the water is the ground speed less the river's current
    probe: { waterDepth: WALK.waterDepth, eyeOverBed: SWIM.dive.eyeOverBed },
    ease: { swim: SW.ease, stroke: 4, dive: DV.ease }, // (avatar.js: swimAmt at SW.ease, strokeAmt at 4/s, diveAmt at DV.ease)
    strokeSpeed: SW.strokeSpeed, speed: SWIM.speed, strokeHz: SW.strokeHz,
    clips: clips.map(({ name, stroke, dive, seconds, line, lineRange }) => ({ name, stroke, dive, seconds, line, lineRange })),
    // #3036: the stroke (ghosts.js: a jump of more than `jump` m/s to over `over` m/s through the water starts one, avatar.js
    // swimStroke: not again before 0.8 x SWIM.kick.pause), its two clips, the tempo's clamp and the mask (head bone frame, m)
    kick: { time: KA.time, pause: SWIM.kick.pause, jump: KA.jump, over: KA.over, again: SWIM.kick.pause * 0.8, ease: 10, far: 8 },
    kicks: KICKS.map(({ name, stroke, dive, seconds }) => ({ name, stroke, dive, seconds })),
    rate: RATE,
    mask: { ...M, strapZ: PVP_RIFLE_HEAD.skull.centre[2] },
  };
}

export async function exportClips(dir) {
  await fs.mkdir(dir, { recursive: true });
  const hashes = Object.fromEntries(await Promise.all(inputs.map(async (name) => [name, sha((await fs.readFile(path.join(root, name), 'utf8')).replaceAll('\r\n', '\n'))])));
  for (const c of [...CLIPS, ...KICKS]) {
    const { scene, bones } = buildAvatarModel();
    const { clip } = swimClip(c, bones);
    const glb = await new GLTFExporter().parseAsync(scene, { binary: true, animations: [clip] });
    const out = path.join(dir, `AvatarSwim_${c.name}.glb`);
    await fs.writeFile(out, Buffer.from(glb));
    await fs.writeFile(`${out}.json`, JSON.stringify({ glb: sha(Buffer.from(glb)), inputs: hashes }, null, 2) + '\n');
  }
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const args = process.argv.slice(2), check = args.includes('--check');
  const file = path.join(root, 'tools/unreal-engine/swim-pose.json');
  const text = JSON.stringify(await contract(), null, 1) + '\n';
  if (check) {
    const old = await fs.readFile(file, 'utf8').catch(() => '');
    if (old.replaceAll('\r\n', '\n') !== text) { console.error('swim-pose.json is stale: node tools/unreal-engine/swim-pose.mjs'); process.exit(1); }
    console.log('swim-pose.json is current');
  } else {
    await fs.writeFile(file, text);
    const dir = args.find((a) => !a.startsWith('--')) ?? 'unreal/Lunden/Saved/avatar-swim';
    await exportClips(dir);
    console.log(`wrote swim-pose.json and ${CLIPS.length + KICKS.length} clips to ${dir}`);
  }
}
