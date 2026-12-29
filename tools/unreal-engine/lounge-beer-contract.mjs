// #3413: the big beer served on the patio's lounge table (#117, #472: src/beer.js Beer) for the Unreal port
// (python/build_lounge_beer.py, tests/test_lounge_beer.py). From the web's own class:
//   * the tankard: its glass (wall, bottom, handle), the beer (one unit high, scaled to the level) and the foam as triangles
//     in Unreal cm (X = x, Y = z, Z = y) with the bottom centre at the origin;
//   * where Beer.placeForSpot puts it for each seat of the lounge sofa, with the table at its place in src/config.js;
//   * its carry row (as export-scene.js carryData), the gulps, and the level's heights as Beer.setLevel sets them.
// The web bodies the Python side transcribes are hashed: a change fails --check until the port is looked at again.
//   node tools/unreal-engine/lounge-beer-contract.mjs [--check]
import fs from 'node:fs';
import { createHash } from 'node:crypto';
import * as THREE from 'three';
import { BEER, BREAK, FURNITURE, PATIO } from '../../src/config.js';
// (the sofa's cushions paint a canvas; only its seats are read here)
const context = new Proxy({}, { get: (o, k) => o[k] ?? ((...a) => (k === 'createImageData' || k === 'getImageData' ? { data: new Uint8ClampedArray(a.at(-1) * a.at(-2) * 4) } : { addColorStop() {} })), set: (o, k, v) => { o[k] = v; return true; } });
globalThis.document ??= { createElement: () => ({ width: 1, height: 1, style: {}, getContext: () => context }) };
const { Beer } = await import('../../src/beer.js');
const { veronasofa } = await import('../../src/patio.js');
const { pocketable } = await import('../../src/holdable.js');
const { inventoryIcon } = await import('../../src/inventoryhud.js');
const { handPose } = await import('./export-hand.js');

const read = (path) => fs.readFileSync(new URL(`../../${path}`, import.meta.url), 'utf8').replaceAll('\r\n', '\n');
const hash = (text) => createHash('sha256').update(text).digest('hex');
const main = read('src/main.js');
for (const line of ["if (target.name === 'loungesoffan') beer.serve(spot);", "if (target.name === 'loungesoffan' && now && beer.out) beer.serve(spot);",
  "beer.onGulp = () => bump('beer');", "breaker.add(beer, 'beer');", 'if (!on) beer.show(false); else beer.show(beer.out);'])
  if (!main.includes(line)) throw new Error(`main.js changed: ${line}`);
const r4 = (v) => Math.round(v * 1e4) / 1e4 + 0;
const cm = (v) => [r4(v.x * 100), r4(v.z * 100), r4(v.y * 100)];
const view = (v) => [-v.z, v.x, v.y], swap = (v) => [v.x, v.z, v.y]; // as export-scene.js carryData
const axes = (q, map) => Object.fromEntries([['x', [1, 0, 0]], ['y', [0, 0, 1]], ['z', [0, 1, 0]]]
  .map(([k, e]) => [k, map(new THREE.Vector3(...e).applyQuaternion(q)).map(r4)]));
/** A furniture piece where furniture.js puts it: its yaw is `rot` + 180°. */
const place = (item, object = new THREE.Group()) => {
  object.position.set(item.x, 0, item.z); object.rotation.y = THREE.MathUtils.degToRad(item.rot ?? 0) + Math.PI; object.updateMatrixWorld(true);
  return object;
};

const table = place(FURNITURE.find((f) => f.type === 'slattable'));
const camera = new THREE.PerspectiveCamera();
const beer = new Beer(new THREE.Scene(), camera, { furniture: { movable: [{ item: { type: 'slattable' }, object: table }] } });

