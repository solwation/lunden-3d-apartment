import * as THREE from 'three';
import { inventoryIcon } from '../../src/inventoryhud.js';
import { SIZES } from '../../src/items.js';
import { wateringRandom } from './export-watering.js';

// #2615, #2814: the web's kitchen storage with what it holds at the start of a visit (src/stores.js buildStores and
// Life.restock in src/life.js, as main.js runs them): the pantry, the plates' wall cabinet, the glass cabinet, the utensil
// drawer, the fridge (its shelves and door bins), the freezer and their cold drawers. Not the dishwasher's racks, the
// bins under the sink or the cutting board's place.
export const STORED_STORES = ['pantry', 'plates', 'glasses', 'utensils', 'fridge', 'freezer', 'fridgeDrawer',
  'freezerDrawer1', 'freezerDrawer2', 'freezerDrawer3', 'freezerDrawer4'];
const SOURCE = { pantry: 'src/config.js#LIFE_FOOD.stock', plates: 'src/config.js#LIFE_TOOLS.stock', glasses: 'src/config.js#LIFE_TOOLS.stock',
  utensils: 'src/config.js#LIFE_TOOLS.stock' };
const STOCK = { pantry: 'pantry', plates: 'platesLife', glasses: 'glasses', utensils: 'utensils' };

/** The front (`{ object }`, the pivot exported as an interaction.storage row) that must be open to reach a store. */
function frontOf(world, store) {
  if (STOCK[store]) return world.lids.find((l) => l.stock === STOCK[store]) ?? null;
  const fridges = world.lids.filter((l) => l.kind === 'fridge');
  if (store === 'fridge' || store === 'freezer') {
    const f = fridges.find((l) => !!l.freezer === (store === 'freezer'));
    return f && { object: f.door };
  }
  return fridges.flatMap((f) => f.drawers).find((d) => d.storeId === store) ?? null;
}

/** {things: [{ id, type, store, slot, source, holdable }], stores: [{ id, name, front, slots }]}: one exported thing per
 *  stocked slot (`holdable.model` stands at the slot's world pose, not yet parented; `holdable.store` names the store, its
 *  front, the home slot, the thing's size class and type), and every slot of the stores with its world pose (`anchor`: a
 *  detached copy), size class, accepted type and whether it rides with the front (a drawer, the fridge door's bins). */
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
    const keep = new THREE.Group(), things = [], stores = [];
    for (const store of STORED_STORES) {
      const spec = life.items.store(store);
      if (!spec) throw Error(`Missing life store ${store}`);
      const front = frontOf(world, store);
      if (!front) throw Error(`Missing front for life store ${store}`);
      const slots = spec.slots.map((slot, k) => {
        const anchor = life.anchors.get(store)(k);
        anchor.updateWorldMatrix(true, false);
        let rides = false;
        for (let o = anchor.parent; o; o = o.parent) if (o === front.object) rides = true;
        const accepts = slot.accepts ?? spec.accepts ?? null;
        if (accepts && accepts.length !== 1) throw Error(`Store ${store} slot ${k}: one accepted type expected`);
        return { position: anchor.getWorldPosition(new THREE.Vector3()), quaternion: anchor.getWorldQuaternion(new THREE.Quaternion()),
          size: SIZES[slot.size ?? 'm'], accepts: accepts?.[0] ?? null, rides };
      });
      stores.push({ id: store, name: spec.name, front, slots });
      for (const item of life.restock(store)) {
        const view = life.views.get(item.id);
        view.model.updateWorldMatrix(true, true);
        keep.attach(view.model);
        const slot = item.place.slot;
        things.push({ id: `furn_life_${store}_${slot}`, type: item.type, store, slot,
          source: SOURCE[store] ?? 'src/config.js#LIFE_FOOD.stock',
          holdable: { model: view.model, name: life.items.name(item), heldPose: view.heldPose, rest: view.rest,
            carryIcon: inventoryIcon(view), carryPocketable: !life.items.has(item, 'fixed') && !item.lock, // holdable.js lifePocketable, in the hand
            store: { id: store, name: spec.name, shutText: spec.shutText, front, slot, size: life.items.size(item), type: item.type } } });
      }
    }
    const added = [];
    world.object.traverse((o) => { if (!before.has(o)) added.push(o); });
    for (const o of added) o.removeFromParent();
    return { things, stores };
  } finally {
    Math.random = sceneRandom;
  }
}
