// #2356: the hot-air balloon (#1646, #1770: src/balloon.js Balloon, src/balloongeo.js, BALLOON in src/config.js) for the
// Unreal port (python/build_balloon.py, tests/test_balloon.py). From the real web code:
//   * the model: the web's own merged mesh (envelope gores, basket wall, floor, rim, four ropes), every triangle in Unreal cm
//     (X = x, Y = z, Z = y) in the basket floor's frame, with its normal and its linear vertex colour;
//   * every BALLOON number the schedule, the circle and the basket use, in cm where they are lengths;
//   * the web's own answers: balloonScale / balloonPos at sample times of the wall clock, and a visitor standing in the basket
//     carried by Balloon.update over the end of a window (the balloon stays up while somebody is aboard).
// The web bodies the Python side transcribes are hashed: a change fails --check until the port is looked at again.
//   node tools/unreal-engine/balloon-contract.mjs [--check]
import fs from 'node:fs';
import { createHash } from 'node:crypto';
import * as THREE from 'three';
import { BALLOON } from '../../src/config.js';
import { Balloon } from '../../src/balloon.js';
import { balloonScale, balloonPos, basketCarries } from '../../src/balloongeo.js';
// #3343: the beers in the basket (#1770, src/balloonbeer.js) as carry things (the hand's rows as export-scene.js carryData)
const { makeBalloonBeers } = await import('../../src/balloonbeer.js');
const { pocketable } = await import('../../src/holdable.js');
const { inventoryIcon } = await import('../../src/inventoryhud.js');
const { handPose } = await import('./export-hand.js');

const read = (path) => fs.readFileSync(new URL(`../../${path}`, import.meta.url), 'utf8').replaceAll('\r\n', '\n');
const hash = (text) => createHash('sha256').update(text).digest('hex');
const body = (text, start, end) => { const i = text.indexOf(start); if (i < 0) throw new Error(`no ${start}`); return text.slice(i, text.indexOf(end, i) + end.length); };
const geo = read('src/balloongeo.js'), web = read('src/balloon.js'), config = read('src/config.js'), player = read('src/player.js');
const TRANSCRIBED = {
  balloonScale: hash(body(geo, 'export function balloonScale(', '\n}\n')),
  balloonPos: hash(body(geo, 'export function balloonPos(', '\n}\n')),
  basketCarries: hash(body(geo, 'export function basketCarries(', '\n}\n')),
  basketFloor: hash(body(geo, 'export function basketFloor(', '\n}\n')),
  basketCollide: hash(body(geo, 'export function basketCollide(', '\n}\n')),
  update: hash(body(web, '  update(player, hidden = false) {', '\n  }\n')),
  geometry: hash(body(web, 'function balloonGeometry() {', '\n}\n')),
  BALLOON: hash(body(config, 'export const BALLOON = {', '\n\n')),
  groundAt: hash(body(player, '    const bl = this.world.balloon;', '\n')),
  balloonBeer: hash(read('src/balloonbeer.js')), // #3343
  appearance: hash(body(web, '  appearance(t = this.clock()) {', '\n')),
};
// #3343: main.js's toast on a basket beer's first gulp of an appearance (the badge line)
const TOAST = "if (!balloon.toasted) { balloon.toasted = true; badge('🎈 Skål över molnen!', false); }";
if (!read('src/main.js').includes(TOAST)) throw new Error('main.js balloon toast changed');
const SOURCES = ['src/balloon.js', 'src/balloongeo.js', 'src/balloonbeer.js', 'tools/unreal-engine/balloon-contract.mjs'];
const r4 = (v) => Math.round(v * 1e4) / 1e4 + 0;
const cm = (x, y, z) => [r4(x * 100), r4(z * 100), r4(y * 100)]; // web m -> Unreal cm (coordinates.mjs)

