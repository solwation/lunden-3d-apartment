// The web's static paddock on the existing river park terrain. Movement uses
// the same closed gate, fence opening, stile walls and tread heights as farwalk.
import * as THREE from 'three';
import { PADDOCK, SITE } from '../../src/config.js';
import { fenceGeometry, paddockLayout } from '../../src/paddock.js';
import { PaddockFeed } from '../../src/paddockfeed.js';
import { blanketGeometry } from '../../src/ponyblanket.js';
import { shelterWinter } from '../../src/shelterwinter.js';
import { shelterSpots } from '../../src/paddockshelter.js';
import { fenceSegments, gateSpan, insideFence, posts, stile, stileWalls } from '../../src/paddockgeo.js';
import { stileBase, stileSurface } from '../../src/farwalk.js';
import { parkGround, treeFeet } from '../../src/surroundings.js';
import { webToUnrealRounded } from './coordinates.mjs';
import { footprintCollision } from './export-parked-vehicles.js';

const zone = 'paddock';
/** #2660: the shelter's winter decor nodes (shown by BP_LundenPaddockPony while snow lies) and pony i's rug. */
export const WINTER_DECOR = ['paddock-winter-decor', 'paddock-winter-bulbs'];
export const rugId = (i) => `paddock-rug-${i}`;
const MESH = 'paddock-fence';

function box(id, [x0, z0, x1, z1], width, base, top) {
  const scale = width / (2 * Math.hypot(x1 - x0, z1 - z0));
  const dx = (z1 - z0) * scale, dz = (x0 - x1) * scale;
  const foot = [[x0 + dx, z0 + dz], [x1 + dx, z1 + dz], [x1 - dx, z1 - dz], [x0 - dx, z0 - dz]];
  return { id, zone, foot, base, top };
}

export function paddockBlockers(ground) {
  if (!stile) throw Error('The paddock export needs the web stile');
  const gateStart = posts[gateSpan], { post, stile: dimensions } = PADDOCK;
  const fence = fenceSegments().map((segment, i) => {
    const [x0, z0, x1, z1] = segment;
    const heights = [ground(x0, z0), ground(x1, z1), ground((x0 + x1) / 2, (z0 + z1) / 2)];
    const gate = x0 === gateStart[0] && z0 === gateStart[1];
    return box(gate ? 'paddock-gate' : `paddock-fence-${i}`, segment, post.w,
      Math.min(...heights) - 0.3, Math.max(...heights) + post.h + (gate ? 0.18 : 0));
  });
  const base = stileBase();
  const sides = stileWalls().map((segment, i) => box(`paddock-stile-side-${i}`, segment, 0.07,
    base - 0.3, base + 3 * dimensions.rise + dimensions.post));
  const { platform, tread, w, rise } = dimensions;
  const intervals = [-platform - 2 * tread, -platform - tread, -platform, platform, platform + tread, platform + 2 * tread];
  const point = distance => [stile.x + stile.nx * distance, stile.z + stile.nz * distance];
  const treads = [1, 2, 3, 2, 1].map((step, i) => box(`paddock-stile-tread-${i}`,
    [...point(intervals[i]), ...point(intervals[i + 1])], w - 0.02, base - 0.3, base + step * rise));
  return [...fence, ...sides, ...treads];
}

function placement({ x, z, ...rest }, y = parkGround(x, z)) {
  const web = [x, y, z];
  return { ...rest, web, unreal: webToUnrealRounded(web) };
}

function paddockRoute() {
  const { paths, woodBridge: { ends: [north, south], ramp } } = SITE.riverPark;
  const northwest = paths.find(path => path.source === '51890086');
  const southeast = paths.find(path => path.source === '1432565773');
  const [approach, turn] = southeast.path.slice(1, 3);
  const routePoint = (name, [x, z], y) => placement({ x, z, name }, y);
  const stilePoint = distance => [stile.x + stile.nx * distance, stile.z + stile.nz * distance];
  const northRamp = north.map((value, i) => value + ramp.dirs[0][i] * ramp.length);
  const middle = north.map((value, i) => (value + south[i]) / 2);
  const { platform, tread } = PADDOCK.stile;
  const distances = [-platform - 1.5 * tread, -platform - 0.5 * tread, 0,
    platform + 0.5 * tread, platform + 1.5 * tread];
  return [
    routePoint('north path', northRamp.map((value, i) => (value + northwest.path[1][i]) / 2)),
    routePoint('north ramp', northRamp),
    routePoint('north bridge deck', north),
    routePoint('timber bridge', middle),
    routePoint('south bridge deck', south),
    routePoint('south path turn', turn),
    routePoint('south path approach', approach),
    routePoint('stile approach', stilePoint(-2)),
    ...distances.map((distance, i) => {
      const point = stilePoint(distance);
      return routePoint(`stile tread ${i + 1}`, point, stileSurface(...point));
    }),
    routePoint('inside paddock', stilePoint(2)),
  ];
}

