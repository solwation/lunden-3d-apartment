import * as THREE from 'three';
import { ITEMS, LIFE, WATERING } from '../../src/config.js';
import { inventoryIcon } from '../../src/inventoryhud.js';
import { webToUnrealRounded } from './coordinates.mjs';

export const WATERING_CAN_ID = 'furn_watering_can';
const TYPES = new Set(['palm', 'zzplant']);

export function wateringRandom(seed = 2342) {
  let state = seed;
  return () => (state = (Math.imul(state, 1664525) + 1013904223) >>> 0) / 4294967296;
}

export async function exportWateringCan() {
  // Three allocates material and object UUIDs by drawing from Math.random. Preserve
  // the existing scene's seeded sequence when loading and building this new prop.
  const sceneRandom = Math.random;
  Math.random = wateringRandom();
  try {
    const { wateringCan } = await import('../../src/wateringmodels.js');
    return makeCan(wateringCan);
  } finally {
    Math.random = sceneRandom;
  }
}

function makeCan(wateringCan) {
  const can = wateringCan();
  const spec = ITEMS.wateringCan;
  can.show({ amount: spec.amount });
  can.object.position.set(...WATERING.home);
  return {
    object: can.object,
    holdable: {
      model: can.object,
      name: spec.name,
      carryIcon: inventoryIcon({ lifeItem: true, item: { type: 'wateringCan' } }),
      carryPocketable: !spec.tags.includes('fixed'),
      heldPose: { pos: new THREE.Vector3(...spec.held.pos), rot: new THREE.Euler(...spec.held.rot) },
    },
  };
}

export function wateringSoil(material) {
  return material instanceof THREE.Material && material.userData.plantSoil === true;
}

function soilRows(root, soilIds) {
  const soil = [];
  root.traverseVisible(mesh => {
    const actorId = soilIds.get(mesh);
    if (!actorId) return;
    const material = mesh.material;
    soil.push({
      actorId,
      centreCm: webToUnrealRounded(new THREE.Box3().setFromObject(mesh).getCenter(new THREE.Vector3()).toArray()),
      dryColour: material.color.toArray(),
      dryRoughness: material.roughness,
    });
  });
  return soil;
}

export function wateringRows({ world, atoms, soilIds, taps }) {
  const plants = [];
  for (const piece of world.furniture.movable) {
    if (!TYPES.has(piece.item.type) || !atoms.has(piece.object)) continue;
    const soil = soilRows(piece.object, soilIds);
    if (!soil.length) throw Error(`Missing exported soil for furniture:${piece.id}`);
    const bounds = new THREE.Box3().setFromObject(piece.object);
    plants.push({
      id: `furniture:${piece.id}`,
      centreCm: webToUnrealRounded(bounds.getCenter(new THREE.Vector3()).toArray()),
      halfCm: webToUnrealRounded(bounds.getSize(new THREE.Vector3()).multiplyScalar(.5).toArray()),
      soil,
    });
  }
  // #2650: the pot plants furniture carries (src/watering.js `thing:<fullName>:<back>`: Things.js names a plant
  // 'blomkrukan' unless it has its own name). They stand in their furniture in the export; a plant whose soil was not
  // exported (a web-only or hidden piece) has nothing to darken and is left to the web.
  const inZone = (o) => { for (let p = o; p; p = p.parent) if (atoms.has(p)) return true; return false; };
  for (const t of world.things ?? []) {
    if (t.kind !== 'plant' || !inZone(t.model)) continue;
    const soil = soilRows(t.model, soilIds);
    if (!soil.length) continue;
    const bounds = new THREE.Box3().setFromObject(t.model);
    plants.push({
      id: `thing:${t.fullName ?? t.name ?? 'blomkrukan'}:${t.back}`,
      centreCm: webToUnrealRounded(bounds.getCenter(new THREE.Vector3()).toArray()),
      halfCm: webToUnrealRounded(bounds.getSize(new THREE.Vector3()).multiplyScalar(.5).toArray()),
      soil,
    });
  }
  if (!plants.length) throw Error('Missing living-room watering targets');
  return {
    can: WATERING_CAN_ID,
    capacityMl: ITEMS.wateringCan.capacity,
    initialMl: ITEMS.wateringCan.amount,
    doseMl: WATERING.dose,
    pourSeconds: WATERING.seconds,
    fillSeconds: LIFE.drink.fill,
    wetDarkening: WATERING.soilWet,
    wetRoughness: WATERING.soilRoughness,
    pickMarginCm: WATERING.pickMargin * 100,
    taps: taps.filter(tap => !tap.shower).map(tap => tap.id),
    plants,
  };
}
