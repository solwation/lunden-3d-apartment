// A piece that can be rebuilt from its chosen options (#3484): the `variant` rearrange.js applies and saves for everyone.
// The furniture builder makes the new shape with its own cushions, seats, tops and footprint, and all of it takes the old one's place.
import { configForm, validConfig } from './piececonfig.js';
import { buildPiece, surfaceBox } from './furniture.js';
import { restTarget } from './rest.js';

const KEYS = ['footprint', 'rest', 'surfaces', 'materialSurfaces'];

/** `ready(object)`: the flat's lights reach the new parts before they are first drawn. */
export function installShape(piece, world, ready) {
  const object = piece.object, data = object.userData, target = data.interact, form = configForm(piece.id);
  const lists = [world.furniture.surfaces, world.cupSurfaces];
  const boxes = object.children.filter((o) => o.userData.surface !== undefined);
  const original = { parts: object.children.filter((o) => !boxes.includes(o)), boxes, ...Object.fromEntries(KEYS.map((k) => [k, data[k]])) };
  const taken = []; // who keeps a seat, by its number (Santa on the sofa)
  let now = original;
  function make(choice) {
    const built = buildPiece({ ...piece.item, config: form.decode(choice) }), boxes = [];
    for (const r of built.userData.surfaces ?? []) surfaceBox(r, boxes);
    ready?.(built);
    for (const m of built.children) m.traverse((o) => { o.userData.door ??= target; });
    return { parts: [...built.children], boxes: [...new Set(boxes)], own: true, ...Object.fromEntries(KEYS.map((k) => [k, built.userData[k]])) };
  }
  function release(shape) { // the original's parts are shared and stay
    if (!shape.own) return;
    const own = new Set(shape.materialSurfaces?.flatMap((s) => s.materials()));
    for (const part of shape.parts) part.traverse((m) => { if (m.isMesh) { m.geometry.dispose(); if (own.has(m.material)) m.material.dispose(); } });
  }
  data.variant = {
    surface: 'variant', choice: 'original', form,
    apply(choice) {
      if (!validConfig(piece.id, choice)) choice = 'original';
      if (choice === this.choice) return false;
      const next = choice === 'original' ? original : make(choice);
      object.remove(...now.parts, ...now.boxes); release(now);
      object.add(...next.parts, ...next.boxes);
      for (const list of lists) for (const box of now.boxes) for (let i; (i = list.indexOf(box)) !== -1;) list.splice(i, 1);
      for (const list of lists) list.push(...next.boxes);
      for (const key of KEYS) data[key] = next[key];
      now = next;
      if (target) {
        object.rotation.reorder('YXZ'); // (restTarget reads rotation.y; XYZ folds a saved half-turn into X and Z)
        const { x, y, z } = object.position, placed = restTarget(object, { x, z, level: piece.level }, y);
        target.spots.forEach((s, i) => { if (s.taken) taken[i] = s.taken; });
        placed.spots.forEach((s, i) => { const by = taken[i] ?? taken.at(-1); if (by) s.taken = by; });
        target.spots.splice(0, target.spots.length, ...placed.spots);
      }
      this.choice = choice;
      return true;
    },
  };
}
