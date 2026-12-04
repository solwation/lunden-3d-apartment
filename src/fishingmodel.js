import * as THREE from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { FISHING as F } from './config.js';

const paint = (g, hex) => {
  g = g.index ? g.toNonIndexed() : g;
  g.deleteAttribute('uv');
  const c = new THREE.Color(hex), n = g.attributes.position.count, a = new Float32Array(n * 3);
  for (let i = 0; i < n; i++) { a[i * 3] = c.r; a[i * 3 + 1] = c.g; a[i * 3 + 2] = c.b; }
  g.setAttribute('color', new THREE.BufferAttribute(a, 3));
  return g;
};
export const BUTT = 0.12; // m behind the grip (the origin) the handle ends
/** The rod along −z, the grip (the hand) at the origin: cork handle, reel under it, the tapering blank, a red tip. */
export function rodGeometry() {
  const { length: L, butt, tip, handle, reel } = F.rod, along = (g, z) => g.rotateX(Math.PI / 2).translate(0, 0, z);
  const blank = L - handle;
  return mergeGeometries([
    paint(along(new THREE.CylinderGeometry(0.016, 0.017, handle, 8), BUTT - handle / 2), 0xb98a55),          // the cork handle
    paint(along(new THREE.CylinderGeometry(butt * 1.3, butt * 1.3, 0.05, 8), BUTT - handle - 0.02), 0x2a2d30), // the reel seat
    paint(along(new THREE.CylinderGeometry(tip, butt, blank, 6), BUTT - handle - blank / 2), 0x1f3d2c),       // the blank (radiusTop = the tip end, rotated to −z)
    paint(along(new THREE.CylinderGeometry(tip * 1.6, tip * 1.6, 0.04, 5), BUTT - L + 0.02), 0xc8321f),     // the red tip
    paint(new THREE.BoxGeometry(0.008, 0.035, 0.012).translate(0, -0.03, -0.02), 0x2a2d30),               // the reel's foot
    paint(along(new THREE.CylinderGeometry(reel, reel, 0.04, 10), -0.02).translate(0, -0.03 - reel, 0), 0x3a3f44), // the spinning reel
  ]);
}
export const ROD_TIP = new THREE.Vector3(0, 0, BUTT - F.rod.length);

/** The float: a red cap over a white body with a short antenna, its waterline at y = 0. */
export function floatGeometry() {
  const r = F.float.r;
  return mergeGeometries([
    paint(new THREE.SphereGeometry(r, 8, 3, 0, Math.PI * 2, 0, Math.PI / 2), 0xd8261c),
    paint(new THREE.SphereGeometry(r, 8, 3, 0, Math.PI * 2, Math.PI / 2, Math.PI / 2), 0xf4f1ea),
    paint(new THREE.CylinderGeometry(r * 0.15, r * 0.15, r * 1.6, 4).translate(0, r * 1.6, 0), 0xd8261c),
  ]);
}
