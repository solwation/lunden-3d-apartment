// #2357: bind one existing street bicycle and its real rack to the native local ride.
import { BICYCLE } from '../../src/config.js';

const ID = 'yard-bicycle-0';
const cm = ([x, y, z]) => [x * 100, z * 100, y * 100].map(value => +value.toFixed(3));

export function yardBicycleMeasurements(bicycles, { vehicles, footprints }) {
  const model = vehicles.get(ID);
  const bike = bicycles.find(row => row.id.startsWith('yard-') &&
    [row.position.x, row.position.y, row.position.z].every((value, i) => Math.abs(value - model?.feet[i]) < 0.00002));
  if (!bike || model.parts.length !== 4 || new Set(model.parts.map(part => part.node)).size !== 4) {
    throw new Error('The local Unreal ride needs all four parts of the measured street bicycle');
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
