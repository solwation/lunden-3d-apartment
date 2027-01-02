// What grows, lies and drifts in Höje å for Unreal (#2665, part of #2345): the web's river flora (src/riverflora.js floraLayout
// placed by src/riverfloraview.js RiverFlora: field stones, ribbon weed, water-lily pads and their flowers), the blue mussels'
// bed (src/musselfield.js musselSpots with src/mussels.js's arguments) and the flecks and leaves drifting downstream on the
// surface (src/riverdrift.js DriftField on src/riverdriftview.js driftRiver).
//
// The zone `river-habitat` holds one static mesh per kind, built by the web's own geometry functions, and the drift ribbon: a
// strip lying on the water along the drift path's smoothed centre line, its lanes bent round the bridge piers by the web's own
// DriftField.around, with UV0 = (chainage m, lane -1 … 1) and UV1.x = the lane half width (m). river_habitat.py places the flora
// and mussels as foliage instances (one draw per kind) and draws the flecks on the ribbon in its material: the web's parcels of
// water moving downstream at RIVER_DRIFT.speed, laid out on a jittered grid in the water's own frame (no per-frame CPU work).
import { GLTFExporter } from 'three/addons/exporters/GLTFExporter.js';
import { BufferAttribute, BufferGeometry, Color, Euler, Group, Matrix4, Mesh, MeshStandardMaterial, Quaternion, Scene, Vector3 } from 'three';
import { RiverFlora, stoneGeometry, weedGeometry, lilyGeometry, flowerGeometry } from '../../src/riverfloraview.js';
import { driftRiver } from '../../src/riverdriftview.js';
import { DriftField } from '../../src/riverdrift.js';
import { musselSpots } from '../../src/musselfield.js';
import { musselGeometry, crackedGeometry, musselMaterial } from '../../src/musselmodel.js';
import { riverPath, riverAt, pierBoxes } from '../../src/riverbridge.js';
import { swimBedY, swimWater, farWalls } from '../../src/farwalk.js';
import { MUSSELS, RIVER_DRIFT, RIVER_FLORA, SITE, WALK } from '../../src/config.js';
import { webToUnreal, webToUnrealRounded } from './coordinates.mjs';
import { pathPoints, clearSight } from './river-fish-day.mjs';
import { riverPoint, riverProject } from '../../src/riverfishswim.js';
import { deckAt } from '../../src/riverbridge.js';
import { renderedTerrainY } from '../../src/surroundings.js';

export const HABITAT_ZONE = 'river-habitat';
export const HABITAT_NODES = {
  stone: 'river-habitat-stone', weed: 'river-habitat-weed', lily: 'river-habitat-lily', flower: 'river-habitat-lily-flower',
  mussel: 'river-habitat-mussel', drift: 'river-habitat-drift',
  musselOpen: 'river-habitat-mussel-open', // #2969: the cracked shell (src/musselmodel.js crackedGeometry), only on a picked mussel
};
const LANE_EDGE = 1.25; // the ribbon reaches this far past the outermost lane (lane units), so a fleck there is drawn whole
const LANE_COLUMNS = 11; // vertices across the ribbon
const PIER_STEP = 0.25; // m between the ribbon's stations near a pier, where the lanes bend (1 m elsewhere)
const LANES = 4, CHANCE = 0.5; // the flecks' grid: lanes across the channel, the share of cells holding one

const r2 = (v) => Math.round(v * 100) / 100;
const r4 = (v) => Math.round(v * 1e4) / 1e4;
const linear = (hex) => { const c = new Color(hex); return [r4(c.r), r4(c.g), r4(c.b)]; }; // (three's working space is linear)

/** A web world matrix of a mesh turned only about +Y (and tilted about its own x for a mussel) as an Unreal instance row:
 *  [X, Y, Z (cm), yaw, roll (degrees), scale X, Y, Z]. Interchange maps a mesh's local axes as the world's (x → X, z → Y, y → Z),
 *  so a web turn `a` about +Y is an Unreal yaw of -a and a scale (sx, sy, sz) is (sx, sz, sy). */
function row(position, yaw, scale, tilt = 0) {
  return [...webToUnreal([position.x, position.y, position.z]).map(r2), r2(-yaw * 180 / Math.PI), r2(-tilt * 180 / Math.PI),
    r4(scale.x), r4(scale.z), r4(scale.y)];
}

function floraRows(flora) {
  const P = new Vector3(), Q = new Quaternion(), S = new Vector3(), out = {};
  for (const [kind, list] of Object.entries(flora.items)) {
    out[kind] = list.map((item) => {
      item.m.decompose(P, Q, S);
      return { t: row(P, 2 * Math.atan2(Q.y, Q.w), S), c: [r4(item.c.r), r4(item.c.g), r4(item.c.b)], s: r2(item.s) };
    });
  }
  return out;
}

