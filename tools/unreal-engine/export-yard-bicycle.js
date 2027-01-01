// #2357: bind one existing street bicycle and its real rack to the native local ride.
import { BICYCLE } from '../../src/config.js';

const ID = 'yard-bicycle-0';
const cm = ([x, y, z]) => [x * 100, z * 100, y * 100].map(value => +value.toFixed(3));

export function yardBicycleMeasurements(bicycles, { vehicles, footprints }) {
  const model = vehicles.get(ID);
  const bike = bicycles.find(row => row.id.startsWith('yard-') &&
    [row.position.x, row.position.y, row.position.z].every((value, i) => Math.abs(value - model?.feet[i]) < 0.00002));
  if (!bike || model.parts.length !== 3 || new Set(model.parts.map(part => part.node)).size !== 3) { // (paint, fittings, spokes)
    throw new Error('The local Unreal ride needs all three parts of the measured street bicycle');
  }
  const [x, y, z] = model.feet;
  const rack = footprints.find(row => row.area === 'yard' &&
    x > Math.min(...row.foot.map(p => p[0])) && x < Math.max(...row.foot.map(p => p[0])) &&
    z > Math.min(...row.foot.map(p => p[1])) && z < Math.max(...row.foot.map(p => p[1])));
  if (!rack || Math.abs(Math.sin(bike.yaw)) > 0.001) throw new Error('The selected bicycle needs a source rack aligned east/west');

  const out = Math.cos(bike.yaw) > 0 ? -1 : 1;
  const edge = (out < 0 ? Math.min : Math.max)(...rack.foot.map(p => p[0]));
  const { motion, maxDt, speed, reverse, turn, radius, rear, front, maxRise, maxDrop, standDrop, stand, mountReach, extract } = BICYCLE;
  // The slot proxy is beyond the combined rack visibility box so stock E can see it from the aisle.
  const pick = edge + out * 0.08;
  const departure = edge + out * (Math.max(-rear, front) + radius + 0.18);
  if (Math.abs(departure - x) > extract) throw new Error('Measured bike extraction exceeds the web reach');
  return {
    id: ID, webId: bike.id, rack: rack.id,
    parts: model.parts.map(part => part.node), home: cm(model.feet),
    yaw: +(-bike.yaw * 180 / Math.PI).toFixed(3),
    pick: cm([pick, y + BICYCLE.height * 0.5, z]), departure: cm([departure, y, z]),
    motion: {
      maxDt, turn: turn * 180 / Math.PI, speed: speed * 100, reverse: reverse * 100,
      pedal: motion.pedal * 100, brake: motion.brake * 100, rolling: motion.rolling * 100,
      coast: motion.coast * 100, drag: motion.drag / 100, cap: motion.maxSpeed * 100,
      radius: radius * 100, rear: rear * 100, front: front * 100, maxRise: maxRise * 100,
      maxDrop: maxDrop * 100, standDrop: standDrop * 100, stand: stand.map(m => m * 100),
      mountReach: mountReach * 100,
    },
  };
}

// #2702: every other rideable parked bicycle the web has: the yard racks (src/streetlife.js), the courtyard rack
// (src/courtyard.js) and the bike rooms' racks in the garage (src/garage.js CYKELPARKERING rows). Each row binds the exported
// parked parts to the web bicycle at the same feet, and its exit leaves the rack backwards as Player.mountBicycle's
// extraction does ((-cos yaw, 0, sin yaw), past the rack's own footprint by half the bike, its radius and 0.18 m).
// #2357: the storage cages' bikes (garage.storageBicycles, `restoreOnDismount`) leave through their cage door
// (bike.extractDir, the door's `out`) past the cage's front line by the bike's extent across that way, its radius and
// 0.18 m (at least the web's first 0.6 m step); they are taken out only while that door stands open (`cageDoor`, the
// door's interaction id from export-scene.js) and go back into the cage when the rider gets off (`restore`).
export const BICYCLE_AREAS = ['yard', 'courtyard', 'garage', 'storage'];

