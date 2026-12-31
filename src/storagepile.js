import * as THREE from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { STORAGE_PILE as P } from './config.js';
import { plainGeometry } from './pieceproxy.js';

// The heap in our cage in the basement (#3481): everything in Förrådet, higgledy-piggledy. Only to look at: no targets, nothing to
// pick up. It is built when somebody comes near, a piece a frame, into one mesh in the cage's own fluorescent light (garage.js),
// and lies the same way every time: each piece's place follows from its id and from what was put there before it.
const V = THREE.Vector3;
const hash = (s) => { let h = 2166136261; for (const c of s) h = Math.imul(h ^ c.charCodeAt(0), 16777619); return (h >>> 0) % 2147483646 + 1; };
const random = (seed) => () => (seed = (seed * 16807) % 2147483647) / 2147483647;

/** Where each piece lies: `items` [{ id, size }] in the order they were put away, `room` { x0, x1, z0, z1, floor, top }.
 * → [{ position, quaternion, scale }]; every turned box stays inside the room. */
export function heap(items, room) {
  const cell = 0.1, W = room.x1 - room.x0, D = room.z1 - room.z0, H = room.top - room.floor, nx = Math.ceil(W / cell), nz = Math.ceil(D / cell), high = new Float32Array(nx * nz);
  const axis = new V(), out = [];
  const under = (cx, cz, ex, ez, set) => { // the middle of its plan box: corners may hang over the edge of something
    let top = 0;
    for (let i = Math.max(0, Math.floor((cx - ex * 0.35) / cell)); i <= Math.min(nx - 1, Math.floor((cx + ex * 0.35) / cell)); i++)
      for (let k = Math.max(0, Math.floor((cz - ez * 0.35) / cell)); k <= Math.min(nz - 1, Math.floor((cz + ez * 0.35) / cell)); k++) if (set === undefined) top = Math.max(top, high[i * nz + k]); else high[i * nz + k] = Math.max(high[i * nz + k], set);
    return top;
  };
  for (const { id, size } of items) {
    const R = random(hash(id)); R(); R();
    let best = null;
    for (let k = 0; k < 9; k++) {
      const lie = [[0, 0], [Math.PI / 2, 0], [0, Math.PI / 2], [Math.PI, 0]][Math.floor(R() * 4)], tilt = (P.tilt[0] + R() * (P.tilt[1] - P.tilt[0])) * (R() < 0.5 ? -1 : 1), turn = R() * Math.PI * 2;
      const q = new THREE.Quaternion().setFromAxisAngle(axis.set(0, 1, 0), turn).multiply(new THREE.Quaternion().setFromAxisAngle(axis.set(Math.cos(turn), 0, Math.sin(turn)), tilt)).multiply(new THREE.Quaternion().setFromEuler(new THREE.Euler(lie[0], 0, lie[1])));
      const e = new V();
      for (let i = 0; i < 4; i++) { const c = new V(size.x * (i & 1 ? 1 : -1), size.y * (i & 2 ? 1 : -1), size.z).applyQuaternion(q); e.set(Math.max(e.x, Math.abs(c.x)), Math.max(e.y, Math.abs(c.y)), Math.max(e.z, Math.abs(c.z))); }
      const scale = Math.min(1, W / e.x, D / e.z, H / e.y);
      if (!best || scale > best.scale + 0.001) best = { q, e: e.multiplyScalar(scale), scale };
    }
    const { q, e, scale } = best;
    let spot = null;
    for (let k = 0; k < 10; k++) { const x = e.x / 2 + R() * (W - e.x), z = e.z / 2 + R() * (D - e.z), y = under(x, z, e.x, e.z); if (!spot || y < spot.y) spot = { x, z, y }; }
    const y = Math.min(Math.max(0, spot.y - P.sink * e.y), H - e.y);
    under(spot.x, spot.z, e.x, e.z, y + e.y * 0.8);
    out.push({ position: new V(room.x0 + spot.x, room.floor + y + e.y / 2, room.z0 + spot.z), quaternion: q, scale });
  }
  return out;
}

