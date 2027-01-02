import * as THREE from 'three';
import { wateringRandom } from './export-watering.js';

// #2714: the three Nerf blasters on the pegboard in Sovrum 2 (src/toys.js Blaster, nerfBoard), as main.js builds them
// next to the world: the same classes at their home poses. The darts, the target and the sounds come from
// tools/unreal-engine/nerf-params.json (export-nerf.mjs); the Unreal side builds them (python/build_nerf.py).
export const NERF_IDS = [0, 1, 2].map((i) => `furn_nerf_blaster_${i}`);

export async function exportNerf() {
  // The blasters' rounded parts allocate Three objects. Keep the existing scene's random sequence.
  const sceneRandom = Math.random;
  Math.random = wateringRandom(2714);
  try {
    const { Blaster, nerfBoard } = await import('../../src/toys.js');
    const camera = new THREE.PerspectiveCamera(), darts = { fire() {} };
    const blasters = [0, 1, 2].map((i) => new Blaster(new THREE.Group(), camera, i, darts));
    blasters.forEach((b) => b.near(true)); // #3567: Unreal shows the near level on the wall too
    return { blasters, board: nerfBoard() };
  } finally {
    Math.random = sceneRandom;
  }
}
