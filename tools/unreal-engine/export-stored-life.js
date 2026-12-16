import * as THREE from 'three';
import { inventoryIcon } from '../../src/inventoryhud.js';
import { SIZES } from '../../src/items.js';
import { wateringRandom } from './export-watering.js';
import { laundryClothes } from '../../src/laundrymodels.js';

// #2615, #2814: the web's kitchen storage with what it holds at the start of a visit (src/stores.js buildStores and
// Life.restock in src/life.js, as main.js runs them): the pantry, the plates' wall cabinet, the glass cabinet, the utensil
// drawer, the fridge (its shelves and door bins), the freezer and their cold drawers. The cutting board starts on
// the worktop against the splashback (#2812); it has no front to open.
export const STORED_STORES = ['pantry', 'plates', 'glasses', 'utensils', 'fridge', 'freezer', 'fridgeDrawer',
  'freezerDrawer1', 'freezerDrawer2', 'freezerDrawer3', 'freezerDrawer4', 'boardRack'];
const SOURCE = { pantry: 'src/config.js#LIFE_FOOD.stock', plates: 'src/config.js#LIFE_TOOLS.stock', glasses: 'src/config.js#LIFE_TOOLS.stock',
  utensils: 'src/config.js#LIFE_TOOLS.stock', boardRack: 'src/config.js#LIFE_TOOLS.stock; src/stores.js#boardRack' };
const STOCK = { pantry: 'pantry', plates: 'platesLife', glasses: 'glasses', utensils: 'utensils' };
// #2891: the laundry (src/laundry.js): the basket with its three dirty garments, the washer's and the dryer's drums (their
// front is the machine's door) and the reserved shelf in each lived-in wardrobe. The basket and the shelves have no front
// in the export (the web's basket has none; a shelf is reachable once its sliding door is pushed aside), so their rows
// carry `front: null`. Every laundry slot takes garments only (the web's `accepts: ['laundry']`).
export const LAUNDRY_GARMENT = 'laundryClothes';
const LAUNDRY_SOURCE = 'src/laundry.js#Laundry; src/config.js#LAUNDRY';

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
 *  stocked slot (`holdable.model` stands at the slot's world pose). For stores with a front, also export each slot's
 *  world pose, accepted type and whether it rides with the front, and bind the holdable to that store. */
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
      if (!front && store !== 'boardRack') throw Error(`Missing front for life store ${store}`);
      if (front) {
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
      }
      for (const item of life.restock(store)) {
        const view = life.views.get(item.id);
        view.model.updateWorldMatrix(true, true);
        keep.attach(view.model);
        const slot = item.place.slot;
        things.push({ id: `furn_life_${store}_${slot}`, type: item.type, store, slot,
          source: SOURCE[store] ?? 'src/config.js#LIFE_FOOD.stock',
          holdable: { model: view.model, name: life.items.name(item), heldPose: view.heldPose, rest: view.rest,
            carryIcon: inventoryIcon(view), carryPocketable: !life.items.has(item, 'fixed') && !item.lock, // holdable.js lifePocketable, in the hand
            ...(front && { store: { id: store, name: spec.name, shutText: spec.shutText, front,
              slot, size: life.items.size(item), type: item.type } }) } });
      }
    }
    const laundry = await exportLaundry(world, life, keep, things, stores);
    exportDishwasher(world, life, stores); // #2892 (after the laundry, so the earlier stores keep their slot order)
    const hall = await exportHallCare(world, life, keep, things, stores); // #2899 (last: the earlier stores keep their slot order)
    const added = [];
    world.object.traverse((o) => { if (!before.has(o)) added.push(o); });
    for (const o of added) o.removeFromParent();
    return { things, stores, laundry, hall };
  } finally {
    Math.random = sceneRandom;
  }
}

/** #2891: builds the web's Laundry on the export's Life after the kitchen (so the kitchen's seeded ids stay as they were),
 *  undoes what it hangs on the world (the basket's floor segments, the loose list, the doors' update) and adds its stores,
 *  the three garments (each with its folded shape as a third part: `<id>__1` the crumpled body, `__2` the dirt spot,
 *  `__3` the folded stack) and the basket model. Returns { basket, machines, wardrobes, garments } for export-laundry.js. */
