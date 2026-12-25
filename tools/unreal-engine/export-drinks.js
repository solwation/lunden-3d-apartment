// #2641: L1007's cold drink chain for Unreal: the milk carton in the fridge (src/milk.js, MILK), poured into a drinking
// glass from the glass cabinet and drunk a sip at a time (src/dishes.js pourIn / drink, LIFE.drink, ITEMS.glass). The
// glasses are already exported with the kitchen's stores (export-stored-life.js); this zone adds what the web builds next
// to them: the carton at its home on the fridge shelf (main.js builds it next to the world) and the milk in each glass at
// DRINK_STEPS levels (drinks.js GlassLiquid, the web's own lathe of the glass's inner profile at that fill).
import * as THREE from 'three';
import { seeded } from '../../src/birdflock.js';
import { DRINKS, ITEMS, LIFE, MILK } from '../../src/config.js';
import { Contents, GlassLiquid } from '../../src/drinks.js';
import { roundCm, webToUnrealRounded } from './coordinates.mjs';
import { handPose } from './export-hand.js';

export const DRINKS_ZONE = 'l1007-drinks';
const CARTON_ID = 'kitchen-milk';
export const DRINK_STEPS = 10; // milk levels per glass (fill k/10); Unreal shows the nearest (an assumption: the web's is continuous)

/** fridge: the fridge lid (main.js `fridge`); fridgeDoor: its exported interaction id; glasses: [{ id, model }] the stored
 *  drinking glasses at their slots (export-stored-life.js things of type 'glass'). */
export async function exportDrinks(world, { fridge, fridgeDoor, glasses, living }, formatVersion, copyGeometry, nameMaterial) {
  const previous = Math.random;
  Math.random = seeded(2641);
  try {
    const [{ Milk }, { Life }] = await Promise.all([import('../../src/milk.js'), import('../../src/life.js')]);
    return drinkModels({ fridge, fridgeDoor, glasses, living }, formatVersion, copyGeometry, nameMaterial, Milk, Life);
  } finally {
    Math.random = previous;
  }
}

