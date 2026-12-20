// #3069: the AK-47 in the NORDLI chest in Sovrum 1's Klk (#196; src/rifle.js Rifle, a Trinket in the wide bottom drawer, RIFLE
// in src/config.js) for the Unreal port (python/build_rifle.py, python/rifle_hand.py, tests/test_rifle.py). From the real web code:
//   * the rifle: every triangle of its steel and wood parts in the model's own frame and the magazine's in the magazine's frame,
//     in Unreal cm (X = x, Y = z, Z = y, as every node of the export); the three looks; the magazine's place, the muzzle flash's
//     place and its three quads;
//   * its home: the rifle on its side in the chest's wide bottom drawer (src/furniture.js nordli + addDrawer, the FURNITURE row
//     with `rifle: true`), as a world pose, and the drawer's local frame; the zone export already holds a still copy of it in
//     that drawer (build_rifle.py hides it and puts the carry thing in its place);
//   * the carry row (export-scene.js carryData for one Holdable: the pose in the view, how it lies put down, the grab box, the
//     hand round the pistol grip);
//   * RIFLE's numbers (rounds, rate, spread, range, the reload and the dropped magazines), the hold's recoil and reload literals,
//     MARKS.kinds.hole, and the texts.
// The web bodies it transcribes are hashed: a change fails --check until the port is looked at again.
//   node tools/unreal-engine/rifle-contract.mjs [--check]
import fs from 'node:fs';
import { createHash } from 'node:crypto';
globalThis.window ??= globalThis; globalThis.localStorage ??= { getItem: () => null, setItem() {}, removeItem() {} };
// rifleModel draws the flash's star on a canvas: a 2D context that draws nothing is enough here (build_rifle.py draws its own)
globalThis.document ??= { createElement: () => ({ width: 0, height: 0, getContext: () => new Proxy({}, {
  get: (_, k) => (k === 'createRadialGradient' ? () => ({ addColorStop() {} }) : () => {}), set: () => true }) }) };
const THREE = await import('three');
const { RIFLE, FURNITURE, LEVELS, MARKS } = await import('../../src/config.js');
const { Rifle, rifleModel } = await import('../../src/rifle.js');
const { pocketable } = await import('../../src/holdable.js');
const { inventoryIcon } = await import('../../src/inventoryhud.js');
const { handPose } = await import('./export-hand.js');

const read = (path) => fs.readFileSync(new URL(`../../${path}`, import.meta.url), 'utf8').replaceAll('\r\n', '\n');
const hash = (text) => createHash('sha256').update(text).digest('hex');
const body = (text, start, end) => { const i = text.indexOf(start); if (i < 0) throw new Error(`no ${start}`); return text.slice(i, text.indexOf(end, i) + end.length); };
const rifleJs = read('src/rifle.js'), furniture = read('src/furniture.js'), audio = read('src/audio.js'), marks = read('src/marks.js');
const TRANSCRIBED = {
  magazine: hash(body(rifleJs, 'function magazine() {', '\n}\n')),
  rifleModel: hash(body(rifleJs, 'export function rifleModel() {', '\n}\n')),
  constructor: hash(body(rifleJs, '  constructor(scene, camera, opts) {', '\n  }\n')),
  trigger: hash(body(rifleJs, '  trigger(on) {', '\n  }\n')),
  use: hash(body(rifleJs, '  use() {', '\n  }\n')),
  shoot: hash(body(rifleJs, '  shoot() {', '\n  }\n')),
  dropMag: hash(body(rifleJs, '  dropMag() {', '\n  }\n')),
  goHome: hash(body(rifleJs, '  goHome() {', '}\n')),
  tick: hash(body(rifleJs, '  tick(dt) {', '\n  }\n')),
  updateDrops: hash(body(rifleJs, '  updateDrops(dt) {', '\n  }\n')),
  nordli: hash(body(furniture, 'function nordli(item) {', '\n}\n')),
  addDrawer: hash(body(furniture, 'function addDrawer(g, name,', '\n}\n')),
  gunshot: hash(body(audio, '  gunshot(pos) {', '\n  },\n')),
  magOut: hash(body(audio, '  magOut(pos) {', '\n  },\n')),
  magIn: hash(body(audio, '  magIn(pos) {', '\n  },\n')),
  clatter: hash(body(audio, '  clatter(pos) {', '\n  },\n')),
  hole: hash(body(marks, '  hole: () => canvas(64, (g, n) => {', '\n  }),\n')),
};
const SOURCES = ['src/rifle.js', 'tools/unreal-engine/rifle-contract.mjs'];
const r4 = (v) => Math.round(v * 1e4) / 1e4 + 0, r3 = (v) => Math.round(v * 1e3) / 1e3 + 0, r2 = (v) => Math.round(v * 1e2) / 1e2 + 0;
const cm = (v) => [r4(v.x * 100), r4(v.z * 100), r4(v.y * 100)]; // web m -> Unreal cm (coordinates.mjs)
const view = (v) => [-v.z, v.x, v.y], swap = (v) => [v.x, v.z, v.y]; // as export-scene.js carryData
const axes = (q, map) => Object.fromEntries([['x', [1, 0, 0]], ['y', [0, 0, 1]], ['z', [0, 1, 0]]]
  .map(([k, e]) => [k, map(new THREE.Vector3(...e).applyQuaternion(q)).map(r4)]));
