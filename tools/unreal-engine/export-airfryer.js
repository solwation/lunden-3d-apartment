// The same model used on the web supplies the fixed panel, the basket's slide and the fish's seating pose.
import * as THREE from 'three';
import { AIRFRYER as A, FRIES as FR } from '../../src/config.js';
import { cookRate, cookRefusal } from '../../src/cookrules.js';
import { handPose } from './export-hand.js';
import { roundCm, webToUnrealRounded as at } from './coordinates.mjs';

export const AIRFRYER_BASKET_ID = 'furn_airfryer_basket';
export const FRIES_BAG_ID = 'furn_freezer_fries';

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
    // #2341: src/cookstores.js 'fryerBasket', two sausage spots across the plate, in the basket's frame
    sausage: { spots: [-0.055, 0.055].map((x) => [x, frontZ + 0.02 + 0.105, fryer.plateY + 0.002].map((n) => roundCm(n * 100))),
      yaw: 90, rate: cookRate('sausage', 'airfryer') },
    cycleSeconds: A.seconds, clock: A.clock, temperature: A.temp,
    texts: { open: fryer.panelTarget.blockedText, done: 'End', egg: cookRefusal('egg', 'airfryer'),
      chicken: cookRefusal('chicken', 'airfryer'), other: cookRefusal(null, 'airfryer') },
    source: 'src/airfryer.js (basket, handle, panel, slotAt, press, update); src/config.js AIRFRYER; src/cookrules.js',
  };
}

/** The portion sizes and both stick layouts are the web's, in the basket and hand's own frames. */
export function friesRows(fries, bunch) {
  const basis = { x: [1, 0, 0], y: [0, 0, 1], z: [0, 1, 0] };
  const swap = (v) => [v.x, v.z, v.y], view = (v) => [-v.z, v.x, v.y];
  const cm = (p) => p.map((n) => roundCm(100 * n));
  const axes = (q, map) => Object.fromEntries(Object.entries(basis).map(([k, v]) =>
    [k, map(new THREE.Vector3(...v).applyQuaternion(q)).map(roundCm)]));
  const stick = (o, offset = new THREE.Vector3()) => {
    const centre = offset.multiply(o.scale).applyQuaternion(o.quaternion).add(o.position);
    return { centre: cm(swap(centre)), axes: axes(o.quaternion, swap), size: cm([FR.len * o.scale.x, FR.t, FR.t]) };
  };
  bunch.pose(0);
  const { position, quaternion } = bunch.model;
  const held = { location: cm(view(position)), axes: axes(quaternion, view) };
  held.hand = handPose(bunch, position.clone(), quaternion.clone());
  return {
    bag: FRIES_BAG_ID,
    portions: FR.portions, pour: FR.portion, capacity: FR.portion * FR.max, serving: FR.bunch,
    golden: FR.golden, burnAt: FR.burnAt, burnt: FR.burnt, rate: cookRate('fries', 'airfryer'),
    colours: [FR.raw, FR.goldenColor, FR.dark],
    heap: fries.spots.map(({ o }) => stick(o)),
    bunch: { id: 'kitchen-fries-bunch', held, sticks: bunch.sticks.map((o) => stick(o, new THREE.Vector3(FR.len / 2, FR.t / 2, 0))),
      half: cm([FR.len / 2, FR.t * 2, FR.t * 1.5]) },
    texts: { empty: 'Påsen är tom', fish: 'Korgen har fiskpinnar', full: 'Korgen är full', heated: 'Ät upp pommesen först',
      frozen: fries.takeTarget.blockedText, warming: 'Pommesen är inte klara än', busy: 'Korgen har pommes frites' },
    source: 'src/fries.js FriesBag, Fries, FriesBunch; src/config.js FRIES; src/cookrules.js',
  };
}
