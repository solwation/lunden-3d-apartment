// #3579: where the glasses and bottles of a piece stand in a cabinet with glass doors, when that piece is put away above it: the web's own
// src/showcase.js for every such piece and cabinet, so Unreal (python/furniture_showcase.py) has only a table to read.
import * as THREE from 'three';
import { physicalBounds, within } from '../../src/furnituregroups.js';
import { showcasePlaces } from '../../src/showcase.js';

/** `carry`'s rows [{ h: the holdable, id, grab }] → [{ piece, items, cabinets: [{ piece, at }] }]: `at` is a place in Unreal cm for each item where the
 *  cabinet stands in the export, null for what has no room on its shelves (that falls like everything else). */
export function showcaseRows(world, rows, P) {
  const shelves = world.cupSurfaces.filter((m) => m.userData.showcase), glass = rows.filter(({ h }) => h.kind === 'glass' || h.drink), v = new THREE.Vector3();
  const pieces = world.furniture.movable, cabinets = pieces.filter((q) => shelves.some((m) => within(m, q.object)));
  return pieces.filter((p) => p.object.userData.things?.length).map((p) => {
    const box = physicalBounds(p.object, true).expandByScalar(0.01), mine = glass.filter(({ h }) => box.containsPoint(h.model.getWorldPosition(v)));
    const sized = mine.map(({ h, grab: { half } }) => ({ wide: Math.max(half[0], half[1]) / 50, high: half[2] / 50, bottle: !!h.drink })); // (half, in cm)
    return { piece: p.id, items: mine.map((r) => r.id), cabinets: cabinets.filter((q) => q !== p).map((q) => {
      const own = shelves.filter((m) => within(m, q.object)).map((m) => m.userData.showcase);
      return { piece: q.id, at: showcasePlaces(own, sized).map((at) => { if (!at) return null; v.set(at.x, at.y + 0.001, at.z).applyMatrix4(q.object.matrixWorld); return P(v.x, v.y, v.z).unreal; }) };
    }) };
  }).filter((r) => r.items.length);
}