const pose = (o) => ({ location: cm(o.getWorldPosition(new THREE.Vector3())), axes: axes(o.getWorldQuaternion(new THREE.Quaternion()), swap) });
const hex = (c) => '#' + c.getHexString();
const local = (v) => [r4(v.x * 100), r4(v.z * 100), r4(v.y * 100)]; // a point in a model's own frame, in Unreal cm

/** The triangles of `mesh` in `frame`'s own space: [a, b, c, na, nb, nc] in Unreal cm. */
function triangles(mesh, frame) {
  frame.updateMatrixWorld(true);
  const m = new THREE.Matrix4().copy(frame.matrixWorld).invert().multiply(mesh.matrixWorld);
  const nm = new THREE.Matrix3().getNormalMatrix(m);
  const geo = mesh.geometry, p = geo.attributes.position, n = geo.attributes.normal, idx = geo.index;
  const count = idx ? idx.count : p.count, out = [];
  const v = new THREE.Vector3();
  for (let i = 0; i < count; i += 3) {
    const k = [0, 1, 2].map((j) => (idx ? idx.getX(i + j) : i + j));
    const pts = k.map((j) => cm(v.fromBufferAttribute(p, j).applyMatrix4(m)).map(r2));
    const nrm = k.map((j) => { v.fromBufferAttribute(n, j).applyMatrix3(nm).normalize(); return [r3(v.x), r3(v.z), r3(v.y)]; });
    out.push([...pts, ...nrm]);
  }
  return out;
}