// the web's own mesh, in the basket floor's frame (Balloon places the mesh at the floor centre)
const camera = { position: new THREE.Vector3(BALLOON.center.x, 0, BALLOON.center.z) };
const balloon = new Balloon({ scene: new THREE.Scene(), camera, clock: () => 0 });
const g = balloon.mesh.geometry, p = g.attributes.position, n = g.attributes.normal, c = g.attributes.color;
if (g.index) throw new Error('the balloon mesh is expected non-indexed');
const triangles = [];
for (let i = 0; i < p.count; i += 3) {
  const v = [i, i + 1, i + 2];
  triangles.push([...v.map((j) => cm(p.getX(j), p.getY(j), p.getZ(j))), ...v.map((j) => [r4(n.getX(j)), r4(n.getZ(j)), r4(n.getY(j))]),
    ...v.map((j) => [r4(c.getX(j)), r4(c.getY(j)), r4(c.getZ(j))])]);
}

// balloonScale / balloonPos at wall-clock times (s since 1970): the start of a window, its fade in, the middle, its fade out,
// the gap, and today's large clock values (the cos / sin of a large angle)
const B = BALLOON, base = 736000 * B.period;
const times = [0, 5, 12.5, 25, 600, B.window - B.fadeIn, B.window - 10, B.window, B.window + 100, B.period - 1, base, base + 12.5, base + 1234.5,
  base + B.window - 5, 1766700000, 1766700123.25];
const samples = times.map((t) => { const q = balloonPos(t); return { t, scale: r4(balloonScale(t)), at: cm(q.x, q.y, q.z) }; });

// a visitor standing in the basket (0.3 m east, 0.2 m north of its middle), 0.05 s steps, Balloon.update before
// player.update: `mid` in the middle of a window (carried along the circle), `end` over the start of its fade out (the basket
// stops carrying and holding once the scale drops under 0.999, about 0.46 s in: the web's visitor then falls)
const ride = (start, steps) => {
  const dt = 0.05, rows = [];
  let t = start;
  const b = new Balloon({ scene: new THREE.Scene(), camera, clock: () => t });
  const q = balloonPos(start), pl = { pos: { x: q.x + 0.3, y: q.y, z: q.z - 0.2 } };
  for (let i = 0; i <= steps; i++) {
    t = start + i * dt;
    camera.position.set(pl.pos.x, pl.pos.y + 1.6, pl.pos.z);
    b.update(pl, false);
    if (i % 4 === 0) rows.push({ t: r4(t), scale: r4(b.scale), visible: b.mesh.visible, active: b.active, aboard: b.aboard,
      feet: cm(pl.pos.x, pl.pos.y, pl.pos.z), basket: cm(b.pos.x, b.pos.y, b.pos.z) });
  }
  return { dt, start, offset: [30, -20], rows };
};
const rides = { mid: ride(base + 600, 40), end: ride(base + B.window - B.fadeIn - 1, 40) };
// basketCarries' zone at the edges, for the port's own check
const zone = [[0, 0.5], [B.basketR - 0.01, 0], [B.basketR + 0.01, 0], [0, -0.09], [0, -0.11], [0, 1.99], [0, 2.01]]
  .map(([dx, dy]) => ({ off: [r4(dx * 100), r4(dy * 100)], carries: basketCarries({ x: 0, y: 0, z: 0 }, dx, dy, 0) }));

// #3343: the basket's beers: the bottle's one mesh (bottom centre origin) with its vertex colours, each one's spot in the basket
// floor's frame (the beer group is a child of the balloon mesh) and its carry row
const view = (v) => [-v.z, v.x, v.y], swap = (v) => [v.x, v.z, v.y]; // as export-scene.js carryData
const axes = (q, map) => Object.fromEntries([['x', [1, 0, 0]], ['y', [0, 0, 1]], ['z', [0, 1, 0]]]
  .map(([k, e]) => [k, map(new THREE.Vector3(...e).applyQuaternion(q)).map(r4)]));
