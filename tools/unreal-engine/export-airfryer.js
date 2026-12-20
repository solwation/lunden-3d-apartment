// The same model used on the web supplies the fixed panel, the basket's slide and the fish's seating pose.
import * as THREE from 'three';
import { AIRFRYER as A } from '../../src/config.js';
import { cookRate, cookRefusal } from '../../src/cookrules.js';
import { roundCm, webToUnrealRounded as at } from './coordinates.mjs';

export const AIRFRYER_BASKET_ID = 'furn_airfryer_basket';

export function airFryerRows(fryer) {
  const { object, basket, handle, panelPick, frontZ } = fryer;
  const position = (node) => at(node.getWorldPosition(new THREE.Vector3()).toArray());
  const point = (node, x, y, z) => at(node.localToWorld(new THREE.Vector3(x, y, z)).toArray());
  const home = position(basket);
  const out = point(basket, 0, 0, -A.basket.out);
  const along = new THREE.Vector3(1, 0, 0).applyQuaternion(object.quaternion);
  const slot = fryer.slotAt(0);
  return {
    basket: AIRFRYER_BASKET_ID,
    home, out, slideSeconds: A.basket.in,
    yaw: THREE.MathUtils.radToDeg(Math.atan2(along.z, along.x)),
    handle: { centre: position(handle), halfCm: [3.3, 5.7, 2.4] },
    tray: { centre: point(basket, 0, fryer.plateY + 0.02, frontZ + 0.075), halfCm: [11, 6.5, 2.5] },
    panel: { centre: position(panelPick), halfCm: [12, 5, 1.4] },
    fish: { location: [slot.x, slot.z, slot.y].map((n) => roundCm(n * 100)), yaw: 90, rate: cookRate('fishFinger', 'airfryer') },
    cycleSeconds: A.seconds, clock: A.clock, temperature: A.temp,
    texts: { open: fryer.panelTarget.blockedText, done: 'End', egg: cookRefusal('egg', 'airfryer'),
      chicken: cookRefusal('chicken', 'airfryer'), other: cookRefusal(null, 'airfryer') },
    source: 'src/airfryer.js (basket, handle, panel, slotAt, press, update); src/config.js AIRFRYER; src/cookrules.js',
  };
}
