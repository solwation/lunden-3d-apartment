import * as THREE from 'three';
import { POWER } from '../../src/config.js';
import { Openable } from '../../src/openables.js';
import { webToUnreal } from './coordinates.mjs';

const quat = (q) => [-q.x, -q.z, -q.y, q.w];
const position = (o) => o.getWorldPosition(new THREE.Vector3());
const rotation = (o) => o.getWorldQuaternion(new THREE.Quaternion());

/** Rigid furniture fronts, by the existing GLB node identity of each source Openable. */
export function storageTargets(lids, furniture = []) {
  const other = new Set(['fönstret', 'brevinkastet', 'diskmaskinen']);
  return [...new Set([...lids, ...furniture])].filter((o) =>
    o instanceof Openable && ['cabinet', 'keybox'].includes(o.kind)
    && !other.has(o.name) && !o.pickSurface && !o.coldDrawer && !o.laundry);
}

function pickBox(o, isExported, point) {
  const bounds = new THREE.Box3(), inverse = o.matrixWorld.clone().invert();
  o.traverseVisible((m) => {
    if (!m.isMesh || !isExported(m)) return;
    if (!m.geometry.boundingBox) m.geometry.computeBoundingBox();
    bounds.union(m.geometry.boundingBox.clone().applyMatrix4(inverse.clone().multiply(m.matrixWorld)));
  });
  if (bounds.isEmpty()) throw Error('Empty pick box for ' + o.name);
  const centre = bounds.getCenter(new THREE.Vector3()).applyMatrix4(o.matrixWorld);
  const half = bounds.getSize(new THREE.Vector3()).multiply(o.getWorldScale(new THREE.Vector3())).multiplyScalar(0.5);
  return { centre: point(...centre), halfCm: webToUnreal(half.toArray()).map(Math.abs), rotation: quat(rotation(o)) };
}

export function storageMotion(targets, nodes, isExported, point) {
  return targets.flatMap((target) => {
    const o = target.object, id = nodes.get(o);
    if (!id) return [];
    const originalPosition = o.position.clone(), originalRotation = o.quaternion.clone();
    try {
      const pick = pickBox(o, isExported, point);
      target.pose(0);
      o.updateWorldMatrix(true, true);
      const closed = position(o), closedRotation = rotation(o);
      target.pose(1);
      o.updateWorldMatrix(true, true);
      const opened = position(o), delta = rotation(o).multiply(closedRotation.invert());
      return [{ id, name: target.name, mode: target.mode, initiallyOpen: target.isOpen, seconds: 1 / target.speed,
        closed: point(...closed), open: point(...opened), openRotationDelta: quat(delta), pick }];
    } finally {
      o.position.copy(originalPosition);
      o.quaternion.copy(originalRotation);
      o.updateWorldMatrix(true, true);
    }
  });
}

/** Sample both of the actual room-switch rocker's local poses without changing the exported state. */
export function switchMotion(control, id, setOn = (on) => { control.room.on = on; }) {
  if (!id) return undefined;
  const original = control.room.on;
  const pose = (on) => {
    setOn(on);
    control.update();
    return rotation(control.rocker);
  };
  try {
    const closed = pose(false), opened = pose(true);
    return { id, exportedOn: original, openRotationDelta: quat(opened.multiply(closed.invert())) };
  } finally {
    pose(original);
  }
}

/** Port the fuse box's pick and spark bounds from src/power.js using the actual EL/C cabinet. */
export function powerMeasurement(cabinet, nodes, storage, point) {
  const { back: [bx, bz], front: [fx, fz], y0, y1, normal, leds } = cabinet.fuse;
  const cabinetId = nodes.get(cabinet.object), ledId = nodes.get(leds);
  if (!storage.some((row) => row.id === cabinetId) || !ledId) throw Error('Missing EL/C cabinet motion or router LEDs');
  const x = fx + normal.x * POWER.pick.out, z = fz + normal.z * POWER.pick.out, y = (y0 + y1) / 2;
  const sparkX = (normal.x ? fx : (bx + fx) / 2) + normal.x * 0.02;
  const sparkZ = (normal.z ? fz : (bz + fz) / 2) + normal.z * 0.02;
  return { cabinet: cabinetId, leds: ledId, normal: [normal.x, normal.z, normal.y],
    pick: { centre: point((bx + x) / 2, y, (bz + z) / 2),
      halfCm: webToUnreal([Math.abs(bx - x) / 2, (y1 - y0) / 2, Math.abs(bz - z) / 2]).map(Math.abs) },
    spark: { position: point(sparkX, y, sparkZ), ...POWER.spark },
    buzz: POWER.buzz, flicker: POWER.flicker, repair: POWER.repair, tinker: POWER.tinker, bang: POWER.bang,
    source: 'src/power.js, src/interior.js buildElCabinet, src/config.js POWER' };
}
