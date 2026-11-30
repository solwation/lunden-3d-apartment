import * as THREE from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { SHOWER_SPRAY as S } from './config.js';

// Transparent breaks travel along each jet, without a solid cone between nozzles.
export const sprayTex = (() => {
  const c = document.createElement('canvas'); c.width = 8; c.height = 128;
  const g = c.getContext('2d'), fade = g.createLinearGradient(0, 0, 0, 128);
  for (const [at, alpha] of [[0, 0], [.12, .9], [.5, .55], [.72, 0], [1, 0]]) fade.addColorStop(at, `rgba(255,255,255,${alpha})`);
  g.fillStyle = fade; g.fillRect(0, 0, 8, 128);
  const t = new THREE.CanvasTexture(c); t.wrapS = t.wrapT = THREE.RepeatWrapping;
  return t;
})();
const sprayMat = new THREE.MeshStandardMaterial({ color: 0xe2f3fa, map: sprayTex,
  transparent: true, opacity: S.opacity, roughness: .2, depthWrite: false });

function showerJets(spec, drop) {
  const down = new THREE.Vector3(...spec.dir).normalize();
  const across = new THREE.Vector3(0, 0, 1).cross(down).normalize();
  const side = new THREE.Vector3().crossVectors(down, across).normalize();
  const parts = [];
  for (let i = 0; i < S.jets; i++) {
    // Golden-angle disk fills the head, rather than outlining a hollow waterfall.
    const a = i * Math.PI * (3 - Math.sqrt(5)), r = Math.sqrt((i + .5) / S.jets);
    const radial = across.clone().multiplyScalar(Math.cos(a)).addScaledVector(side, Math.sin(a));
    const start = radial.clone().multiplyScalar(spec.r * S.headInset * r);
    const end = down.clone().multiplyScalar(drop / -down.y).addScaledVector(radial, S.spread * r);
    end.y = -drop; // Every tilted jet reaches the basin plane, including its radial offset.
    const middle = start.clone().lerp(end, .5);
    middle.y += S.bend * Math.hypot(end.x - start.x, end.z - start.z);
    const curve = new THREE.QuadraticBezierCurve3(start, middle, end);
    const geo = new THREE.TubeGeometry(curve, S.segments, S.radius, S.sides, false);
    const uv = geo.attributes.uv;
    // TubeGeometry's u follows the length; make v carry downward texture motion.
    for (let j = 0; j < uv.count; j++) uv.setXY(j, uv.getY(j), uv.getX(j) * S.repeats + i * .618);
    parts.push(geo);
  }
  const geometry = mergeGeometries(parts);
  for (const part of parts) part.dispose();
  return geometry;
}

export function showerStream(spec) {
  const drop = Math.max(0.05, spec.pos[1] - spec.basin);
  return new THREE.Mesh(showerJets(spec, drop), sprayMat);
}
