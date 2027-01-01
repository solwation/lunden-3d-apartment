// #3496. node tools/unreal-engine/furniture-shapes.mjs [--check]
// What Unreal needs to show a piece with other options than the exported ones (src/piececonfig.js, src/pieceshape.js):
//   furniture-shapes.json       for the launcher (unreal/Launcher/FurnitureShape.cs): the options of each piece, the
//                               flat's own measurements, the cushions' places and shapes of the web's own to test against
//   desk-corner.json            for the build: the corner form of Olof's desk, part by part (desk-corner.mjs, #3514)
//   furniture-shape-meshes.json for the build (python/furniture_shape.py): the sofa's blocks and cushions, a few sizes of each
// The launcher works out which part goes where. The game only shows them.
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { pathToFileURL } from 'node:url';
import * as THREE from 'three';
import { CUSHIONS, LANDSKRONA as L } from '../../src/config.js';
import { CONFIG_IDS, configForm, configOf, validConfig } from '../../src/piececonfig.js';
import { sofa, sofaLegs, sofaSeats } from '../../src/foundry-sofa.js';
import { webToUnrealRounded as point } from './coordinates.mjs';
import { ends } from './daybed-ends.mjs';
import { corner } from './desk-corner.mjs';

const round = (x) => Math.round(x * 1e4) / 1e4 + 0;
const ARM = L.armWidth, BACK = 0.28, SLAB = 0.14; // sofa.js: the arm, the seat's back edge, the backrest's depth

/** The sofa's connected pieces in the order sofa.js builds them, each as {kind, at, size, geometry}. A cushion keeps its cords. */
function pieces(root, options) {
  const cloth = root.getObjectByName('Upholstery').geometry, index = cloth.index.array, parent = Array.from({ length: cloth.attributes.position.count }, (_, i) => i);
  const find = (i) => { while (parent[i] !== i) i = parent[i] = parent[parent[i]]; return i; };
  for (let i = 0; i < index.length; i += 3) for (const k of [1, 2]) parent[find(index[i + k])] = find(index[i]);
  // (a tube's seam and a rounded box's faces are not joined by the index: join equal points too. The two sections' frames
  // meet in a corner, so only points of one part: none has 600, and the sections lie further apart than that)
  const p = cloth.attributes.position, seen = new Map();
  for (let i = 0; i < p.count; i++) {
    const key = [p.getX(i), p.getY(i), p.getZ(i)].map((v) => Math.round(v * 1e5)).join();
    if (i - seen.get(key) < 600) parent[find(i)] = find(seen.get(key)); else seen.set(key, i);
  }
  const groups = new Map();
  for (let i = 0; i < p.count; i++) { const r = find(i); if (!groups.has(r)) groups.set(r, []); groups.get(r).push(i); }
  const shells = [...groups.values()].sort((a, b) => a[0] - b[0]), queue = [...shells];
  const { width: W, depth: D, chaise = 'none', chaiseWidth = 0, chaiseDepth = 0 } = options, right = chaise === 'right', cut = chaise === 'none' ? 0 : chaiseWidth;
  const sections = [{ x0: -W / 2 + (right ? cut : 0), x1: W / 2 - (right ? 0 : cut), back: -D / 2, front: D / 2, seats: sofaSeats(options).seats, left: chaise !== 'left', right: !right }];
  if (cut) sections.push({ x0: right ? -W / 2 : W / 2 - cut, x1: right ? -W / 2 + cut : W / 2, back: -D / 2, front: -D / 2 + chaiseDepth, seats: 1, left: !right, right, short: true });
  const out = [];
  const take = (kind, n, at, size) => out.push({ kind, at, size, vertices: queue.splice(0, n).flat() });
  for (const s of sections) {
    const x = (s.x0 + s.x1) / 2, w = s.x1 - s.x0;
    take('frame', 1, [x, (s.back + s.front) / 2], [w, s.front - s.back]);
    take('back', 1, [x, s.back + SLAB / 2], [w, SLAB]);
    const a = s.x0 + (s.right && !s.short ? ARM : 0), b = s.x1 - (s.left && !s.short ? ARM : 0), pitch = (b - a) / s.seats, length = s.front - s.back - BACK + 0.08;
    for (let i = 0; i < s.seats; i++) {
      take('seat', 3, [a + pitch * (i + 0.5), s.front - length / 2 + 0.01], [pitch - 0.01, length]);
      take('rest', 3, [a + pitch * (i + 0.5), s.back + 0.235], [pitch - 0.02, 0.42]);
    }
    for (const at of [s.right && s.x0 + ARM / 2, s.left && s.x1 - ARM / 2]) if (at !== false) take('arm', 2, [at, (s.back + D / 2) / 2], [ARM, D / 2 - s.back]);
  }
  assert.equal(queue.length, 0, 'sofa.js builds other parts than furniture-shapes.mjs expects');
  for (const part of out) part.box = new THREE.Box3().setFromPoints(part.vertices.map((i) => new THREE.Vector3().fromBufferAttribute(p, i)));
  return out;
}