/** #2659: the web's two hay boxes under the shelter roof (src/paddockfeed.js, #1396), split into the wooden box and the
 *  hay, each slot placed in the shelter's frame. The hay's origin is the box floor (PADDOCK.feed.base), so Unreal scales
 *  it in height by the amount left, as the web's vertex shader does (aAmount). Like the web, neither collides. */
export function hayBoxes(spots) {
  const sheds = shelterSpots(spots.shelter, (x, z) => insideFence(x, z, PADDOCK.keep - 0.8)).filter((q) => q.kind === 'shed');
  const feed = new PaddockFeed(new THREE.Scene(), parkGround, spots.shelter, sheds);
  const source = feed.mesh.geometry, food = source.getAttribute('aFood'), base = PADDOCK.feed.base;
  const part = (wanted, lift) => {
    const position = source.getAttribute('position'), color = source.getAttribute('color'), pos = [], col = [];
    for (let i = 0; i < position.count; i++) if ((food.getX(i) > 0.5) === wanted) {
      pos.push(position.getX(i), position.getY(i) - lift, position.getZ(i)); col.push(color.getX(i), color.getY(i), color.getZ(i));
    }
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
    g.setAttribute('color', new THREE.Float32BufferAttribute(col, 3));
    g.computeVertexNormals();
    return g;
  };
  const geometry = { box: part(false, 0), hay: part(true, base) };
  source.dispose();
  return { geometry, slots: feed.slots.map(({ x, y, z, yaw }) => ({ x, y, z, yaw })) };
}

export function exportPaddock(formatVersion, nameMaterial) {
  const { spots, gate } = paddockLayout(parkGround, treeFeet);
  if (!spots.trough || !spots.shelter) throw Error('The exported paddock needs the web shelter and trough');
  const root = new THREE.Group();
  root.name = zone;
  root.userData = { id: zone, zone, kind: 'zone', formatVersion };
  const geometry = fenceGeometry(parkGround, spots);
  geometry.computeBoundingBox();
  const { min, max } = geometry.boundingBox;
  const material = nameMaterial(new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.9 }), 'paddock-timber_vc');
  const mesh = new THREE.Mesh(geometry, material);
  mesh.name = MESH;
  mesh.userData = { id: MESH, zone, kind: 'structure', castShadow: false, noCollision: true, source: 'src/paddock.js#fenceGeometry', materialKeys: [material.name],
    box: { x0: min.x, y0: min.y, z0: min.z, x1: max.x, y1: max.y, z1: max.z } };
  root.add(mesh);
  const hay = hayBoxes(spots);
  let hayTriangles = 0;
  hay.slots.forEach(({ x, y, z, yaw }, i) => {
    for (const [kind, lift] of [['box', 0], ['hay', PADDOCK.feed.base]]) {
      const id = `paddock-hay${kind === 'box' ? '-box' : ''}-${i}`, g = hay.geometry[kind];
      const node = new THREE.Mesh(g, material);
      node.name = id; node.position.set(x, y + lift, z); node.rotation.y = yaw;
      node.updateMatrixWorld(true);
      const box = new THREE.Box3().setFromObject(node);
      node.userData = { id, zone, kind: 'structure', castShadow: false, noCollision: true, source: 'src/paddockfeed.js#PaddockFeed', materialKeys: [material.name],
        box: { x0: box.min.x, y0: box.min.y, z0: box.min.z, x1: box.max.x, y1: box.max.y, z1: box.max.z } };
      root.add(node);
      hayTriangles += g.getAttribute('position').count / 3;
    }
  });
  const winter = winterParts(root, spots, nameMaterial);
  const blockers = paddockBlockers(parkGround);
  const triangles = geometry.getAttribute('position').count / 3 + hayTriangles + winter.triangles +
    footprintCollision(root, blockers, 'src/paddockgeo.js and src/farwalk.js paddock collision');
  return { root, triangles, rows: { mesh: MESH, gate: placement(gate), trough: placement(spots.trough),
    shelter: placement(spots.shelter), hay: hay.slots.map(({ x, y, z, yaw }, i) => ({ id: `paddock-hay-${i}`, box: `paddock-hay-box-${i}`,
      ...placement({ x, z, yaw }, y), baseCm: PADDOCK.feed.base * 100 })), stile: { ...placement(stile), base: stileBase() }, route: paddockRoute(), blockers, winter: winter.rows } };
}

