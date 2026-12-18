// The small birds and corvids for Unreal (#2945, part of #2663): one static mesh per kind (src/gullmodel.js sparrowGeometry and
// corvidGeometry: jackdaw, crow, magpie, at unit length, their vertex colours; UV0.x marks the wing vertices the gull shader flaps
// and folds, its `aWing` side is the sign of x), and loops of the web's own flocks (small-birds-day.mjs) on the perches
// main.js birdSources gives them on the export's site. small_birds.py plays the loops by the shared sky hour.
import { GLTFExporter } from 'three/addons/exporters/GLTFExporter.js';
import { BufferAttribute, Group, Mesh, MeshStandardMaterial } from 'three';
import { sparrowGeometry, corvidGeometry } from '../../src/gullmodel.js';
import { COURTYARD, SITE } from '../../src/config.js';
import { aoTrees, parkGround } from '../../src/surroundings.js';
import { onRoad } from '../../src/roads.js';
import { onParkPath } from '../../src/riverpark.js';
import { riverAt, waterYAt } from '../../src/riverbridge.js';
import { birdLoops, birdNode } from './small-birds-day.mjs';

export const BIRD_ZONE = 'small-birds';
const KINDS = ['sparrow', 'jackdaw', 'crow', 'magpie'];

/** main.js birdSources on the export's site (the roofs of the built world, the courtyard and the park); the gulls' bank points are
 *  left out (the landing gulls are not ported). */
export function birdSources(roofs) {
  const C = COURTYARD, inR = (r, x, z, m = 0) => x > r.x0 - m && x < r.x1 + m && z > r.z0 - m && z < r.z1 + m;
  const sw = C.swing, sl = C.slide, busy = [...C.paths, ...C.sandboxes, ...C.pergolas, ...C.beds, C.playhouse, C.boule,
    { x0: sw.x - sw.len / 2 - 0.3, x1: sw.x + sw.len / 2 + 0.3, z0: sw.z - sw.spread - 0.3, z1: sw.z + sw.spread + 0.3 }, { x0: sl.x - 0.6, x1: sl.x + sl.len + 0.6, z0: sl.z - 0.6, z1: sl.z + 0.6 },
    ...C.benches.map((b) => ({ x0: b.x - 1, x1: b.x + 1, z0: b.z - 1, z1: b.z + 1 }))];
  const rails = [];
  for (const p of C.pergolas) for (const x of [p.x0, p.x1]) rails.push([x, parkGround(x, p.z0) + 2.85, p.z0 - 0.3, x, parkGround(x, p.z1) + 2.85, p.z1 + 0.3]);
  const wb = SITE.riverPark.woodBridge, [[ax, az], [bx, bz]] = wb.ends, l = Math.hypot(bx - ax, bz - az), nx = -(bz - az) / l, nz = (bx - ax) / l, ry = wb.deckY + wb.rail + wb.railSize / 2;
  for (const s of [-1, 1]) rails.push([ax + nx * s * wb.width / 2, ry, az + nz * s * wb.width / 2, bx + nx * s * wb.width / 2, ry, bz + nz * s * wb.width / 2]);
  const houses = SITE.blocks;
  const dry = (x, z) => { const r = riverAt(x, z); return r.distance > r.width / 2 + 1 || parkGround(x, z) > waterYAt(x, z, r) + 0.3; }; // main.js squirrelWalkOk
  return { crowns: aoTrees, roofs, rails, groundY: parkGround, topAt: (x, z) => roofs.topAt(x, z),
    clear: (x, z) => !houses.some((h) => inR(h, x, z, 0.6)),
    groundOk: (x, z) => !busy.some((r) => inR(r, x, z, 0.15)) && !onParkPath(x, z, 0.3) && !onRoad(x, z, 0.5) && dry(x, z),
    patches: (f) => [...(f.gravel ? C.gravel.map((g) => ({ kind: 'gravel', ...g })) : []), ...(f.lawns ?? []).map((g) => ({ kind: 'grass', ...g })),
      ...(f.glades ? SITE.riverPark.glades.map((g) => ({ kind: 'grass', poly: g.polygon })) : [])] };
}

/** A kind's web geometry with its vertex colours and UV0.x = 1 on the wing vertices (as export-outdoor-cats' butterflies). */
function kindGeometry(kind) {
  const g = (kind === 'sparrow' ? sparrowGeometry() : corvidGeometry(kind)).clone();
  const w = g.attributes.aWing, uv = new Float32Array(w.count * 2);
  for (let i = 0; i < w.count; i++) uv[i * 2] = w.getX(i) ? 1 : 0;
  g.setAttribute('uv', new BufferAttribute(uv, 2));
  g.deleteAttribute('aWing');
  return g;
}

export async function smallBirdExport(roofs, formatVersion) {
  const root = new Group();
  root.name = BIRD_ZONE;
  root.userData = { id: BIRD_ZONE, kind: 'zone', zone: BIRD_ZONE, formatVersion };
  let triangles = 0;
  for (const kind of KINDS) {
    const geometry = kindGeometry(kind), id = birdNode(kind);
    const material = new MeshStandardMaterial({ vertexColors: true, roughness: 0.9 });
    material.name = `${id}_vc`;
    const mesh = new Mesh(geometry, material);
    mesh.name = id; mesh.userData = { id, zone: BIRD_ZONE, kind: 'part', name: id, noCollision: true };
    root.add(mesh);
    triangles += geometry.attributes.position.count / 3;
  }
  const model = await new GLTFExporter().parseAsync(root, { binary: true, trs: true });
  const t0 = performance.now();
  const loops = birdLoops(birdSources(roofs));
  const rows = { zone: BIRD_ZONE, kinds: KINDS.map((kind) => ({ kind, node: birdNode(kind) })), bakeSeconds: Math.round((performance.now() - t0) / 100) / 10, ...loops };
  return { model, rows, triangles, nodes: KINDS.length };
}