export function bicyclesMeasurements(bicycles, garageBicycles, { vehicles, footprints }, storageBicycles = []) {
  const sources = { yard: bicycles, courtyard: bicycles, garage: garageBicycles, storage: storageBicycles };
  const { radius, rear, front } = BICYCLE;
  const rows = [];
  for (const vehicle of vehicles.values()) {
    if (!BICYCLE_AREAS.includes(vehicle.area) || !vehicle.id.includes('-bicycle-')) continue;
    const bike = sources[vehicle.area].find(row => [row.position.x, row.position.y, row.position.z]
      .every((value, i) => Math.abs(value - vehicle.feet[i]) < 0.00002));
    if (!bike || !vehicle.parts.length) throw new Error(`No web bicycle at ${vehicle.id}`);
    const [x, y, z] = vehicle.feet;
    const cage = vehicle.area === 'storage' ? storageExit(bike, x, z) : null;
    const dx = cage ? cage.dx : -Math.cos(bike.yaw), dz = cage ? cage.dz : Math.sin(bike.yaw);
    const rack = cage ? null : footprints.find(row => row.area === vehicle.area && inside(row.foot, x, z));
    // how far the rack reaches behind the bike's feet along the way out (0 without a rack)
    const beyond = rack ? Math.max(0, ...rack.foot.map(([px, pz]) => (px - x) * dx + (pz - z) * dz)) : 0;
    const out = cage ? cage.out : beyond + Math.max(-rear, front) + radius + 0.18;
    if (out > BICYCLE.extract) throw new Error(`${vehicle.id}: the way out exceeds the web's extraction reach`);
    const pickAt = rack ? beyond + 0.08 : 0;
    const pick = cage ? [bike.pick.position.x, bike.pick.position.y, bike.pick.position.z]
      : [x + dx * pickAt, y + BICYCLE.height * 0.5, z + dz * pickAt];
    rows.push({
      id: vehicle.id, webId: bike.id, area: vehicle.area, zone: vehicle.zone, rack: rack?.id ?? null,
      parts: [...new Set(vehicle.parts.map(part => part.node))], home: cm(vehicle.feet),
      yaw: +(-bike.yaw * 180 / Math.PI).toFixed(3),
      pick: cm(pick),
      departure: cm([x + dx * out, y, z + dz * out]),
      ...(cage ? { cageDoor: cage.door, restore: true, partial: !!bike.partial } : {}),
    });
  }
  rows.sort((a, b) => BICYCLE_AREAS.indexOf(a.area) - BICYCLE_AREAS.indexOf(b.area) || a.id.localeCompare(b.id, 'en', { numeric: true }));
  return rows;
}

// export-scene.js names the garage's swing leaves door_garage_<kind>_x<cm>_z<cm> (its `tag`)
const doorTag = (axis, v) => { const c = Math.round(v * 100); return `${axis}${c < 0 ? 'm' : ''}${Math.abs(c)}`; };

function storageExit(bike, x, z) {
  const door = bike.cageDoor;
  if (!door || !bike.extractDir || !bike.restoreOnDismount || !bike.pick) throw new Error(`${bike.id}: a storage bike needs its cage door`);
  const len = Math.hypot(bike.extractDir.x, bike.extractDir.z), dx = bike.extractDir.x / len, dz = bike.extractDir.z / len;
  // the cage's front line (the door's hinge lies on it) and the bike's own extent across it
  const beyond = Math.max(0, (door.hx - x) * dx + (door.hz - z) * dz);
  // (the hull: the wheelbase's half along the bike's axis, rounded by its radius; the racks' half + radius + 0.18 above)
  const along = Math.abs(Math.cos(bike.yaw) * dx - Math.sin(bike.yaw) * dz);
  const out = Math.max(0.6, beyond + along * Math.max(-BICYCLE.rear, BICYCLE.front) + BICYCLE.radius + 0.18);
  return { dx, dz, out, door: `door_garage_cage_${doorTag('x', door.hx)}_${doorTag('z', door.hz)}` };
}

function inside(foot, x, z) {
  let hit = false;
  for (let i = 0, j = foot.length - 1; i < foot.length; j = i++) {
    const [xi, zi] = foot[i], [xj, zj] = foot[j];
    if ((zi > z) !== (zj > z) && x < (xj - xi) * (z - zi) / (zj - zi) + xi) hit = !hit;
  }
  return hit;
}
