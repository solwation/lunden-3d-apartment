// #3066: the harpoon gun in its cushion box on the south shore of Höje å (#1953; src/harpoon.js Harpoon, src/harpoonflight.js,
// patio.js dynbox with `inside: 'harpoon'`, HARPOON in src/config.js) for the Unreal port (python/build_harpoon.py,
// python/harpoon_hand.py, tests/test_harpoon.py). From the real web code:
//   * the gun and the spear: every triangle grouped by its vertex colour (one part each), in the model's / spear's own frame,
//     in Unreal cm (X = x, Y = z, Z = y, as every node of the export); the shared look (roughness, metalness);
//   * the cushion box as FURNITURE places it (the world's box is furniture outside every zone the export takes): the body's
//     triangles by material in the box's frame, the lid's in its pivot's frame, the box's and the closed pivot's poses, and
//     the lid as a storage row (export-interaction-motion.js storageMotion, the same row an exported Openable gives);
//   * the gun's home in the box, the spear's place on the gun and the muzzle, the carry row (export-scene.js carryData for
//     one Holdable: the pose in the view, how it lies put down, the grab box, the hand round the grip);
//   * HARPOON's numbers (the spear's flight, the line, the reel, the hit radii) and the texts.
// The web bodies it transcribes are hashed: a change fails --check until the port is looked at again.
//   node tools/unreal-engine/harpoon-contract.mjs [--check]
import fs from 'node:fs';
import { createHash } from 'node:crypto';
globalThis.window ??= globalThis; globalThis.localStorage ??= { getItem: () => null, setItem() {}, removeItem() {} };
const THREE = await import('three');
const { HARPOON, FURNITURE, LEVELS, PATIO } = await import('../../src/config.js');
const { Harpoon } = await import('../../src/harpoon.js');
const { dynbox } = await import('../../src/patio.js');
const { pocketable, restPose } = await import('../../src/holdable.js');
const { inventoryIcon } = await import('../../src/inventoryhud.js');
const { handPose } = await import('./export-hand.js');
const { storageMotion } = await import('./export-interaction-motion.js');
const { webToUnreal } = await import('./coordinates.mjs');

const read = (path) => fs.readFileSync(new URL(`../../${path}`, import.meta.url), 'utf8').replaceAll('\r\n', '\n');
const hash = (text) => createHash('sha256').update(text).digest('hex');
const body = (text, start, end) => { const i = text.indexOf(start); if (i < 0) throw new Error(`no ${start}`); return text.slice(i, text.indexOf(end, i) + end.length); };
const harpoonJs = read('src/harpoon.js'), flight = read('src/harpoonflight.js'), audio = read('src/audio.js'), patio = read('src/patio.js');
// #3343: the words and the ashore test the port follows (Fishing.landSpeared / spearSpot)
for (const line of ["${spot.ashore ? 'Den ligger på stranden.' : 'Den ligger vid dina fötter.'}", "if (Number.isFinite(y) && y > water + 0.3) return { at: new THREE.Vector3(x, y, z), yaw, ashore: true };",
  "else if (!c.ok) this.say(c.kind === 'shark' ? 'Hajen slet sig från harpunen!' : 'Fisken slet sig från harpunen');"])
  if (!(read('src/fishing.js') + harpoonJs).includes(line)) throw new Error(`fishing.js / harpoon.js changed: ${line}`);
