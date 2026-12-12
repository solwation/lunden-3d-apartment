// #2704: another player's bicycle or e-scooter (src/ghostprops.js ghostBike / ghostScooter, shown under a rider by
// src/ghosts.js setBike from the room's `bk` / `sc`) for the Unreal port. The bike is the ghost's own model (the storage
// bikes' near model with spokes and reflectors, one vertex-coloured mesh) in its own small zone; the scooter is the rental
// scooter model the scooter zone already carries (scooterGeometry, the same as ghostScooter). The rider's lift comes from
// the web's pose: on the saddle the hips at bikeride.js bikeSeat's 0.86 m (the seated figure's hips are at REST.avatarSeat),
// on the scooter the feet on the deck (SCOOTER.deck).
import * as THREE from 'three';
import { REST, SCOOTER, SCOOTER_GHOST } from '../../src/config.js';
import { ghostBike } from '../../src/ghostprops.js';
import { bikeSeat } from '../../src/bikeride.js';
import { SCOOTER_ZONE, SCOOTER_NODE } from './export-scooters.js';

export const GHOST_BIKE_ZONE = 'ghost-bike';
export const GHOST_BIKE_NODE = 'ghost_bike';

/** The model zone: one node, ghostBike's geometry (position, normal, vertex colour; the turning-part attributes stay web-only). */
export function ghostBikeModel(formatVersion, nameMaterial) {
  const root = new THREE.Group();
  root.name = GHOST_BIKE_ZONE;
  root.userData = { id: GHOST_BIKE_ZONE, zone: GHOST_BIKE_ZONE, kind: 'zone', formatVersion };
  const source = ghostBike().geometry, geometry = new THREE.BufferGeometry();
  for (const key of ['position', 'normal', 'color']) if (source.attributes[key]) geometry.setAttribute(key, source.attributes[key].clone());
  if (!geometry.attributes.normal) geometry.computeVertexNormals();
  const material = nameMaterial(new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.6, metalness: 0.15 }), `${GHOST_BIKE_NODE}_vc`);
  const mesh = new THREE.Mesh(geometry, material);
  mesh.name = GHOST_BIKE_NODE;
  mesh.userData = { id: GHOST_BIKE_NODE, zone: GHOST_BIKE_ZONE, kind: 'interactive', name: GHOST_BIKE_NODE, materialKeys: [material.name], noCollision: true };
  root.add(mesh);
  return { root, triangles: geometry.attributes.position.count / 3 };
}

/** The models and the rider's lift over the figure's feet, in centimetres. */
export function peerRidesMeasurements() {
  const seat = bikeSeat(0);
  return {
    bike: { zone: GHOST_BIKE_ZONE, node: GHOST_BIKE_NODE, liftCm: +((seat.hip[0] - REST.avatarSeat) * 100).toFixed(2) },
    scooter: { zone: SCOOTER_ZONE, node: SCOOTER_NODE, liftCm: +(SCOOTER.deck * 100).toFixed(2), hipCm: +(SCOOTER_GHOST.hip[0] * 100).toFixed(2) },
  };
}
