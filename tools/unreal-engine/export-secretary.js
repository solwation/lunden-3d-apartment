import * as THREE from 'three';
import { SECRET } from '../../src/config.js';
import { SIZES } from '../../src/items.js';

// #3285: the secretary "Bang" (src/furniture.js `secretary`, #118): its sloping flap (`sekretären`) and its drawers are the
// web's own E targets of kind 'appliance' (not Openables, so storageTargets leaves them out). The flap folds down on its
// bottom edge (dt * 1.6, smoothstep from -slope to a level desk; sfx.cupboard); a drawer slides out along the piece's +z
// (dt * 3, smoothstep, `out` m; sfx.slide 0.22 s, Unreal's drawer sound). The trinkets in the drawers (#182, src/things.js
// Trinket) ride with them and are taken with E: each is a carry thing kept in a store of its drawer, one riding slot that
// takes only that trinket, so it slides out and in with the drawer and goes back only into its own place in the open drawer.
// #2837: the little drawer behind the shelf likewise, its finds (src/secret.js) each in a slot of its own; which one shows
// and the draw on each opening are secretary_hand.py's (interaction.secretary.drawer).
// #3352: the owl and the cactus on its top are Trinkets too (no drawer: taken from the top, put back on it), and the open flap
// stops the player (the web's `segments`: storage row `blocks`) and is a put-down top while it rests open (carry.surfaces `front`).

/** The secretary's flap and its drawers that hold trinkets, as storage targets (export-interaction-motion.js rows). */
export function secretaryTargets(world) {
  const flap = world.furnitureTargets.find((t) => t.kind === 'appliance' && t.name === 'sekretären' && typeof t.segments === 'function');
  if (!flap) return [];
  if (flap.t !== 0 || flap.isOpen) throw Error('The secretary flap is expected shut in the export');
  const pivot = flap.object, shut = pivot.rotation.x; // -slope: closed it leans back with the sides
  const rows = [{ object: pivot, name: flap.name, mode: 'hinge', isOpen: false, speed: 1.6, blocks: true, // furniture.js flap.update: dt * 1.6
    pose(t) { pivot.rotation.x = shut + t * t * (3 - 2 * t) * (Math.PI / 2 - shut); } }];
  for (const drawer of secretaryDrawers(world)) {
    if (drawer.t !== 0 || drawer.isOpen) throw Error('A secretary drawer is expected shut in the export');
    rows.push({ object: drawer.object, name: drawer.name, mode: 'drawer', isOpen: false, speed: 3, out: new THREE.Vector3(0, 0, 1),
      pose(t) { const keep = drawer.t; drawer.t = t; drawer.update(0); drawer.t = keep; } }); // (update(0) only poses at t)
  }
  return rows;
}

/** The drawers whose trinkets are taken (world.things with a drawer), in the web's build order (#2837: the finds' last). */
function secretaryDrawers(world) {
  return [...new Set(drawerThings(world).map((t) => t.drawer))];
}

const drawerThings = (world) => {
  const all = (world.things ?? []).filter((t) => t.kind === 'trinket' && t.drawer);
  return [...all.filter((t) => !t.secret), ...all.filter((t) => t.secret)];
};

/** #3352: the trinkets standing on the secretary's top (furniture.js `trinket('owl' | 'cactus', g, …, null, 'sekretären')`). */
const TOP_IDS = { ugglan: 'furn_secretary_owl', kaktusen: 'furn_secretary_cactus' };
const topThings = (world) => (world.things ?? []).filter((t) => t.kind === 'trinket' && !t.drawer && t.back === 'sekretären');

/** #3352: Map(world.things entry -> carry id) of the secretary's trinkets: a drawer's `furn_secretary_trinket_<drawer>_<slot>`
 *  (drawers and slots in the web's build order), a find's `furn_secretary_find_<slot>` (#2837), the owl's and the cactus's own.
 *  shared-things-contract.mjs gives each its room id `t<index in world.things>` from the same map. */