/** One part's own mesh, about its place on the floor, in Unreal's axes and centimetres. The UVs are the fabric's metres (src/upholstery.js). */
function mesh(source, part) {
  const { position: p, normal: n } = source.attributes, keep = part ? new Set(part.vertices) : null, number = new Map(), out = { position: [], normal: [], uv: [], triangles: [] };
  const index = source.index.array, [cx, cz] = part?.at ?? [0, 0];
  const vertex = (i) => {
    if (!number.has(i)) {
      number.set(i, number.size);
      const at = [p.getX(i) - cx, p.getY(i), p.getZ(i) - cz], to = [n.getX(i), n.getY(i), n.getZ(i)], [ax, ay, az] = to.map(Math.abs);
      out.position.push(...point(at));
      out.normal.push(round(to[0]), round(to[2]), round(to[1]));
      out.uv.push(round(ax > ay && ax > az ? at[2] : at[0]), round(ay >= ax && ay >= az ? at[2] : at[1]));
    }
    return number.get(i);
  };
  for (let i = 0; i < index.length; i += 3) if (!keep || keep.has(index[i])) out.triangles.push(...[0, 1, 2].map((k) => vertex(index[i + k])));
  return out;
}

const built = (options) => { const { root } = sofa(options); root.updateMatrixWorld(true); return root; };
/** Sizes the parts are made in. The launcher stretches the nearest one, at most about a fifth. */
const SEATS = [0.55, 0.75, 1, 1.4, 2, 2.8], FRAMES = [0.8, 1.1, 1.5, 2.1, 3], DEPTH = L.depth, CHAISE = [0.9, 1.5];
/** Which parts have a cord along their edge: the web sews it in instead with `seam` = stitched, the same mesh with a thinner cord. */
const SEWN = ['seat', 'rest', 'arm'];
function cloth(seam) {
  const list = [], add = (kind, geometry, part) => list.push({ kind, size: part.size.map(round), geometry: mesh(geometry, part) });
  const single = (width) => { const o = { width, depth: DEPTH, seats: 1, chaise: 'none', seam }, root = built(o); return [root.getObjectByName('Upholstery').geometry, pieces(root, o)]; };
  const of = (list, kind) => list.find((p) => p.kind === kind);
  for (const w of SEATS) { const [g, parts] = single(w + 2 * ARM); add('seat', g, of(parts, 'seat')); add('rest', g, of(parts, 'rest')); }
  for (const w of FRAMES) { const [g, parts] = single(w); add('frame', g, of(parts, 'frame')); add('back', g, of(parts, 'back')); }
  { const [g, parts] = single(1); add('arm', g, of(parts, 'arm')); }
  { // the chaise: longer than anything on the other section
    const o = { width: 2.8, depth: DEPTH, seats: 1, chaise: 'right', chaiseWidth: CHAISE[0], chaiseDepth: CHAISE[1], seam }, root = built(o), parts = pieces(root, o).slice(-5), g = root.getObjectByName('Upholstery').geometry;
    add('frame', g, of(parts, 'frame')); add('seat', g, of(parts, 'seat'));
  }
  return list;
}
function meshes() {
  const list = cloth('piped'), sewn = cloth('stitched');
  list.push({ kind: 'leg', size: [1, 1], geometry: mesh(new THREE.CylinderGeometry(0.022, 0.016, L.legHeight, 12).translate(0, L.legHeight / 2, 0)) });
  sewn.forEach(({ kind, size, geometry }, like) => {
    if (!SEWN.includes(kind)) return;
    assert.equal(geometry.triangles.join(), list[like].geometry.triangles.join(), 'a sewn part has other triangles than a piped one');
    list.push({ kind, size, seam: 'stitched', like, position: geometry.position });
  });
  return list;
}

const type = (id) => id.split('-')[1];
/** The pieces whose shape Unreal can change, and their forms. */
const KINDS = { sofa: 'sofa', armchair: 'armchair', bunk: 'bunk', tillydesk: 'desk', daybed: 'daybed' }, form = (id) => KINDS[type(id)];
function sample(kind, choice) {
  const form = configOf(kind), o = { ...form.decode(choice), ...form.fixed }, root = built(o), box = new THREE.Box3().setFromObject(root);
  const rects = root.userData.footprint.map((r) => [r.x0, r.x1, r.z0, r.z1].map(round));
  return { type: kind, choice, parts: pieces(root, o).map((p) => ({ kind: p.kind, box: [p.box.min.x, p.box.max.x, p.box.min.z, p.box.max.z].map(round) })),
    legs: root.getObjectByName('Legs').geometry.attributes.position.count / 76, box: [box.min.x, box.max.x, box.min.z, box.max.z].map(round), footprint: rects };
}
const SAMPLES = { sofa: ['original', 'chaise=left', 'width=2.6;chaise=left;legs=walnut', 'chaise=none', 'width=3.4;seats=4;chaise=none', 'width=2;seats=1;chaise=none', 'width=3.4;depth=1;seats=3;chaiseWidth=0.7;chaiseDepth=1.9',
  'width=2.2;depth=0.8;chaise=left;chaiseWidth=1.1;chaiseDepth=1.2;legs=black', 'seam=stitched'], armchair: ['original', 'width=1.2', 'width=0.8;depth=1;legs=black'] };

