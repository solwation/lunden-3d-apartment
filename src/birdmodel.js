// The birds over the quarter (#3555): Realism Foundry 3D's gull, sparrow, jackdaw, hooded crow and magpie (realism-foundry-3d/bird.js, updated
// only with Foundry's sync.js). Their bodies, plumage, wings and legs come from there, and so do the two poses a flock is drawn between: wings
// spread with the feet tucked up, and sitting with folded wings on its own legs. src/birds.js draws whole flocks in one call from them.
import * as THREE from 'three';
import { bird } from './realism-foundry-3d/bird.js';

const PARTS = { Wing: 1, Wrist: 2, Leg: 3, Foot: 3 }, V = new THREE.Vector3(), made = new Map();

/** Foundry's bird in `pose`, each point where its joint puts it, in units of the bird's size with the body's middle at 0. */
function posed(species, pose, detail) {
  const { root, mesh, bones } = bird({ species, pose, detail }), g = mesh.geometry, p = g.attributes.position, at = new Float32Array(p.count * 3);
  root.position.set(0, 0, 0); root.updateMatrixWorld(true);
  for (let i = 0; i < p.count; i++) mesh.applyBoneTransform(i, V.fromBufferAttribute(p, i)).toArray(at, 3 * i);
  const o = new THREE.BufferGeometry().setAttribute('position', new THREE.BufferAttribute(at, 3)).setIndex(g.index); o.computeVertexNormals();
  return { g, mesh, at, normals: o.attributes.normal.array, joints: Object.fromEntries(bones.map((b) => [b.name, b.getWorldPosition(new THREE.Vector3())])), names: bones.map((b) => b.name) };
}

/** One species, `near` with every feather, shared by the flock and the collector's binder: never dispose it. `size`: its Foundry size in m
 *  (a gull's span, the others' length without the tail); everything else is in units of it. Beside position, normal and colour (wings
 *  spread): aSit / aSitNormal = the same points sitting; aPart = what it belongs to (0 body; ±1 inner and ±2 outer wing with the shoulder's
 *  x, y and the wrist's x; ±3 leg with the hip's y, z), + on the bird's left. userData.stand = the feet's depth under the body. */
export function birdBody(species, near = false) {
  const key = species + near; if (made.has(key)) return made.get(key);
  const detail = near ? 'full' : 'light', air = posed(species, 'glide', detail), sit = posed(species, 'perch', detail), n = air.at.length / 3;
  const size = SIZES[species], part = new Float32Array(n * 4), unit = (a) => a.map((v) => v / size), joint = air.g.attributes.skinIndex;
  let low = 0;
  for (let i = 0; i < n; i++) {
    low = Math.min(low, sit.at[3 * i + 1]);
    const [name, side] = air.names[joint.getX(i)].split('_'), kind = PARTS[name]; if (!kind) continue;
    const root = air.joints['Wing_' + side], wrist = air.joints['Wrist_' + side], hip = sit.joints['Leg_' + side], s = side === 'L' ? 1 : -1;
    part.set(kind === 3 ? [3 * s, hip.y / size, hip.z / size, 0] : [kind * s, Math.abs(root.x) / size, root.y / size, Math.abs(wrist.x) / size], 4 * i);
  }
  const g = new THREE.BufferGeometry(), set = (k, a, w) => g.setAttribute(k, new THREE.BufferAttribute(a, w));
  set('position', unit(air.at), 3); set('normal', air.normals, 3); g.setAttribute('color', air.g.attributes.color);
  set('aSit', unit(sit.at), 3); set('aSitNormal', sit.normals, 3); set('aPart', part, 4); g.setIndex(air.g.index);
  g.userData.stand = -low / size; g.computeBoundingBox(); g.computeBoundingSphere();
  made.set(key, g); return g;
}
const SIZES = { gull: 1.6, sparrow: 0.24, jackdaw: 0.36, crow: 0.47, magpie: 0.46 }; // (Foundry's own, which it does not export; tools/birdmodel.test.mjs checks them)
