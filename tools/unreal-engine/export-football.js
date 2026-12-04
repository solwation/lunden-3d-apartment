import * as THREE from 'three';
import { FOOTBALL as C } from '../../src/config.js';
import { footballGeometry } from '../../src/footballmodel.js';
import { footballWorld } from '../../src/footballphysics.js';
import { webToUnrealRounded } from './coordinates.mjs';

export const FOOTBALL_BALL_ZONE = 'campus-football-ball';
const BALL_NODE = 'campus_football_ball';
const BALL_MATERIAL = 'campus_football_ball_vc';

export function footballMeasurements(site) {
  const at = (u, v) => {
    const [x, z] = footballWorld(C, u, v);
    return webToUnrealRounded([x, site.ground(x, z), z]);
  };
  return {
    version: 1,
    ball: { zone: FOOTBALL_BALL_ZONE, node: BALL_NODE, radiusCm: C.ballR * 100, homeCm: at(-C.reserveSpacing, 0) },
    pitch: { centreCm: at(0, 0), side: [Math.cos(C.yaw), -Math.sin(C.yaw), 0],
      forward: [Math.sin(C.yaw), Math.cos(C.yaw), 0],
      halfWidthCm: C.width * 50, halfLengthCm: C.length * 50, runoffCm: C.runoff * 100,
      goalHalfOpeningCm: (C.goalWidth / 2 - C.postR - C.ballR) * 100,
      goalDepthCm: C.goalDepth * 100, drawDistanceCm: C.ballDrawDist * 100 },
    play: { footAheadCm: C.footAhead * 100, reachCm: C.reach * 100,
      speedsCm: C.kick.map(speed => speed * 100), decelerationCm: C.friction * 100,
      stopSpeedCm: C.stopSpeed * 100, stepSeconds: C.tickMs / 1000, goalResetSeconds: C.goalResetMs / 1000,
      outResetSeconds: C.outResetMs / 1000, maxGoals: C.maxGoals },
    source: 'src/footballmodel.js footballGeometry; src/config.js FOOTBALL; src/footballphysics.js goalCrossing',
  };
}

export function exportFootballBall(version, nameMaterial) {
  const root = new THREE.Group();
  root.name = FOOTBALL_BALL_ZONE;
  root.userData = { id: FOOTBALL_BALL_ZONE, zone: FOOTBALL_BALL_ZONE, kind: 'zone', formatVersion: version };
  const geometry = footballGeometry();
  const material = nameMaterial(new THREE.MeshStandardMaterial({ color: 0xffffff, vertexColors: true, roughness: .75 }),
    BALL_MATERIAL);
  const mesh = new THREE.Mesh(geometry, material);
  mesh.name = BALL_NODE;
  mesh.userData = { id: BALL_NODE, zone: FOOTBALL_BALL_ZONE, kind: 'interactive',
    source: 'src/footballmodel.js footballGeometry', noCollision: true, materialKeys: [material.name] };
  root.add(mesh);
  return { root, triangles: geometry.getAttribute('position').count / 3 };
}