export function secretaryThingIds(world) {
  const ids = new Map(), list = drawerThings(world);
  secretaryDrawers(world).forEach((drawer, d) => list.filter((t) => t.drawer === drawer)
    .forEach((t, slot) => ids.set(t, t.secret ? `furn_secretary_find_${slot}` : `furn_secretary_trinket_${d}_${slot}`)));
  for (const t of topThings(world)) {
    if (!TOP_IDS[t.name]) throw Error('An unknown trinket on the secretary: ' + t.name);
    ids.set(t, TOP_IDS[t.name]);
  }
  return ids;
}

/** {stores, things}: one store per drawer (front: the drawer's target), one riding slot per trinket at its home pose (world,
 *  the drawer shut), and the trinkets as the web's own Trinkets (things: [{ object, id, type, name, source, holdable }]). */
export async function exportSecretaryThings(world, camera) {
  const list = drawerThings(world), tops = topThings(world), ids = secretaryThingIds(world);
  if (!list.length) return { stores: [], things: [], drawer: null };
  const { buildThings } = await import('../../src/things.js');
  const trinkets = buildThings(new THREE.Group(), camera, [...list, ...tops]);
  const stores = [], things = [], types = new Set();
  for (const drawer of secretaryDrawers(world)) {
    const id = `secretaryDrawer${stores.length}`, store = { id, name: drawer.name, front: drawer, slots: [] };
    stores.push(store);
    for (const [i, thing] of trinkets.entries()) {
      if (i >= list.length || list[i].drawer !== drawer) continue; // (#3352: the top's trinkets after the list)
      const m = thing.model;
      m.updateWorldMatrix(true, true);
      const type = `trinket:${thing.name}`; // (the slot takes this one only)
      if (types.has(type)) throw Error('Two secretary trinkets share a name: ' + thing.name);
      types.add(type);
      const slot = store.slots.length;
      store.slots.push({ position: m.getWorldPosition(new THREE.Vector3()), quaternion: m.getWorldQuaternion(new THREE.Quaternion()),
        size: SIZES.xs, accepts: type, rides: true });
      thing.store = { id, name: drawer.name, shutText: 'Öppna lådan först', front: drawer, slot, size: SIZES.xs, type,
        needsOpen: true }; // (taken only from an open drawer: hand_stores.py ItemNeedsOpen)
      const secret = list[i].secret;
      things.push({ object: m, id: ids.get(list[i]),
        type: 'trinket', name: thing.name, secret, holdable: thing,
        source: secret ? 'src/furniture.js#secretary, #SECRETS; src/things.js#Trinket; src/config.js#SECRET' : 'src/furniture.js#secretary, #TRINKETS; src/things.js#Trinket' });
    }
  }
  // #3352: the owl and the cactus on the top, after every drawer's (their carry rows last): no store, home on the top
  tops.forEach((t, k) => {
    const thing = trinkets[list.length + k];
    thing.model.updateWorldMatrix(true, true);
    things.push({ object: thing.model, id: ids.get(t), type: 'trinket', name: thing.name, holdable: thing,
      source: 'src/furniture.js#secretary (on top); src/things.js#Trinket' });
  });
  // #2837: src/secret.js's rules for secretary_hand.py: every find (SECRET.items' order), its weight and rarity, the first one
  // shown (SecretDrawer: the star), SECRET.keep
  const finds = things.filter((t) => t.secret).map((t) => {
    const spec = SECRET.items.find((s) => s.key === t.secret);
    if (!spec) throw Error('No SECRET item for ' + t.secret);
    return { id: t.id, key: spec.key, name: spec.name, weight: spec.weight, ...(spec.rare && { rare: true }) };
  });
  const first = finds.findIndex((f) => f.key === 'star');
  const drawer = finds.length ? { finds, first: Math.max(0, first), keep: SECRET.keep, source: 'src/secret.js SecretDrawer; src/config.js SECRET' } : null;
  return { stores, things, drawer };
}