function musselRows() {
  const C = MUSSELS, foot = SITE.bridges.road.foot / 2 + C.pierClear;
  const spots = musselSpots({ path: riverPath, frame: riverAt, open: swimWater, bedY: swimBedY, bounds: WALK, cfg: C,
    piers: pierBoxes().map((p) => ({ ...p, half: foot })), walls: (x, z) => farWalls(x, z, SITE.bridges.bedY) });
  const lift = (s) => s.size * C.shape.thick * 0.5 - C.sink; // src/mussels.js `lift`
  return spots.map((s) => ({ t: row({ x: s.x, y: s.y + lift(s), z: s.z }, s.yaw, { x: s.size, y: s.size, z: s.size }, s.tilt) }));
}

/** The ribbon the flecks drift on: stations every 1 m of the drift path (every PIER_STEP m near a pier), LANE_COLUMNS across. */
function driftRibbon() {
  const D = RIVER_DRIFT, C = D.surface, { path, waterY, obstacles } = driftRiver();
  const field = new DriftField({ path, count: C.count, range: C.range, speed: D.speed, laneMax: C.laneMax, margin: C.margin,
    obstacles, bend: D.pier.bend });
  const stations = new Set();
  for (let k = 0; k <= path.n; k++) stations.add(k * path.step);
  for (const p of obstacles) {
    const reach = D.pier.bend + p.r + 1;
    for (let s = Math.max(0, p.s - reach); s <= Math.min(path.length, p.s + reach); s += PIER_STEP) stations.add(Math.round(s * 1e3) / 1e3);
  }
  const list = [...stations].sort((a, b) => a - b), o = {};
  const pos = [], uv0 = [], uv1 = [], nor = [], index = [];
  for (const s of list) {
    path.at(s, o);
    const lane = C.laneMax * Math.max(0, o.hw - C.margin); // DriftField.particle: the lane's offset at lane 1
    for (let j = 0; j < LANE_COLUMNS; j++) {
      const v = -LANE_EDGE + 2 * LANE_EDGE * j / (LANE_COLUMNS - 1), u = field.around(s, v * lane, o.hw);
      pos.push(o.x - o.tz * u, waterY(s) + C.lift, o.z + o.tx * u);
      uv0.push(s, v); uv1.push(lane, 0); nor.push(0, 1, 0);
    }
  }
  for (let k = 0; k + 1 < list.length; k++) for (let j = 0; j + 1 < LANE_COLUMNS; j++) {
    const a = k * LANE_COLUMNS + j, b = a + LANE_COLUMNS;
    index.push(a, a + 1, b, a + 1, b + 1, b); // (counter-clockwise seen from above: the face looks up)
  }
  const g = new BufferGeometry();
  g.setAttribute('position', new BufferAttribute(new Float32Array(pos), 3));
  g.setAttribute('normal', new BufferAttribute(new Float32Array(nor), 3));
  g.setAttribute('uv', new BufferAttribute(new Float32Array(uv0), 2));
  g.setAttribute('uv1', new BufferAttribute(new Float32Array(uv1), 2));
  g.setIndex(index);
  return { geometry: g, stations: list.length, length: path.length };
}

function weedMesh() {
  const g = weedGeometry(), p = g.attributes.position, uv = new Float32Array(p.count * 2);
  for (let i = 0; i < p.count; i++) uv[i * 2] = p.getY(i); // UV0.x = the height the web's sway bends by (k = y²)
  g.setAttribute('uv', new BufferAttribute(uv, 2));
  return g;
}

const EYE = 1.6; // m: an eye over the path or bank (the player's eye height, *guess* for the pictures only)
/** Views for the PIE test and the matched pictures: a flowering lily patch (most pads within 2.5 m of a flower) seen from a park
 *  path 3-25 m away (`footpath`) and from the bank top 2-8 m beyond the water's edge (`bank`), with the next clear eyes for a game
 *  whose trees or ground hide the first; and the drift from the GC bridge's deck, looking downstream (`bridge`). */
