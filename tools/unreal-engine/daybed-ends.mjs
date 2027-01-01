// #3525. The daybed's bedding, for its pillow end (#3523, src/furniture.js daybed): what changes ends with the `head` choice, read
// from the web's own model. furniture-shapes.mjs writes it to furniture-shapes.json, for the launcher (how far each part moves) and
// for the build (python/furniture_shape.py, which finds the exported parts by it).
import assert from 'node:assert/strict';
import { FURNITURE } from '../../src/config.js';
import { sheet } from './desk-corner.mjs';

/** `work` with a page whose pictures are never painted: only shapes and places are read here. */
function withPage(work) {
  const before = globalThis.document;
  globalThis.document = { createElement: sheet };
  const after = () => { if (before) globalThis.document = before; else delete globalThis.document; };
  let result;
  try { result = work(); } catch (error) { after(); throw error; }
  if (result instanceof Promise) return result.finally(after);
  after();
  return result;
}
const { buildPiece } = await withPage(() => import('../../src/furniture.js')); // (draws as it loads)
const round = (x) => Math.round(x * 1e4) / 1e4 + 0;

export function ends() {
  return withPage(() => {
    const bed = buildPiece(FURNITURE.find((item) => item.type === 'daybed')), { variant, materialSurfaces } = bed.userData, [right] = bed.userData.rest.spots;
    const home = new Map(bed.children.map((o) => [o, o.position.clone()]));
    variant.apply('left');
    const [left] = bed.userData.rest.spots, moved = bed.children.filter((o) => !o.position.equals(home.get(o)));
    // the game only mirrors: every part and the place to lie cross the middle, and nothing else changes
    for (const o of moved) assert.ok(o.isMesh && o.position.x === -home.get(o).x && o.position.y === home.get(o).y && o.position.z === home.get(o).z, 'the bedding only changes ends');
    assert.ok(left.x === -right.x && left.dir[0] === -right.dir[0] && left.y === right.y && left.z === 0 && right.z === 0, 'the place to lie only changes ends');
    variant.apply('original');
    const linen = [];
    for (const surface of materialSurfaces) {
      const worn = moved.map((o) => o.material.color.getHex());
      surface.apply('upholstery-olive');
      moved.forEach((o, i) => { if (o.material.color.getHex() !== worn[i]) linen.push({ surface: surface.id, x: round(o.position.x) }); });
      surface.apply('original');
    }
    assert.equal(linen.length, moved.length, 'every part that moves wears one of the bed\'s surfaces');
    return { linen };
  });
}
