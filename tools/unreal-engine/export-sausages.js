// #2873 (sausages): grill sausages and hot-dog buns for Unreal (src/sausages.js, src/sausagemodels.js, src/cooking.js
// dispense / addTopping / eat, src/config.js SAUSAGE). The packs themselves are already exported as stored things (the sausage
// pack on the fridge's milk shelf, the bun bag in the pantry, export-stored-life.js); this zone adds what comes out of them:
// SAUSAGE.pack sausages waiting hidden at the pack's home, SAUSAGE.buns buns at the bag's home (each with the grilled sausage
// that lies in its split once one is put in), their held poses, and per kettle grill the sausage spots on its grate.
// BP_LundenSausages (build_sausages.py) runs them.
import * as THREE from 'three';
import { seeded } from '../../src/birdflock.js';
import { GRILL, ITEMS, SAUSAGE } from '../../src/config.js';
import { roundCm, webToUnrealRounded } from './coordinates.mjs';
import { handPose } from './export-hand.js';

export const SAUSAGE_ZONE = 'l1007-sausages';

/** ids: { pack, bag } (the stored things' node ids), packPosition / bagPosition: their slots (web metres); fridgeSlots /
 *  pantrySlots: the stores' slot positions, whose boxes tell a pack put down outside its store from one in it. */
export async function exportSausages(ids, fridgeSlots, pantrySlots, formatVersion, copyGeometry, nameMaterial) {
  const previous = Math.random;
  Math.random = seeded(2873);
  try {
    const [{ Life }, { SAUSAGE_BUILDERS }, rules] = await Promise.all([import('../../src/life.js'), import('../../src/sausagemodels.js'),
      import('../../src/cookrules.js')]);
    return models(ids, fridgeSlots, pantrySlots, formatVersion, copyGeometry, nameMaterial, Life, SAUSAGE_BUILDERS, rules);
  } finally {
    Math.random = previous;
  }
}

