// Bake the web's ordinary lying pose for Unreal's existing Web-to-Mannequin retargeter.
import fs from 'node:fs/promises';
import path from 'node:path';
import { createHash } from 'node:crypto';
import { fileURLToPath } from 'node:url';
import * as THREE from 'three';
import { GLTFExporter } from 'three/examples/jsm/exporters/GLTFExporter.js';
import { buildAvatarModel } from '../buildavatarglb.mjs';
import { applyRestPose } from '../../src/remote-pose.js';

const LIE = 2;
const root = fileURLToPath(new URL('../..', import.meta.url));
const inputs = ['tools/unreal-engine/avatar-lie.mjs', 'tools/buildavatarglb.mjs', 'src/config.js', 'src/olof.js', 'src/remote-pose.js'];
const sha = data => createHash('sha256').update(data).digest('hex');

// #3228 / #2348: the retargeter measures each source bone against a rest that faces the other way, so every bone is
// exported as its web rotation followed by half a turn in its own frame (as swim-pose.mjs does). Without it the pelvis and
// spine came out turned: the lying figure's left limbs were on its right side.
const HALF = new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(0, 1, 0), Math.PI);
const HALF_BACK = HALF.clone().invert();
export function facing(bone) {
  if (bone.name === 'hips') return [bone.quaternion.clone().multiply(HALF), bone.position.clone()];
  return [HALF_BACK.clone().multiply(bone.quaternion).multiply(HALF), bone.position.clone().applyQuaternion(HALF_BACK)];
}

export function lyingClip(scene, bones) {
  const bind = bones.map(bone => ({ position: bone.position.clone(), rotation: bone.quaternion.clone() }));
  applyRestPose({ object: scene, bones: Object.fromEntries(bones.map(bone => [bone.name, bone])), head: new THREE.Vector3() }, LIE);
  const tracks = bones.flatMap((bone) => {
    const [turned, placed] = facing(bone), rotation = turned.toArray();
    const keys = [new THREE.QuaternionKeyframeTrack(`${bone.name}.quaternion`, [0, 1], [...rotation, ...rotation])];
    const position = placed.toArray();
    keys.push(new THREE.VectorKeyframeTrack(`${bone.name}.position`, [0, 1], [...position, ...position]));
    return keys;
  });
  // (the skeleton goes back to its bind pose, the retargeter's reference)
  bones.forEach((bone, i) => { bone.position.copy(bind[i].position); bone.quaternion.copy(bind[i].rotation); });
  scene.updateMatrixWorld(true);
  return new THREE.AnimationClip('lie', 1, tracks);
}

export async function exportLyingAvatar(out) {
  const { scene, bones } = buildAvatarModel();
  const glb = await new GLTFExporter().parseAsync(scene, { binary: true, animations: [lyingClip(scene, bones)] });
  await fs.mkdir(path.dirname(out), { recursive: true });
  await fs.writeFile(out, Buffer.from(glb));
  const hashes = await Promise.all(inputs.map(async name => sha((await fs.readFile(path.join(root, name), 'utf8')).replaceAll('\r\n', '\n'))));
  await fs.writeFile(`${out}.json`, JSON.stringify({ glb: sha(Buffer.from(glb)), inputs: Object.fromEntries(inputs.map((name, i) => [name, hashes[i]])) }, null, 2) + '\n');
  return glb.byteLength;
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const out = process.argv[2] ?? 'unreal/Lunden/Saved/avatar-lie/AvatarLie.glb';
  const bytes = await exportLyingAvatar(out);
  console.log(`Exported the web's lying pose to ${out} (${bytes} bytes).`);
}