/** The triangles of meshes under the tankard (its own frame): [a, b, c, na, nb, nc]. */
function triangles(meshes) {
  const out = [];
  for (const mesh of meshes) {
    mesh.updateMatrix();
    const geo = mesh.geometry.index ? mesh.geometry.toNonIndexed() : mesh.geometry, p = geo.attributes.position, n = geo.attributes.normal;
    const nm = new THREE.Matrix3().getNormalMatrix(mesh.matrix), v = new THREE.Vector3();
    const point = (i) => cm(v.fromBufferAttribute(p, i).applyMatrix4(mesh.matrix)), normal = (i) => swap(v.fromBufferAttribute(n, i).applyMatrix3(nm).normalize()).map(r4);
    for (let i = 0; i < p.count; i += 3) {
      const a = point(i), b = point(i + 1), c = point(i + 2);
      const same = (s, t) => s.every((x, k) => x === t[k]);
      if (!same(a, b) && !same(b, c) && !same(a, c)) out.push([a, b, c, normal(i), normal(i + 1), normal(i + 2)]);
    }
  }
  return out;
}
const levels = [];
for (const level of [1, 0.8, 0.6, 0.4, 0.2, 0]) {
  beer.setLevel(level);
  levels.push({ level, height: r4(beer.beer.scale.y * 100), beerZ: r4(beer.beer.position.y * 100), foamZ: r4(beer.foam.position.y * 100), visible: beer.beer.visible });
}
beer.setLevel(1);
const [wall, base, handle] = beer.model.children;
const still = (mesh) => new THREE.Mesh(mesh.geometry, mesh.material); // at the origin, one unit high
const parts = { glass: triangles([wall, base, handle]), beer: triangles([still(beer.beer)]), foam: triangles([still(beer.foam)]) };

// the seats: src/patio.js veronasofa's rest spots in the world, in FURNITURE's order (measurements spawn.rest.spots `loungesoffan`)
const home = () => ({ location: cm(beer.home.pos), axes: axes(new THREE.Quaternion().setFromEuler(beer.home.rot), swap) });
const seats = [];
for (const item of FURNITURE.filter((f) => f.type === 'veronasofa')) {
  const sofa = veronasofa(item);
  place(item, sofa);
  for (const s of sofa.userData.rest.spots) {
    const pos = sofa.localToWorld(new THREE.Vector3(s.x, s.y, s.z));
    beer.placeForSpot({ pos, dir: s.dir });
    seats.push({ at: cm(pos).slice(0, 2), home: home() });
  }
}

const m = beer.model, viewRot = new THREE.Quaternion().setFromEuler(beer.heldPose.rot), { pos, size } = beer.pick ?? { size: [0.16, BEER.h + 0.04, 0.16] };
const grab = { centre: [0, 0, r4(BEER.h * 50)], half: [size[0], size[2], size[1]].map((x) => r4(x * 50)) };
const contract = {
  issue: 3413,
  sources: Object.fromEntries(['src/beer.js', 'tools/unreal-engine/lounge-beer-contract.mjs'].map((s) => [s, hash(read(s))])),
  sofa: 'loungesoffan', table: cm(table.position),
  beer: { name: beer.name, back: beer.backName, gulp: BEER.gulp, radius: BEER.r * 100, height: BEER.h * 100, cooldown: 0.6 },
  colours: { glass: 0xe8f0f2, glassOpacity: 0.32, beer: 0xd99a1e, foam: 0xfbf6ea },
  break: BREAK.kinds.beer, levels, seats, parts,
  carry: { id: 'furn_lounge_beer', name: beer.name, pocketable: pocketable(beer), icon: inventoryIcon(beer),
    held: { location: view(beer.heldPose.pos).map((x) => r4(x * 100)), axes: axes(viewRot, view) },
    rest: { lift: r4(100 * beer.rest.lift), axes: axes(beer.rest.q, swap) }, grab, hand: handPose(beer, beer.heldPose.pos, viewRot, m.scale) },
};
for (const [key, value] of Object.entries({ glass: contract.colours.glass, beer: contract.colours.beer, foam: contract.colours.foam })) {
  const mesh = { glass: wall, beer: beer.beer, foam: beer.foam }[key];
  if (mesh.material.color.getHex() !== value) throw new Error(`the tankard's ${key} colour changed`);
}
const file = new URL('./lounge-beer-contract.json', import.meta.url), text = JSON.stringify(contract) + '\n';
if (process.argv.includes('--check')) {
  const old = fs.existsSync(file) ? fs.readFileSync(file, 'utf8').replaceAll('\r\n', '\n') : '';
  if (old !== text) { console.error('lounge-beer-contract.json is stale: run node tools/unreal-engine/lounge-beer-contract.mjs'); process.exit(1); }
  console.log('lounge beer contract ok');
} else {
  fs.writeFileSync(file, text);
  console.log(`lounge beer contract: ${seats.length} seats, triangles ${Object.values(parts).map((p) => p.length).join(' / ')}`);
}