function habitatViews(flora) {
  const P = new Vector3(), Q = new Quaternion(), S = new Vector3(), at = (item) => (item.m.decompose(P, Q, S), [P.x, P.y, P.z]);
  const pads = flora.items.lilies.map(at), patches = flora.items.flowers.map(at)
    .map((f) => ({ f, n: pads.filter((p) => Math.hypot(p[0] - f[0], p[2] - f[2]) < 2.5).length })).sort((a, b) => b.n - a.n);
  const paths = pathPoints(), views = [], o = {};
  for (const { f, n } of patches) {
    const look = [f[0], f[1], f[2]], foot = [];
    for (const [x, z, y] of paths.map(([x, z, y]) => [x, z, y, Math.hypot(x - f[0], z - f[2])]).filter((e) => e[3] >= 3 && e[3] <= 25)
      .sort((a, b) => a[3] - b[3])) {
      const e = [x, y + EYE, z];
      if (foot.length < 16 && deckAt(x, z) === null && foot.every((q) => Math.hypot(q[0] - x, q[2] - z) > 1.5) && clearSight(e, look)) foot.push(e);
    }
    const q = riverProject(f[0], f[2]), r = riverPoint(q.s), bank = [];
    for (const side of [1, -1]) for (let d = r.hw + 2; d <= r.hw + 8 && bank.length < 16; d += 0.5) {
      const x = f[0] + r.nx * side * (d - q.d * side), z = f[2] + r.nz * side * (d - q.d * side), e = [x, renderedTerrainY(x, z) + EYE, z];
      if (swimWater(x, z) === false && clearSight(e, look)) bank.push(e);
    }
    if (!foot.length || !bank.length) continue;
    views.push({ kind: 'footpath', pads: n, lookCm: webToUnrealRounded(look), eyeCm: webToUnrealRounded(foot[0]), eyes: foot.map(webToUnrealRounded) });
    views.push({ kind: 'bank', pads: n, lookCm: webToUnrealRounded(look), eyeCm: webToUnrealRounded(bank[0]), eyes: bank.map(webToUnrealRounded) });
    break;
  }
  const { path, waterY } = driftRiver(), deck = paths.filter((p) => deckAt(p[0], p[1]) !== null);
  let best = null;
  for (const [x, z, y] of deck) { path.nearest(x, z, o); if (!best || o.d < best.d) best = { x, z, y, s: o.s, d: o.d }; }
  if (best) {
    const c = path.at(best.s + 7, {}), look = [c.x, waterY(best.s + 7), c.z], eye = [best.x, best.y + EYE, best.z];
    views.push({ kind: 'bridge', lookCm: webToUnrealRounded(look), eyeCm: webToUnrealRounded(eye), eyes: [webToUnrealRounded(eye)] });
  }
  return views;
}

export async function riverHabitatExport(formatVersion) {
  const root = new Group();
  root.name = HABITAT_ZONE;
  root.userData = { id: HABITAT_ZONE, kind: 'zone', zone: HABITAT_ZONE, formatVersion };
  const ribbon = driftRibbon();
  const shell = musselGeometry();
  const geometries = { stone: stoneGeometry(), weed: weedMesh(), lily: lilyGeometry(), flower: flowerGeometry(), mussel: shell,
    drift: ribbon.geometry, musselOpen: crackedGeometry() };
  let triangles = 0;
  for (const [kind, geometry] of Object.entries(geometries)) {
    const id = HABITAT_NODES[kind];
    const material = new MeshStandardMaterial({ vertexColors: kind !== 'drift', roughness: 1 });
    material.name = `${id}_mat`;
    const mesh = new Mesh(geometry, material);
    mesh.name = id; mesh.userData = { id, zone: HABITAT_ZONE, kind: 'part', name: id, noCollision: true };
    root.add(mesh);
    triangles += (geometry.index ? geometry.index.count : geometry.attributes.position.count) / 3;
  }
  const model = await new GLTFExporter().parseAsync(root, { binary: true, trs: true });
  const flora = new RiverFlora({ scene: new Scene(), bedY: swimBedY, open: swimWater }); // main.js's arguments
  const F = RIVER_FLORA, D = RIVER_DRIFT, C = D.surface, W = F.weeds;
  const rows = {
    version: 1, zone: HABITAT_ZONE, nodes: HABITAT_NODES,
    source: 'src/riverflora.js floraLayout, floraSeason; src/riverfloraview.js RiverFlora and its geometries; src/musselfield.js musselSpots; ' +
      'src/musselmodel.js musselGeometry, src/mussels.js lift; src/riverdrift.js driftPath, DriftField; src/riverdriftview.js driftRiver, RiverDriftSurface; ' +
      'src/config.js RIVER_FLORA, LILY_SURFACE, MUSSELS, RIVER_DRIFT',
    flora: floraRows(flora),
    mussels: musselRows(),
    views: habitatViews(flora),
    drawDistanceCm: F.drawDist * 100,
    musselDrawDistanceCm: MUSSELS.near * 100,
    season: { leaves: F.lilies.months, bloom: F.lilies.bloom },
    weed: { lean: W.lean, sway: W.sway[0], hz: W.sway[1] },
    mussel: (({ roughness, metalness }) => ({ roughness, metalness }))(musselMaterial()), // Foundry's (#3559)
    drift: {
      speed: D.speed, lengthM: r4(ribbon.length), stations: ribbon.stations, lanes: LANES, chance: CHANCE,
      // the web's density: `count` parcels over 2 x `range` m of river; a cell is as long as gives the same number per metre
      cellM: r4(LANES * CHANCE / (C.count / (2 * C.range))), endFade: C.endFade, drawDistanceCm: C.drawDist * 100,
      size: C.size, stretch: C.stretch, alpha: C.alpha, color: linear(C.color),
      leaf: { share: C.leaf.share, size: C.leaf.size, stretch: C.leaf.stretch, alpha: C.leaf.alpha, colors: C.leaf.colors.map(linear) },
    },
  };
  rows.counts = { ...Object.fromEntries(Object.entries(rows.flora).map(([k, v]) => [k, v.length])), mussels: rows.mussels.length };
  return { model, rows, triangles, nodes: Object.keys(geometries).length };
}