// ---- the chest and its wide bottom drawer as Furniture places the FURNITURE row (src/furniture.js: yaw = rot + π, on its
// level's floor) and nordli / addDrawer lay out row 3, part [0, 2/3]: the drawer's anchor, its moving object, the rifle in it
const item = FURNITURE.find((f) => f.type === 'nordli' && f.rifle);
if (!item) throw new Error('FURNITURE has no NORDLI with the rifle');
for (const line of [
  'const { w, h, d } = item, plinth = 0.06, gap = 0.004, rowH = (h - plinth - 0.02) / 4;',
  'const y0 = plinth + 0.01 + (3 - r) * rowH, narrowLeft = r < 2;',
  "const parts = narrowLeft ? [[0, 1 / 3], [1 / 3, 1]] : [[0, 2 / 3], [2 / 3, 1]];",
  'const x0 = -w / 2 + a * w + gap, x1 = -w / 2 + b * w - gap, cx = (x0 + x1) / 2;',
  "const dr = addDrawer(g, 'lådan', { x: cx, y: y0 + gap, zf: d / 2, w: x1 - x0, h: rowH - 2 * gap, depth: d - 0.08, front: white, inner: white,",
  'if (item.rifle && r === 3 && a === 0) {',
  'gun.quaternion.setFromAxisAngle(new THREE.Vector3(0, 1, 0), Math.PI / 2).multiply(new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(0, 0, 1), Math.PI / 2));',
  'gun.position.set(0.21, 0.046, -0.11);',
  'box.add(gun);',
  "(g.userData.things ??= []).push({ model: gun, kind: 'rifle', name: 'AK-47:an', homeParent: box, drawer: dr, back: 'lådan', parts: { mag, flash } });",
]) if (!furniture.includes(line)) throw new Error(`furniture.js nordli changed: ${line}`);
if (!furniture.includes('anchor.position.set(x, y, zf);') || !furniture.includes('const o = new THREE.Group();\n  anchor.add(o);')) throw new Error('furniture.js addDrawer changed');
const { w, h, d } = item, plinth = 0.06, gap = 0.004, rowH = (h - plinth - 0.02) / 4;
const x0 = -w / 2 + gap, x1 = -w / 2 + (2 / 3) * w - gap;
const scene = new THREE.Scene(), camera = new THREE.PerspectiveCamera();
const chest = new THREE.Group();
chest.position.set(item.x, LEVELS[item.level].floor, item.z);
chest.rotation.y = THREE.MathUtils.degToRad(item.rot ?? 0) + Math.PI;
scene.add(chest);
const anchor = new THREE.Group();
anchor.position.set((x0 + x1) / 2, plinth + 0.01 + gap, d / 2);
chest.add(anchor);
const box = new THREE.Group(); // the drawer's moving object (Openable: it slides out along its anchor's +z)
anchor.add(box);
const { g: gun, mag, flash } = rifleModel();
gun.quaternion.setFromAxisAngle(new THREE.Vector3(0, 1, 0), Math.PI / 2).multiply(new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(0, 0, 1), Math.PI / 2));
gun.position.set(0.21, 0.046, -0.11);
box.add(gun);
scene.updateMatrixWorld(true);
const rifle = new Rifle(scene, camera, { model: gun, kind: 'rifle', name: 'AK-47:an', homeParent: box, drawer: { isOpen: false }, back: 'lådan', parts: { mag, flash } });
const home = pose(gun);
const drawer = { location: cm(anchor.getWorldPosition(new THREE.Vector3())), out: r4(100 * 0.3),
  gun: { location: local(gun.position), axes: axes(gun.quaternion, swap) } };

// ---- the parts: steel and wood in the gun's frame (the magazine and the flash left out), the magazine in its own frame ------
const inside = (o, root) => { for (let q = o; q; q = q.parent) if (q === root) return true; return false; };
const looks = {}, parts = {};
const keyOf = (m) => (m.color.getHex() === 0x8a4b25 ? 'wood' : m.color.getHex() === 0x2a2624 ? 'mag' : 'steel');
gun.traverse((o) => {
  if (!o.isMesh || inside(o, flash)) return;
  const key = keyOf(o.material);
  looks[key] = { colour: hex(o.material.color), roughness: r4(o.material.roughness), metalness: r4(o.material.metalness ?? 0) };
  (parts[key] ??= []).push(...triangles(o, inside(o, mag) ? mag : gun));
});
if (Object.keys(parts).sort().join() !== 'mag,steel,wood') throw new Error(`rifle.js materials changed: ${Object.keys(parts)}`);
const meshCount = (() => { let n = 0; gun.traverse((o) => { if (o.isMesh && !inside(o, flash)) n++; }); return n; })();
// the flash: two crossed 0.12 m quads facing along the barrel and a 0.06 x 0.16 m one lying flat, at (0, 0.004, -0.6)
if (!rifleJs.includes('new THREE.PlaneGeometry(0.12, 0.12), fm); q.rotation.z = a;') || !rifleJs.includes('new THREE.PlaneGeometry(0.06, 0.16), fm); side.rotation.x = Math.PI / 2;')
  || !rifleJs.includes('flash.position.set(0, 0.004, -0.6);')) throw new Error('rifle.js flash changed');
const muzzle = { location: local(flash.position), front: 12, side: [6, 16] };
const magHome = local(mag.position);

// ---- the carry row (export-scene.js carryData for one Holdable) -----------------------------------------------------
const rest = rifle.rest;
const viewPos = rifle.heldPose.pos, viewRot = new THREE.Quaternion().setFromEuler(rifle.heldPose.rot);
flash.removeFromParent(); // (hidden: no part of the grab box)
gun.removeFromParent(); gun.position.set(0, 0, 0); gun.quaternion.identity(); gun.updateMatrixWorld(true);
const bounds = new THREE.Box3().setFromObject(gun), centre = bounds.getCenter(new THREE.Vector3()), half = bounds.getSize(new THREE.Vector3()).multiplyScalar(0.5);
const hand = handPose(rifle, viewPos, viewRot, gun.scale);
const c100 = (v) => v.map((x) => r4(100 * x));
const carry = { id: 'furn_rifle', name: rifle.name, pocketable: pocketable(rifle), icon: inventoryIcon(rifle),
  held: { location: c100(view(viewPos)), axes: axes(viewRot, view) },
  rest: { lift: r4(100 * rest.lift), axes: axes(rest.q, swap) }, grab: { centre: c100(swap(centre)), half: c100(swap(half)) }, hand };

