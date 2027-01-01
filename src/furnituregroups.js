import * as THREE from 'three';
import { REARRANGE } from './config.js';

const V = THREE.Vector3;
export const shown = (o) => { for (; o; o = o.parent) if (!o.visible) return false; return true; };
export const within = (o, root) => { for (; o; o = o.parent) if (o === root) return true; return false; };
// Actual solid geometry, excluding invisible targets and light overlays (notably TV Ambilight).
export function physicalBounds(root, hiddenRoot = false) {
  const visible = o => { for (; o && o !== root; o = o.parent) if (!o.visible) return false; return true; };
  root.updateWorldMatrix(true, true);
  const bounds = new THREE.Box3();
  root.traverse(o => {
    if (!o.isMesh || !(hiddenRoot ? visible(o) : shown(o)) || o.userData.surface !== undefined) return;
    const materials = Array.isArray(o.material) ? o.material : [o.material];
    if (materials.every(m => m.blending === THREE.AdditiveBlending || m.blending === THREE.CustomBlending)) return;
    if (o.isInstancedMesh) { o.computeBoundingBox(); bounds.union(o.boundingBox.clone().applyMatrix4(o.matrixWorld)); }
    else { o.geometry.computeBoundingBox(); bounds.union(o.geometry.boundingBox.clone().applyMatrix4(o.matrixWorld)); }
  });
  return bounds;
}

// Test both rectangles' axes. A wall or another piece can be flush with a
// rotated bed without obstructing it. Only a positive overlap blocks a swap.
function separate(a, r, b, s) {
  const relative = a.matrixWorld.clone().invert().multiply(b.matrixWorld);
  const corners = [[s.x0,s.z0],[s.x0,s.z1],[s.x1,s.z0],[s.x1,s.z1]]
    .map(([x,z]) => new V(x,0,z).applyMatrix4(relative));
  return corners.every(p => p.x <= r.x0 + 1e-6) || corners.every(p => p.x >= r.x1 - 1e-6)
    || corners.every(p => p.z <= r.z0 + 1e-6) || corners.every(p => p.z >= r.z1 - 1e-6);
}
/** Do the footprints `rs` of a and `ss` of b (their own frames) lie over each other anywhere? */
export const overlaps = (a, rs, b, ss) => rs.some(r => ss.some(s => !separate(a, r, b, s) && !separate(b, s, a, r)));

// Geometry-only support queries, shared with the Unreal export of the default arrangement.
export class FurnitureGroups {
  constructor(world, carryables) {
    this.world = world;
    this.pieces = world.furniture.movable;
    this.carryables = carryables;
  }
  supports(piece) {
    if (piece.item.type === 'rug' || piece.picture) return [];
    return [...this.world.furniture.surfaces, ...(this.world.furniture.rearrangeSurfaces ?? [])].filter((s) => within(s, piece.object) && shown(s.parent)).map((s) => new THREE.Box3().setFromObject(s));
  }
  onTop(o, surfaces) {
    if (!surfaces.length) return false;
    o.updateWorldMatrix(true, true);
    const b = physicalBounds(o), c = b.getCenter(new V()), origin = new V().setFromMatrixPosition(o.matrixWorld);
    const inside = (s, p) => p.x >= s.min.x && p.x <= s.max.x && p.z >= s.min.z && p.z <= s.max.z;
    // Tall/asymmetric plants can overhang: their base origin still rests on the support.
    return surfaces.some((s) => Math.abs(b.min.y - s.max.y) < REARRANGE.supportGap
      && (inside(s, c) || (Math.abs(origin.y - b.min.y) < REARRANGE.supportGap && inside(s, origin))));
  }
  /** A pot plant (#3492): its own place counts, also while it is in a hand. */
  standsOn(p, surfaces) {
    const { x, y, z } = p.holdable.home.pos;
    return surfaces.some((s) => Math.abs(y - s.max.y) < REARRANGE.supportGap && x >= s.min.x && x <= s.max.x && z >= s.min.z && z <= s.max.z);
  }
  groupFor(piece) {
    const group = [piece];
    for (let i = 0; i < group.length; i++) {
      const surfaces = this.supports(group[i]);
      for (const p of this.pieces) if (!group.includes(p) && p.level === piece.level && !p.picture && !p.object.userData.mount?.hung && (p.holdable ? !p.stored && this.standsOn(p, surfaces) : shown(p.object) && this.onTop(p.object, surfaces))) group.push(p);
    }
    return group;
  }
  looseOn(piece) {
    const surfaces = this.supports(piece);
    return this.carryables().filter((h) => h.model && !h.held && !h.broken && shown(h.model) && !within(h.model, piece.object)
      && (!h.item || h.item.place.at === 'world')
      && (this.onTop(h.model, surfaces) || (!h.placed && h.furnitureHome && within(h.furnitureHome, piece.object))));
  }
}
