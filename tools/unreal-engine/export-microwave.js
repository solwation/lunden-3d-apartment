// #2640: L1007's microwave for Unreal (src/microwave.js, src/ovens.js buildOvens `mikron`). The door is a storage row
// (export-interaction-motion.js applianceTargets) and the cabinet, panel, buttons and turntable are already exported with
// the kitchen, so this writes rows only: the panel's start / stop box, the time button's box, the display's place, the
// turntable's spot and the cavity box a plate is put in through, the presets and the web's refusal texts; #2934: the cavity
// lamp's box and glow (src/ovens.js ApplianceDoor update: emissiveIntensity 1.1 while lit) and the door's black pane, which
// glows through its mesh while it heats (#3175, src/microwave.js litPane), its box with the door shut.
import * as THREE from 'three';
import { MICROWAVE } from '../../src/config.js';
import { webToUnrealRounded } from './coordinates.mjs';

const at = (v) => webToUnrealRounded(v.toArray());
const half = (size) => webToUnrealRounded(size.clone().multiplyScalar(0.5).toArray()).map(Math.abs);
const boxRow = (box) => ({ centre: at(box.getCenter(new THREE.Vector3())), halfCm: half(box.getSize(new THREE.Vector3())) });

/** door: the microwave's ApplianceDoor (world.lids, with `cav`); doorId: its exported storage id; plates: the stored plates' ids. */
export function microwaveRows(door, doorId, plates) {
  const cav = door?.cav;
  if (!cav || !doorId) throw Error('Missing the L1007 microwave or its exported door');
  if (!plates.length) throw Error('Missing the stored plates for the microwave');
  const parts = cav.parts;
  parts.updateWorldMatrix(true, true);
  const local = (x, y, z) => new THREE.Vector3(x, y, z).applyMatrix4(parts.matrixWorld);
  const display = parts.children.find((m) => m.isMesh && m.material?.map === cav.screenTex);
  if (!display) throw Error('Missing the microwave display');
  const lamp = parts.children.find((m) => m.isMesh && m.material === cav.lampMat);
  if (!lamp) throw Error('Missing the microwave lamp');
  if (!cav.pane) throw Error('Missing the microwave door pane');
  cav.pane.updateWorldMatrix(true, false); // (the door hangs on its own pivot, outside `parts`; exported shut)
  const panel = new THREE.Box3().setFromObject(cav.panel), time = new THREE.Box3().setFromObject(cav.timeBtn);
  // the cavity's pick volume as src/microwave.js builds it (centre cav.y + h/2 - 0.02; across x the cavity's width)
  const cavity = new THREE.Box3().setFromCenterAndSize(local(cav.x, cav.y + cav.h / 2 - 0.02, cav.z), new THREE.Vector3(cav.w, cav.h, cav.d));
  const normal = new THREE.Vector3(0, 0, 1).applyQuaternion(display.getWorldQuaternion(new THREE.Quaternion()));
  const size = display.geometry.parameters;
  return {
    door: doorId, plates,
    panel: boxRow(panel), time: boxRow(time), cavity: boxRow(cavity),
    turntable: at(local(cav.x, cav.y, cav.z)),
    lamp: { ...boxRow(new THREE.Box3().setFromObject(lamp)), colour: '#' + cav.lampMat.emissive.getHexString(), intensity: 1.1 },
    pane: boxRow(new THREE.Box3().setFromObject(cav.pane)),
    display: { location: at(display.getWorldPosition(new THREE.Vector3())), normal: [normal.x, normal.z, normal.y].map((n) => Math.round(n * 1e4) / 1e4),
      widthCm: Math.round(size.width * 1e4) / 100, heightCm: Math.round(size.height * 1e4) / 100,
      running: '#7dff9a', idle: '#4fd0ff' },
    presets: MICROWAVE.presets, clock: MICROWAVE.clock, preset: 1, heat: MICROWAVE.heat,
    texts: { shut: 'Stäng luckan först', power: 'Strömmen är borta', empty: 'Ställ in en tallrik först', full: 'Det står redan en tallrik i mikron',
      running: 'Mikron är igång', stopFirst: 'Stoppa mikron först', plateFirst: 'Lägg maten på en tallrik först', done: 'End' },
    source: 'src/microwave.js, src/ovens.js buildOvens (mikron, cav, microLamp), ApplianceDoor update (the lamp), src/microwave.js litPane (#3175), src/keep.js (the door is an openable; the microwave itself is not kept), src/config.js MICROWAVE',
  };
}
