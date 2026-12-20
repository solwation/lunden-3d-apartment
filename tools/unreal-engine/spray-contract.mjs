// #3078 (part of #2715): the spray cans in the grey electrical cabinet by Sankt Lars väg (#1707; src/elcabinet.js buildElCabinet,
// src/elcabinetbody.js, src/spraycan.js SprayCan, SPRAY / ELCABINET in src/config.js) for the Unreal port (python/build_spray.py,
// python/spray_hand.py, tests/test_spray.py). The cabinet's body is street.js's pole batch, which the world export already
// draws (omgivning); the door and the cans are main.js's and are not exported. From the real web code:
//   * the door: its triangles by vertex colour in its pivot's frame (Unreal cm, X = x, Y = z, Z = y as every exported node),
//     the closed pivot's pose and the door as a storage row (export-interaction-motion.js storageMotion, the row an exported
//     Openable gives); the shared look (roughness, metalness);
//   * each can (S.cans): its triangles by vertex colour in the model's frame, its home on the shelf, its carry row
//     (export-scene.js carryData for one Holdable: the pose in the view, how it lies put down, the grab box, the hand);
//   * SPRAY's painting numbers in Unreal units and the paint colour indices; the texts.
// The web bodies build_spray.py transcribes are hashed: a change fails --check until the port is looked at again.
//   node tools/unreal-engine/spray-contract.mjs [--check]
import fs from 'node:fs';
import { createHash } from 'node:crypto';
globalThis.window ??= globalThis; globalThis.localStorage ??= { getItem: () => null, setItem() {}, removeItem() {} };
const THREE = await import('three');
const { SPRAY, ELCABINET, SCORE } = await import('../../src/config.js');
const { lampGroundY } = await import('../../src/surroundings.js');
const { buildElCabinet } = await import('../../src/elcabinet.js');
const { cabinetY } = await import('../../src/elcabinetbody.js');
const { pocketable, restPose } = await import('../../src/holdable.js');
const { inventoryIcon } = await import('../../src/inventoryhud.js');
const { handPose } = await import('./export-hand.js');
const { storageMotion } = await import('./export-interaction-motion.js');
const { webToUnreal } = await import('./coordinates.mjs');

const read = (path) => fs.readFileSync(new URL(`../../${path}`, import.meta.url), 'utf8').replaceAll('\r\n', '\n');
const hash = (text) => createHash('sha256').update(text).digest('hex');
const body = (text, start, end) => { const i = text.indexOf(start); if (i < 0) throw new Error(`no ${start}`); return text.slice(i, text.indexOf(end, i) + end.length); };
const can = read('src/spraycan.js'), graffiti = read('src/graffiti.js'), audio = read('src/audio.js');
const TRANSCRIBED = {
  target: hash(body(can, '  get target() {', '\n  }\n')),
  trigger: hash(body(can, '  trigger(on) {', '\n  }\n')),
  use: hash(body(can, '  use() {', '\n  }\n')),
  start: hash(body(can, '  start() {', '\n  }\n')),
  sprayOnce: hash(body(can, '  sprayOnce() {', '\n  }\n')),
  tick: hash(body(can, '  tick(dt) {', '\n  }\n')),
  add: hash(body(graffiti, '  add({ point, normal }, c, dist = 1) {', '\n  }\n')),
  spray: hash(body(audio, '  spray(pos) {', '\n  },\n')),
  clink: hash(body(audio, '  clink(pos) {', '\n  },\n')),
};
const SOURCES = ['src/spraycan.js', 'src/elcabinet.js', 'src/elcabinetbody.js', 'tools/unreal-engine/spray-contract.mjs'];
const r4 = (v) => Math.round(v * 1e4) / 1e4 + 0, r3 = (v) => Math.round(v * 1e3) / 1e3 + 0, r2 = (v) => Math.round(v * 1e2) / 1e2 + 0;
const cm = (v) => [r4(v.x * 100), r4(v.z * 100), r4(v.y * 100)]; // web m -> Unreal cm (coordinates.mjs)
const view = (v) => [-v.z, v.x, v.y], swap = (v) => [v.x, v.z, v.y]; // as export-scene.js carryData
const axes = (q, map) => Object.fromEntries([['x', [1, 0, 0]], ['y', [0, 0, 1]], ['z', [0, 1, 0]]]
  .map(([k, e]) => [k, map(new THREE.Vector3(...e).applyQuaternion(q)).map(r4)]));
const pose = (o) => ({ location: cm(o.getWorldPosition(new THREE.Vector3())), axes: axes(o.getWorldQuaternion(new THREE.Quaternion()), swap) });
const hex = (c) => '#' + c.getHexString();

/** A vertex-coloured mesh's triangles in `frame`'s own space, grouped by colour: { '#rrggbb': [[a, b, c, na, nb, nc] …] } (cm). */
function byColour(mesh, frame) {
  frame.updateMatrixWorld(true);
  const m = new THREE.Matrix4().copy(frame.matrixWorld).invert().multiply(mesh.matrixWorld), nm = new THREE.Matrix3().getNormalMatrix(m);
  const geo = mesh.geometry, p = geo.attributes.position, n = geo.attributes.normal, col = geo.attributes.color, idx = geo.index;
  const count = idx ? idx.count : p.count, out = {}, v = new THREE.Vector3();
  for (let i = 0; i < count; i += 3) {
    const k = [0, 1, 2].map((j) => (idx ? idx.getX(i + j) : i + j));
    const pts = k.map((j) => cm(v.fromBufferAttribute(p, j).applyMatrix4(m)).map(r2));
    const nrm = k.map((j) => { v.fromBufferAttribute(n, j).applyMatrix3(nm).normalize(); return [r3(v.x), r3(v.z), r3(v.y)]; });
    const c = hex(new THREE.Color().setRGB(col.getX(k[0]), col.getY(k[0]), col.getZ(k[0]), THREE.LinearSRGBColorSpace));
    (out[c] ??= []).push([...pts, ...nrm]);
  }
  return out;
}

