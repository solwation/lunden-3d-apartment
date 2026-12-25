// #2669: bake the web's long sit (pose 3, #1237: the seated torso with the legs stretched out on the furniture) for
// Unreal's existing Web-to-Mannequin retargeter, exactly as avatar-lie.mjs bakes the lying pose.
import fs from 'node:fs/promises';
import path from 'node:path';
import { createHash } from 'node:crypto';
import { fileURLToPath } from 'node:url';
import * as THREE from 'three';
import { GLTFExporter } from 'three/examples/jsm/exporters/GLTFExporter.js';
import { buildAvatarModel } from '../buildavatarglb.mjs';
import { applyRestPose } from '../../src/remote-pose.js';
import { facing } from './avatar-lie.mjs';

const LONG_SIT = 3;
const root = fileURLToPath(new URL('../..', import.meta.url));
const inputs = ['tools/unreal-engine/avatar-longsit.mjs', 'tools/unreal-engine/avatar-lie.mjs', 'tools/buildavatarglb.mjs', 'src/config.js', 'src/olof.js', 'src/remote-pose.js'];
const sha = data => createHash('sha256').update(data).digest('hex');

export function longSitClip(scene, bones) {
  const bind = bones.map(bone => ({ position: bone.position.clone(), rotation: bone.quaternion.clone() }));
  applyRestPose({ object: scene, bones: Object.fromEntries(bones.map(bone => [bone.name, bone])), head: new THREE.Vector3() }, LONG_SIT);
  // (exported facing the retargeter's way, as the lying pose: otherwise the left leg and arm come out on the right)
  const tracks = bones.flatMap((bone) => {
    const [turned, placed] = facing(bone), rotation = turned.toArray(), position = placed.toArray();
    return [new THREE.QuaternionKeyframeTrack(`${bone.name}.quaternion`, [0, 1], [...rotation, ...rotation]),
      new THREE.VectorKeyframeTrack(`${bone.name}.position`, [0, 1], [...position, ...position])];
  });
  bones.forEach((bone, i) => { bone.position.copy(bind[i].position); bone.quaternion.copy(bind[i].rotation); });
  scene.updateMatrixWorld(true);
  return new THREE.AnimationClip('longsit', 1, tracks);
}

export async function exportLongSitAvatar(out) {
  const { scene, bones } = buildAvatarModel();
  const glb = await new GLTFExporter().parseAsync(scene, { binary: true, animations: [longSitClip(scene, bones)] });
  await fs.mkdir(path.dirname(out), { recursive: true });
  await fs.writeFile(out, Buffer.from(glb));
  const hashes = await Promise.all(inputs.map(async name => sha((await fs.readFile(path.join(root, name), 'utf8')).replaceAll('\r\n', '\n'))));
  await fs.writeFile(`${out}.json`, JSON.stringify({ glb: sha(Buffer.from(glb)), inputs: Object.fromEntries(inputs.map((name, i) => [name, hashes[i]])) }, null, 2) + '\n');
  return glb.byteLength;
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const out = process.argv[2] ?? 'unreal/Lunden/Saved/avatar-longsit/AvatarLongSit.glb';
  const bytes = await exportLongSitAvatar(out);
  console.log(`Exported the web's long sit to ${out} (${bytes} bytes).`);
}
