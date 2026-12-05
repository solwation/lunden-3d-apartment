import * as THREE from 'three';
import { webToUnreal } from './coordinates.mjs';
import { BLINDS } from '../../src/config.js';

export const COVERINGS_ZONE = 'l1007-window-coverings';
// #2529: positions sampled between the stops. Every pose is an axis scale of either end pose about its box, so
// the native controller interpolates part boxes linearly; 20 steps keep the blind's pleat depth within 0.5 mm.
export const COVERING_STEPS = 20;
const RUNNER_SECONDS = 0.42; // Curtain.step: one runner rattle per 0.42 s while it moves

export function windowCoveringParts(covering) {
  if (covering.kind === 'curtain') return covering.panels.map(({ mesh }) => mesh);
  const [rail] = covering.top.children.filter((mesh) => mesh.material.visible);
  return [covering.fabric, rail];
}

function dimensions(geometry, matrix) {
  const box = new THREE.Box3().setFromBufferAttribute(geometry.getAttribute('position')).applyMatrix4(matrix);
  return { centre: webToUnreal(box.getCenter(new THREE.Vector3()).toArray()),
    half: webToUnreal(box.getSize(new THREE.Vector3()).multiplyScalar(0.5).toArray()).map(Math.abs) };
}

// Sample the real alternate folds. The main level keeps all original nodes, materials and poses.
export function windowCoveringPoses(coverings, nodes, copyGeometry, formatVersion) {
  const root = new THREE.Group();
  root.name = COVERINGS_ZONE;
  root.userData = { id: COVERINGS_ZONE, zone: COVERINGS_ZONE, kind: 'zone', formatVersion };
  // The native builder uses the corresponding imported L1007 material on each alternate mesh.
  const placeholder = new THREE.MeshStandardMaterial({ name: 'window-covering-pose' });
  const rows = [];
  let triangles = 0;
  for (const covering of coverings) {
    const parts = windowCoveringParts(covering), ids = parts.map((part) => nodes.get(part));
    if (!ids.every(Boolean) || !covering.room) throw Error('Missing L1007 window covering parts: ' + covering.id);
    const initial = covering.t;
    if (initial !== 0 && initial !== 1) throw Error('Window covering export starts between stops: ' + covering.id);
    covering.object.updateWorldMatrix(true, true);
    const rests = parts.map((part) => dimensions(part.geometry, part.matrixWorld));
    const grip = covering.kind === 'blind' && covering.top.children.find((mesh) => !mesh.material.visible);
    const gripAtRest = grip && dimensions(grip.geometry, grip.matrixWorld);
    try {
      covering.set(1 - initial);
      covering.object.updateWorldMatrix(true, true);
      const poses = parts.map((part, index) => {
        const pose = new THREE.Mesh(copyGeometry(part.geometry, false), placeholder);
        const id = 'window-covering-' + covering.id + '__' + (index + 1);
        pose.name = id;
        pose.userData = { id, zone: COVERINGS_ZONE, kind: 'interactive', ...(part.castShadow ? {} : { castShadow: false }) };
        part.matrixWorld.decompose(pose.position, pose.quaternion, pose.scale);
        root.add(pose);
        const g = pose.geometry;
        triangles += (g.index?.count ?? g.getAttribute('position').count) / 3;
        const picks = grip && index === 1 ? { restPick: gripAtRest, changePick: dimensions(grip.geometry, grip.matrixWorld) } : {};
        return { original: ids[index], alternate: id, rest: rests[index], change: dimensions(g, part.matrixWorld), ...picks };
      });
      const samples = [];
      for (let step = 0; step <= COVERING_STEPS; step++) {
        covering.set(step / COVERING_STEPS);
        covering.object.updateWorldMatrix(true, true);
        samples.push({ t: step / COVERING_STEPS, cover: covering.cover,
          parts: parts.map((part) => dimensions(part.geometry, part.matrixWorld)),
          ...(grip && { pick: dimensions(grip.geometry, grip.matrixWorld) }),
          ...(covering.kind === 'curtain' && { sound: webToUnreal([covering.panels.at(-1).a, covering.yTop, covering.spec.z]) }) });
      }
      // Blinds.update: the held control moves t at speed / travel per second (a blind's travel is hMax - hMin).
      const travel = covering.travel ?? covering.hMax - covering.hMin, speed = covering.speed ?? BLINDS.speed;
      rows.push({ id: 'window-covering-' + covering.id, webId: covering.id, kind: covering.kind, name: covering.name, level: covering.level,
        room: covering.room, roomNormal: [0, -covering.out, 0], drawn: initial === 1,
        ...(covering.kind === 'curtain' && { materialId: covering.spec.materialId, runnerSeconds: RUNNER_SECONDS }), parts: poses,
        motion: { travel, speed, rate: speed / travel, samples } });
    } finally {
      covering.set(initial);
      covering.object.updateWorldMatrix(true, true);
    }
  }
  return { root, triangles, rows };
}