const boxOf = (node) => {
  node.updateMatrixWorld(true);
  const b = new THREE.Box3().setFromObject(node);
  return { x0: b.min.x, y0: b.min.y, z0: b.min.z, x1: b.max.x, y1: b.max.y, z1: b.max.z };
};

/** #2660: the snow months' things (src/ponyblanket.js #1397, src/shelterwinter.js #1345): one winter rug per pony
 *  (`paddock-rug-<i>`, the web's blanket geometry in the pony's own frame with its colour times the geometry's tone,
 *  double-sided as the web draws it; placed in its stall here, Unreal hangs it on its pony) and the shelter's straw
 *  bedding with its front-beam garland (`paddock-winter-decor`, lit, with the web's faint warm emissive) and the
 *  garland's bulbs (`paddock-winter-bulbs`, unlit as the web's MeshBasicMaterial). Like the web, none collides or casts
 *  a shadow; BP_LundenPaddockPony shows them while snow lies. */
function winterParts(root, spots, nameMaterial) {
  const B = PADDOCK.blanket, rows = { rugs: [], decor: [] };
  let triangles = 0;
  const rug = blanketGeometry(), tone = rug.getAttribute('color');
  const sheds = shelterSpots(spots.shelter, (x, z) => insideFence(x, z, PADDOCK.keep - 0.8)).filter((q) => q.kind === 'shed');
  const rugMaterial = nameMaterial(new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.95, side: THREE.DoubleSide }), 'paddock-rug_vc');
  PADDOCK.pony.animals.forEach((animal, i) => {
    const g = rug.clone(), colour = new THREE.Color(B.colors[i % B.colors.length]), rgb = new Float32Array(tone.count * 3);
    for (let k = 0; k < tone.count; k++) rgb.set([colour.r * tone.getX(k), colour.g * tone.getY(k), colour.b * tone.getZ(k)], k * 3);
    g.setAttribute('color', new THREE.Float32BufferAttribute(rgb, 3));
    const sp = sheds[i % sheds.length], id = rugId(i), node = new THREE.Mesh(g, rugMaterial);
    node.name = id; node.position.set(sp.x, parkGround(sp.x, sp.z), sp.z); node.rotation.y = spots.shelter.yaw;
    node.userData = { id, zone, kind: 'structure', castShadow: false, noCollision: true, source: 'src/ponyblanket.js#blanketGeometry', materialKeys: [rugMaterial.name], box: boxOf(node) };
    root.add(node);
    triangles += g.getAttribute('position').count / 3;
    rows.rugs.push({ id, pony: animal.name, colour: '#' + colour.getHexString(), triangles: g.getAttribute('position').count / 3 });
  });
  rug.dispose();
  const group = shelterWinter(parkGround, spots.shelter);
  group.updateMatrixWorld(true);
  for (const [mesh, id] of [[group.getObjectByName('shelter-straw-garland'), WINTER_DECOR[0]], [group.getObjectByName('shelter-winter-bulbs'), WINTER_DECOR[1]]]) {
    if (!mesh) throw Error(`The web's shelter winter decor lacks ${id}`);
    const m = mesh.material, material = nameMaterial(m.isMeshBasicMaterial ? new THREE.MeshBasicMaterial({ vertexColors: true })
      : new THREE.MeshStandardMaterial({ vertexColors: true, roughness: m.roughness, emissive: m.emissive.clone(), emissiveIntensity: m.emissiveIntensity }), `${id}_vc`);
    const node = new THREE.Mesh(mesh.geometry, material);
    node.name = id; node.position.copy(group.position); node.rotation.y = spots.shelter.yaw;
    node.userData = { id, zone, kind: 'structure', castShadow: false, noCollision: true, source: 'src/shelterwinter.js#shelterWinter', materialKeys: [material.name], box: boxOf(node) };
    root.add(node);
    triangles += mesh.geometry.getAttribute('position').count / 3;
    rows.decor.push({ id, triangles: mesh.geometry.getAttribute('position').count / 3, unlit: !!m.isMeshBasicMaterial });
  }
  return { triangles, rows };
}
