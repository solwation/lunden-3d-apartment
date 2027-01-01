// #3229: Olof at the wheel of our car for Unreal, from the web's own driver (src/olof.js drivingPose / poseOlof / driverFit).
// Writes olof-drive.glb: the web rig (one tiny triangle per bone) with one clip `olof`, sampled on a time line:
//   0–2 s   the hands round the wheel: steer -maxWheel … +maxWheel, the head straight on;
//   3–5 s   the same with the look over the shoulder (reversing: torso and head turned);
//   6–7 s   one swing of the wave (the left hand up), the wheel straight;
//   8 s on  #3097: the sweep, then the sweep over the shoulder, with the body on a 3 x 3 grid of bodyMotion (forward, upright,
//           back; left, upright, right, at its caps), 3 s apart. The hands are where the web has them in every one, so they
//           stay on the wheel in a blend of the four nearest (checked here).
// and olof-drive.json: his look code and own colours, his place in the car, and the numbers BP_LundenOlof animates with.
//   node tools/unreal-engine/olof-drive.mjs [--check]
import fs from 'node:fs';
import path from 'node:path';
import { createHash } from 'node:crypto';
import { fileURLToPath } from 'node:url';
import * as THREE from 'three';
import { GLTFExporter } from 'three/examples/jsm/exporters/GLTFExporter.js';
import '../buildavatarglb.mjs'; // (its FileReader for GLTFExporter in Node)
import { NAMES, attachSkeleton, bindAt, drivingPose, driverFit, poseOlof, seasonalOlofLook } from '../../src/olof.js';
import { OLOF, OLOF_DRIVE as D, avatarHeightCm, encodeAvatarLook } from '../../src/config.js';

const root = fileURLToPath(new URL('../..', import.meta.url));
const GLB = path.join(root, 'tools/unreal-engine/olof-drive.glb'), JSON_FILE = path.join(root, 'tools/unreal-engine/olof-drive.json');
const FPS = 30, SWEEP = 2, SHOULDER_AT = 3, WAVE_AT = 6, LEAN_AT = 8, LEAN_STEP = 3;
// [lean, roll] as shares of maxLean / maxRoll: + back into the seat, + to his right (src/olofdrive.js bodyMotion)
const GRID = [-1, 0, 1].flatMap((roll) => [-1, 0, 1].map((lean) => [lean, roll]));
const sha = (data) => createHash('sha256').update(data).digest('hex');
const code = (name) => fs.readFileSync(path.join(root, name), 'utf8').replaceAll('\r\n', '\n');

const car = code('src/car.js');
for (const rule of ['f.accel += ((reversing ? -accel : accel) - f.accel) * Math.min(1, dt * OD.bodyEase);', 'f.lat += (lat - f.lat) * Math.min(1, dt * OD.bodyEase);',
  '(this.speed - v0) / Math.max(dt, 1e-4), this.speed ** 2 * (rev ? -k : k), rev, this.speed);'])
  if (!car.includes(rule)) throw new Error(`src/car.js no longer has: ${rule}`);

// the web figure's code this follows: a change here means the bake (and BP_LundenOlof) must be looked at again
const olof = code('src/olof.js');
for (const rule of ["o.position.set(D.at[0], D.floor, D.at[1]);", 'o.rotation.y = Math.PI / 2;', 'turn: this.look + this.eyeTurn - OD.shoulderHead * this.shoulderK',
  'torsoYaw: -OD.shoulderTorso * this.shoulderK', 'bm = bodyMotion(F.accel, F.lat)', 'leanExtra: bm.lean + br.lean * g,', 'torsoRoll: bm.roll', 'this.look += (wantTurn - this.look) * k;', "if (this.state === 'away') { if (this.carOut) this.show(); return; }",
  'const olofGlasses = month => month >= 6 && month <= 8 ? AVATAR_GLASSES.aviator.kind : 0;', 'this.lookT = 3 + Math.random() * 5;', "greetable(seatedInCar = false) { return this.state === 'drive' && this.car.parked && this.car.object.visible && !seatedInCar; }",
  "this.waveK = this.state === 'joke' ? Math.min(1, this.t / 0.4) : Math.max(0, this.waveK - dt / 0.4);", 'if (!this.said && this.t > 0.6)', 'if (this.t >= 0.6 + O.car.jokeTime)', 'ph: this.t * 9'])
  if (!olof.includes(rule)) throw new Error(`src/olof.js no longer has: ${rule}`);

