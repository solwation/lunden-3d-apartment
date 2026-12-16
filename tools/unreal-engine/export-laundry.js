// #2891 (part of #2651): L1007's laundry for Unreal (src/laundry.js, src/laundryprogramme.js, src/laundrymodels.js). The
// machines' doors are storage rows (export-interaction-motion.js storageTargets), the basket, the drums and the wardrobes'
// laundry shelves are interaction.carry.stores and the three garments carry items (export-stored-life.js), so this writes
// rows only: each machine's door, store, programme seconds and panel (the web's canvas plane: place, facing, size, pick box),
// the garments' ids, the wardrobe shelves' store ids, the wet tint and the web's texts.
import * as THREE from 'three';
import { LAUNDRY } from '../../src/config.js';
import { webToUnrealRounded } from './coordinates.mjs';

const at = (v) => webToUnrealRounded(v);
const r2 = (v) => Math.round(v * 100) / 100;

/** laundry: export-stored-life.js exportLaundry's result; nodeOf(object): the exported storage id of a door's pivot. */
export function laundryRows(laundry, nodeOf) {
  if (!laundry?.machines?.length) throw Error('Missing the L1007 laundry machines');
  const P = LAUNDRY.panel;
  const order = { washer: 0, dryer: 1 }; // (the washer first: BP_LundenLaundry's machine 0)
  const machines = [...laundry.machines].sort((a, b) => order[a.kind] - order[b.kind]).map((m) => {
    const door = nodeOf(m.door.object);
    if (!door) throw Error(`Missing the exported door of ${m.door.name}`);
    const [x, y, z] = m.door.laundry.center, centre = [x + P.offset, y + P.lift, z];
    // the panel plane faces +x (PlaneGeometry.rotateY(PI / 2), laundryprogramme.js); its pick box is pickDepth deep
    const normal = new THREE.Vector3(1, 0, 0);
    const pickHalf = at([P.pickDepth / 2, P.h * 1.4 / 2, P.w / 2]).map(Math.abs);
    return {
      kind: m.kind, name: m.door.name, door, store: m.store.id,
      seconds: m.kind === 'dryer' ? LAUNDRY.drySeconds : LAUNDRY.washSeconds,
      panel: { location: at(centre), normal: [normal.x, normal.z, normal.y], widthCm: r2(100 * P.w), heightCm: r2(100 * P.h),
        pick: { centre: at(centre), halfCm: pickHalf } },
    };
  });
  if (machines.map((m) => m.kind).join() !== 'washer,dryer') throw Error('Expected the washer, then the dryer');
  return {
    machines, basket: 'laundryBasket', wardrobes: laundry.wardrobes, garments: laundry.garments,
    // export-stored-life.js: each garment's parts, <id>__<n> (the export counts a thing's parts from 1): the crumpled body,
    // the dirt spot, the folded stack
    parts: { body: 1, dirt: 2, folded: 3 },
    wet: 0.68, // laundrymodels.js show: a wet garment's colour times .68
    texts: {
      start: { washer: 'Tvätta', dryer: 'Torka' }, run: { washer: 'Tvätt', dryer: 'Tork' }, pause: 'Paus',
      done: { washer: 'Klart · vått', dryer: 'Klart · torrt' },
      power: 'Strömmen är borta', shut: 'Stäng luckan först', empty: { washer: 'Tvättmaskinen är tom', dryer: 'Torktumlaren är tom' },
      clean: 'Tvätten är redan ren', dry: 'Tvätten är redan torr', washFirst: 'Tvätta kläderna först',
      busy: { washer: 'Tvättprogrammet pågår – vänta tills det är klart', dryer: 'Torkprogrammet pågår – vänta tills det är klart' },
      onlyClothes: 'Här lägger du bara kläder', washGarment: 'Tvätta plagget först', dryGarment: 'Torka plagget först',
      dryerDone: 'Tvätten är torr', washerDone: 'Tvätten är klar och våt',
    },
    source: 'src/laundry.js, src/laundryprogramme.js, src/laundrymodels.js, src/config.js LAUNDRY',
  };
}
