import * as THREE from 'three';
import { wateringRandom } from './export-watering.js';

export const FLASHLIGHT_ID = 'furn_flashlight_l1007';

export async function exportFlashlight() {
  // Sampling the lamp allocates Three objects. Keep the existing scene's random sequence.
  const sceneRandom = Math.random;
  Math.random = wateringRandom(2356);
  try {
    const { Flashlight } = await import('../../src/toys.js');
    const flashlight = new Flashlight(new THREE.Group(), new THREE.PerspectiveCamera());
    const spot = flashlight.spot;
    flashlight.lit = true;
    flashlight.tick(); // the test camera at the origin faces local −z
    const profile = {
      intensityCd: spot.intensity,
      rangeCm: spot.distance * 100,
      outerDeg: THREE.MathUtils.radToDeg(spot.angle),
      innerDeg: THREE.MathUtils.radToDeg(spot.angle * (1 - spot.penumbra)),
      decay: spot.decay,
      tint: spot.color.getHex(),
      lensTint: flashlight.lensMat.color.toArray(),
      forwardCm: -spot.position.z * 100,
      downCm: -spot.position.y * 100,
      aimCm: -spot.target.position.z * 100,
      castShadow: spot.castShadow,
    };
    flashlight.lit = false;
    return { flashlight, profile };
  } finally {
    Math.random = sceneRandom;
  }
}

export function flashlightRow({ flashlight, profile }, materialKeys) {
  const keys = [...(materialKeys.get(flashlight.lensMat) ?? [])];
  if (keys.length !== 1) throw Error(`Expected one exported flashlight lens material, found ${keys.length}`);
  return { id: FLASHLIGHT_ID, lensMaterial: keys[0], cooldown: flashlight.cooldown,
    useLabel: flashlight.useLabel, source: 'src/toys.js#Flashlight; src/config.js#TOYS.flashlight', ...profile };
}
