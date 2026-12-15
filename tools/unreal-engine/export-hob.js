// #2642: L1007's hob chain for Unreal: the induction hob's glow and display (src/hob.js), the frying pan in its drawer
// under the hob (src/pan.js), one egg out of the fridge's carton, cracked into the pan and fried there (src/eggs.js,
// src/eggmodels.js, src/cooking.js crackEgg/eat). The hob and the drawer are already exported with the kitchen; this zone
// adds what the web builds next to them: the glow ring and the "9" (opacity 0 in the static export), the pan with its
// dirty smear, a raw egg for the hand and the fried egg in four looks along EGG.seconds / EGG.burnAt.
import * as THREE from 'three';
import { seeded } from '../../src/birdflock.js';
import { EGG, FISH, KITCHEN, LIFE } from '../../src/config.js';
import { roundCm, webToUnrealRounded } from './coordinates.mjs';
import { handPose } from './export-hand.js';

export const HOB_ZONE = 'l1007-hob';
const PAN_ID = 'kitchen-pan', RAW_EGG_ID = 'kitchen-raw-egg', EGG_ID = 'kitchen-egg', FISH_ID = 'kitchen-fish-finger';
const PAN_SIZE = 9; // a size class above every kitchen store slot (src/items.js SIZES), so the pan fits its drawer only

/** hob: world.hob; drawer: world.panDrawer; drawerId / cartonId / hobId: their exported node ids; fridgeSlots: the fridge
 *  store's slot positions (web metres), whose box tells a carton put down outside the fridge from one in it. */
export async function exportHob(world, ids, fridgeSlots, formatVersion, copyGeometry, nameMaterial) {
  const previous = Math.random;
  Math.random = seeded(2642);
  try {
    const [{ Pan }, { Life }, eggs, { FishPack, FishFinger }] = await Promise.all([import('../../src/pan.js'), import('../../src/life.js'),
      import('../../src/eggmodels.js'), import('../../src/fishfingers.js')]);
    return hobModels(world, ids, fridgeSlots, formatVersion, copyGeometry, nameMaterial, Pan, Life, { ...eggs, FishPack, FishFinger });
  } finally {
    Math.random = previous;
  }
}