async function exportLaundry(world, life, keep, things, stores) {
  const { Laundry } = await import('../../src/laundry.js');
  const lists = world.levels.flatMap((l) => [l.segments, l.fixedSegments]).filter(Boolean).map((list) => [list, list.length]);
  const loose = world.looseItems?.length, doors = world.lids.filter((l) => l.laundry), updates = doors.map((d) => d.update);
  const laundry = new Laundry(life, world);
  for (const [list, n] of lists) list.length = n;
  if (world.looseItems) world.looseItems.length = loose;
  doors.forEach((d, i) => { d.update = updates[i]; });
  const fronts = new Map(laundry.machines.map((m) => [m.store.id, m.door]));
  const ids = ['laundryBasket', ...laundry.machines.map((m) => m.store.id), ...laundry.wardrobes.map((w) => w.store.id)];
  for (const id of ids) {
    const spec = life.items.store(id), front = fronts.get(id) ?? null;
    stores.push({ id, name: spec.name, front, slots: spec.slots.map((slot, k) => {
      const anchor = life.anchors.get(id)(k);
      anchor.updateWorldMatrix(true, false);
      return { position: anchor.getWorldPosition(new THREE.Vector3()), quaternion: anchor.getWorldQuaternion(new THREE.Quaternion()),
        size: SIZES[slot.size ?? 'm'], accepts: LAUNDRY_GARMENT, rides: false }; // (the drums' anchors hang in the machine, not the door)
    }) });
  }
  const basket = life.items.store('laundryBasket'), garments = [];
  for (const item of life.restock('laundryBasket')) {
    const view = life.views.get(item.id), slot = item.place.slot, id = `furn_life_laundryBasket_${slot}`;
    const folded = laundryClothes();
    folded.show({ ...item, machine: { ...item.machine, folded: true } });
    const stack = folded.object.children[0];
    view.model.add(stack); // (the third part: hidden in Unreal until the garment is folded)
    view.model.updateWorldMatrix(true, true);
    keep.attach(view.model);
    garments.push(id);
    things.push({ id, type: item.type, store: 'laundryBasket', slot, source: LAUNDRY_SOURCE,
      holdable: { model: view.model, name: life.items.name(item), heldPose: view.heldPose, rest: view.rest,
        carryIcon: inventoryIcon(view), carryPocketable: !life.items.has(item, 'fixed') && !item.lock,
        store: { id: 'laundryBasket', name: basket.name, shutText: basket.shutText, front: null, slot, size: life.items.size(item), type: item.type } } });
  }
  if (garments.length !== 3) throw Error(`Expected the laundry basket's three garments, got ${garments.length}`);
  laundry.basketModel.updateWorldMatrix(true, true);
  keep.attach(laundry.basketModel);
  return { basket: laundry.basketModel, machines: laundry.machines, wardrobes: laundry.wardrobes.map((w) => w.store.id), garments, source: LAUNDRY_SOURCE };
}

/** #2892: the dishwasher's racks as stores (src/stores.js: dwLower the plates on edge, dwUpper the glasses upside down, dwTray
 *  the cutlery on the tray riding on the upper rack). Each store's front is its rack (an Openable drawer, a storage row of
 *  export-interaction-motion.js dishwasherTargets) and every slot rides with it. The lower and the upper rack take one type
 *  each (plate, glass); the tray's slots take any small thing here (`accepts` null) because the web's 'tool' is a tag
 *  shared by three types: BP_LundenDishwasher refuses anything but the cutlery there. They start empty. */