// ---- the cabinet as main.js builds it (the same ground: surroundings.js lampGroundY) --------------------------------------
const scene = new THREE.Scene(), camera = new THREE.PerspectiveCamera();
const { group, lid, cans } = buildElCabinet(scene, camera, lampGroundY, {}, {});
group.updateMatrixWorld(true);
const pivot = lid.object, [doorMesh] = pivot.children;
const P = (x, y, z) => ({ web: [r4(x), r4(y), r4(z)], unreal: webToUnreal([x, y, z]).map(r4) });
const [doorRow] = storageMotion([lid], new Map([[pivot, 'furn_spray_door']]), () => true, P);
if (!doorRow || doorRow.initiallyOpen || doorRow.mode !== 'hinge') throw new Error('the cabinet door must export as a closed hinge row');
const door = { pose: pose(pivot), triangles: byColour(doorMesh, pivot), row: doorRow,
  look: { roughness: r4(doorMesh.material.roughness), metalness: r4(doorMesh.material.metalness) } };

// ---- the cans: their models, homes and carry rows ---------------------------------------------------------------------------
const canLook = { roughness: r4(cans[0].model.children[0].material.roughness), metalness: r4(cans[0].model.children[0].material.metalness) };
const items = cans.map((c, i) => {
  const model = c.model, mesh = model.children[0];
  model.position.copy(c.home.pos); model.rotation.copy(c.home.rot); model.updateMatrixWorld(true);
  const home = pose(model), triangles = byColour(mesh, model);
  const rest = restPose(model);
  const viewPos = c.heldPose.pos, viewRot = new THREE.Quaternion().setFromEuler(c.heldPose.rot);
  model.removeFromParent(); model.position.set(0, 0, 0); model.quaternion.identity(); model.updateMatrixWorld(true);
  const bounds = new THREE.Box3().setFromObject(model), centre = bounds.getCenter(new THREE.Vector3()), half = bounds.getSize(new THREE.Vector3()).multiplyScalar(0.5);
  const c100 = (v) => v.map((x) => r4(100 * x));
  const carry = { id: `furn_spray_${i}`, name: c.name, pocketable: pocketable(c), icon: inventoryIcon(c),
    held: { location: c100(view(viewPos)), axes: axes(viewRot, view) },
    rest: { lift: r4(100 * rest.lift), axes: axes(rest.q, swap) }, grab: { centre: c100(swap(centre)), half: c100(swap(half)) },
    hand: handPose(c, viewPos, viewRot, model.scale) };
  return { index: i, colour: hex(new THREE.Color(SPRAY.cans[i].color)), home, triangles, carry };
});

const contract = {
  issue: 3078,
  sources: Object.fromEntries(SOURCES.map((p) => [p, hash(read(p))])),
  transcribed: TRANSCRIBED,
  cabinet: { x: ELCABINET.x, z: ELCABINET.z, yaw: ELCABINET.yaw, bottom: r4(cabinetY(lampGroundY) * 100), pose: pose(group) },
  door,
  cans: items,
  canLook,
  // SPRAY in Unreal units (cm, s): the paint's reach from the eye, the spot's size at the surface and its growth per metre,
  // the time between spots, the gap under which a spot of the same can is skipped, the aim's scatter (rad), a click's burst,
  // the hiss's period (SprayCan.tick: 0.28 s) and the take's clink
  spray: { range: SPRAY.range * 100, size: SPRAY.size * 100, grow: SPRAY.grow * 100, every: SPRAY.every, gap: SPRAY.gap * 100,
    jitter: SPRAY.jitter, tap: SPRAY.tap, hiss: 0.28, sizeRandom: [0.85, 0.3], useGap: 0.4,
    cost: SCORE.penalties.spray }, // (points per started second, BPC_LundenStats.Penalize('spray'), #3252)
  texts: { use: cans[0].useLabel, back: `${cans[0].backVerb}`, names: cans.map((c) => c.name) },
};
const file = new URL('./spray-contract.json', import.meta.url);
const text = JSON.stringify(contract) + '\n';
if (process.argv.includes('--check')) {
  const old = fs.existsSync(file) ? fs.readFileSync(file, 'utf8').replaceAll('\r\n', '\n') : '';
  if (old !== text) { console.error('spray-contract.json is stale: run node tools/unreal-engine/spray-contract.mjs'); process.exit(1); }
  console.log('spray contract ok');
} else {
  fs.writeFileSync(file, text);
  const n = (g) => Object.values(g).reduce((k, l) => k + l.length, 0);
  console.log(`spray contract: door ${n(door.triangles)} triangles (${Object.keys(door.triangles).length} colours), ${items.length} cans of `
    + `${n(items[0].triangles)} triangles; held at ${items[0].carry.held.location}, icon ${items[0].carry.icon}, pocketable ${items[0].carry.pocketable}; `
    + `door ${doorRow.mode} ${r3(doorRow.seconds)} s; cabinet bottom ${contract.cabinet.bottom} cm`);
}