const TRANSCRIBED = {
  harpoonGeometry: hash(body(harpoonJs, 'export function harpoonGeometry() {', '\n}\n')),
  spearGeometry: hash(body(harpoonJs, 'export function spearGeometry() {', '\n}\n')),
  constructor: hash(body(harpoonJs, '  constructor(scene, camera, box,', '\n  }\n')),
  target: hash(body(harpoonJs, '  get target() {', '\n  }\n')),
  dock: hash(body(harpoonJs, '  dock() {', '\n  }\n')),
  abort: hash(body(harpoonJs, '  abort() {', '\n  }\n')),
  shoot: hash(body(harpoonJs, '  shoot() {', '\n  }\n')),
  collect: hash(body(harpoonJs, '  collect() {', '\n  }\n')),
  strike: hash(body(harpoonJs, '  strike(t) {', '\n  }\n')),
  landed: hash(body(harpoonJs, '  landed() {', '\n  }\n')),
  step: hash(body(harpoonJs, '  step(dt) {', '\n  }\n')),
  fireSpear: hash(body(flight, 'export function fireSpear(', '\n}\n')),
  stepSpear: hash(body(flight, 'export function stepSpear(', '\n}\n')),
  stickSpear: hash(body(flight, 'export function stickSpear(', '\n}\n')),
  recallSpear: hash(body(flight, 'export function recallSpear(', '\n}\n')),
  reelSpear: hash(body(flight, 'export function reelSpear(', '\n}\n')),
  spearHit: hash(body(flight, 'export function spearHit(', '\n}\n')),
  dynbox: hash(body(patio, 'export function dynbox(item = {}) {', '\n}\n')),
  thwip: hash(body(audio, '  thwip(pos = null) {', '\n  },\n')),
  splash: hash(body(audio, '  splash(pos) {', '\n  },\n')),
  splat: hash(body(audio, '  splat(pos) {', '\n  },\n')),
};
const SOURCES = ['src/harpoon.js', 'src/harpoonflight.js', 'tools/unreal-engine/harpoon-contract.mjs'];
const r4 = (v) => Math.round(v * 1e4) / 1e4 + 0, r3 = (v) => Math.round(v * 1e3) / 1e3 + 0, r2 = (v) => Math.round(v * 1e2) / 1e2 + 0;
const cm = (v) => [r4(v.x * 100), r4(v.z * 100), r4(v.y * 100)]; // web m -> Unreal cm (coordinates.mjs)
const view = (v) => [-v.z, v.x, v.y], swap = (v) => [v.x, v.z, v.y]; // as export-scene.js carryData
const axes = (q, map) => Object.fromEntries([['x', [1, 0, 0]], ['y', [0, 0, 1]], ['z', [0, 1, 0]]]
  .map(([k, e]) => [k, map(new THREE.Vector3(...e).applyQuaternion(q)).map(r4)]));
const pose = (o) => ({ location: cm(o.getWorldPosition(new THREE.Vector3())), axes: axes(o.getWorldQuaternion(new THREE.Quaternion()), swap) });
const hex = (c) => '#' + c.getHexString();
const local = (v) => [r4(v.x * 100), r4(v.z * 100), r4(v.y * 100)]; // a point in a model's own frame, in Unreal cm

/** The triangles of `mesh` in `frame`'s own space: [a, b, c, na, nb, nc] in Unreal cm (with `colour` per triangle when asked). */
function triangles(mesh, frame) {
  frame.updateMatrixWorld(true);
  const m = new THREE.Matrix4().copy(frame.matrixWorld).invert().multiply(mesh.matrixWorld);
  const nm = new THREE.Matrix3().getNormalMatrix(m);
  const geo = mesh.geometry, p = geo.attributes.position, n = geo.attributes.normal, col = geo.attributes.color, idx = geo.index;
  const count = idx ? idx.count : p.count, out = [];
  const v = new THREE.Vector3();
  for (let i = 0; i < count; i += 3) {
    const k = [0, 1, 2].map((j) => (idx ? idx.getX(i + j) : i + j));
    const pts = k.map((j) => cm(v.fromBufferAttribute(p, j).applyMatrix4(m)).map(r2)); // (0.1 mm and 0.001: the box has 17 700 triangles)
    const nrm = k.map((j) => { v.fromBufferAttribute(n, j).applyMatrix3(nm).normalize(); return [r3(v.x), r3(v.z), r3(v.y)]; });
    const tri = [...pts, ...nrm];
    if (col) tri.colour = hex(new THREE.Color().setRGB(col.getX(k[0]), col.getY(k[0]), col.getZ(k[0]), THREE.LinearSRGBColorSpace));
    out.push(tri);
  }
  return out;
}
/** A vertex-coloured mesh's triangles grouped by colour: { '#rrggbb': [...] }. */
const byColour = (mesh, frame) => triangles(mesh, frame).reduce((acc, t) => ((acc[t.colour] ??= []).push([...t]), acc), {});

