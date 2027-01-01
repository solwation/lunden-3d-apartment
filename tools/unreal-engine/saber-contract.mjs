// #3064: the lightsaber on the Nerf pegboard in Sovrum 2 (#78, #324; src/saber.js Saber / buildSaber, SABER in
// src/config.js) for the Unreal port (python/build_saber.py, python/saber_hand.py, tests/test_saber.py). From the real web code:
//   * the model: every triangle of the hilt (grouped by its material: metal, grip, the red button) in the model's own frame,
//     and the blade's white core and coloured glow in the blade's frame (its base at the hilt's top), in Unreal cm
//     (X = x, Y = z, Z = y, as every node of the export); the materials' colours, roughness and metalness, the glow's opacity;
//   * the two pegboard hooks (the Saber constructor's parts) and the home pose on them (Unreal cm and axes);
//   * the carry row (what export-scene.js carryData gives a Holdable: the pose in the view, how it lies put down, the grab
//     box, the hand round the hilt), so the hand takes, pockets and hangs it back like the exported things;
//   * the swing (Saber.tick: rotation (-1 - 0.6k, 0.5k, -0.25 + 1.2k) with k = sin(swingT pi), swingT falling 3.5 a second)
//     as the held pose's axes at 21 steps of k; the blade's 0.25 s to full length; the cooldown and SABER.swingSpeed;
//   * the hum's numbers (sfx.saberHum) and the swing sound's strength (Saber.onUse).
// The web bodies it transcribes are hashed: a change fails --check until the port is looked at again.
//   node tools/unreal-engine/saber-contract.mjs [--check]
import fs from 'node:fs';
import { createHash } from 'node:crypto';
globalThis.window ??= globalThis; globalThis.localStorage ??= { getItem: () => null, setItem() {}, removeItem() {} };
const THREE = await import('three');
const { SABER, LEVELS } = await import('../../src/config.js');
const { Saber } = await import('../../src/saber.js');
const { pocketable, restPose } = await import('../../src/holdable.js');
const { inventoryIcon } = await import('../../src/inventoryhud.js');
const { handPose } = await import('./export-hand.js');

const read = (path) => fs.readFileSync(new URL(`../../${path}`, import.meta.url), 'utf8').replaceAll('\r\n', '\n');
const hash = (text) => createHash('sha256').update(text).digest('hex');
const body = (text, start, end) => { const i = text.indexOf(start); if (i < 0) throw new Error(`no ${start}`); return text.slice(i, text.indexOf(end, i) + end.length); };
const saberJs = read('src/saber.js'), holdable = read('src/holdable.js'), audio = read('src/audio.js');
const TRANSCRIBED = {
  buildSaber: hash(body(saberJs, 'export function buildSaber(hilt = hiltModel({ light: true })) {', '\n}\n')),
  constructor: hash(body(saberJs, '  constructor(scene, camera) {', '\n  }\n')),
  onTake: hash(body(saberJs, '  onTake() {', '\n  }\n')),
  onPut: hash(body(saberJs, '  onPut() {', '\n  }\n')),
  onUse: hash(body(saberJs, '  onUse(speed) {', '\n  }\n')),
  tick: hash(body(saberJs, '  tick(dt, speed) {', '\n  }\n')),
  use: hash(body(holdable, '  use(speed = 0) {', '\n  }\n')),
  update: hash(body(holdable, '  update(dt) {', '\n  }\n')),
  saberOn: hash(body(audio, '  saberOn(pos) {', '\n  },\n')),
  saberOff: hash(body(audio, '  saberOff(pos) {', '\n  },\n')),
  saberHum: hash(body(audio, '  saberHum(pos) {', '\n  },\n')),
  saberSwing: hash(body(audio, '  saberSwing(pos, k = 0.5) {', '\n  },\n')),
};
const SOURCES = ['src/saber.js', 'tools/unreal-engine/saber-contract.mjs'];
const r4 = (v) => Math.round(v * 1e4) / 1e4 + 0;
const cm = (v) => [r4(v.x * 100), r4(v.z * 100), r4(v.y * 100)]; // web m -> Unreal cm (coordinates.mjs)
const view = (v) => [-v.z, v.x, v.y], swap = (v) => [v.x, v.z, v.y]; // as export-scene.js carryData
const axes = (q, map) => Object.fromEntries([['x', [1, 0, 0]], ['y', [0, 0, 1]], ['z', [0, 1, 0]]]
  .map(([k, e]) => [k, map(new THREE.Vector3(...e).applyQuaternion(q)).map(r4)]));
