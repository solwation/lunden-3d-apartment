import * as THREE from 'three';
import { GHOST_CAT as C } from './config.js';
import { BREEDS, createHeldCatVisual } from './cat.js';

/** Compact appearance only: no names, position, gameplay or cat ownership crosses the wire. */
export function heldCatState(holder, cat) {
  if (!holder.held || !cat.held || !cat.visible) return null;
  const b = BREEDS.indexOf(cat.breed), v = cat.breed.coats.indexOf(cat.variant);
  return b < 0 || v < 0 ? null : [b, v, cat.kitten === true];
}

const cache = new Map(); // key → { object, size, users }, `object` null until the body is made (#3552)
const left = new THREE.Vector3(), right = new THREE.Vector3();
const discard = (object) => object?.traverse((o) => { o.geometry?.dispose(); for (const v of Object.values(o.material ?? {})) if (v?.isTexture) v.dispose(); o.material?.dispose(); });
function entryOf(key, [b, v, kitten]) {
  const entry = { object: null, users: 0, size: 1 };
  entry.ready = createHeldCatVisual(BREEDS[b], BREEDS[b].coats[v], kitten).then((object) => {
    if (cache.get(key) !== entry) { discard(object); return; } // nobody holds that cat any more
    object.name = 'ghost-held-cat'; Object.assign(entry, { object, size: object.catSize });
  });
  return entry;
}

export class GhostCat {
  set(state, parent) {
    const [b, v, k] = Array.isArray(state) ? state : [];
    const valid = Number.isInteger(b) && BREEDS[b] && Number.isInteger(v) && BREEDS[b].coats[v] && typeof k === 'boolean';
    const key = valid ? `${b}:${v}:${k && !BREEDS[b].superRare}` : '';
    if (this.key === key) return;
    this.dispose(); this.key = key;
    if (!key) return;
    if (!cache.has(key)) cache.set(key, entryOf(key, [b, v, k && !BREEDS[b].superRare]));
    const entry = this.entry = cache.get(key); entry.users++;
    const show = () => {
      if (this.entry !== entry || !entry.object) return;
      this.object = entry.object.clone();
      this.object.traverse(o => { o.raycast = () => {}; });
      parent.add(this.object);
    };
    if (entry.object) show(); else this.ready = entry.ready.then(show);
  }

  hands() {
    // Guessed cradle: palms beneath the cat's sides in the avatar's unscaled figure frame.
    const width = C.gripWidth * (this.entry?.size ?? 1);
    return { L: { at: [width, C.gripY, C.gripZ], pole: C.elbow }, R: { at: [-width, C.gripY, C.gripZ], pole: [-C.elbow[0], ...C.elbow.slice(1)] } };
  }

  update(avatar, parent) {
    if (!this.object) return;
    avatar.object.updateMatrixWorld(true);
    avatar.hand('L', left); avatar.hand('R', right);
    parent.worldToLocal(left.add(right).multiplyScalar(.5));
    this.object.position.copy(left);
    // The cat looks back at its carrier; its natural size is independent of avatar height.
    this.object.quaternion.copy(avatar.object.quaternion);
    this.object.rotateY(Math.PI);
  }

  dispose() {
    this.object?.removeFromParent(); this.object = null;
    if (this.entry && --this.entry.users === 0) {
      discard(this.entry.object);
      cache.delete(this.key);
    }
    this.entry = null; this.key = '';
  }
}