// ---- the box as Furniture places a FURNITURE row (src/furniture.js: yaw = rot + π, on its level's floor; `item.y` outdoors) --
const item = FURNITURE.find((f) => f.type === 'dynbox' && f.inside === 'harpoon');
if (!item) throw new Error('FURNITURE has no harpoon box');
const scene = new THREE.Scene(), camera = new THREE.PerspectiveCamera();
const box = dynbox(item);
if (box.position.y !== item.y) throw new Error('patio.js dynbox no longer stands on item.y');
box.rotation.y = THREE.MathUtils.degToRad(item.rot ?? 0) + Math.PI;
box.position.set(item.x, LEVELS[item.level].floor + box.position.y, item.z);
scene.add(box);
box.updateMatrixWorld(true);
const info = box.userData.box, lid = info.lid, pivot = lid.object;
const harpoon = new Harpoon(scene, camera, box, {});
const model = harpoon.model, spear = harpoon.spear;
model.updateMatrixWorld(true);

// ---- the box's and the lid's triangles, by material ---------------------------------------------------------------------
const boxLooks = {}, boxTris = {}, lidTris = {};
const inLid = (o) => { for (let q = o; q; q = q.parent) if (q === pivot) return true; return false; };
box.traverse((o) => {
  if (!o.isMesh || !o.visible || o.parent === lid.contents) return;
  const key = o.material.color.getHex() === PATIO.dynbox.color ? 'body' : 'dark';
  boxLooks[key] = { colour: hex(o.material.color), roughness: r4(o.material.roughness), metalness: r4(o.material.metalness ?? 0) };
  if (inLid(o)) (lidTris[key] ??= []).push(...triangles(o, pivot));
  else (boxTris[key] ??= []).push(...triangles(o, box));
});
const P = (x, y, z) => ({ web: [r4(x), r4(y), r4(z)], unreal: webToUnreal([x, y, z]).map(r4) });
const [lidRow] = storageMotion([lid], new Map([[pivot, 'furn_harpoon_lid']]), () => true, P);
if (!lidRow || lidRow.initiallyOpen) throw new Error('the harpoon box lid must export as a closed storage row');

// ---- the gun and the spear --------------------------------------------------------------------------------------------
const [gunMesh] = model.children.filter((c) => c.isMesh && c !== spear);
const gun = byColour(gunMesh, model);
const spearParts = byColour(spear, spear);
const look = { roughness: r4(gunMesh.material.roughness), metalness: r4(gunMesh.material.metalness) };
// the spear docked (Harpoon.dock): its tail at SPEAR_HOME, turned π about y (its point to the muzzle at −z)
if (!harpoonJs.includes("const MUZZLE = new THREE.Vector3(0, 0.026, -0.6), SPEAR_HOME = new THREE.Vector3(0, 0.026, 0.05);")
  || !harpoonJs.includes('this.spear.position.copy(SPEAR_HOME); this.spear.rotation.set(0, Math.PI, 0);')) throw new Error('harpoon.js dock / MUZZLE changed');
const docked = { location: local(spear.position), axes: axes(spear.quaternion, swap) };
const muzzle = local(new THREE.Vector3(0, 0.026, -0.6));
const home = pose(model);

// ---- the carry row (export-scene.js carryData for one Holdable) -----------------------------------------------------
const rest = restPose(model);
const viewPos = harpoon.heldPose.pos, viewRot = new THREE.Quaternion().setFromEuler(harpoon.heldPose.rot);
model.removeFromParent(); model.position.set(0, 0, 0); model.quaternion.identity(); model.updateMatrixWorld(true);
const bounds = new THREE.Box3().setFromObject(model), centre = bounds.getCenter(new THREE.Vector3()), half = bounds.getSize(new THREE.Vector3()).multiplyScalar(0.5);
const hand = handPose(harpoon, viewPos, viewRot, model.scale);
const c100 = (v) => v.map((x) => r4(100 * x));
const carry = { id: 'furn_harpoon', name: harpoon.name, pocketable: pocketable(harpoon), icon: inventoryIcon(harpoon),
  held: { location: c100(view(viewPos)), axes: axes(viewRot, view) },
  rest: { lift: r4(100 * rest.lift), axes: axes(rest.q, swap) }, grab: { centre: c100(swap(centre)), half: c100(swap(half)) }, hand };

