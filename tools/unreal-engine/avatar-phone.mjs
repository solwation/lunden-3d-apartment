// #2348: the phone a remote figure holds while its player types in the chat or is away (src/avatartype.js, src/avatarphone.js),
// for Unreal. Runs the web's figure in Node with the typing pose at full weight and reads where the phone ends up in the hand.
//
//   node tools/unreal-engine/avatar-phone.mjs [--out DIR] [--check]
//
// writes tools/unreal-engine/avatar-phone.json (the pose, the phone's place from the right wrist, the screen and light, the
// GLBs' hashes) and, with --out, SM_LundenPhoneBody.glb and SM_LundenPhoneScreen.glb (build inputs, not committed).
//
// The GLBs import as X out of the screen, Y right (the phone's -x), Z towards the phone's top. The body's colours are
// linear in the UVs as avatar-held.mjs; the screen's UV0 is its position across / up, -1 ... 1.
import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';
import { fileURLToPath, pathToFileURL } from 'node:url';
import * as THREE from 'three';
import { GLTFExporter } from 'three/examples/jsm/exporters/GLTFExporter.js';
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js';

globalThis.self ??= globalThis;
globalThis.FileReader ??= class { readAsArrayBuffer(blob) { blob.arrayBuffer().then((b) => { this.result = b; this.onloadend(); }); } };
const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../..');
const OUT_JSON = path.join(ROOT, 'tools/unreal-engine/avatar-phone.json');
const src = (name) => import(pathToFileURL(path.join(ROOT, 'src', name)).href);
const C = await src('config.js');
const { typePose } = await src('avatartype.js');
const { phoneParts, phoneFrame } = await src('avatarphone.js');
const { Avatar } = await src('avatar.js');

const args = process.argv.slice(2), check = args.includes('--check');
const outDir = args.includes('--out') ? path.resolve(args[args.indexOf('--out') + 1]) : null;
const round = (v) => Math.round(v * 1e4) / 1e4 + 0;
const vec = (a) => a.map(round);
const SP = C.AVATAR_SMARTPHONE, T = C.TYPING;

// where the web's right hand (and the phone on it) is once the pose is in, in the figure's frame
const avatar = new Avatar(C.decodeAvatarLook('012340100177', 'phone2348'));
avatar.noIdle = true;
const pose = typePose(1, -1);
for (let i = 0; i < 90; i++) avatar.update(1 / 30, { hands: { R: pose.hand }, pitch: pose.head });
avatar.object.updateMatrixWorld(true);
const hand = avatar.bones.handR.getWorldQuaternion(new THREE.Quaternion());
const figure = avatar.object.getWorldQuaternion(new THREE.Quaternion()).invert().multiply(hand);
const frame = phoneFrame(-1);
const inFigure = (a) => new THREE.Vector3(...a).applyQuaternion(figure).toArray();
// web figure frame (x left, y up, z forward) -> Unreal actor frame (ahead, right, up)
const actor = ([x, y, z]) => [z, -x, y];

/** The phone's own frame (x across, y up the screen, z out) -> the glTF that imports as described above. */
async function glb(name, parts, uvOf) {
  const list = parts.map(({ g, colour }) => {
    const part = g.index ? g.toNonIndexed() : g.clone();
    const n = part.attributes.position.count, c = new THREE.Color(colour), uv = new Float32Array(n * 2), uv1 = new Float32Array(n * 2);
    for (let i = 0; i < n; i++) {
      const p = part.attributes.position;
      uv.set(uvOf ? uvOf(p.getX(i), p.getY(i)) : [c.r, c.g], i * 2);
      uv1.set([uvOf ? 0 : c.b, 0], i * 2);
    }
    const turned = new THREE.BufferGeometry();
    const turn = (a) => { const out = new Float32Array(n * 3); for (let i = 0; i < n; i++) out.set([a.getZ(i), a.getY(i), -a.getX(i)], i * 3); return out; };
    turned.setAttribute('position', new THREE.BufferAttribute(turn(part.attributes.position), 3));
    turned.setAttribute('normal', new THREE.BufferAttribute(turn(part.attributes.normal), 3));
    turned.setAttribute('uv', new THREE.BufferAttribute(uv, 2));
    turned.setAttribute('uv1', new THREE.BufferAttribute(uv1, 2));
    return turned;
  });
  const mesh = new THREE.Mesh(mergeGeometries(list), new THREE.MeshStandardMaterial());
  mesh.name = name;
  const data = Buffer.from(await new GLTFExporter().parseAsync(mesh, { binary: true }));
  if (outDir) { fs.mkdirSync(outDir, { recursive: true }); fs.writeFileSync(path.join(outDir, `${name}.glb`), data); }
  return crypto.createHash('sha256').update(data).digest('hex');
}

const hw = SP.size[0] / 2 - SP.bezel, hh = SP.size[1] / 2 - SP.bezel;
const parts = phoneParts();
const meshes = {
  SM_LundenPhoneBody: await glb('SM_LundenPhoneBody', parts.filter((p) => p.part !== 'screen')),
  SM_LundenPhoneScreen: await glb('SM_LundenPhoneScreen', parts.filter((p) => p.part === 'screen'), (x, y) => [x / hw, y / hh]),
};
const json = JSON.stringify({
  formatVersion: 1, writer: 'tools/unreal-engine/avatar-phone.mjs', meshes,
  // src/avatartype.js at full weight: the right wrist's target and elbow pole (web figure frame), the head down and lean (rad)
  typing: { up: T.up, down: T.down, head: T.head, lean: T.lean, show: SP.show, at: vec(pose.hand.at), pole: vec(pose.hand.pole) },
  // the phone from the right wrist, cm and unit axes in the actor's frame (ahead, right, up)
  phone: { offsetCm: vec(actor(inFigure(frame.at)).map((v) => v * 100)), front: vec(actor(inFigure(frame.z))), top: vec(actor(inFigure(frame.y))) },
  screen: SP.screen, flicker: SP.flicker, sizeCm: [SP.size[0] * 100, SP.size[1] * 100], light: { rgb: SP.light.rgb, rangeCm: SP.light.range * 100 },
}, null, 1) + '\n';
if (check) {
  if (!fs.existsSync(OUT_JSON) || fs.readFileSync(OUT_JSON, 'utf8').replaceAll('\r\n', '\n') !== json) {
    console.error('avatar-phone.json is stale: run node tools/unreal-engine/avatar-phone.mjs');
    process.exit(1);
  }
  console.log('avatar-phone.json is current.');
} else {
  fs.writeFileSync(OUT_JSON, json);
  console.log(`Wrote avatar-phone.json${outDir ? ` and the GLBs to ${outDir}` : ''}.`);
}
