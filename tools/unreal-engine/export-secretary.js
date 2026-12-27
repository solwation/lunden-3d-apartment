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

/** The secretary's flap and its drawers that hold trinkets, as storage targets (export-interaction-motion.js rows). */
export function secretaryTargets(world) {
  const flap = world.furnitureTargets.find((t) => t.kind === 'appliance' && t.name === 'sekretären' && typeof t.segments === 'function');
  if (!flap) return [];
  if (flap.t !== 0 || flap.isOpen) throw Error('The secretary flap is expected shut in the export');
  const pivot = flap.object, shut = pivot.rotation.x; // -slope: closed it leans back with the sides
  const rows = [{ object: pivot, name: flap.name, mode: 'hinge', isOpen: false, speed: 1.6, // furniture.js flap.update: dt * 1.6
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

/** {stores, things}: one store per drawer (front: the drawer's target), one riding slot per trinket at its home pose (world,
 *  the drawer shut), and the trinkets as the web's own Trinkets (things: [{ object, id, type, name, source, holdable }]). */
export async function exportSecretaryThings(world, camera) {
  const list = drawerThings(world);
  if (!list.length) return { stores: [], things: [], drawer: null };
  const { buildThings } = await import('../../src/things.js');
  const trinkets = buildThings(new THREE.Group(), camera, list);
  const stores = [], things = [], types = new Set();
  for (const drawer of secretaryDrawers(world)) {
    const id = `secretaryDrawer${stores.length}`, store = { id, name: drawer.name, front: drawer, slots: [] };
    stores.push(store);
    for (const [i, thing] of trinkets.entries()) {
      if (list[i].drawer !== drawer) continue;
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
      things.push({ object: m, id: secret ? `furn_secretary_find_${slot}` : `furn_secretary_trinket_${stores.length - 1}_${slot}`,
        type: 'trinket', name: thing.name, secret, holdable: thing,
        source: secret ? 'src/furniture.js#secretary, #SECRETS; src/things.js#Trinket; src/config.js#SECRET' : 'src/furniture.js#secretary, #TRINKETS; src/things.js#Trinket' });
    }
  }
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