function rig() {
  const at = [], skin = [], weight = [];
  NAMES.forEach((name, i) => {
    const p = bindAt(name);
    for (const [x, y] of [[0, 0], [0.01, 0], [0, 0.01]]) { at.push(p.x + x, p.y + y, p.z); skin.push(i, 0, 0, 0); weight.push(1, 0, 0, 0); }
  });
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute('position', new THREE.Float32BufferAttribute(at, 3));
  geometry.setAttribute('skinIndex', new THREE.Uint16BufferAttribute(skin, 4));
  geometry.setAttribute('skinWeight', new THREE.Float32BufferAttribute(weight, 4));
  geometry.computeVertexNormals();
  const mesh = new THREE.SkinnedMesh(geometry, new THREE.MeshStandardMaterial());
  mesh.name = 'olof';
  return { mesh, bones: attachSkeleton(mesh) };
}

const look = seasonalOlofLook(1), fit = driverFit(avatarHeightCm(look)), C = OLOF.car;
const { mesh, bones } = rig(), fig = { object: mesh, bones, head: new THREE.Vector3() };
const base = { seat: C.seat, wheel: C.wheel, pedals: C.pedals, adjust: fit };
const times = [], rotations = Object.fromEntries(NAMES.map((n) => [n, []])), hips = [], hands = [];
function key(time, pose) {
  poseOlof(fig, drivingPose({ ...base, ...pose }));
  times.push(time);
  for (const n of NAMES) rotations[n].push(...bones[n].quaternion.toArray());
  hips.push(...bones.hips.position.toArray());
  mesh.updateMatrixWorld(true);
  // the wrists and the head in the car's frame in Unreal cm (web car +x forward, z right), for the test
  const place = (n) => { const p = bones[n].getWorldPosition(new THREE.Vector3()).multiplyScalar(fit.s); return [p.z + C.at[0], -p.x + C.at[1], p.y + C.floor].map((v) => Math.round(v * 1000) / 10); };
  hands.push({ time: Math.round(time * 1000) / 1000, handL: place('handL'), handR: place('handR'), head: place('head') });
}
const frames = SWEEP * FPS, steerAt = (i) => -D.maxWheel + 2 * D.maxWheel * i / frames;
for (let i = 0; i <= frames; i++) key(i / FPS, { steer: steerAt(i) });
for (let i = 0; i <= frames; i++) key(SHOULDER_AT + i / FPS, { steer: steerAt(i), turn: -D.shoulderHead, torsoYaw: -D.shoulderTorso });
for (let i = 0; i <= FPS; i++) key(WAVE_AT + i / FPS, { wave: 1, ph: 2 * Math.PI * i / FPS });
const shoulder = { turn: -D.shoulderHead, torsoYaw: -D.shoulderTorso };
[{}, shoulder].forEach((over, n) => GRID.forEach(([lean, roll], c) => {
  for (let i = 0; i <= frames; i++) key(LEAN_AT + LEAN_STEP * (9 * n + c) + i / FPS, { steer: steerAt(i), ...over, leanExtra: lean * D.maxLean, torsoRoll: roll * D.maxRoll });
}));

/** The pose ABP_LundenOlof blends from the grid's four nearest for the shares `l`, `r` (-1 ... 1): its wrists and head against the web's own, cm. */
const keyAt = (n, c, i) => times.findIndex((t) => Math.abs(t - (LEAN_AT + LEAN_STEP * (9 * n + c) + i / FPS)) < 1e-6);
function blendError(n, i, l, r) {
  const places = () => { mesh.updateMatrixWorld(true); return ['handL', 'handR', 'head'].map((b) => bones[b].getWorldPosition(new THREE.Vector3()).multiplyScalar(fit.s)); };
  const at = [[0, 0], [l, 0], [0, r], [l, r]].map(([x, y]) => keyAt(n, 4 + Math.sign(x) + 3 * Math.sign(y), i)), turn = (name, k) => new THREE.Quaternion().fromArray(rotations[name], 4 * at[k]);
  poseOlof(fig, drivingPose({ ...base, steer: steerAt(i), ...(n ? shoulder : {}), leanExtra: l * D.maxLean, torsoRoll: r * D.maxRoll }));
  const want = places();
  for (const name of NAMES) bones[name].quaternion.copy(turn(name, 0).slerp(turn(name, 1), Math.abs(l)).slerp(turn(name, 2).slerp(turn(name, 3), Math.abs(l)), Math.abs(r)));
  return Math.max(...places().map((p, k) => p.distanceTo(want[k]) * 100));
}
let worst = 0;
for (const n of [0, 1]) for (let i = 0; i <= frames; i += 10) for (const l of [-1, -0.5, 0, 0.5, 1]) for (const r of [-1, -0.5, 0, 0.5, 1]) worst = Math.max(worst, blendError(n, i, l, r));
if (worst > 2) throw new Error(`olof-drive: blending the leaning poses moves his hands or head ${worst.toFixed(2)} cm from the web's`);
const clip = new THREE.AnimationClip('olof', times.at(-1), [
  new THREE.VectorKeyframeTrack('hips.position', times, hips),
  ...NAMES.map((n) => new THREE.QuaternionKeyframeTrack(`${n}.quaternion`, times, rotations[n]))]);
