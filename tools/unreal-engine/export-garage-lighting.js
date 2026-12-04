import { GARAGE, SITE } from '../../src/config.js';
import { webToUnreal } from './coordinates.mjs';

/** Feet-based garage exposure. The export only measures the regular garage and four assembled cores. */
export function garageExposureContract(core) {
  const { feetAboveFloor, entranceDistance, easePerSecond, snap } = GARAGE.exposure;
  const feetLimit = GARAGE.floor + feetAboveFloor;
  const cores = core.garageExposureBoxes(feetLimit);
  if (cores.length !== 4 || cores.some(({ boxes }) => !boxes.length)) throw Error('Garage exposure requires the four basement cores');
  return {
    version: 1,
    feetBelowCm: feetLimit * 100,
    entranceXCm: SITE.terrain.garageDoor.x * 100,
    entranceLengthCm: entranceDistance * 100,
    dim: GARAGE.lights.dim,
    easePerSecond,
    snap,
    garage: GARAGE.rects.map(({ id, x0, x1, z0, z1 }) => ({ id, min: [x0 * 100, z0 * 100], max: [x1 * 100, z1 * 100] })),
    cores: cores.map(({ house, boxes }) => ({
      house,
      boxes: boxes.map(({ min, max, includeMin }) => ({
        min: webToUnreal(min), max: webToUnreal(max), includeMin: [includeMin[0], includeMin[2], includeMin[1]]
      }))
    })),
    source: 'src/garage.js Garage.update/inside; src/player.js below/inCore; src/core.js and src/corehouse.js contains',
  };
}

// #2404: the garage's fluorescent lighting is already baked into MeshBasic vertex colours.
// Observe the real setLevel endpoints without changing the export scene or its geometry.
export function garageLightingMaterials(garage) {
  if (!garage?.areas || typeof garage.setLevel !== 'function') throw Error('Garage lighting source missing');
  const result = new Map();
  for (const area of Object.values(garage.areas)) {
    const materials = [area.mats.shell, area.mats.mesh, area.mats.signs, area.mats.tubes,
      ...area.mats.floors, area.mats.plans].filter(Boolean);
    const before = materials.map(m => [m, m.color.toArray()]);
    const level = area.level;
    try {
      garage.setLevel(area, 1);
      const on = new Map(materials.map(m => [m, m.color.toArray()]));
      garage.setLevel(area, 0);
      for (const material of materials) {
        const colour = on.get(material), off = material.color.toArray();
        if (!material.isMeshBasicMaterial || colour.some(c => !(c > 0))) throw Error('Invalid garage baked material');
        const cuts = off.map((c, i) => c / colour[i]);
        if (cuts.some(c => c < 0 || c > 1 || Math.abs(c - cuts[0]) > 1e-8)) throw Error('Garage colour endpoints need RGB power support');
        result.set(material, { colour, powerCut: cuts[0] });
      }
    } finally {
      garage.setLevel(area, level);
      // #2435 intentionally normalises labels independently of area.level. Preserve that exact state too.
      for (const [material, colour] of before) material.color.fromArray(colour);
    }
  }
  // garageBikeRowLod clones the material but deliberately shares the live area's exact Color.
  // Follow that source identity; comparing numeric colours would confuse unrelated/off materials.
  const areaColours = new Map([...result].map(([material, profile]) => [material.color, profile]));
  // Independent Basic doors, spokes and emergency signs already have their own baked colour.
  // They do not follow setLevel on the web; never invent a sensor/power multiplier for them.
  garage.object.traverse(object => {
    for (const material of (Array.isArray(object.material) ? object.material : [object.material])) {
      if (material?.isMeshBasicMaterial && material.visible !== false && !result.has(material))
        result.set(material, areaColours.get(material.color) ?? { colour: material.color.toArray(), powerCut: 1 });
    }
  });
  return result;
}