const hex = (c) => '#' + c.getHexString();

const camera = new THREE.PerspectiveCamera(), scene = new THREE.Scene();
const saber = new Saber(scene, camera);
const model = saber.model, blade = saber.blade;

// ---- the model's triangles: [a, b, c, na, nb, nc] in Unreal cm, in `frame`'s own space -----------------------------
function triangles(mesh, frame) {
  frame.updateMatrixWorld(true);
  const m = new THREE.Matrix4().copy(frame.matrixWorld).invert().multiply(mesh.matrixWorld);
  const nm = new THREE.Matrix3().getNormalMatrix(m);
  const geo = mesh.geometry, p = geo.attributes.position, n = geo.attributes.normal, idx = geo.index;
  const count = idx ? idx.count : p.count, out = [];
  const v = new THREE.Vector3();
  for (let i = 0; i < count; i += 3) {
    const k = [0, 1, 2].map((j) => (idx ? idx.getX(i + j) : i + j));
    const pts = k.map((j) => cm(v.fromBufferAttribute(p, j).applyMatrix4(m)));
    const nrm = k.map((j) => { v.fromBufferAttribute(n, j).applyMatrix3(nm).normalize(); return [r4(v.x), r4(v.z), r4(v.y)]; });
    out.push([...pts, ...nrm]);
  }
  return out;
}
// the blade at full length for its own triangles (its frame: the base at the hilt's top)
blade.scale.y = 1; blade.visible = true;
model.position.set(0, 0, 0); model.rotation.set(0, 0, 0); model.scale.set(1, 1, 1); model.updateMatrixWorld(true);
const hilt = {}, looks = {}, tones = {};
let core = null, glow = null;
model.traverse((o) => {
  if (!o.isMesh) return;
  let inBlade = false;
  for (let q = o.parent; q; q = q.parent) if (q === blade) inBlade = true;
  if (inBlade) {
    if (o.material === saber.glowMat) glow = triangles(o, blade); else core = triangles(o, blade);
    return;
  }
  for (let q = o; q; q = q.parent) if (!q.visible) return; // (the near level, for the hand)
  // #3567: Foundry's hilt is one material with the finish as a texel (roughness, metalness) and the colour on the vertices
  const { color, uv } = o.geometry.attributes, { data, width } = o.material.metalnessMap.image, index = o.geometry.index;
  triangles(o, model).forEach((t, i) => {
    const v = index ? index.getX(3 * i) : 3 * i, at = 4 * Math.floor(uv.getX(v) * width), metalness = data[at + 2] / 255, c = new THREE.Color(color.getX(v), color.getY(v), color.getZ(v));
    const key = metalness > 0.5 ? 'metal' : c.r > 3 * c.g ? 'red' : 'grip'; (hilt[key] ??= []).push(t);
    ((tones[key] ??= new Map()).get(hex(c)) ?? tones[key].set(hex(c), { n: 0, roughness: r4(data[at + 1] / 255), metalness: r4(metalness) }).get(hex(c))).n++;
  });
});
if (!core || !glow || Object.keys(hilt).length !== 3) throw new Error('saber.js buildSaber changed: expected the hilt\'s three materials, a core and a glow');
for (const [key, of] of Object.entries(tones)) { const [colour, { roughness, metalness }] = [...of].sort((a, b) => b[1].n - a[1].n)[0]; looks[key] = { colour, roughness, metalness }; } // (the one most of it has)
blade.scale.y = 0.0001; blade.visible = false;

// ---- the hooks and the home pose (the Saber constructor), in the world ---------------------------------------------
const hooks = saber.parts.map((h) => {
  const size = new THREE.Box3().setFromObject(h).getSize(new THREE.Vector3());
  return { centre: cm(h.position), half: [r4(size.x * 50), r4(size.z * 50), r4(size.y * 50)] };
});
const hookLook = { colour: hex(saber.parts[0].material.color), roughness: r4(saber.parts[0].material.roughness) };
const homeQ = new THREE.Quaternion().setFromEuler(saber.home.rot);
const home = { location: cm(saber.home.pos), axes: axes(homeQ, swap) };

