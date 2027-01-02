// The toys on the board in Sovrum 2 (#3567): Realism Foundry 3D's blasters, their darts, bandolier and goggles and the light sabre's hilt
// (realism-foundry-3d/toys.js, updated only with Foundry's sync.js), in this home's colours and frame: the barrel along local −z, the
// pistol grip at TOYS.nerf.grip, the hilt along +y from 0. The sabre's blade, and what the toys do, stay in saber.js and toys.js.
import * as THREE from 'three';
import { blaster, blasterGear, lightSabre } from './realism-foundry-3d/toys.js';
import { TOYS } from './config.js';

const N = TOYS.nerf, hex = (n) => '#' + n.toString(16).padStart(6, '0');
const detailOf = (light) => (light ? 'light' : 'full');
const shaded = (root) => { root.traverse((o) => { if (o.isMesh) o.castShadow = o.receiveShadow = true; }); return root; };

/** Blaster number `i` of TOYS.nerf. `merged`: one mesh (one draw call), which cannot move its trigger, slide or drum; else `model.userData.move`
 *  does: { trigger, slide 0 … 1, turn° }. `model.userData.muzzle` is the barrel's mouth and `outline` its side seen with the barrel ahead: [[ahead, up], …]. */
export function blasterModel(i, { light = false, merged = false } = {}) {
  const made = blaster({ style: N.models[i], body: hex(N.colors[i]), panel: hex(N.accents[i]), detail: detailOf(light), meshes: merged ? 'merged' : 'parts' });
  const [, y] = made.places.grip, model = new THREE.Group(), at = (z, h) => [z - N.grip[2], h - y + N.grip[1]];
  made.root.rotation.y = Math.PI; made.root.position.set(0, N.grip[1] - y, N.grip[2]); // Foundry's muzzle is along +z
  model.add(shaded(made.root));
  const [ahead, up] = at(made.places.muzzle[2], made.places.muzzle[1]);
  Object.assign(model.userData, { move: merged ? null : made.set, muzzle: new THREE.Vector3(0, up, -ahead), outline: made.outline.map((l) => l.map(([z, h]) => at(z, h))) });
  return model;
}

/** What hangs beside them: 'bandolier' (with its darts, along x, its hook at y 0) or 'goggles' (round their own middle). Both face +z. */
export function gearModel(item, { light = false } = {}) {
  const { mark, peg, ...G } = N.gear[item], { root, places } = blasterGear({ item, detail: detailOf(light), ...G }), g = new THREE.Group(), box = new THREE.Box3().setFromObject(root);
  root.position.set(0, item === 'bandolier' ? -places.hook[1] : -(box.min.y + box.max.y) / 2, -box.min.z);
  g.add(shaded(root)); return g;
}

let dart = null;
/** A foam dart, its tip along +z (as Object3D.lookAt turns it). They all share one shape and material. */
export function dartModel() {
  dart ??= blasterGear({ item: 'dart', detail: 'light' }).root.children.find((o) => o.isMesh);
  const m = new THREE.Mesh(dart.geometry, dart.material), g = new THREE.Group(); m.position.copy(dart.position); m.castShadow = true; g.add(m);
  return g;
}

/** The light sabre's hilt, its foot at y 0 and its switch toward +z. */
export function hiltModel({ light = false } = {}) {
  const { root, nodes } = lightSabre({ detail: detailOf(light), blade: 0 });
  nodes.Blade.removeFromParent(); // (ours, which ignites, hums and takes its colour when it is taken: saber.js)
  return shaded(root);
}