const beers = makeBalloonBeers(new THREE.Scene(), camera, balloon);
const bottle = beers[0].model.children[0].geometry, bp = bottle.attributes.position, bn = bottle.attributes.normal, bc = bottle.attributes.color;
if (bottle.index) throw new Error('the balloon beer mesh is expected non-indexed');
const bottleTris = [];
for (let i = 0; i < bp.count; i += 3) {
  const v = [i, i + 1, i + 2];
  bottleTris.push([...v.map((j) => cm(bp.getX(j), bp.getY(j), bp.getZ(j))), ...v.map((j) => [r4(bn.getX(j)), r4(bn.getZ(j)), r4(bn.getY(j))]),
    ...v.map((j) => [r4(bc.getX(j)), r4(bc.getY(j)), r4(bc.getZ(j))])]);
}
const beerRows = beers.map((b, i) => {
  const m = b.model;
  m.position.copy(b.local.pos); m.rotation.copy(b.local.rot); m.updateMatrix();
  const spot = { location: cm(m.position.x, m.position.y, m.position.z), axes: axes(m.quaternion, swap) };
  const viewPos = b.heldPose.pos, viewRot = new THREE.Quaternion().setFromEuler(b.heldPose.rot);
  const bounds = new THREE.Box3().setFromBufferAttribute(bp), centre = bounds.getCenter(new THREE.Vector3()), half = bounds.getSize(new THREE.Vector3()).multiplyScalar(0.5);
  const c100 = (v) => v.map((x) => r4(100 * x));
  const carry = { id: `furn_balloon_beer_${i}`, name: b.beer.name, pocketable: pocketable(b), icon: inventoryIcon(b),
    held: { location: c100(view(viewPos)), axes: axes(viewRot, view) },
    rest: { lift: r4(100 * b.rest.lift), axes: axes(b.rest.q, swap) }, grab: { centre: c100(swap(centre)), half: c100(swap(half.addScalar(0.015))) },
    hand: handPose(b, viewPos, viewRot, m.scale) };
  return { index: i, spot, carry };
});
const beer = { name: B.beer.name, ml: B.beer.ml, bottle: true, toast: '🎈 Skål över molnen!', triangles: bottleTris, rows: beerRows };

const contract = {
  issue: 2356,
  sources: Object.fromEntries(SOURCES.map((s) => [s, hash(read(s))])),
  transcribed: TRANSCRIBED,
  balloon: {
    center: cm(B.center.x, 0, B.center.z).slice(0, 2), radius: B.radius * 100, speed: B.speed * 100, floor: B.floor * 100, period: B.period,
    window: B.window, fadeIn: B.fadeIn, basketR: B.basketR * 100, rim: B.rim * 100, far: B.far * 100, envR: B.envR * 100, envLow: B.envLow * 100,
    carryBelow: 10, carryAbove: 200, // basketCarries: feet from 0.1 m under the floor to 2 m over it
    rimBelow: 30, rimSlack: 2, // basketCollide's inRim: feet from 0.3 m under the floor up to the rim less 2 cm
  },
  look: { side: 'double', shading: 'lambert', castShadow: false },
  // the mesh's base colours, linear (as the vertex colours): the rainbow's gores, then balloonGeometry's basket wall, floor,
  // rim and ropes; every vertex colour is one of them times a tint (the envelope darker towards its mouth)
  palette: [...B.rainbow, 0x9a7040, 0x7a5630, 0x5c4020, 0x4a3a28].map((h) => new THREE.Color(h).toArray().map(r4)),
  // #3343: the beers' bottle colours (balloonbeer.js bottleGeometry: glass, label, cap), linear, the same palette scheme
  beerPalette: [0x5b300f, 0xf0e2b6, 0xd8ae2e].map((h) => new THREE.Color(h).toArray().map(r4)),
  beer,
  triangles, samples, rides, zone,
};
const file = new URL('./balloon-contract.json', import.meta.url);
const text = JSON.stringify(contract) + '\n';
if (process.argv.includes('--check')) {
  const old = fs.existsSync(file) ? fs.readFileSync(file, 'utf8').replaceAll('\r\n', '\n') : '';
  if (old !== text) { console.error('balloon-contract.json is stale: run node tools/unreal-engine/balloon-contract.mjs'); process.exit(1); }
  console.log('balloon contract ok');
} else {
  fs.writeFileSync(file, text);
  console.log(`balloon contract: ${triangles.length} triangles; mid ride aboard ${rides.mid.rows.every((r) => r.aboard)}, end ride last aboard ${rides.end.rows.at(-1).aboard}`);
}
