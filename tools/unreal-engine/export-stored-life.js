import * as THREE from 'three';
import { inventoryIcon } from '../../src/inventoryhud.js';
import { wateringRandom } from './export-watering.js';

// #2615: the web's kitchen storage with what it holds at the start of a visit (src/stores.js buildStores and Life.restock
// in src/life.js, as main.js runs them). Only the stores whose front Unreal already opens as a hinged cabinet (#2332)
// and whose slots stand still in the carcass: the pantry, the plates' wall cabinet and the glass cabinet. The fridge and
// the freezer are not openable in Unreal yet, and the utensil drawer's slots ride with the drawer.
export const STORED_STORES = ['pantry', 'plates', 'glasses'];
const SOURCE = { pantry: 'src/config.js#LIFE_FOOD.stock', plates: 'src/config.js#LIFE_TOOLS.stock', glasses: 'src/config.js#LIFE_TOOLS.stock' };

/** [{ id, type, store, slot, source, holdable }]: one exported thing per stocked slot; `holdable.model` stands at the
 *  slot's world pose (not yet parented), `holdable.store` names the store and its front for the measurements. */
export async function exportStoredLife(world) {
  const sceneRandom = Math.random;
  Math.random = wateringRandom(2615);
  try {
    const [{ Life }, { buildStores }] = await Promise.all([import('../../src/life.js'), import('../../src/stores.js')]);
    const before = new Set();
    world.object.traverse((o) => before.add(o));
    const scene = new THREE.Group(), camera = new THREE.PerspectiveCamera();
    const life = new Life({ scene, camera });
    buildStores(life, world);
    const keep = new THREE.Group(), out = [];
    for (const store of STORED_STORES) {
      const spec = life.items.store(store);
      if (!spec) throw Error(`Missing life store ${store}`);
      const front = world.lids.find((l) => l.stock === { pantry: 'pantry', plates: 'platesLife', glasses: 'glasses' }[store]);
      for (const item of life.restock(store)) {
        const view = life.views.get(item.id);
        view.model.updateWorldMatrix(true, true);
        keep.attach(view.model);
        const slot = item.place.slot;
        out.push({ id: `furn_life_${store}_${slot}`, type: item.type, store, slot, source: SOURCE[store],
          holdable: { model: view.model, name: life.items.name(item), heldPose: view.heldPose, rest: view.rest,
            carryIcon: inventoryIcon(view), carryPocketable: !life.items.has(item, 'fixed') && !item.lock, // holdable.js lifePocketable, in the hand
            store: { id: store, name: spec.name, shutText: spec.shutText, front } } });
      }
    }
    const added = [];
    world.object.traverse((o) => { if (!before.has(o)) added.push(o); });
    for (const o of added) o.removeFromParent();
    return out;
  } finally {
    Math.random = sceneRandom;
  }
}
