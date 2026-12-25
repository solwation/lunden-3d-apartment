// #2933: Billys pan pizzas and Gorby's pirogs out of the freezer for Unreal (src/frozenmealmodels.js, src/cooking.js dispense /
// eat, src/life.js open (unwrap), src/microwave.js heatOne, src/config.js FROZEN_MEALS / MICROWAVE / ITEMS). The two boxes are
// already exported as stored things in the top freezer drawer (export-stored-life.js); this zone adds what comes out of them:
// FROZEN_MEALS.billys.count pizzas waiting hidden at the Billys box's home and FROZEN_MEALS.gorbys.count pirogs at the Gorby's
// box's, and ICECREAM_CONES.count cones (#2341, src/icecreammodels.js) at the ice cream box's, each with its baked body (tinted frosty in Unreal while not heated) and its clear film, their held poses, the
// freezer's box (a box put down outside it gives a piece), the plates and the web's texts. BP_LundenFrozenMeals
// (build_frozen_meals.py) runs them.
import * as THREE from 'three';
import { seeded } from '../../src/birdflock.js';
import { FROZEN_MEALS, ICECREAM_CONES, ITEMS, MICROWAVE } from '../../src/config.js';
import { roundCm, webToUnrealRounded } from './coordinates.mjs';
import { handPose } from './export-hand.js';

export const FROZEN_MEALS_ZONE = 'l1007-frozen-meals';
const KINDS = [['billys', 'billysBox', 'billys'], ['gorbys', 'gorbysBox', 'pirog']]; // FROZEN_MEALS key, box type, piece type
// the cones: one box, three flavours. The web asks which one; Unreal hands them out in turn (the order below, deviation).
const CONE_TYPES = ['iceCreamConeVanilla', 'iceCreamConeStrawberry', 'iceCreamConeChocolate'];

/** boxes: { billysBox: { id, position }, gorbysBox, iceCreamBox } (the stored boxes' node ids and slots, web metres);
 *  freezerSlots: the freezer's and its drawers' slot positions; plates: the stored plates' ids. */
export async function exportFrozenMeals(boxes, freezerSlots, plates, formatVersion, copyGeometry, nameMaterial) {
  const previous = Math.random;
  Math.random = seeded(2933);
  try {
    const [{ Life }, { FROZEN_MEAL_BUILDERS }, { ICECREAM_BUILDERS }] = await Promise.all([import('../../src/life.js'),
      import('../../src/frozenmealmodels.js'), import('../../src/icecreammodels.js')]);
    return models(boxes, freezerSlots, plates, formatVersion, copyGeometry, nameMaterial, Life, { ...FROZEN_MEAL_BUILDERS, ...ICECREAM_BUILDERS });
  } finally {
    Math.random = previous;
  }
}

