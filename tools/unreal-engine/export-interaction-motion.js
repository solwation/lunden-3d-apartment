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
    && !other.has(o.name) && !o.pickSurface && !o.coldDrawer); // (#2891: the laundry machines' doors too)
}

/** #2814: the fridge's and the freezer's doors (src/fridge.js Fridge, no Openable: its own swing, `update`) and their cold
 *  drawers (Openables with `coldDrawer`), as storage targets. #2849: a door row names its drawers (`blockedBy`) and the
 *  web's refusal (`blockedText`): it does not shut while one of them is out. The door's use box is its steel slab only, so the things in
 *  its bins stay reachable; a drawer's is its front wall and grip, so the things inside it do. */
export function coldTargets(lids) {
  return lids.filter((f) => f.kind === 'fridge' && f.door).flatMap((f) => [
    { object: f.door, name: f.name, mode: 'hinge', isOpen: f.isOpen, speed: 1.6, pickMeshes: [f.door.children[0]], // Fridge.update: dt * 1.6
      blockers: f.drawers.map((d) => d.object), blockedText: f.blockedText, // #2849: Fridge.blocked, an open drawer keeps the door open
      pose(t) { f.door.rotation.y = f.sign * t * t * (3 - 2 * t) * THREE.MathUtils.degToRad(f.max); } },
    ...f.drawers.map((d) => ({ object: d.object, name: d.name, mode: d.mode, isOpen: d.isOpen, speed: d.speed, pose: (t) => d.pose(t),
      out: d.out, frontDepth: 0.04 })), // its front wall and grip (fridge.js makeDrawer)
  ]);
}

/** #2892: the dishwasher's fold-down door (`diskmaskinen`, an Openable 'flap' with `racks`, src/dishwasher.js buildRacks) and
 *  its two racks (Openable drawers with a `pickSurface`, which storageTargets leaves out), as storage targets. The door names
 *  the racks as its blockers (it does not fold up over a rack that is out, the web's door.blocked); a rack needs the door down
 *  on the web too, which the shut door's own use box gives here (it covers the racks). */
export function dishwasherTargets(lids) {
  const door = lids.find((l) => l instanceof Openable && l.name === 'diskmaskinen' && l.racks);
  if (!door) return [];
  const row = (o, extra = {}) => ({ object: o.object, name: o.name, mode: o.mode, isOpen: o.isOpen, speed: o.speed, out: o.out, pose: (t) => o.pose(t), ...extra });
  return [row(door, { blockers: door.racks.map((r) => r.object), blockedText: 'Skjut in korgarna först' }), ...door.racks.map((r) => row(r))];
}

/** #2640: the microwave's side-hinged door (src/ovens.js ApplianceDoor `mikron`, no Openable: its own swing in `update`,
 *  dt * 2.2, the free edge to -x up to `maxAngle`), as a storage target, so it opens and shuts with E like a cupboard.
 *  #2872: the oven's drop-down door (`ugnen`, hinged at its bottom edge: the top falls towards -x) likewise. */
export function applianceTargets(lids) {
  return lids.filter((l) => l.kind === 'appliance' && ((l.name === 'mikron' && l.cav) || (l.name === 'ugnen' && l.rack))).map((d) => ({
    object: d.door, name: d.name, mode: 'hinge', isOpen: d.isOpen, speed: 2.2,
    pose(t) {
      const e = t * t * (3 - 2 * t) * d.maxAngle;
      if (d.hinge === 'bottom') d.door.rotation.z = e;
      else d.door.rotation.y = -e;
    } }));
}

/** #3229: the hall's key cabinet (src/keycabinet.js KeyCabinet, kind 'keybox', not an Openable): its door swings 110° on its
 *  left edge (update: t eased smoothstep at dt * 2.5). The car key inside stays on the carcass (export-car.js key). */
export function keyCabinetTargets(lids) {
  return lids.filter((l) => l.kind === 'keybox' && l.door && l.key).map((c) => ({
    object: c.door, name: c.name, mode: 'hinge', isOpen: c.isOpen, speed: 2.5,
    pose(t) { c.door.rotation.y = -t * t * (3 - 2 * t) * THREE.MathUtils.degToRad(110); } }));
}

/** #2814: a drawer's use box cut to the `depth` (m) of its front, the side it slides out to (`out`, parent space). */
function frontOnly(o, out, depth) {
  return (b) => {
    const d = out.clone().applyQuaternion(o.quaternion.clone().invert()), k = ['x', 'y', 'z'].reduce((a, c) => (Math.abs(d[c]) > Math.abs(d[a]) ? c : a));
    if (d[k] > 0) b.min[k] = Math.max(b.min[k], b.max[k] - depth);
    else b.max[k] = Math.min(b.max[k], b.min[k] + depth);
  };
}

function pickBox(o, isExported, point, { pickMeshes = null, out = null, frontDepth = 0 } = {}) {
  const pickTrim = frontDepth > 0 ? frontOnly(o, out, frontDepth) : null;
  const bounds = new THREE.Box3(), inverse = o.matrixWorld.clone().invert();
  o.traverseVisible((m) => {
    if (!m.isMesh || !isExported(m) || (pickMeshes && !pickMeshes.includes(m))) return;
    if (!m.geometry.boundingBox) m.geometry.computeBoundingBox();
    bounds.union(m.geometry.boundingBox.clone().applyMatrix4(inverse.clone().multiply(m.matrixWorld)));
  });
  pickTrim?.(bounds);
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
      const pick = pickBox(o, isExported, point, target);
      target.pose(0);
      o.updateWorldMatrix(true, true);
      const closed = position(o), closedRotation = rotation(o);
      target.pose(1);
      o.updateWorldMatrix(true, true);
      const opened = position(o), delta = rotation(o).multiply(closedRotation.invert());
      const blocked = target.blockers ? { blockedBy: target.blockers.map((b) => nodes.get(b)).filter(Boolean), blockedText: target.blockedText } : {};
      // #3352: an open flap that stops the player on the web (its `segments`: the secretary's, the Berdi desk's)
      if (target.blocks || typeof target.segments === 'function') blocked.blocks = true;
      return [{ id, name: target.name, mode: target.mode, initiallyOpen: target.isOpen, seconds: 1 / target.speed,
        closed: point(...closed), open: point(...opened), openRotationDelta: quat(delta), pick, ...blocked }];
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
