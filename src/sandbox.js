import { COURTYARD } from './config.js';

// The courtyard's two sandboxes (#681): the heaped sand and where the toys lie, shared by the courtyard's own geometry
// (src/courtyard.js) and the toys one can pick up (#3572, src/digging.js). Pure: no three.js.

const bump = (x, z, [cx, cz], r) => Math.exp(-((x - cx) ** 2 + (z - cz) ** 2) / (r * r));

/** Sandbox `i`: { box, y(x, z) the height of the sand, at(u, v) a point by its share of the width and depth, spots } */
export function sandbox(i) {
  const s = COURTYARD.sandboxes[i], W = s.x1 - s.x0, D = s.z1 - s.z0, at = (u, v) => [s.x0 + W * u, s.z0 + D * v];
  const hill = at(i ? 0.65 : 0.3, 0.35), pit = at(i ? 0.3 : 0.68, 0.66);
  const y = (x, z) => {
    const e = Math.max(0, Math.min(x - s.x0 - 0.1, s.x1 - 0.1 - x, z - s.z0 - 0.1, s.z1 - 0.1 - z)); // from the boards
    return 0.13 + 0.01 * Math.sin(x * 9.1 + z * 3.3) * Math.sin(z * 7.7 - x * 2.1) + 0.07 * bump(x, z, hill, 0.35) - 0.04 * bump(x, z, pit, 0.25) + 0.025 * Math.max(0, 1 - e / 0.15);
  };
  return { box: s, y, at, spots: { pie: at(0.45, 0.25), bucket: at(i ? 0.25 : 0.62, 0.3), spade: at(0.5, 0.55), mould: at(i ? 0.7 : 0.25, 0.7), rake: at(0.72, 0.84) } };
}

/** Is (x, z) in a sandbox (its boards included)? */
export const inSandbox = (x, z) => COURTYARD.sandboxes.some((s) => x >= s.x0 && x <= s.x1 && z >= s.z0 && z <= s.z1);