// What the web makes of a saved code, right or wrong
const CODES = { sofa: ['original', 'width=2.6', 'width=2.60', 'width=9', 'width=2.6;', 'width=2.601', 'width=.5', 'width=2.', 'width=', 'width=2.82', 'chaise=left;width=2.6', 'width=2.6;chaise=left', 'chaise=none;chaiseWidth=1', 'seats=4', 'seats=5',
  'width=2;chaiseWidth=1.1', 'width=2;seats=2', 'width=2;seats=1', 'width=2.1;seats=2;chaiseWidth=0.7', 'legs=walnut', 'seam=stitched', 'legs=black;seam=stitched', 'seam=glued', 'legs=pine', 'fabric=sand', 'loft-none-0'],
  armchair: ['original', 'width=0.8', 'width=0.7', 'seats=1', 'chaise=left', 'depth=0.95;legs=black'],
  desk: ['original', 'corner', 'form=corner', 'Corner', ''],
  daybed: ['original', 'left', 'right', 'head=left', ''],
  bunk: ['original', 'loft-none-0', 'loft-desktop-7', 'loft-laptop-5', 'loft-laptop-8', 'loft-tablet-1', 'loft-none-07', 'width=2'] };
const codes = () => Object.entries(CODES).flatMap(([kind, list]) => { const id = CONFIG_IDS.find((i) => form(i) === kind), rules = configForm(id);
  return list.map((choice) => { const values = rules.decode(choice); return { id, choice, valid: validConfig(id, choice), saved: rules.encode(values), problem: rules.problem(values) }; }); });

export function shapes() {
  const wood = Object.fromEntries(Object.entries(sofaLegs).map(([key, hex]) => [key, new THREE.Color(hex).toArray().map(round)]));
  const parts = meshes(), desk = corner();
  return {
    launcher: {
      source: 'src/piececonfig.js, src/furniture.js sofa/armchair, src/foundry-sofa.js; metres, the web\'s axes',
      pieces: Object.fromEntries(CONFIG_IDS.map((id) => [id, form(id)])),
      forms: Object.fromEntries(Object.entries(KINDS).map(([name, kind]) => { const { fields, fixed = {} } = configOf(name); return [kind, { fields, fixed }]; })),
      seat: { height: L.seatHeight, back: 0.35, step: 0.553, inset: ARM + 0.14, place: 0.365 },
      cushions: { sofa: CUSHIONS.sofa.map(({ materialId, x, z, yaw }) => ({ id: materialId, x, z, yaw })), armchair: CUSHIONS.armchair.map(({ materialId, x, z, yaw }) => ({ id: materialId, x, z, yaw })) },
      throw: (({ materialId, x, zFront, yaw }) => ({ id: materialId, x, zFront, yaw }))(CUSHIONS.sofaThrow), chairThrow: CUSHIONS.chairThrow.materialId,
      woods: Object.keys(wood), desk: desk.launcher, daybed: ends(), meshes: parts.map(({ kind, size, seam }) => ({ kind, size, seam })),
      codes: codes(),
      samples: Object.entries(SAMPLES).flatMap(([kind, choices]) => choices.map((c) => { assert.equal(configOf(kind).encode(configOf(kind).decode(c)), c); return sample(kind, c); })),
    },
    build: { woods: wood, meshes: parts }, desk: desk.build,
  };
}

const lines = (o) => { // one row per entry of the long lists
  const long = Object.entries(o).filter(([, v]) => Array.isArray(v) && typeof v[0] === 'object'), short = Object.entries(o).filter(([k]) => !long.some(([l]) => l === k));
  return '{\n' + [...short.map(([k, v]) => `  ${JSON.stringify(k)}: ${JSON.stringify(v)}`), ...long.map(([k, v]) => `  ${JSON.stringify(k)}: [\n${v.map((x) => '    ' + JSON.stringify(x)).join(',\n')}\n  ]`)].join(',\n') + '\n}\n';
};
export const files = () => { const { launcher, build, desk } = shapes(); return { 'desk-corner.json': lines(desk), 'furniture-shapes.json': lines(launcher), 'furniture-shape-meshes.json': lines(build) }; };

if (import.meta.url === pathToFileURL(process.argv[1] ?? '').href) {
  assert.ok(CONFIG_IDS.every((id) => configForm(id) && form(id)));
  for (const [name, text] of Object.entries(files())) {
    const file = new URL(name, import.meta.url);
    if (!process.argv.includes('--check')) fs.writeFileSync(file, text);
    else if (fs.readFileSync(file, 'utf8') !== text) { console.error(name + ' differs from the web: run this without --check'); process.exitCode = 1; }
    console.log(`${name}: ${Math.round(text.length / 1024)} kB`);
  }
}