const contract = {
  issue: 3066,
  sources: Object.fromEntries(SOURCES.map((p) => [p, hash(read(p))])),
  transcribed: TRANSCRIBED,
  // HARPOON in Unreal units: cm, cm/s, s (`drag` stays per second; hit radii in cm, `len` per cm of the fish)
  harpoon: { spear: HARPOON.spear * 100, speed: HARPOON.speed * 100, drag: HARPOON.drag, sink: HARPOON.sink * 100,
    gravity: HARPOON.gravity * 100, line: HARPOON.line * 100, flight: HARPOON.flight, stuck: HARPOON.stuck, reel: HARPOON.reel * 100,
    hitFish: HARPOON.hit.fish * 100, hitLen: HARPOON.hit.len, hitShark: HARPOON.hit.shark * 100, verdict: HARPOON.verdict,
    // #3343: Fishing.spearSpot: a swimmer's catch lies on the nearest dry bank spot on their side within `bank`, ground `ashore` over the water
    bank: HARPOON.bank * 100, ashore: 30,
    // Harpoon.shoot: from 0.35 m in front of the eye and 0.1 m lower; Harpoon.use: a click within 0.4 s of a shot is not another;
    // Harpoon.step: a stuck spear sits 0.05 m deep (its tail H.spear − 0.05 m back along the flight)
    ahead: 35, down: 10, useGap: 0.4, depth: 5,
    // the fish on the spear (Harpoon.strike): at H.spear − 0.12 m along the spear, turned (0, π/2, 0.5), scaled to its length
    carried: { location: local(new THREE.Vector3(0, 0, HARPOON.spear - 0.12)), axes: axes(new THREE.Quaternion().setFromEuler(new THREE.Euler(0, Math.PI / 2, 0.5)), swap) } },
  box: { item: { x: item.x, z: item.z, y: item.y, rot: item.rot }, pose: pose(box), looks: boxLooks, body: boxTris,
    lid: { pose: pose(pivot), triangles: lidTris, row: lidRow }, inner: { L: info.L * 100, D: info.D * 100, hb: info.hb * 100 } },
  model: { gun, spear: spearParts, look, docked, muzzle },
  home,
  carry,
  texts: { name: harpoon.name, use: harpoon.useLabel, back: `${harpoon.backVerb} ${harpoon.backName}`, lost: 'Fisken slet sig från harpunen',
    feet: 'Den ligger vid dina fötter.', shore: 'Den ligger på stranden.' }, // (#3343: Fishing.landSpeared, spot.ashore)
};
const file = new URL('./harpoon-contract.json', import.meta.url);
const text = JSON.stringify(contract) + '\n';
if (process.argv.includes('--check')) {
  const old = fs.existsSync(file) ? fs.readFileSync(file, 'utf8').replaceAll('\r\n', '\n') : '';
  if (old !== text) { console.error('harpoon-contract.json is stale: run node tools/unreal-engine/harpoon-contract.mjs'); process.exit(1); }
  console.log('harpoon contract ok');
} else {
  fs.writeFileSync(file, text);
  const n = (g) => Object.values(g).reduce((k, l) => k + l.length, 0);
  console.log(`harpoon contract: gun ${n(gun)} triangles (${Object.keys(gun).length} colours), spear ${n(spearParts)}, box ${n(boxTris)}, lid ${n(lidTris)}; `
    + `held at ${carry.held.location}, icon ${carry.icon}, pocketable ${carry.pocketable}; home ${home.location}; lid row ${lidRow.mode} ${lidRow.seconds}s`);
}
