// #2872: L1007's oven for Unreal (src/ovens.js buildOvens `ugnen`, src/oventray.js, src/chicken.js roasting, src/fishfingers.js
// on the tray, src/cookrules.js). The door is a storage row (export-interaction-motion.js applianceTargets), the tray a carry
// item built with the home things (export-home-things.js), the cavity, racks and lamp housing are already exported with the
// kitchen, so this writes rows only: the cavity box food and the tray are aimed into, the lamp's box and glow, where the
// chicken and a fish finger lie on the tray (in the tray's frame), the cooking numbers and the web's texts.
import * as THREE from 'three';
import { CHICKEN, COOKING, FISH } from '../../src/config.js';
import { cookRate, cookRefusal } from '../../src/cookrules.js';
import { roundCm, webToUnrealRounded } from './coordinates.mjs';

const at = (v) => webToUnrealRounded(v.toArray());
const half = (size) => webToUnrealRounded(size.clone().multiplyScalar(0.5).toArray()).map(Math.abs);
const boxRow = (box) => ({ centre: at(box.getCenter(new THREE.Vector3())), halfCm: half(box.getSize(new THREE.Vector3())) });
const swap = (v) => [v.x, v.z, v.y];
const axes = (q) => Object.fromEntries([['x', [1, 0, 0]], ['y', [0, 0, 1]], ['z', [0, 1, 0]]]
  .map(([k, e]) => [k, swap(new THREE.Vector3(...e).applyQuaternion(q)).map(roundCm)]));
/** An object's pose in the tray model's frame, as Unreal relative location (cm) and axes. */
const relative = (o) => ({ location: swap(o.position).map((n) => roundCm(100 * n)), axes: axes(o.quaternion) });

/** door: the oven's ApplianceDoor (world.lids `ugnen`, with `rack`); doorId: its exported storage id; tray / chicken: the
 *  home things' OvenTray and Chicken (export-home-things.js homeThings); ids: { tray, chicken, fish } carry ids. */
export function ovenRows(door, doorId, tray, chicken, ids, fries) {
  if (!door?.rack || !doorId) throw Error('Missing the L1007 oven or its exported door');
  if (!tray || !chicken) throw Error('Missing the oven tray or the chicken (export-home-things.js)');
  const parts = door.parts;
  parts.updateWorldMatrix(true, true);
  const cavity = door.cavity.clone().applyMatrix4(parts.matrixWorld);
  const lamp = parts.children.find((m) => m.isMesh && m.material === door.lamp);
  if (!lamp) throw Error('Missing the oven lamp');
  const lampBox = new THREE.Box3().setFromObject(lamp);
  // the chicken on the tray (src/chicken.js intoOven: at `spot`, turned a quarter) and a fish finger in slot 0
  // (src/fishfingers.js intoOven: its end at spot.x - len / 2, the slots FISH.fry.slots wide, 4 cm apart)
  const bird = new THREE.Object3D();
  bird.position.copy(tray.spot);
  bird.rotation.set(0, Math.PI / 2, 0);
  const finger = new THREE.Object3D();
  const n = FISH.fry.slots;
  finger.position.set(tray.spot.x - FISH.len / 2, tray.spot.y + 0.002, tray.spot.z + (0 - (n - 1) / 2) * 0.04);
  tray.model.updateWorldMatrix(true, false);
  // #2874: a fish finger in the frying pan's slot 0, in the pan model's frame (src/fishfingers.js intoPan: 3.2 cm apart)
  const fried = new THREE.Object3D();
  fried.position.set(-FISH.len / 2, 0.004, (0 - (n - 1) / 2) * 0.032);
  const busy = (what) => `Det ligger redan ${what} på ugnsplåten`; // src/main.js vesselBusy('oven')
  return {
    door: doorId, tray: ids.tray, cavity: boxRow(cavity), home: at(tray.model.getWorldPosition(new THREE.Vector3())),
    lamp: { ...boxRow(lampBox), colour: '#' + door.lamp.emissive.getHexString(), intensity: 1.1 }, // src/ovens.js update
    chicken: {
      id: ids.chicken, onTray: relative(bird), cookSeconds: CHICKEN.cookSeconds, burnSeconds: CHICKEN.burnSeconds,
      darken: CHICKEN.darken, rate: cookRate('chicken', 'oven'),
      grillRate: cookRate('chicken', 'grill'), // #2873: on a lit kettle's grate (src/chicken.js intoGrill, update)
      // src/chicken.js skins: the bird is exported raw (its constructor paints it 0), so each skin's material key holds its
      // raw colour; `cooked` is the golden colour it browns to (one row per raw colour: the light and the dark skin)
      skins: [...new Map(chicken.skins.map((k) => [k.raw.getHexString(), { raw: k.raw.getHexString(), cooked: k.c0.getHexString() }])).values()],
      plate: chicken.plate.material.color.getHexString(),
    },
    fish: {
      id: ids.fish, onTray: relative(finger), rate: cookRate('fishFinger', 'oven'), seconds: FISH.fry.seconds,
      burnAt: FISH.fry.burnAt, burnt: FISH.fry.burnt, golden: new THREE.Color(FISH.fry.golden).getHexString(),
      dark: new THREE.Color(FISH.fry.dark).getHexString(), bites: FISH.bites,
      inPan: relative(fried), panRate: cookRate('fishFinger', 'pan'), // #2874: fried in the pan on the lit hob
    },
    fries: {
      ...fries,
      offset: relative({ position: tray.spot, quaternion: new THREE.Quaternion() }).location.map((v, i) => roundCm(v + fries.offset[i])),
      centre: relative({ position: tray.spot, quaternion: new THREE.Quaternion() }).location.map((v, i) => roundCm(v + fries.centre[i])),
    },
    // #2341: src/cookstores.js 'ovenRack', two sausage spots on the tray
    sausage: {
      spots: [-0.09, 0.09].map((dz) => relative({ position: tray.spot.clone().add(new THREE.Vector3(0, 0.003, dz)),
        quaternion: new THREE.Quaternion() })),
      rate: cookRate('sausage', 'oven'),
    },
    texts: {
      tray: 'Lägg maten på ugnsplåten', open: 'Öppna ugnen först', heldTray: 'Ställ ner ugnsplåten först',
      chickenBusy: busy('fiskpinnar'), fishBusy: busy('kycklingen'), egg: cookRefusal('egg', 'oven'),
      fried: 'Den är stekt nu – ät upp den!', closeChicken: 'Stäng ugnsluckan så steks kycklingen.',
      trayChicken: 'Sätt in plåten i ugnen så steks kycklingen.',
      grillOff: 'Tänd grillen först.', // #2873: src/chicken.js intoGrill
      panBusy: 'Stekpannan är upptagen', chickenPan: cookRefusal('chicken', 'pan'), // #2874: src/main.js fry targets
      grillSausages: 'Ta av korvarna först – kycklingen behöver hela grillen.', // #2873: src/chicken.js intoGrill (#1124)
    },
    source: 'src/ovens.js buildOvens (ugnen: rack, cavity, lamp), src/oventray.js, src/chicken.js (intoOven, intoGrill, update, paint), src/fishfingers.js (intoOven, fry, paint, use), src/cookrules.js, src/main.js vesselBusy, src/config.js CHICKEN, FISH, COOKING, OVEN_TRAY',
    rates: Object.fromEntries(Object.entries(COOKING.foods).map(([k, f]) => [k, f.rate.oven ?? 0])),
  };
}