// ---- the hold (Rifle.tick) and the reload, as literals the port follows -------------------------------------------------
for (const line of [
  'this.kick = Math.max(0, this.kick - dt * 14);',
  'const out = Math.min(1, t / 0.35), back = Math.max(0, Math.min(1, (t - 0.75) / 0.45));',
  'this.mag.position.copy(this.magHome).add(new THREE.Vector3(0, t < 0.75 ? -0.09 * out : -0.12 * (1 - back), 0));',
  'if (t0 < 1.2 && t >= 1.2) { sfx.magIn(this.where()); this.ammo = R.mag; }',
  'this.model.position.set(R.held.x, R.held.y - 0.05 * r, R.held.z + 0.04 * this.kick);',
  'this.model.rotation.set(0.02 + 0.06 * this.kick + 0.35 * r, 0.03, 0.5 * r);',
  'this.flashT = 0.045;',
  'if (!this.held || performance.now() - this.trigAt < 400) return;',
  "d.m.position.y = d.floor + 0.015; d.down = true;",
  "this.drops.push({ m, v: new THREE.Vector3((Math.random() - 0.5) * 0.4, -0.3, (Math.random() - 0.5) * 0.4), spin: (Math.random() - 0.5) * 6, floor, age: 0, down: false });",
]) if (!rifleJs.includes(line)) throw new Error(`rifle.js changed: ${line}`);
const H = MARKS.kinds.hole;
const contract = {
  issue: 3069,
  sources: Object.fromEntries(SOURCES.map((p) => [p, hash(read(p))])),
  transcribed: TRANSCRIBED,
  // RIFLE in Unreal units (cm, s); the hold's literals (Rifle.tick: cm, radians); the hole marks (MARKS)
  rifle: { mag: RIFLE.mag, rpm: RIFLE.rpm, spread: RIFLE.spread, range: RIFLE.range * 100, reloadDelay: RIFLE.reloadDelay,
    reloadSeconds: RIFLE.reloadSeconds, magLife: RIFLE.magLife, maxDrops: RIFLE.maxDrops, useGap: 0.4, flash: 0.045,
    kickDecay: 14, kickBack: 4, kickPitch: 0.06, reloadDown: 5, reloadPitch: 0.35, reloadRoll: 0.5,
    magOut: { at: 0.35, down: 9 }, magIn: { at: 0.75, from: 12, over: 0.45, click: 1.2 },
    drop: { spread: 40, down: 30, spin: 6, gravity: 980, rest: 1.5 } },
  holes: { size: H.size * 100, life: H.life, fade: MARKS.fade, max: MARKS.max },
  model: { parts, looks, magHome, muzzle, meshes: meshCount },
  home,
  drawer,
  carry,
  texts: { name: rifle.name, use: rifle.useLabel, back: `${rifle.backVerb} ${rifle.backName}` },
};
const file = new URL('./rifle-contract.json', import.meta.url);
const text = JSON.stringify(contract) + '\n';
if (process.argv.includes('--check')) {
  const old = fs.existsSync(file) ? fs.readFileSync(file, 'utf8').replaceAll('\r\n', '\n') : '';
  if (old !== text) { console.error('rifle-contract.json is stale: run node tools/unreal-engine/rifle-contract.mjs'); process.exit(1); }
  console.log('rifle contract ok');
} else {
  fs.writeFileSync(file, text);
  const n = (p) => p.length;
  console.log(`rifle contract: steel ${n(parts.steel)}, wood ${n(parts.wood)}, mag ${n(parts.mag)} triangles, ${meshCount} meshes; held at ${carry.held.location}, `
    + `icon ${carry.icon}, pocketable ${carry.pocketable}; home ${home.location}; drawer anchor ${drawer.location}`);
}