// ---- the carry row (export-scene.js carryData for one Holdable) -----------------------------------------------------
const rest = restPose(model);
const viewPos = saber.heldPose.pos, viewRot = new THREE.Quaternion().setFromEuler(saber.heldPose.rot);
model.removeFromParent(); model.position.set(0, 0, 0); model.quaternion.identity(); model.updateMatrixWorld(true);
const box = new THREE.Box3().setFromObject(model), centre = box.getCenter(new THREE.Vector3()), half = box.getSize(new THREE.Vector3()).multiplyScalar(0.5);
const hand = handPose(saber, viewPos, viewRot, model.scale);
const c100 = (v) => v.map((x) => r4(100 * x));
const carry = { id: 'furn_saber', name: saber.name, pocketable: pocketable(saber), icon: inventoryIcon(saber),
  held: { location: c100(view(viewPos)), axes: axes(viewRot, view) },
  rest: { lift: r4(100 * rest.lift), axes: axes(rest.q, swap) }, grab: { centre: c100(swap(centre)), half: c100(swap(half)) }, hand };

// ---- the swing (Saber.tick): the held pose's axes for k = 0 … 1 ----------------------------------------------------
if (!saberJs.includes('this.swingT = Math.max(0, this.swingT - dt * 3.5);') || !saberJs.includes('this.model.rotation.set(-1.0 - 0.6 * k, 0.5 * k, -0.25 + 1.2 * k);')
  || !saberJs.includes('this.blade.scale.y = Math.min(1, this.t / 0.25);')) throw new Error('saber.js tick changed');
const swing = Array.from({ length: 21 }, (_, i) => {
  const k = i / 20;
  return axes(new THREE.Quaternion().setFromEuler(new THREE.Euler(-1.0 - 0.6 * k, 0.5 * k, -0.25 + 1.2 * k)), view);
});

const contract = {
  issue: 3064,
  sources: Object.fromEntries(SOURCES.map((p) => [p, hash(read(p))])),
  transcribed: TRANSCRIBED,
  saber: { level: SABER.level, floor: LEVELS[SABER.level].floor * 100, hilt: SABER.hilt * 100, blade: SABER.blade * 100,
    colors: SABER.colors.map((c) => '#' + c.toString(16).padStart(6, '0')), swingSpeed: SABER.swingSpeed, cooldown: saber.cooldown,
    extendSeconds: 0.25, swingDecay: 3.5, clickSpeed: SABER.swingSpeed * 1.5, swingFull: SABER.swingSpeed * 3, humFull: SABER.swingSpeed * 2 },
  model: { hilt, core, glow, looks, glowOpacity: saber.glowMat.opacity, coreColour: '#ffffff' },
  hooks, hookLook, home,
  carry,
  swing,
  // sfx.saberHum: two sawtooths (90 and 92.5 Hz, bent +40 / +42.5 Hz at k = 1) through a 420 Hz low-pass, 0.06 (+0.06 k),
  // fading in over 0.3 s, following set(k) with a 0.05 s time constant, fading out over 0.2 s; out(pos, 0.7)
  hum: { hz: [90, 92.5], bend: [40, 42], gain: 0.06, gainBend: 0.06, lowpass: 420, fadeIn: 0.3, fadeOut: 0.2, follow: 0.05, out: 0.7 },
  texts: { name: saber.name, use: saber.useLabel, back: `${saber.backVerb} ${saber.backName}` },
};
const file = new URL('./saber-contract.json', import.meta.url);
const text = JSON.stringify(contract) + '\n';
if (process.argv.includes('--check')) {
  const old = fs.existsSync(file) ? fs.readFileSync(file, 'utf8').replaceAll('\r\n', '\n') : '';
  if (old !== text) { console.error('saber-contract.json is stale: run node tools/unreal-engine/saber-contract.mjs'); process.exit(1); }
  console.log('saber contract ok');
} else {
  fs.writeFileSync(file, text);
  console.log(`saber contract: ${Object.values(hilt).reduce((n, l) => n + l.length, 0)} hilt triangles, ${core.length} core, ${glow.length} glow; held at ${carry.held.location}, icon ${carry.icon}, pocketable ${carry.pocketable}`);
}