export class StoragePile {
  /** garage: its cage, light and materials; pieces(): what is in Förrådet, the last one first. */
  constructor({ garage, renderer, pieces, lowMemory = false }) {
    Object.assign(this, { garage, renderer, pieces, key: null, work: null, plain: new Map(), budget: lowMemory ? P.triangles.phone : P.triangles.computer });
    const c = garage.ourCage, front = c.front === 'n';
    this.room = { x0: c.x0 + P.wall, x1: c.x1 - P.wall, z0: front ? c.z0 + P.doorway : c.z0 + P.wall, z1: front ? c.z1 - P.wall : c.z1 - P.doorway, floor: garage.floorY, top: garage.floorY + P.height };
    this.at = new V((c.x0 + c.x1) / 2, garage.floorY + 1, (c.z0 + c.z1) / 2);
    this.area = garage.cageArea(c);
    this.group = new THREE.Group(); this.group.name = 'storage pile'; this.area.group.add(this.group);
    this.shown = [];
  }
  /** The heap is in the way as a block, never the metre inside the door. */
  segments() {
    if (!this.shown.length) return [];
    const { x0, x1, z0, z1 } = this.room, front = this.garage.ourCage.front === 'n' ? z0 : z1;
    return [[x0, front, x1, front]];
  }
  clear() { for (const m of [...this.group.children]) { this.group.remove(m); m.geometry.dispose(); if (m.userData.own) m.material.dispose(); } this.shown = []; }
  update(camera) {
    const near = this.garage.object.visible && this.area.group.visible && camera.position.distanceTo(this.at) < P.near;
    this.group.visible = near;
    if (!near) return;
    const pieces = this.pieces(), key = pieces.map((p) => `${p.id}:${p.revision}`).join();
    if (key !== this.key) { this.key = key; const [one, all] = this.budget, most = Math.max(200, Math.min(one, 2 ** Math.floor(Math.log2(all / Math.max(1, pieces.length))))); if (most !== this.most) { this.most = most; this.plain.clear(); } this.work = { pieces: [...pieces].reverse(), i: 0 }; for (const k of this.plain.keys()) if (!pieces.some((p) => p.id === k)) this.plain.delete(k); }
    if (this.work) {
      const { pieces: list, i } = this.work;
      if (i < list.length) { const p = list[i]; this.work.i++; if (this.plain.get(p.id)?.revision !== p.revision) this.plain.set(p.id, { revision: p.revision, ...plainGeometry(this.renderer, p, this.most) }); }
      else { this.build(list.filter((p) => this.plain.get(p.id)?.geometry)); this.work = null; }
    }
    const lit = this.area.mats.shell.color;
    for (const m of this.group.children) if (m.userData.own) m.material.color.copy(m.userData.own).multiply(lit);
  }
  build(list) {
    this.clear();
    if (!list.length) return;
    const items = list.map((p) => ({ id: p.id, size: this.plain.get(p.id).size })), lies = heap(items, this.room), solid = [], m = new THREE.Matrix4();
    const light = (g) => { // the cage's tubes from above, darker down in the heap; into the vertex colours like everything else there
      const pos = g.attributes.position, n = g.attributes.normal, col = g.attributes.color ?? new THREE.BufferAttribute(new Float32Array(pos.count * 3).fill(1), 3);
      for (let i = 0; i < pos.count; i++) { const k = this.garage.lightAt(pos.getX(i), pos.getY(i), pos.getZ(i)) * (0.6 + 0.2 * n.getY(i) + 0.09 * n.getX(i) - 0.11 * n.getZ(i)) * (0.7 + 0.3 * Math.min(1, (pos.getY(i) - this.room.floor) / 0.8)); col.setXYZ(i, col.getX(i) * k, col.getY(i) * k, col.getZ(i) * k); }
      g.setAttribute('color', col); g.deleteAttribute('normal'); return g;
    };
    list.forEach((p, i) => {
      const { geometry, prints } = this.plain.get(p.id), { position, quaternion, scale } = lies[i];
      m.compose(position, quaternion, new V(scale, scale, scale));
      if (geometry.attributes.position.count) solid.push(light(geometry.clone().applyMatrix4(m)));
      for (const print of prints) {
        const g = print.geometry.clone().applyMatrix4(m); if (!g.attributes.normal) g.computeVertexNormals(); g.deleteAttribute('color');
        const mesh = new THREE.Mesh(light(g), new THREE.MeshBasicMaterial({ map: print.map, vertexColors: true, side: THREE.DoubleSide }));
        mesh.userData.own = print.colour; mesh.raycast = () => {}; this.group.add(mesh);
      }
    });
    if (solid.length) { const mesh = new THREE.Mesh(mergeGeometries(solid), this.area.mats.shell); mesh.raycast = () => {}; this.group.add(mesh); for (const g of solid) g.dispose(); }
    this.shown = list.map((p) => p.id);
  }
}
