// #3482, #3518: the brows of Unreal's figures until Foundry's whole figure is there (#3530). The web's brows are Foundry's own (src/avatarwhiskers.js).
// Unreal's thickness slider is a morph target, which needs the same hairs at every thickness, and Foundry's `growBristles` grows another number of
// them for each. So these hairs, and the soft shade under them in the portrait's mesh, stay as they were. Nothing here is to be improved: remove it then.
import * as T from 'three';
import { faceShapeValue } from '../../src/config.js';
import { jitter } from '../../src/realism-foundry-3d/hair.js';

const HAIRS = 110, REACH = 0.8, smooth = T.MathUtils.smoothstep;
/** One hair from `root` (mm) along `flow`, bowed out from the root and in again towards the tip. */
function blade(out, root, normal, { flow, long, wide, lift, curl, tone }) {
  const first = out.pos.length / 3, v = new T.Vector3(), side = new T.Vector3();
  const lie = new T.Vector3(...flow).addScaledVector(normal, -(flow[0] * normal.x + flow[1] * normal.y + flow[2] * normal.z)).normalize();
  side.crossVectors(lie, normal);
  for (const [t, stand, thin] of [[0, 0, 1], [.5, .62, .8], [1, 1 - curl, 0]]) for (const s of thin ? [-1, 1] : [0]) {
    v.copy(root).addScaledVector(lie, long * t).addScaledVector(normal, .1 + lift * stand).addScaledVector(side, s * wide * thin / 2);
    out.pos.push(v.x / 1000, v.y / 1000, v.z / 1000);
    out.tone.push(tone * (.84 + .3 * t));
    v.copy(normal).addScaledVector(side, s * .5).normalize(); out.nor.push(v.x, v.y, v.z);
  }
  out.index.push(first, first + 1, first + 2, first + 1, first + 3, first + 2, first + 2, first + 3, first + 4);
}

/** Both brows on the assembled head `mesh` (its eyes `eyeX` mm from the middle): { hairs, shade }, each { pos, nor, index }, in the head's frame. */
export function brows(look, mesh, eyeX) {
  const { position } = mesh.geometry.attributes, all = mesh.geometry.index.array, near = [];
  for (let i = 0; i < all.length; i += 3) {
    const tri = [...all.slice(i, i + 3)];
    if (tri.some((n) => position.getY(n) > .002 && position.getY(n) < .032 && position.getZ(n) > .055)) near.push(...tri);
  }
  const geometry = new T.BufferGeometry().setAttribute('position', position).setIndex(near), surface = new T.Mesh(geometry), ray = new T.Raycaster();
  const width = faceShapeValue(look, 'headWidth'), length = faceShapeValue(look, 'headLength'), up = faceShapeValue(look, 'browY'), thick = faceShapeValue(look, 'browThick');
  const hairs = { pos: [], nor: [], tone: [], index: [] }, shade = { pos: [], nor: [], index: [] };
  for (const sign of [-1, 1]) {
    const start = shade.pos.length / 3, rows = [];
    const spot = (t, s) => [sign * width * (eyeX - 14 + 36 * t) / 1000, (.014 + .005 * Math.sin(t * Math.PI) - .004 * t) * length + up
      + s * .0024 * thick * (1 - .8 * t * t) * (.45 + .55 * smooth(t, 0, .2))];
    for (let i = 0; i <= 12; i++) {
      rows.push([-REACH, REACH].map((s) => {
        const [x, y] = spot(i / 12, s);
        ray.set(new T.Vector3(x, y, .2), new T.Vector3(0, 0, -1));
        const z = ray.intersectObject(surface, false)[0]?.point.z ?? .085;
        shade.pos.push(x, y, z + .0007); shade.nor.push(sign * .25 * i / 12, .05, .97);
        return z;
      }));
      const a = start + i * 2;
      if (i) shade.index.push(...(sign === 1 ? [a - 2, a, a + 1, a + 1, a - 1, a - 2] : [a - 2, a + 1, a, a + 1, a - 2, a - 1]));
    }
    for (let i = 0; i < HAIRS; i++) {
      const n = i + (sign > 0 ? 0 : 500), t = jitter(n, 70) ** 1.15 * .96, s = 2 * jitter(n, 71) - 1;
      const row = Math.min(11, Math.floor(t * 12)), u = t * 12 - row, across = (s / REACH + 1) / 2, at = ([p, q]) => p + (q - p) * across;
      const root = new T.Vector3(...spot(t, s), at(rows[row]) * (1 - u) + at(rows[row + 1]) * u + .0006).multiplyScalar(1000);
      const angle = 1.15 * (1 - t) ** 2 - .42 * t + .3 * (jitter(n, 82) - .5);
      blade(hairs, root, new T.Vector3(sign * .25 * t, .05, 1).normalize(), { flow: [sign * Math.cos(angle), Math.sin(angle), 0],
        long: (5.5 - 1.5 * t) * (.7 + .5 * jitter(n, 83)), wide: .5, lift: .5, curl: .4, tone: .7 + .4 * jitter(n, 84) });
    }
  }
  return { hairs: { ...hairs, pos: Float32Array.from(hairs.pos) }, shade };
}