function models(boxes, freezerSlots, plates, formatVersion, copyGeometry, nameMaterial, Life, B) {
  const scene = new THREE.Group(), camera = new THREE.PerspectiveCamera();
  const root = new THREE.Group();
  root.name = FROZEN_MEALS_ZONE;
  root.userData = { id: FROZEN_MEALS_ZONE, zone: FROZEN_MEALS_ZONE, kind: 'zone', formatVersion };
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
    if (material.opacity >= 1) material.transparent = false; // (#2905: solid parts stay opaque; the film stays see-through)
    const node = new THREE.Mesh(copyGeometry(mesh.geometry, false), material);
    node.name = id;
    node.userData = { id, zone: FROZEN_MEALS_ZONE, kind: 'interactive', ...(mesh.castShadow ? {} : { castShadow: false }) };
    mesh.updateWorldMatrix(true, false);
    mesh.matrixWorld.decompose(node.position, node.quaternion, node.scale);
    root.add(node);
    triangles += (node.geometry.index?.count ?? node.geometry.getAttribute('position').count) / 3;
    return id;
  }

  const life = new Life({ scene, camera });
  /** The paper-wrapped cones: the parts' shape after each bite comes from the web's own show() (swirl, scoop, waffle). */
  function cones() {
    const home = boxes.iceCreamBox, count = ICECREAM_CONES.count, bites = ITEMS[CONE_TYPES[0]].bites;
    if (!home) throw Error('Missing the stored iceCreamBox');
    const first = pieces.length;
    for (let i = 0; i < count; i++) {
      const type = CONE_TYPES[i % CONE_TYPES.length];
      const held = heldPose(life.views.get(life.create(type, { at: 'world', pos: [0, 0, 0], yaw: 0 }).id));
      const look = B[type]({ amount: 1 });
      look.object.position.set(...home.position);
      scene.add(look.object);
      look.show({ pkg: 'closed', amount: 1 });
      look.object.updateWorldMatrix(true, true);
      const [body, wrap] = look.object.children;
      const b = new THREE.Box3().expandByObject(wrap, true);
      b.expandByObject(body, true);
      const id = `kitchen-icecream-${i + 1}`;
      const meshes = body.children.filter((m) => m.isMesh), collar = wrap.children[0];
      const collarId = part(collar, `${id}-collar`); // (the white band, shown only while wrapped)
      const wrapId = part(wrap, `${id}-film`);
      look.show({ pkg: 'open', amount: 1 });
      const parts = meshes.map((m, k) => part(m, `${id}-${k + 1}`));
      const shapes = meshes.map(() => []);
      for (let n = 0; n < bites; n++) {
        look.show({ pkg: 'open', amount: 1 - n / bites });
        meshes.forEach((m, k) => shapes[k].push({ show: m.visible, scale: swap(m.scale),
          position: swap(m.position).map((v) => roundCm(v * 100)) }));
      }
      pieces.push({ id, kind: 'cone', ...pose(look.object), parts, wrap: wrapId, wrapParts: [collarId], shapes, pick: box(b), held });
    }
    const name = ITEMS.iceCreamBox.name, cap = name[0].toUpperCase() + name.slice(1);
    kinds.cone = { box: home.id, first, count, cooks: false, bites, crust: c(ICECREAM_CONES.cone.waffle), lengthCm: 0,
      texts: { empty: `${cap} är tom`, cook: '' } };
  }
  const c = (hex) => new THREE.Color(hex).toArray().map((n) => Math.round(n * 1e5) / 1e5); // linear, as three.js lerps them
  const pieces = [], kinds = {};
  for (const [kind, boxType, type] of KINDS) {
    const P = FROZEN_MEALS[kind], home = boxes[boxType];
    if (!home) throw Error('Missing the stored ' + boxType);
    const held = heldPose(life.views.get(life.create(type, { at: 'world', pos: [0, 0, 0], yaw: 0 }).id));
    const first = pieces.length;
    for (let i = 0; i < P.count; i++) {
      const look = B[type]({ amount: 1 });
      look.show({ pkg: 'open', amount: 1, machine: { cooked: true } }); // exported baked (the frost is a tint in Unreal)
      look.object.position.set(...home.position);
      scene.add(look.object);
      look.object.updateWorldMatrix(true, true);
      const [body, wrap] = look.object.children; // (src/frozenmealmodels.js piece: the body group, then the film)
      const id = `kitchen-${type}-${i + 1}`, b = new THREE.Box3().expandByObject(wrap, true);
      // the body's parts: the crust first (the base / the loaf), then the pizza's top print
      const parts = body.children.filter((m) => m.isMesh).map((m, k) => part(m, `${id}-${k + 1}`));
      wrap.visible = true;
      pieces.push({ id, kind, ...pose(look.object), parts, wrap: part(wrap, `${id}-film`), pick: box(b), held });
    }
    const name = ITEMS[boxType].name, cap = name[0].toUpperCase() + name.slice(1);
    kinds[kind] = { box: home.id, first, count: P.count, cooks: true, bites: ITEMS[type].bites, crust: c(P.crust), lengthCm: roundCm(P.piece[0] * 100),
      texts: { empty: `${cap} är tom`, cook: ITEMS[type].cookText, // (src/cooking.js dispense / eat)
        wrapped: ITEMS[type].wrappedName, frozen: ITEMS[type].frozenName, hot: ITEMS[type].hotName } };
  }
  cones();
  const freezer = new THREE.Box3();
  for (const p of freezerSlots) freezer.expandByPoint(p);
  freezer.expandByScalar(0.12);
  return {
    root, triangles, rows: {
      zone: FROZEN_MEALS_ZONE, pieces, kinds, plates,
      freezer: { min: at(freezer.min), max: at(freezer.max) },
      frost: FROZEN_MEALS.frost, frostColour: c(0xf4f7fa), // (src/frozenmealmodels.js look: crust → frost by `frost`, the top by 0.6 of it)
      heat: MICROWAVE.heat, clock: MICROWAVE.clock, // (src/microwave.js heatOne: display seconds while it runs; warm makes it eatable)
      source: 'src/frozenmealmodels.js, src/cooking.js (dispense, eat), src/life.js open, src/microwave.js heatOne, src/config.js FROZEN_MEALS, MICROWAVE, ITEMS',
    },
  };
}
