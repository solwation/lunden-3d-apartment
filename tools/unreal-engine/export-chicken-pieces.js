// #2341: the pieces broken off the cooked chicken for Unreal (src/chicken.js ChickenPiece, src/chickenpiece.js, src/config.js
// CHICKEN). The bird itself is exported as a loose thing with one node per web mesh; this zone holds what comes off it: the two
// legs, the two wings and the three bits of the body, each waiting out of sight under its place until BP_LundenChickenPieces
// (build_chicken_pieces.py) takes it into the hand. They wear the bird's own materials in Unreal, as on the web.
import * as THREE from 'three';
import { seeded } from '../../src/birdflock.js';
import { CHICKEN } from '../../src/config.js';
import { roundCm, webToUnrealRounded } from './coordinates.mjs';
import { handPose } from './export-hand.js';

export const CHICKEN_PIECES_ZONE = 'l1007-chicken-pieces';
const DEPTH = 10; // m below the bird's place: where a piece waits unseen

/** home: the chicken's home in its fridge (web metres). */
export async function exportChickenPieces(home, formatVersion, copyGeometry, nameMaterial) {
  const previous = Math.random;
  Math.random = seeded(2341);
  try {
    const { Chicken, ChickenPiece } = await import('../../src/chicken.js');
    const fridge = { object: new THREE.Group(), shelfSpot: new THREE.Vector3() };
    const bird = new Chicken(new THREE.Group(), new THREE.PerspectiveCamera(), fridge, null, null);
    const root = new THREE.Group();
    root.name = CHICKEN_PIECES_ZONE;
    root.userData = { id: CHICKEN_PIECES_ZONE, zone: CHICKEN_PIECES_ZONE, kind: 'zone', formatVersion };
    const swap = (v) => [v.x, v.z, v.y], view = (v) => [-v.z, v.x, v.y];
    const axes = (q, map) => Object.fromEntries([['x', [1, 0, 0]], ['y', [0, 0, 1]], ['z', [0, 1, 0]]]
      .map(([k, e]) => [k, map(new THREE.Vector3(...e).applyQuaternion(q)).map(roundCm)]));
    const bodyScales = bird.body.map((m) => m.scale.clone());
    // the four limbs (src/chicken.js parts), then the body's bits in the order they come off (bodyLeft 2, 1, 0)
    const specs = [...bird.parts.map((part, i) => ({ part, meshes: part.meshes, partIdx: i })),
      ...[...Array(CHICKEN.bodyBites)].map((_, i) => ({ part: null, meshes: bird.body, bodyIdx: CHICKEN.bodyBites - i }))];
    let triangles = 0;
    const pieces = specs.map((s, index) => {
      if (!s.part) bird.body.forEach((m, k) => m.scale.copy(bodyScales[k]).multiplyScalar(0.45 + 0.55 * (s.bodyIdx - 1) / CHICKEN.bodyBites));
      const piece = new ChickenPiece(bird, s.part, s.meshes, { partIdx: s.partIdx, bodyIdx: s.bodyIdx, generation: 0 });
      const id = `furn_chickenpiece_${index}`;
      const group = new THREE.Group();
      group.name = id;
      group.userData = { id, zone: CHICKEN_PIECES_ZONE, kind: 'interactive' };
      group.position.set(home.x + index * 0.3, home.y - DEPTH, home.z);
      piece.model.updateMatrixWorld(true);
      const parts = piece.model.children.map((mesh, k) => {
        const name = `${id}-${k + 1}`, node = new THREE.Mesh(copyGeometry(mesh.geometry, false), nameMaterial(mesh.material.clone(), name + '-material'));
        node.name = name;
        node.userData = { id: name, zone: CHICKEN_PIECES_ZONE, kind: 'interactive' };
        node.position.copy(mesh.position); node.quaternion.copy(mesh.quaternion); node.scale.copy(mesh.scale);
        group.add(node);
        triangles += (node.geometry.index?.count ?? node.geometry.getAttribute('position').count) / 3;
        return name;
      });
      root.add(group);
      const box = new THREE.Box3().setFromObject(piece.model), centre = box.getCenter(new THREE.Vector3());
      piece.pose(0);
      const at = piece.model.position.clone(), q = piece.model.quaternion.clone();
      const hand = handPose(piece, at.clone(), q.clone());
      return { id, part: s.partIdx ?? -1, name: piece.name, parts, location: webToUnrealRounded(group.position.toArray()),
        held: { location: view(at).map((n) => roundCm(n * 100)), axes: axes(q, view), ...(hand && { hand }) },
        liftCm: roundCm(-100 * box.min.y), centreCm: webToUnrealRounded(centre.toArray()),
        halfCm: webToUnrealRounded(box.getSize(new THREE.Vector3()).multiplyScalar(0.5).toArray()).map(Math.abs) };
    });
    return { root, triangles, rows: {
      zone: CHICKEN_PIECES_ZONE, pieces, bites: CHICKEN.bites, bodyBites: CHICKEN.bodyBites, biteSeconds: 0.4,
      reachCm: [-16, 9, 10].map(roundCm), // ChickenPiece.pose(k): x −0.1 k, y +0.09 k, z +0.16 k (Unreal forward, right, up, cm)
      chewRate: 0.8, texts: { renewed: 'En ny rå kyckling ligger i kylen.' },
      source: 'src/chicken.js (breakOff, ChickenPiece, renewIfEaten), src/chickenpiece.js, src/config.js CHICKEN',
    } };
  } finally {
    Math.random = previous;
  }
}
