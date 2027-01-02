// The shark of Höje å (#3557): Realism Foundry 3D's fish, fin, trophy, beached body and skeleton (realism-foundry-3d/shark.js, updated only
// with Foundry's sync.js). Here they are only turned to the game's frame (nose towards +z, y up), joined to one mesh each and kept.
import * as THREE from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { SHARK as S } from './config.js';
import { shark } from './realism-foundry-3d/shark.js';

const cache = new Map();
/** One of Foundry's forms as one geometry in metres; shared, never dispose it. `onAxis`: y = 0 is the body's own axis, not its lowest point. */
function baked(options, onAxis = false) {
  const key = JSON.stringify(options) + onAxis; let g = cache.get(key);
  if (g) return g;
  const { root } = shark(options);
  if (onAxis) root.position.y = 0;
  root.updateMatrixWorld(true);
  const turn = new THREE.Matrix4().makeRotationY(-Math.PI / 2), M = new THREE.Matrix4(), parts = []; // (Foundry's nose is at +x)
  root.traverse((o) => { if (o.isMesh) { o.geometry.morphAttributes = {}; o.geometry.morphTargetsRelative = false; parts.push(o.geometry.applyMatrix4(M.multiplyMatrices(turn, o.matrixWorld))); } });
  g = parts.length > 1 ? mergeGeometries(parts) : parts[0];
  g.computeBoundingBox(); g.computeBoundingSphere(); cache.set(key, g);
  return g;
}

/** The dorsal fin, `h` m high, its base at y = 0 and its leading edge towards +z. `cut`: the one cut off, red underneath; `far`: the lighter one. */
export function finGeometry(h = S.fin, cut = false, far = false) {
  const g = baked({ form: cut ? 'trophy' : 'fin', detail: far ? 'light' : 'full' }).clone(), k = h / g.boundingBox.max.y;
  g.scale(k, k, k); g.computeBoundingBox(); g.computeBoundingSphere();
  return g;
}
/** The whole fish, straight, round its own axis (y = 0), with its dorsal fin. */
export const swimmerGeometry = (far = false) => baked({ detail: far ? 'light' : 'full' }, true);
/** Its dark shape on the water: the light fish with its highest triangles first, so a see-through material that writes depth covers each spot once. */
export function shapeGeometry() {
  const g = swimmerGeometry(true).clone(), p = g.attributes.position, i = g.index.array, rows = [];
  for (let k = 0; k < i.length; k += 3) rows.push([p.getY(i[k]) + p.getY(i[k + 1]) + p.getY(i[k + 2]), i[k], i[k + 1], i[k + 2]]);
  rows.sort((a, b) => b[0] - a[0]);
  g.setIndex(rows.flatMap((r) => r.slice(1)));
  return g;
}
/** The caught one on the ground, on its side with its back towards -x, and the cut where the fin in your hand was. */
export const carcassGeometry = () => baked({ form: 'ashore', dorsal: 'cut' });
/** What is left of it after an hour, lying on the ground. */
export const skeletonGeometry = () => baked({ form: 'skeleton' });

/** Foundry's wet skin; the fins are thin sheets. */
export const sharkSkin = (more = {}) => new THREE.MeshStandardMaterial({ roughness: 0.22, metalness: 0.04, vertexColors: true, side: THREE.DoubleSide, ...more });
export const sharkBone = () => sharkSkin({ roughness: 0.87, metalness: 0 });
