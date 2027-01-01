// #3526: every bicycle in the game is Foundry's shared model (src/realism-foundry-3d/bicycle.js), here fitted to the game: its
// origin, the level of detail and the two ways it is drawn. The yard instances it (streetlife.js); the courtyard, the bike rooms
// and another player's bicycle put paint and fittings in one vertex-coloured mesh beside the spokes. Placement, paint, riding,
// light and saving stay with the callers. Bike frame: x forward, y up, z the rider's right.
import * as THREE from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { bicycleFleet, bicycleRack, cyclePoint, cycleTurns, turnCycle } from './realism-foundry-3d/bicycle.js';
import { BIKE_MODEL as M } from './config.js';

const kits = [], racks = [], solids = new Map();

/** The model at `lod` 1 (near) or 0 (far): its `paint` (white, for the caller to tint), `trim` and `spokes` as { geometry, material },
 * and the `pivots` they turn about. Shared, so callers clone before they move anything. */
export function bikeKit(lod = 1) {
  return kits[lod] ??= (() => {
    const { layers, pivots: from, places } = bicycleFleet({ ...M.options, colour: '#ffffff', detail: lod ? 'low' : 'far' });
    // Foundry rests with the left pedal up, the ride (bikeride.js) counts from the right one: half a turn of the crank.
    const half = { crank: Math.PI };
    const shift = ([x, y]) => [x + M.x, y];
    const pivots = { rear: shift(from.rear), front: shift(from.front), crank: shift(from.crank), left: shift(from.right), right: shift(from.left), steer: { at: shift(from.steer.at), axis: from.steer.axis } };
    const kit = { pivots, places };
    for (const { name, geometry, material } of layers) {
      const { position: p, normal: n, cyclePart: c } = geometry.attributes;
      for (let i = 0; i < p.count; i++) {
        const part = c.getX(i); if (part < 3) continue;
        p.setXYZ(i, ...cyclePoint([p.getX(i), p.getY(i), p.getZ(i)], [part, 0], from, half));
        if (part === 3) n.setXY(i, -n.getX(i), -n.getY(i));
      }
      geometry.translate(M.x, 0, 0);
      kit[name] = { geometry, material };
    }
    return kit;
  })();
}

/** Paint in `hex` and the fittings in their own colours, in one non-indexed geometry (`uv` is there for merging only). With `shade`
 * the light from above is in the colours, for the basement's unlit materials. Shared: clone before moving it. */
export function bikeSolid(hex, lod = 1, shade = false) {
  const key = `${hex}|${lod}|${shade}`; let g = solids.get(key);
  if (!g) {
    const { paint, trim } = bikeKit(lod), c = new THREE.Color(hex);
    g = mergeGeometries([paint, trim].map(({ geometry }) => {
      const own = geometry.toNonIndexed(), { position: p, normal: n } = own.attributes, had = own.attributes.color, col = new Float32Array(p.count * 3);
      for (let i = 0; i < p.count; i++) {
        const l = shade ? M.shade + (1 - M.shade) * (0.5 + 0.5 * n.getY(i)) : 1;
        col.set(had ? [had.getX(i) * l, had.getY(i) * l, had.getZ(i) * l] : [c.r * l, c.g * l, c.b * l], i * 3);
      }
      own.setAttribute('color', new THREE.BufferAttribute(col, 3)); own.setAttribute('uv', new THREE.BufferAttribute(new Float32Array(p.count * 2), 2));
      return own;
    }));
    solids.set(key, g);
  }
  return g;
}

/** The spokes beside bikeSolid(), non-indexed. */
export const bikeSpokes = (lod = 1) => { const kit = bikeKit(lod); return kit.flatSpokes ??= kit.spokes.geometry.toNonIndexed(); };

/** `material` with the spokes' picture (how much of each pixel a spoke covers, in the alpha). */
export function spokeMaterial(material) {
  const { map, side } = bikeKit().spokes.material;
  return Object.assign(material, { map, side, transparent: true, depthWrite: false, forceSinglePass: true }); // (one draw, not one a side)
}

/** One stall: two hoops for the front wheel, in the frame of a bicycle that stands in it. The caller adds the rail at M.rail. */
export const bikeStall = (lod = 1) => (racks[lod] ??= bicycleRack({ detail: lod ? 'low' : 'far' }).geometry.translate(bikeKit(lod).pivots.front[0], 0, 0)).clone();

/** The rail that joins a row of stalls, `length` m along z, at the front wheel's contact point (x 0). */
export const bikeRail = (length) => new THREE.CylinderGeometry(M.rail.r, M.rail.r, length, 8).rotateX(Math.PI / 2).translate(M.rail.x, M.rail.y, 0);

/** The distance from the bicycle's origin to the front wheel's hub: a parked bicycle stands that far out from its rack. */
export const bikeNose = () => bikeKit().pivots.front[0];

/** `n` bicycles as three draws, all with their own place, paint and turn: { meshes, turns }, where turns holds wheel, crank and steer
 * for each. */
export function bikeFleet(n) {
  const { paint, trim, spokes, pivots } = bikeKit();
  const meshes = [paint, trim, spokes].map(({ geometry, material }) => {
    const own = material.clone(); own.metalness *= M.metal; own.forceSinglePass = true; turnCycle(own, pivots, { instanced: true });
    const mesh = new THREE.InstancedMesh(geometry.clone(), own, n);
    mesh.castShadow = material !== spokes.material; mesh.receiveShadow = true;
    return mesh;
  });
  const turns = cycleTurns(meshes); turns.setUsage(THREE.DynamicDrawUsage);
  return { meshes, turns };
}

/** Lets a mesh of bikeSolid() or bikeSpokes() turn by `ride()`, a bikeride.js state or null. The material must be the mesh's own. */
export function turnBike(mesh, ride) {
  const now = turnCycle(mesh.material, bikeKit().pivots).value;
  mesh.onBeforeRender = () => { const r = ride(); now.set(r?.wheel ?? 0, r?.crank ?? 0, r?.steer ?? 0, 0); };
  return mesh;
}

const combos = Array.from({ length: 12 }, () => new THREE.Matrix4()), about = new THREE.Matrix4(), axis = new THREE.Vector3();
/** One matrix for each kind of vertex, at [2 * part + steered] of its cyclePart, for a caller that moves the vertices itself. */
export function bikePartMatrices({ wheel = 0, crank = 0, steer = 0 } = {}) {
  const { pivots: p } = bikeKit(), spin = (m, [x, y], a) => m.makeRotationZ(a).setPosition(x - x * Math.cos(a) + y * Math.sin(a), y - x * Math.sin(a) - y * Math.cos(a), 0);
  const [sx, sy] = p.steer.at, turn = about.makeRotationAxis(axis.set(...p.steer.axis, 0), steer); axis.set(sx, sy, 0).applyMatrix4(turn); turn.setPosition(sx - axis.x, sy - axis.y, -axis.z);
  for (let part = 0; part < 6; part++) {
    const m = combos[2 * part];
    if (part === 0) m.identity(); else if (part < 3) spin(m, part === 1 ? p.rear : p.front, wheel); else spin(m, p.crank, crank);
    if (part > 3) { const [x, y] = part === 4 ? p.left : p.right; axis.set(x, y, 0).applyMatrix4(m); m.makeTranslation(axis.x - x, axis.y - y, 0); }
    combos[2 * part + 1].multiplyMatrices(turn, m);
  }
  return combos;
}
