// #2703: the web's rental e-scooters (src/scooters.js buildScooters, src/scootermotion.js scooterSpots) for the Unreal port.
// The model is one mesh (#3527: Foundry's, scooterModel; vertex colours and its finish map) in its own small zone; every scooter's place is computed by the
// web's own placement with main.js's arguments (the pavements within SCOOTER.area, not on a road or a parked vehicle,
// SCOOTER.spacing apart, the first SCOOTER.count). Each row: id, home and yaw in Unreal units, the pick point, and the
// shared handling (SCOOTER.untuned: the bicycle's rule with the scooter's motor, cap and drag; the bicycle's wheel base
// and hull, which the web scooter rides with) in centimetres.
import * as THREE from 'three';
import { BICYCLE, SCOOTER, SITE } from '../../src/config.js';
import { scooterModel as webModel, Screwdriver } from '../../src/scooters.js';
import { parkedMaterial } from './export-parked-vehicles.js';
import { wateringRandom } from './export-watering.js';
import { scooterSpots } from '../../src/scootermotion.js';
import { onWalk, onVehicle, samples as roadSamples } from '../../src/roads.js';

export const SCOOTER_ZONE = 'scooter-model';
export const SCOOTER_NODE = 'scooter_model';
/** #3040: the screwdriver that tunes a scooter at its hatch, a loose carry thing of the l1007 zone (the tuning's ToolTag). */
export const SCREWDRIVER_ID = 'furn_screwdriver_l1007';

/** #3040: the web's screwdriver (src/scooters.js Screwdriver) at its home on the fuse box in the hall's EL/C cabinet
 *  (SCOOTER.screwdriver). three's ids draw on Math.random, so it is built on its own seeded random and leaves the scene's
 *  sequence as it was. */
export function exportScrewdriver() {
  const sceneRandom = Math.random;
  Math.random = wateringRandom(3040);
  try { return new Screwdriver(new THREE.Group(), new THREE.PerspectiveCamera(), SCOOTER.screwdriver); }
  finally { Math.random = sceneRandom; }
}

const cm = ([x, y, z]) => [x * 100, z * 100, y * 100].map(value => +value.toFixed(3));

/** The model zone: one node, the web model with its vertex colours and finish map. */
export function scooterModel(formatVersion, nameMaterial) {
  const root = new THREE.Group();
  root.name = SCOOTER_ZONE;
  root.userData = { id: SCOOTER_ZONE, zone: SCOOTER_ZONE, kind: 'zone', formatVersion };
  const web = webModel(), geometry = new THREE.BufferGeometry();
  for (const key of ['position', 'normal', 'uv', 'color']) geometry.setAttribute(key, web.geometry.attributes[key].clone()); // (the turning parts stay web-only)
  geometry.setIndex(web.geometry.index.clone());
  const material = nameMaterial(parkedMaterial(new THREE.Mesh(geometry, web.material)).clone(), `${SCOOTER_NODE}_vc`);
  const mesh = new THREE.Mesh(geometry, material);
  mesh.name = SCOOTER_NODE;
  mesh.userData = { id: SCOOTER_NODE, zone: SCOOTER_ZONE, kind: 'interactive', name: SCOOTER_NODE, materialKeys: [material.name], noCollision: true };
  root.add(mesh);
  return { root, triangles: geometry.index.count / 3 };
}

/** The places and handling (main.js: ground = max(groundY, renderedTerrainY), ok = onWalk(-0.35) and not onVehicle(0.6)). */
export function scooterMeasurements(groundY, renderedTerrainY) {
  const spots = scooterSpots(SITE.roads, roadSamples, (x, z) => onWalk(x, z, -0.35) && !onVehicle(x, z, 0.6), SCOOTER.count);
  const P = SCOOTER.untuned, M = P.motion;
  return {
    zone: SCOOTER_ZONE, node: SCOOTER_NODE,
    scooters: spots.map((spot, index) => {
      const y = Math.max(groundY(spot.x, spot.z), renderedTerrainY(spot.x, spot.z)) + SCOOTER.lift;
      return { id: `scooter-${index}`, home: cm([spot.x, y, spot.z]), yaw: +(-spot.yaw * 180 / Math.PI).toFixed(3),
        pick: cm([spot.x, y + 0.55, spot.z]) };
    }),
    view: { eye: SCOOTER.eye * 100, cameraBack: SCOOTER.cameraBack * 100, pitch: +(SCOOTER.pitch * 180 / Math.PI).toFixed(3) },
    motion: {
      maxDt: BICYCLE.maxDt, turn: BICYCLE.turn * 180 / Math.PI, speed: P.speed * 100, reverse: P.reverse * 100,
      pedal: M.pedal * 100, brake: M.brake * 100, rolling: M.rolling * 100, coast: M.coast * 100, drag: M.drag / 100,
      cap: M.maxSpeed * 100, radius: BICYCLE.radius * 100, rear: BICYCLE.rear * 100, front: BICYCLE.front * 100,
      maxRise: BICYCLE.maxRise * 100, maxDrop: BICYCLE.maxDrop * 100, standDrop: BICYCLE.standDrop * 100,
      stand: BICYCLE.stand.map(m => m * 100), mountReach: BICYCLE.mountReach * 100,
    },
  };
}