function drinkModels({ fridge, fridgeDoor, glasses, living }, formatVersion, copyGeometry, nameMaterial, Milk, Life) {
  if (!fridge?.milkAt || !fridgeDoor) throw Error('Missing L1007 fridge or its milk place');
  if (!glasses.length) throw Error('Missing the drinking glasses of the glass cabinet');
  const scene = new THREE.Group(), camera = new THREE.PerspectiveCamera();
  const root = new THREE.Group();
  root.name = DRINKS_ZONE;
  root.userData = { id: DRINKS_ZONE, zone: DRINKS_ZONE, kind: 'zone', formatVersion };
  const at = (v) => webToUnrealRounded(v.toArray());
  const swap = (v) => [v.x, v.z, v.y], view = (v) => [-v.z, v.x, v.y];
  const axes = (q, map) => Object.fromEntries([['x', [1, 0, 0]], ['y', [0, 0, 1]], ['z', [0, 1, 0]]]
    .map(([k, e]) => [k, map(new THREE.Vector3(...e).applyQuaternion(q)).map(roundCm)]));
  const pose = (o) => {
    o.updateWorldMatrix(true, false);
    return { location: at(o.getWorldPosition(new THREE.Vector3())), axes: axes(o.getWorldQuaternion(new THREE.Quaternion()), swap) };
  };
  let triangles = 0;
  function part(mesh, id, matrix = null, opaque = false) {
    // the carton's body has a material per face group (label, white): one named copy per distinct material
    const sources = Array.isArray(mesh.material) ? mesh.material : [mesh.material], named = new Map();
    for (const m of sources) if (!named.has(m)) named.set(m, nameMaterial(m.clone(), `${id}-material${named.size ? '-' + (named.size + 1) : ''}`));
    const material = Array.isArray(mesh.material) ? sources.map((m) => named.get(m)) : named.get(mesh.material);
    if (opaque) { material.transparent = false; material.opacity = 1; }
    const node = new THREE.Mesh(copyGeometry(mesh.geometry, false), material);
    node.name = id;
    node.userData = { id, zone: DRINKS_ZONE, kind: 'interactive', ...(mesh.castShadow ? {} : { castShadow: false }) };
    if (!matrix) { mesh.updateWorldMatrix(true, false); matrix = mesh.matrixWorld; }
    matrix.decompose(node.position, node.quaternion, node.scale);
    root.add(node);
    triangles += (node.geometry.index?.count ?? node.geometry.getAttribute('position').count) / 3;
    return id;
  }

  // The carton at home on its fridge shelf (Milk's own model and home), with its held pose and hand.
  const milk = new Milk(scene, camera, fridge);
  milk.model.updateWorldMatrix(true, true);
  const parts = [], box = new THREE.Box3();
  milk.model.traverse((m) => {
    if (!m.isMesh) return;
    box.expandByObject(m, true);
    parts.push(part(m, `${CARTON_ID}-${parts.length + 1}`));
  });
  const q = new THREE.Quaternion().setFromEuler(milk.heldPose.rot);
  const carton = {
    id: CARTON_ID, name: 'mjölken', emptyName: 'den tomma mjölkkartongen', ...pose(milk.model), parts,
    pick: { centre: at(box.getCenter(new THREE.Vector3())), halfCm: webToUnrealRounded(box.getSize(new THREE.Vector3()).multiplyScalar(0.5).toArray()).map(Math.abs) },
    held: { location: view(milk.heldPose.pos).map((n) => roundCm(n * 100)), axes: axes(q, view),
      hand: handPose(milk, milk.heldPose.pos.clone(), q, milk.model.scale) },
  };
  milk.model.removeFromParent();
  milk.holder?.removeFromParent();

  // The milk in a glass: the life glass's own liquid (drinks.js GlassLiquid) at each level, placed in every stored glass.
  const life = new Life({ scene, camera });
  const probe = life.create('glass', { at: 'world', pos: [0, 0, 0], yaw: 0 });
  const probeView = life.views.get(probe.id);
  const look = probeView.model;
  look.removeFromParent();
  look.position.set(0, 0, 0); look.quaternion.identity(); look.scale.set(1, 1, 1);
  const capacity = ITEMS.glass.capacity;
  const rows = glasses.map(({ id, model }) => {
    model.updateWorldMatrix(true, false);
    const levels = [];
    for (let k = 1; k <= DRINK_STEPS; k++) {
      probeView.view.level('milk', capacity * k / DRINK_STEPS);
      look.updateMatrixWorld(true);
      let liquid = null;
      look.traverse((m) => { if (m.isMesh && m.renderOrder === -1 && m.visible) liquid = m; });
      if (!liquid) throw Error('The life glass shows no milk at level ' + k);
      liquid.castShadow = false;
      levels.push(part(liquid, `${id}-milk-${k}`, model.matrixWorld.clone().multiply(liquid.matrixWorld), true));
    }
    return { id, ...pose(model), levels };
  });

  // #2341: the same for the living room's stemmed glasses and tumblers (things.js Glass: their own inner profile), and
  // the bottles that pour into them (they never run dry). A level is DRINK_STEPS'th of the fill, as a fraction.
  const livingGlasses = living.filter((t) => t.kind === 'glass'), bottles = living.filter((t) => t.kind !== 'glass');
  if (!livingGlasses.length || !bottles.length) throw Error('Missing the living room glasses or bottles');
  const livingRows = livingGlasses.map(({ id, name, model, inner, thing }) => {
    model.updateWorldMatrix(true, false);
    const holder = new THREE.Group(), liquid = new GlassLiquid(holder, inner), levels = [];
    for (let k = 1; k <= DRINK_STEPS; k++) {
      const contents = new Contents();
      contents.set('wine', k / DRINK_STEPS);
      liquid.show(contents);
      liquid.mesh.castShadow = false;
      levels.push(part(liquid.mesh, `${id}-drink-${k}`, model.matrixWorld.clone(), true));
    }
    return { id, name, thing, ...pose(model), levels };
  });
  const drink = (kind) => ({ kind, name: DRINKS[kind].name, colour: DRINKS[kind].color, opacity: DRINKS[kind].opacity, ...DRINKS.pour.glass[kind] });

  return {
    root, triangles, rows: {
      zone: DRINKS_ZONE, carton, fridgeDoor, glasses: rows, steps: DRINK_STEPS,
      living: livingRows, bottles: bottles.map(({ id, kind, name, thing }) => ({ id, kind, name, thing })),
      drinks: ['wine', 'champagne', 'whisky', 'beer'].map(drink),
      livingSip: DRINKS.sip, livingMl: DRINKS.ml.glass, livingSeconds: DRINKS.secs,
      milk: { ml: MILK.ml, colour: DRINKS.milk.color },
      glass: { ml: capacity, drinks: ITEMS.glass.drinks },
      pourMl: LIFE.drink.pourMl, pourSeconds: LIFE.drink.pour, sipMl: LIFE.drink.sip, sipSeconds: LIFE.drink.seconds,
      texts: { empty: milk.emptyText, full: 'Dricksglaset är fullt', drained: 'Dricksglaset är tomt' },
      source: 'src/milk.js (MILK, keepState), src/dishes.js (pourIn, drink: a milk sip leaves a film, the glass dirty), src/drinks.js GlassLiquid, src/lifemodels.js glass, src/config.js LIFE.drink, ITEMS.glass, DRINKS.milk',
    },
  };
}
