// #2348: what another player holds, for Unreal. Runs the web's own proxies (src/ghostprops.js ghostItem, one per
// src/heldcategory.js category) and carry poses (src/avatarcarry.js carryPose) in Node.
//
//   node tools/unreal-engine/avatar-held.mjs [--out DIR] [--check]
//
// writes tools/unreal-engine/avatar-held.json (per category: the arms' targets, where the thing sits from the right
// wrist, the GLB's hash) and, with --out, one GLB per category (build inputs for build_network_peers.py, not committed).
// --check fails when the JSON no longer matches the web.
//
// The GLBs are turned so that Unreal's import gives X ahead, Y right, Z up from the web's prop space (ahead -z, right +x,
// up +y). Colours are linear in the UVs (UV0 = red, green; UV1.x = blue): no colour-space conversion on the way.
import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';
import { fileURLToPath, pathToFileURL } from 'node:url';
import * as THREE from 'three';
import { GLTFExporter } from 'three/examples/jsm/exporters/GLTFExporter.js';

globalThis.self ??= globalThis;
globalThis.FileReader ??= class { readAsArrayBuffer(blob) { blob.arrayBuffer().then((b) => { this.result = b; this.onloadend(); }); } };
const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../..');
const OUT_JSON = path.join(ROOT, 'tools/unreal-engine/avatar-held.json');
const src = (name) => import(pathToFileURL(path.join(ROOT, 'src', name)).href);
const C = await src('config.js');
const { HELD_CATEGORIES } = await src('heldcategory.js');
const { carryPose, carryKind } = await src('avatarcarry.js');
const { armTarget } = await src('avatar.js');
const { ghostItem } = await src('ghostprops.js');
const { gripFor } = await src('avatargrip.js');

const args = process.argv.slice(2), check = args.includes('--check');
const outDir = args.includes('--out') ? path.resolve(args[args.indexOf('--out') + 1]) : null;
const round = (v) => Math.round(v * 1e4) / 1e4 + 0;
const vec = (a) => a.map(round);
// *guess*: where the closed hand holds, from the wrist, in cm ahead, right and up: a hand held out (the palm faces in)
// and a hanging arm. The web takes it from its hand bone (avatar.js gripAt), whose axes the retargeted rig does not keep.
const POINT = { out: [6, -3, 0], hang: [0, -3, -7] };

async function glb(key, geometry) {
  const g = new THREE.BufferGeometry(), at = geometry.attributes, n = at.position.count;
  const turn = (a) => { const out = new Float32Array(n * 3); for (let i = 0; i < n; i++) out.set([-a.getZ(i), a.getY(i), a.getX(i)], i * 3); return out; };
  if (geometry.index) throw new Error(`avatar-held: ${key} is indexed`);
  const uv = new Float32Array(n * 2), uv1 = new Float32Array(n * 2), colour = at.color;
  for (let i = 0; i < n; i++) { uv.set([colour.getX(i), colour.getY(i)], i * 2); uv1.set([colour.getZ(i), 0], i * 2); }
  g.setAttribute('position', new THREE.BufferAttribute(turn(at.position), 3));
  g.setAttribute('normal', new THREE.BufferAttribute(turn(at.normal), 3));
  g.setAttribute('uv', new THREE.BufferAttribute(uv, 2));
  g.setAttribute('uv1', new THREE.BufferAttribute(uv1, 2));
  const mesh = new THREE.Mesh(g, new THREE.MeshStandardMaterial());
  mesh.name = `SM_LundenHeld_${key}`;
  return Buffer.from(await new GLTFExporter().parseAsync(mesh, { binary: true }));
}

const items = [];
for (const key of HELD_CATEGORIES) {
  const mesh = ghostItem(key);
  if (!mesh) throw new Error(`avatar-held: src/ghostprops.js has no proxy for ${key}`);
  let geometry = mesh.geometry;
  if (geometry.index) geometry = geometry.toNonIndexed();
  if (!geometry.attributes.color) throw new Error(`avatar-held: ${key} has no vertex colours`);
  geometry.computeBoundingBox();
  const box = geometry.boundingBox, size = box.getSize(new THREE.Vector3()), centre = box.getCenter(new THREE.Vector3());
  // src/ghosts.js setItem: a compact thing is held by its middle, a long one by its own grip origin
  const hold = Math.max(size.x, size.y, size.z) < C.AVATAR_GRIP.compact ? [-centre.z, centre.x, centre.y].map((v) => v * 100) : [0, 0, 0];
  const kind = carryKind(key), K = C.AVATAR_CARRY.kinds[kind], pose = carryPose(key, 0);
  const R = pose.R ?? armTarget.forward(-1, 0.04);
  // src/ghosts.js animate: carry.item = [right, up, back] in the figure's root frame (ahead -z)
  const shift = K.item ? [-K.item[2] * 100, K.item[0] * 100, K.item[1] * 100] : [0, 0, 0];
  const point = kind === 'hang' ? POINT.hang : POINT.out;
  const data = await glb(key, geometry);
  if (outDir) { fs.mkdirSync(outDir, { recursive: true }); fs.writeFileSync(path.join(outDir, `SM_LundenHeld_${key}.glb`), data); }
  items.push({
    key, kind, sha256: crypto.createHash('sha256').update(data).digest('hex'),
    R: { at: vec(R.at), pole: vec(R.pole) },
    L: pose.L ? { at: vec(pose.L.at), pole: vec(pose.L.pole) } : null,
    // the targets at gaze pitch p: y + sinM sin p, z + reachM (cos p - 1); tilt: the thing points along the gaze
    sinM: kind === 'aim' ? K.reach : kind === 'eyes' ? 0.1 : 0, reachM: kind === 'aim' ? K.reach : 0,
    tilt: kind === 'aim' && key !== 'rod',
    // src/ghosts.js animate: the fingers' grip (src/avatargrip.js) and the torso's lean under the thing (rad, + forward)
    grip: gripFor(key, ''), carryLean: K.lean,
    offsetCm: vec(point.map((v, i) => v - hold[i] + shift[i])),
  });
}
const json = JSON.stringify({ formatVersion: 1, writer: 'tools/unreal-engine/avatar-held.mjs', pitchLimit: C.AVATAR_CARRY.pitchLimit, items }, null, 1) + '\n';
if (check) {
  if (!fs.existsSync(OUT_JSON) || fs.readFileSync(OUT_JSON, 'utf8').replaceAll('\r\n', '\n') !== json) {
    console.error('avatar-held.json is stale: run node tools/unreal-engine/avatar-held.mjs');
    process.exit(1);
  }
  console.log(`avatar-held.json is current (${items.length} held categories).`);
} else {
  fs.writeFileSync(OUT_JSON, json);
  console.log(`Wrote avatar-held.json (${items.length} held categories)${outDir ? ` and their GLBs to ${outDir}` : ''}.`);
}