// back to the bind pose: the exported skeleton is the look pieces' own
for (const n of NAMES) bones[n].quaternion.identity();
bones.hips.position.copy(bindAt('hips'));
mesh.updateMatrixWorld(true);
const scene = new THREE.Scene();
scene.add(mesh);
const glb = Buffer.from(await new GLTFExporter().parseAsync(scene, { binary: true, animations: [clip] }));

const hex = (c) => `#${c.toString(16).padStart(6, '0')}`;
const cm = (v) => Math.round(v * 100) / 100;
const pick = (t) => hands.find((h) => Math.abs(h.time - t) < 1e-6);
// #3479: without his years, which change on his birthday: build_save.py writes them from `born` on the day itself
const portraitCode = ({ years, ...appearance }) => encodeAvatarLook(appearance) + (appearance.olofPortrait ? 's9' : '');
const contract = {
  what: '#3229: Olof at the wheel (tools/unreal-engine/olof-drive.mjs, from src/olof.js); build_olof.py reads it. Lengths in cm, the car\'s Unreal frame (+X forward, +Y right).',
  sources: Object.fromEntries(['src/olof.js', 'src/olofdrive.js', 'tools/unreal-engine/olof-drive.mjs'].map((n) => [n, sha(code(n))])),
  glb: sha(glb),
  // his sunglasses in June to August (`olofGlasses`)
  look: { code: portraitCode(look), summerCode: portraitCode(seasonalOlofLook(7)), summer: [6, 8], born: OLOF.born, colours: { Skin: hex(look.skin), Hair: hex(look.hair), Brow: hex(look.hair), Beard: hex(look.beard), Top: hex(look.top), Pants: hex(look.pants), Shoes: hex(look.shoes) } },
  at: [C.at[0] * 100, C.at[1] * 100, C.floor * 100], scale: fit.s,
  clip: { length: clip.duration, sweep: SWEEP, shoulderAt: SHOULDER_AT, waveAt: WAVE_AT, leanAt: LEAN_AT, leanStep: LEAN_STEP, waveSeconds: Math.round(2 * Math.PI / 9 * 1e4) / 1e4 },
  drive: { maxWheel: D.maxWheel, range: D.range * 100, headShare: D.headShare, maxTurn: D.maxTurn, maxPitch: D.maxPitch, turnEase: D.turnEase, glance: D.glance,
    forwardEvery: D.forwardEvery, forwardFor: D.forwardFor, shoulderEase: D.shoulderEase,
    // #3097: the body (bodyMotion, car.js driveFeel): rad per m/s², its caps, the ease per s, and the route's window for the curvature (m)
    accel: D.accel, roll: D.roll, maxLean: D.maxLean, maxRoll: D.maxRoll, bodyEase: D.bodyEase, span: D.span },
  // the pick box (his frame: x left, y up, z forward) in the car's Unreal frame; the words; the web's times (`OlofDriver.update`)
  greeting: { pick: { centre: [(C.box[2] + C.box[5]) * 50 + C.at[0] * 100, -(C.box[0] + C.box[3]) * 50 + C.at[1] * 100, (C.box[1] + C.box[4]) * 50 + C.floor * 100].map(cm),
    half: [(C.box[5] - C.box[2]) * 50, (C.box[3] - C.box[0]) * 50, (C.box[4] - C.box[1]) * 50].map(cm) },
    label: 'Hälsa på Olof | E', hello: C.hello, jokes: C.jokes, waveSeconds: 0.4, jokeAt: 0.6, jokeSeconds: C.jokeTime },
  poses: { left: pick(2), straight: pick(1), right: pick(0), shoulder: pick(4), wave: pick(WAVE_AT), braking: pick(LEAN_AT + 3 * LEAN_STEP + 1), starting: pick(LEAN_AT + 5 * LEAN_STEP + 1), leftBend: pick(LEAN_AT + 7 * LEAN_STEP + 1) },
};
const text = JSON.stringify(contract, null, 2) + '\n';
if (process.argv.includes('--check')) {
  const old = fs.readFileSync(JSON_FILE, 'utf8').replaceAll('\r\n', '\n');
  if (old !== text || sha(fs.readFileSync(GLB)) !== contract.glb) { console.error('olof-drive.json / .glb are stale: run node tools/unreal-engine/olof-drive.mjs and build_olof.py'); process.exit(1); }
} else { fs.writeFileSync(GLB, glb); fs.writeFileSync(JSON_FILE, text); }
console.log(`olof-drive: ${times.length} keys, blend within ${worst.toFixed(2)} cm, ${glb.length} bytes, look ${contract.look.code}`);