function hobModels(world, ids, fridgeSlots, formatVersion, copyGeometry, nameMaterial, Pan, Life, { rawEgg, friedEgg, FishPack, FishFinger }) {
  const hob = world.hob, drawer = world.panDrawer;
  if (!hob || !drawer) throw Error('Missing L1007 hob or pan drawer');
  const scene = new THREE.Group(), camera = new THREE.PerspectiveCamera();
  const root = new THREE.Group();
  root.name = HOB_ZONE;
  root.userData = { id: HOB_ZONE, zone: HOB_ZONE, kind: 'zone', formatVersion };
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
  let triangles = 0;
  function part(mesh, id) {
    const material = nameMaterial(mesh.material.clone(), id + '-material');
    if (material.opacity < 1 && !material.transparent) material.opacity = 1;
    if (material.opacity >= 1) material.transparent = false; // #2905: the fried egg's white is solid; as glTF BLEND it renders dark in Unreal
    const node = new THREE.Mesh(copyGeometry(mesh.geometry, false), material);
    node.name = id;
    node.userData = { id, zone: HOB_ZONE, kind: 'interactive', ...(mesh.castShadow ? {} : { castShadow: false }) };
    mesh.updateWorldMatrix(true, false);
    mesh.matrixWorld.decompose(node.position, node.quaternion, node.scale);
    root.add(node);
    triangles += (node.geometry.index?.count ?? node.geometry.getAttribute('position').count) / 3;
    return id;
  }
  function model(object, id, excluded = []) {
    const parts = [], box = new THREE.Box3();
    object.updateWorldMatrix(true, true);
    object.traverse((mesh) => {
      if (!mesh.isMesh || excluded.includes(mesh) || mesh.material?.visible === false) return;
      box.expandByObject(mesh, true);
      parts.push(part(mesh, `${id}-${parts.length + 1}`));
    });
    if (!parts.length) throw Error('Empty L1007 hob model: ' + id);
    return { ...pose(object), parts, pick: { centre: at(box.getCenter(new THREE.Vector3())),
      halfCm: webToUnrealRounded(box.getSize(new THREE.Vector3()).multiplyScalar(0.5).toArray()).map(Math.abs) } };
  }

  // The hob: the glow ring and the digit (transparent, opacity 0 while off) and the glass's E box.
  hob.object.updateWorldMatrix(true, true);
  const glow = hob.object.children.find((m) => m.material === hob.glowMat), digit = hob.object.children.find((m) => m.material === hob.digitMat);
  const lit = (mesh, id) => {
    const copy = new THREE.Mesh(mesh.geometry, new THREE.MeshBasicMaterial({ color: mesh.material.color, map: mesh.material.map }));
    copy.castShadow = false;
    mesh.matrixWorld.decompose(copy.position, copy.quaternion, copy.scale);
    copy.updateMatrixWorld(true);
    return part(copy, id);
  };
  const H = KITCHEN.hob, glass = new THREE.Box3().setFromObject(hob.object);
  const hobRow = {
    original: ids.hob, zone: at(hob.zone), glow: lit(glow, 'hob-glow'), digit: lit(digit, 'hob-digit'),
    pick: { centre: at(glass.getCenter(new THREE.Vector3())), halfCm: webToUnrealRounded(glass.getSize(new THREE.Vector3()).multiplyScalar(0.5).toArray()).map(Math.abs) },
    width: roundCm(100 * H.w), depth: roundCm(100 * H.d),
  };

  // The pan at home in its drawer (the drawer shut, as exported), with the egg anchor and its pose on the front zone.
  const pan = new Pan(scene, camera, drawer, hob);
  pan.model.updateWorldMatrix(true, true);
  const smear = pan.smear;
  const panRow = { id: PAN_ID, ...model(pan.model, PAN_ID, [smear]), smear: null, held: heldPose(pan), drawer: ids.drawer, size: PAN_SIZE };
  smear.visible = true;
  panRow.smear = part(smear, PAN_ID + '-smear');
  smear.visible = false;
  const anchor = new THREE.Object3D();
  anchor.position.y = 0.006; // src/eggs.js: the frying pan store's anchor
  pan.model.add(anchor);
  panRow.anchorCm = swap(anchor.position).map((n) => roundCm(100 * n));
  const onHob = new THREE.Object3D();
  scene.add(onHob);
  pan.poseAt(onHob, hob.zone.clone()); // src/pan.js: upright on the zone, the handle towards the room
  panRow.onHob = pose(onHob);

  // One raw egg (a life item's look and held pose) at the carton's home, and the fried egg's four looks in the pan.
  const life = new Life({ scene, camera });
  const carton = ids.cartonPosition;
  const raw = life.create('rawEgg', { at: 'world', pos: carton, yaw: 0 });
  const rawView = life.views.get(raw.id);
  rawView.model.position.set(...carton);
  const rawLook = rawEgg().object;
  rawLook.position.set(...carton);
  scene.add(rawLook);
  const rawRow = { id: RAW_EGG_ID, ...model(rawLook, RAW_EGG_ID), held: heldPose(rawView) };
  const fried = life.create('friedEgg', { at: 'world', pos: [0, 0, 0], yaw: 0 });
  const friedView = life.views.get(fried.id);
  const looks = {};
  const eggAt = anchor.getWorldPosition(new THREE.Vector3());
  const eggRoot = new THREE.Group();
  eggRoot.position.copy(eggAt);
  scene.add(eggRoot);
  for (const [name, cook] of [['raw', 0], ['half', EGG.seconds / 2], ['cooked', EGG.seconds], ['burnt', EGG.burnAt + EGG.seconds]]) {
    const look = friedEgg();
    look.show({ amount: 1, machine: { cook } });
    look.object.position.copy(eggAt);
    scene.add(look.object);
    look.object.updateWorldMatrix(true, true);
    looks[name] = [];
    look.object.traverse((m) => { if (m.isMesh) looks[name].push(part(m, `${EGG_ID}-${name}-${looks[name].length + 1}`)); });
  }
  const eggBox = new THREE.Box3().setFromCenterAndSize(eggAt.clone().setY(eggAt.y + 0.006), new THREE.Vector3(2 * EGG.whiteRadius, 0.012, 2 * EGG.whiteRadius));
  const eggRow = { id: EGG_ID, ...pose(eggRoot), looks, held: heldPose(friedView),
    pick: { centre: at(eggBox.getCenter(new THREE.Vector3())), halfCm: webToUnrealRounded(eggBox.getSize(new THREE.Vector3()).multiplyScalar(0.5).toArray()).map(Math.abs) } };
  pan.model.removeFromParent(); // (Pan.goHome hung it on the drawer: the drawer was already written)
  pan.holder.removeFromParent();

  // #2847: one fish finger (src/fishfingers.js FishFinger, frozen) waiting hidden in the pack at its freezer home; E on the
  // pack takes it into the hand and puts it back (FishPack press / putIn). The pack itself is exported with the home things.
  const freezer = world.lids.find((l) => l.kind === 'fridge' && l.freezer);
  if (!freezer) throw Error('Missing L1007 freezer');
  const pack = new FishPack(scene, camera, freezer);
  const finger = new FishFinger(pack);
  pack.object.updateWorldMatrix(true, true);
  const packBox = new THREE.Box3().setFromObject(pack.object);
  const middle = packBox.getCenter(new THREE.Vector3());
  finger.model.visible = true;
  finger.poseAt(finger.model, middle.clone().setY(packBox.min.y + 0.01), pack.object.rotation.y);
  finger.cap.visible = false; // (the bitten end shows only after a bite: src/fishfingers.js setBites)
  finger.pose(0);
  const fingerHeld = { pos: finger.model.position.clone(), rot: finger.model.rotation.clone() };
  finger.poseAt(finger.model, middle.clone().setY(packBox.min.y + 0.01), pack.object.rotation.y);
  const fishRow = { id: FISH_ID, ...model(finger.model, FISH_ID, [finger.cap]), count: FISH.n, pack: ids.fishPack,
    held: heldPose({ ...finger, model: finger.model, heldPose: fingerHeld, grip: finger.grip, handCurl: finger.handCurl }),
    packPick: { centre: at(middle), halfCm: webToUnrealRounded(packBox.getSize(new THREE.Vector3()).multiplyScalar(0.5).toArray()).map(Math.abs) } };
  pack.object.removeFromParent();
  for (const sp of finger.puffs) sp.removeFromParent();

  const fridge = new THREE.Box3();
  for (const p of fridgeSlots) fridge.expandByPoint(p);
  fridge.expandByScalar(0.12);
  return {
    root, triangles, rows: {
      zone: HOB_ZONE, carton: ids.carton, tap: ids.tap, hob: hobRow, pan: panRow, rawEgg: rawRow, egg: eggRow, fish: fishRow,
      fridge: { min: at(fridge.min), max: at(fridge.max) },
      eggs: { count: EGG.count, crackSeconds: EGG.crack, seconds: EGG.seconds, burnAt: EGG.burnAt, bites: 4 },
      washFirst: LIFE.rules.washFirst,
      source: 'src/hob.js, src/pan.js, src/eggs.js, src/eggmodels.js, src/cooking.js (dispense, eat), src/fishfingers.js (FishPack press / putIn, FishFinger), src/dishes.js (wash), src/keep.js (on.hob), src/config.js EGG, KITCHEN.hob, PAN',
    },
  };
}