function models(ids, fridgeSlots, pantrySlots, formatVersion, copyGeometry, nameMaterial, Life, B, { cookRate }) {
  const scene = new THREE.Group(), camera = new THREE.PerspectiveCamera();
  const root = new THREE.Group();
  root.name = SAUSAGE_ZONE;
  root.userData = { id: SAUSAGE_ZONE, zone: SAUSAGE_ZONE, kind: 'zone', formatVersion };
  const at = (v) => webToUnrealRounded(v.toArray());
  const swap = (v) => [v.x, v.z, v.y], view = (v) => [-v.z, v.x, v.y];
  const axes = (q, map) => Object.fromEntries([['x', [1, 0, 0]], ['y', [0, 0, 1]], ['z', [0, 1, 0]]]
    .map(([k, e]) => [k, map(new THREE.Vector3(...e).applyQuaternion(q)).map(roundCm)]));
  const pose = (o) => {
    o.updateWorldMatrix(true, false);
    return { location: at(o.getWorldPosition(new THREE.Vector3())), axes: axes(o.getWorldQuaternion(new THREE.Quaternion()), swap) };
  };
  const heldPose = (h) => {
    const q = new THREE.Quaternion().setFromEuler(h.heldPose.rot);
    return { location: view(h.heldPose.pos).map((n) => roundCm(n * 100)), axes: axes(q, view),
      hand: handPose(h, h.heldPose.pos.clone(), q, h.model.scale) };
  };
  const box = (b) => ({ centre: at(b.getCenter(new THREE.Vector3())),
    halfCm: webToUnrealRounded(b.getSize(new THREE.Vector3()).multiplyScalar(0.5).toArray()).map(Math.abs) });
  let triangles = 0;
  function part(mesh, id) {
    const material = nameMaterial(mesh.material.clone(), id + '-material');
    if (material.opacity >= 1) material.transparent = false; // (#2905: solid parts stay opaque)
    const node = new THREE.Mesh(copyGeometry(mesh.geometry, false), material);
    node.name = id;
    node.userData = { id, zone: SAUSAGE_ZONE, kind: 'interactive', ...(mesh.castShadow ? {} : { castShadow: false }) };
    mesh.updateWorldMatrix(true, false);
    mesh.matrixWorld.decompose(node.position, node.quaternion, node.scale);
    root.add(node);
    triangles += (node.geometry.index?.count ?? node.geometry.getAttribute('position').count) / 3;
    return id;
  }
  function model(object, id, only = null) {
    const parts = [], b = new THREE.Box3();
    object.updateWorldMatrix(true, true);
    object.traverse((mesh) => {
      if (!mesh.isMesh || (only && !only.includes(mesh))) return;
      b.expandByObject(mesh, true);
      parts.push(part(mesh, `${id}-${parts.length + 1}`));
    });
    if (!parts.length) throw Error('Empty sausage model: ' + id);
    return { ...pose(object), parts, pick: box(b) };
  }

  const life = new Life({ scene, camera });
  const held = (type) => heldPose(life.views.get(life.create(type, { at: 'world', pos: [0, 0, 0], yaw: 0 }).id));
  const sausageHeld = held('sausage'), bunHeld = held('hotdogBun');
  // the sausages wait at the pack's home, the buns at the bag's (hidden until taken: src/cooking.js dispense)
  const sausages = [...Array(SAUSAGE.pack)].map((_, i) => {
    const look = B.sausage({ amount: 1 });
    look.object.position.set(...ids.packPosition);
    scene.add(look.object);
    return { id: `kitchen-sausage-${i + 1}`, ...model(look.object, `kitchen-sausage-${i + 1}`), held: sausageHeld };
  });
  const buns = [...Array(SAUSAGE.buns)].map((_, i) => {
    const look = B.hotdogBun({ amount: 1 });
    look.object.position.set(...ids.bagPosition);
    scene.add(look.object);
    const body = look.object.children[0], link = body.children[body.children.length - 1]; // (src/sausagemodels.js hotdogBun: the halves, the slit, the link)
    link.visible = true;
    const id = `kitchen-bun-${i + 1}`, row = { id, ...model(look.object, id, body.children.filter((m) => m !== link)), held: bunHeld };
    row.link = part(link, `${id}-link`);
    return row;
  });
  // per kettle the sausage spots across its grate (src/sausages.js anchors: top.x + dx q, grateTop.y + 0.004, turned a quarter),
  // in the kettle's own frame (Unreal cm), as BP_LundenGrill's root follows it
  const kettle = (K) => {
    const q = K.r / GRILL.kettle.r;
    return SAUSAGE.slots.map((dx) => webToUnrealRounded([dx * q, K.rim - K.grate + 0.004, 0]));
  };
  const storeBox = (slots) => {
    const b = new THREE.Box3();
    for (const p of slots) b.expandByPoint(p);
    b.expandByScalar(0.12);
    return { min: at(b.min), max: at(b.max) };
  };
  const c = (hex) => new THREE.Color(hex).toArray().map((n) => Math.round(n * 1e5) / 1e5); // linear, as three.js lerps them
  const S = SAUSAGE, items = ITEMS;
  return {
    root, triangles, rows: {
      zone: SAUSAGE_ZONE, pack: ids.pack, bag: ids.bag, sausages, buns,
      grills: { courtyard: kettle(GRILL.kettle), patio: kettle(GRILL.big), yaw: 90 },
      fridge: storeBox(fridgeSlots), pantry: storeBox(pantrySlots),
      seconds: S.seconds, burnAt: S.burnAt, rate: cookRate('sausage', 'grill'),
      colours: { raw: c(S.colors.raw), grilled: c(S.colors.grilled), burnt: c(S.colors.burnt) },
      bites: { sausage: items.sausage.bites, bun: items.hotdogBun.bites },
      texts: {
        packEmpty: 'Korvpaketet är tomt', bagEmpty: 'Korvbrödspåsen är tom', // (src/cooking.js dispense: `${name} är tom`)
        cook: items.sausage.cookText, // "Grilla korven först" (eat / addTopping)
        full: 'Det får inte plats fler korvar på ', // + the grill's name (src/sausages.js fullText)
        chicken: 'Kycklingen tar upp grillen', // (src/sausages.js refuse)
        oneSausage: 'Det ligger redan en korv i brödet', // (src/cooking.js addTopping)
      },
      source: 'src/sausages.js, src/sausagemodels.js, src/cooking.js (dispense, addTopping, eat), src/cookrules.js, src/config.js SAUSAGE, ITEMS',
    },
  };
}
