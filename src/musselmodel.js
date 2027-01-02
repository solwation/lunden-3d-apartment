// The blue mussels of Höje å (#3559): Realism Foundry 3D's (realism-foundry-3d/mussel.js, updated only with Foundry's sync.js), 1 long along x
// with the hinge at -x and the seam of the closed shell at y 0, so that a mussel's scale is its length in metres.
import { mussel } from './realism-foundry-3d/mussel.js';

const made = {};
function shell(pose, detail) {
  return made[pose + detail] ??= (() => {
    const { mesh } = mussel({ species: 'blue', pose, detail }), g = mesh.geometry, k = 1 / .075; // (Foundry's is 75 mm long and stands on y 0)
    const half = pose === 'shut' ? g.boundingBox.max.y / 2 || 0 : shell('shut', detail).half;
    g.translate(0, -half, 0).scale(k, k, k); g.computeBoundingBox(); g.computeBoundingSphere();
    return { geometry: g, material: mesh.material, half };
  })();
}
/** The closed shell; `light` for the many on the bed. */
export const musselGeometry = (light = false) => shell('shut', light ? 'light' : 'full').geometry;
/** The cracked one: the lower valve as it lay, the upper one open about the hinge, the meat between them. */
export const crackedGeometry = (light = false) => shell('open', light ? 'light' : 'full').geometry;
/** Their one material (the colours lie on the vertices). */
export const musselMaterial = () => shell('shut', 'full').material;