export const DISHWASHER_STORES = { dwLower: 'plate', dwUpper: 'glass', dwTray: null };
function exportDishwasher(world, life, stores) {
  const door = world.lids.find((l) => l.name === 'diskmaskinen' && l.racks);
  if (!door) throw Error('Missing the L1007 dishwasher and its racks');
  const [lower, upper] = door.racks;
  for (const [id, accepts] of Object.entries(DISHWASHER_STORES)) {
    const spec = life.items.store(id), rack = id === 'dwLower' ? lower : upper;
    if (!spec) throw Error(`Missing life store ${id}`);
    stores.push({ id, name: spec.name, front: rack, slots: spec.slots.map((slot, k) => {
      const anchor = life.anchors.get(id)(k);
      anchor.updateWorldMatrix(true, false);
      let rides = false;
      for (let o = anchor.parent; o; o = o.parent) if (o === rack.object) rides = true;
      if (!rides) throw Error(`${id} slot ${k} does not ride with its rack`);
      return { position: anchor.getWorldPosition(new THREE.Vector3()), quaternion: anchor.getWorldQuaternion(new THREE.Quaternion()),
        size: SIZES[slot.size ?? 'm'], accepts, rides };
    }) });
  }
}

/** #2899: the web's HallCare (src/hallcare.js) on the export's Life: the shell jacket and the sneakers on the hall floor
 *  (`hallFloorjacket`, `hallFloorshoes`, their home slots), the hat shelf's hook, the shoe rack and the hall wardrobe's rod
 *  as stores that each take one type. The floor stock is armed here so the two things exist; Unreal hides them until the
 *  task "Städa i hallen" is known (the web's `tasksShown`). Returns { jacket, shoes, body, tidy, hang } for the rows. */
export const HALL_STORES = ['hallFloorjacket', 'hallFloorshoes', 'hallCoatRack', 'hallShoeRack', 'hallWardrobeHook'];
const HALL_SOURCE = 'src/hallcare.js#HallCare; src/config.js#HALL_CARE';
async function exportHallCare(world, life, keep, things, stores) {
  const [{ HallCare }, { HALL_CARE }] = await Promise.all([import('../../src/hallcare.js'), import('../../src/config.js')]);
  const loose = world.looseItems?.length, updates = (world.hallWardrobes ?? []).map((w) => w.doors.map((d) => d.update));
  const hall = new HallCare(life, world);
  if (world.looseItems) world.looseItems.length = loose;
  (world.hallWardrobes ?? []).forEach((w, i) => w.doors.forEach((d, k) => { d.update = updates[i][k]; }));
  for (const id of HALL_STORES) {
    const spec = life.items.store(id);
    if (!spec) throw Error(`Missing hall store ${id}`);
    stores.push({ id, name: spec.name, front: null, slots: spec.slots.map((slot, k) => {
      const anchor = life.anchors.get(id)(k);
      anchor.updateWorldMatrix(true, false);
      return { position: anchor.getWorldPosition(new THREE.Vector3()), quaternion: anchor.getWorldQuaternion(new THREE.Quaternion()),
        size: SIZES[slot.size ?? 'm'], accepts: slot.accepts[0], rides: false };
    }) });
  }
  hall.armed = true; // (the web's tasksShown with 'tidyHall': the floor stock is laid out once)
  const out = { tidy: HALL_CARE.tidy, hang: ['hallCoatRack', 'hallWardrobeHook'], source: HALL_SOURCE };
  for (const store of ['hallFloorjacket', 'hallFloorshoes']) {
    const [item] = life.restock(store);
    if (!item) throw Error(`Expected a thing on ${store}`);
    const view = life.views.get(item.id), spec = life.items.store(store), id = `furn_life_${store}_0`;
    view.model.updateWorldMatrix(true, true);
    keep.attach(view.model);
    if (item.type === 'hallJacket') { out.jacket = id; out.body = view.model.children[0]; } else out.shoes = id;
    things.push({ id, type: item.type, store, slot: 0, source: HALL_SOURCE,
      holdable: { model: view.model, name: life.items.name(item), heldPose: view.heldPose, rest: view.rest,
        carryIcon: inventoryIcon(view), carryPocketable: !life.items.has(item, 'fixed') && !item.lock,
        store: { id: store, name: spec.name, shutText: spec.shutText, front: null, slot: 0, size: life.items.size(item), type: item.type } } });
  }
  if (!out.jacket || !out.shoes || !out.body) throw Error('Expected the hall jacket and shoes');
  return out;
}
