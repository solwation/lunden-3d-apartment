import * as THREE from 'three';
import { LIGHTING } from '../../src/config.js';
import { wateringRandom } from './export-watering.js';

export function silviaSource(copper, group, name = 'silvialampan') {
  // Pendant nests the petal meshes under its movable fixture group before export.
  const meshes = group.getObjectsByProperty('name', name);
  const sources = copper?.filter(({ material }) => meshes.some(mesh => mesh.material === material)) ?? [];
  return sources.length === 1 ? sources[0] : null;
}

/** The lamps that draw a white inside (BackSide) on the copper outside's own surface: Silvia's petals (#2591) and the
 * kitchen's three pendants (#3423). Exported unflipped, both face outwards and fight over the same depth: white blotches. */
export const isInnerShade = (name, material) => ['silvialampan', 'kopparlamporna'].includes(name) && material.side === THREE.BackSide;

/** glTF has no BackSide flag. Export Silvia's existing inner petals, and the copper pendants' insides (#3423), as front-facing geometry. */
export function silviaBackFaces(source) {
  const sceneRandom = Math.random;
  let geometry;
  // The added geometry UUID must not consume the seeded world/export RNG.
  Math.random = wateringRandom(2482);
  try { geometry = source.clone(); }
  finally { Math.random = sceneRandom; }
  const indices = geometry.getIndex(), normals = geometry.getAttribute('normal');
  if (!indices || indices.count % 3 || !normals || geometry.getAttribute('tangent')) {
    throw new Error('Unexpected mesh data in the Silvia inside shade');
  }
  for (let i = 0; i < indices.count; i += 3) {
    const b = indices.getX(i + 1);
    indices.setX(i + 1, indices.getX(i + 2));
    indices.setX(i + 2, b);
  }
  for (let i = 0; i < normals.count; i++) {
    const x = normals.getX(i), y = normals.getY(i), z = normals.getZ(i);
    // At a pointed petal tip the source normal can be zero. Flip GLTFExporter's +X fallback there too.
    normals.setXYZ(i, x || y || z ? -x : -1, -y, -z);
  }
  return geometry;
}

export function silviaReflection(lights) {
  return reflection(lights, lights.silvia, LIGHTING.shades.silvia, 'Silvia', 'silviaPendant');
}

export function kitchenReflection(lights) {
  return reflection(lights, lights.kitchenCopper, LIGHTING.shades.copper, 'kitchen copper', 'copperPendants');
}

function reflection(lights, source, shade, name, method) {
  const { material, room } = source ?? {};
  const [node, ...otherNodes] = lights.materialNodes.get(material) ?? [];
  const [materialKey, ...otherKeys] = lights.materialKeys.get(material) ?? [];
  const [lamp, ...otherLamps] = room?.lamps.filter(item => item.shade === shade) ?? [];
  const row = lights.exportedPoolLamps.get(lamp);
  if (!node || !materialKey || !row?.id || !material.envMap || otherNodes.length || otherKeys.length || otherLamps.length) {
    throw new Error(`Missing unique ${name} reflection binding: source ${!!material}, mesh ${node ?? 'missing'} (${otherNodes.length} extra), material ${materialKey ?? 'missing'} (${otherKeys.length} extra), lamp ${row?.id ?? 'missing'} (${otherLamps.length} extra)`);
  }
  return { node, materialKey, lamp: row.id, source: `src/lights.js#${method}, #updateAuto; src/roomprobe.js#roomEnv` };
}
