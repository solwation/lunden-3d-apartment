// #2341: the bitten stages of the coffee table's fruit for Unreal (src/fruit.js, src/config.js FRUIT). The fruit itself is
// already exported as loose things; this zone holds, per piece, its shape after each bite, built by the web's own Fruit.biteOff
// with the piece held before the eye as in the game (so the scoop faces the mouth), and the core / peel an apple / a banana
// leaves. BP_LundenFruit (build_fruit.py) swaps the held piece's mesh between them.
import * as THREE from 'three';
import { seeded } from '../../src/birdflock.js';
import { FRUIT } from '../../src/config.js';
import { roundCm, webToUnrealRounded } from './coordinates.mjs';

export const FRUIT_ZONE = 'l1007-fruit';

export async function exportFruit(formatVersion, copyGeometry, nameMaterial) {
  const previous = Math.random;
  Math.random = seeded(2341);
  try {
    const { FruitBowl } = await import('../../src/fruit.js');
    const scene = new THREE.Group(), camera = new THREE.PerspectiveCamera();
    const bowl = new FruitBowl(scene, camera);
    scene.add(camera);
    const root = new THREE.Group();
    root.name = FRUIT_ZONE;
    root.userData = { id: FRUIT_ZONE, zone: FRUIT_ZONE, kind: 'zone', formatVersion };
    let triangles = 0;
    const fruit = bowl.fruit.map((f) => {
      scene.updateMatrixWorld(true);
      const home = f.model.getWorldPosition(new THREE.Vector3()), q = f.model.getWorldQuaternion(new THREE.Quaternion());
      camera.add(f.model);
      const stages = [], max = FRUIT.bites[f.kind];
      for (let b = 1; b <= max; b++) {
        f.pose(0); // (turned by the bites so far: each bite takes a fresh side)
        f.model.updateMatrixWorld(true);
        f.biteOff();
        if (b === max && !f.isRemnant) break; // eaten up: nothing left to show
        const id = `furn_fruitbite_${f.slot}_${b}`;
        const material = nameMaterial(f.model.material.clone(), id + '-material_vc'); // (_vc: import_world puts it on a vertex-colour master)
        const node = new THREE.Mesh(copyGeometry(f.model.geometry.clone(), true), material);
        node.name = id;
        node.userData = { id, zone: FRUIT_ZONE, kind: 'interactive' };
        node.position.copy(home);
        node.quaternion.copy(q);
        root.add(node);
        triangles += (node.geometry.index?.count ?? node.geometry.getAttribute('position').count) / 3;
        stages.push(id);
      }
      return { slot: f.slot, kind: f.kind, name: f.name, bites: max, stages, home: webToUnrealRounded(home.toArray()),
        remains: f.isRemnant ? (f.kind === 'banana' ? 'bananskalet' : 'äppelskrutten') : '' };
    });
    // src/fruit.js pose(k): towards the mouth (camera frame x right, y up, z back → Unreal forward, right, up, cm)
    return { root, triangles, rows: { zone: FRUIT_ZONE, fruit, reachCm: [-16, -11, 10].map(roundCm),
      biteSeconds: 0.4, turnDegrees: Math.round(-1.3 * 180 / Math.PI * 100) / 100, crisp: ['apple', 'pear'],
      source: 'src/fruit.js (Fruit.pose, biteOff, use), src/config.js FRUIT' } };
  } finally {
    Math.random = previous;
  }
}
