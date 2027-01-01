// #2704: another player's bicycle or e-scooter (src/ghostprops.js ghostBike / ghostScooter, shown under a rider by
// src/ghosts.js setBike from the room's `bk` / `sc`) for the Unreal port. The bike is the ghost's own model (#3526:
// Foundry's bicycle, one vertex-coloured material and one for the spokes) in its own small zone; the scooter is the rental
// scooter model the scooter zone already carries (the same as ghostScooter). The rider's lift comes from
// the web's pose: on the saddle the hips at bikeride.js bikeSeat (the seated figure's hips are at REST.avatarSeat),
// on the scooter the feet on the deck (scooterModel's deck).
import * as THREE from 'three';
import { REST, SCOOTER_GHOST } from '../../src/config.js';
import { ghostBike } from '../../src/ghostprops.js';
import { scooterModel } from '../../src/scooters.js';
import { bikeSeat } from '../../src/bikeride.js';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { parkedMaterial } from './export-parked-vehicles.js';
import { SCOOTER_ZONE, SCOOTER_NODE } from './export-scooters.js';

export const GHOST_BIKE_ZONE = 'ghost-bike';
export const GHOST_BIKE_NODE = 'ghost_bike';

/** The model zone: one node, ghostBike's geometry in two materials (position, normal, vertex colour, uv; the turning-part attribute stays web-only). */
export function ghostBikeModel(formatVersion, nameMaterial) {
  const root = new THREE.Group();
  root.name = GHOST_BIKE_ZONE;
  root.userData = { id: GHOST_BIKE_ZONE, zone: GHOST_BIKE_ZONE, kind: 'zone', formatVersion };
  const bike = ghostBike(), [spokes] = bike.children;
  const geometry = mergeGeometries([bike, spokes].map(({ geometry: source }) => {
    const own = new THREE.BufferGeometry(), white = new THREE.BufferAttribute(new Float32Array(source.attributes.position.count * 3).fill(1), 3);
    for (const key of ['position', 'normal', 'uv']) own.setAttribute(key, source.attributes[key].clone());
    return own.setAttribute('color', source.attributes.color?.clone() ?? white);
  }), true);
  const cut = parkedMaterial(spokes).clone(); cut.vertexColors = false; // (vehicles in the zones share the other one)
  const material = [nameMaterial(new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.6, metalness: 0.15, side: THREE.DoubleSide }), `${GHOST_BIKE_NODE}_vc`), nameMaterial(cut, `${GHOST_BIKE_NODE}_parked_bicycle_spokes`)];
  const mesh = new THREE.Mesh(geometry, material);
  mesh.name = GHOST_BIKE_NODE;
  mesh.userData = { id: GHOST_BIKE_NODE, zone: GHOST_BIKE_ZONE, kind: 'interactive', name: GHOST_BIKE_NODE, materialKeys: material.map((m) => m.name), noCollision: true };
  root.add(mesh);
  return { root, triangles: geometry.attributes.position.count / 3 };
}

/** The models and the rider's lift over the figure's feet, in centimetres. */
export function peerRidesMeasurements() {
  const seat = bikeSeat(0);
  return {
    bike: { zone: GHOST_BIKE_ZONE, node: GHOST_BIKE_NODE, liftCm: +((seat.hip[0] - REST.avatarSeat) * 100).toFixed(2) },
    scooter: { zone: SCOOTER_ZONE, node: SCOOTER_NODE, liftCm: +(scooterModel().hold.deck * 100).toFixed(2), hipCm: +(SCOOTER_GHOST.hip[0] * 100).toFixed(2) },
  };
}
