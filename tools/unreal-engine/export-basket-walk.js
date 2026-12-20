// #3217 (part of #3007): where the basketball counts as out for Unreal, from the web's own Basketball.isWalkable
// (src/basket.js, #1036) on the export's world with its garage and stairwells (main.js sets world.garage and world.core).
// The web asks it every frame for the ball's centre; here it is sampled over BASKET.return.outBounds on a grid of `CELL` m
// (plan) by `STEP` m (height) from `Y0` up to `Y1` m, and the cells merged into boxes (export-player.js mergeCells):
// code 1 = out (isWalkable(c, false) is false), code 2 = out only for a resting ball (isWalkable(c, true) is false). Above
// Y1 nothing is out (no block, roof or ground rule reaches it; a ball never rests that high). Outside outBounds the
// Unreal controller answers itself (out). python/basket_flight.py WebOut looks a point up in these boxes.
import { mergeCells } from './export-player.js';
import { webToUnreal } from './coordinates.mjs';

export const CELL = 0.5, STEP = 0.25, Y0 = -15, Y1 = 40;
const r1 = (v) => Math.round(v * 10) / 10 + 0;

/** { cell, step, y0, y1, boxes: [[minX, minY, minZ, maxX, maxY, maxZ] (Unreal cm), …], codes: [1|2, …], counts, ms }. */
export function basketWalk(ball, world, extra, bounds) {
  const t0 = performance.now();
  const host = { world: Object.assign(Object.create(world), { core: extra.core ?? world.core, garage: extra.garage ?? world.garage }) };
  const walkable = (c, resting) => ball.isWalkable.call(host, c, resting);
  const nx = Math.round((bounds.x1 - bounds.x0) / CELL), nz = Math.round((bounds.z1 - bounds.z0) / CELL), ny = Math.round((Y1 - Y0) / STEP);
  const codes = new Int8Array(nx * nz * ny).fill(-1), c = { x: 0, y: 0, z: 0 }, counts = { 1: 0, 2: 0 };
  for (let k = 0; k < ny; k++) for (let j = 0; j < nz; j++) for (let i = 0; i < nx; i++) {
    c.x = bounds.x0 + (i + 0.5) * CELL; c.y = Y0 + (k + 0.5) * STEP; c.z = bounds.z0 + (j + 0.5) * CELL;
    const code = !walkable(c, false) ? 1 : !walkable(c, true) ? 2 : -1;
    if (code > 0) { codes[(k * nz + j) * nx + i] = code; counts[code]++; }
  }
  const boxes = [], out = [];
  const merged = mergeCells(codes, nx, nz, ny);
  for (const b of merged) {
    const a = webToUnreal([bounds.x0 + b.i0 * CELL, Y0 + b.k0 * STEP, bounds.z0 + b.j0 * CELL]);
    const z = webToUnreal([bounds.x0 + b.i1 * CELL, Y0 + b.k1 * STEP, bounds.z0 + b.j1 * CELL]);
    boxes.push([0, 1, 2].map((n) => r1(Math.min(a[n], z[n]))).concat([0, 1, 2].map((n) => r1(Math.max(a[n], z[n])))));
    out.push(b.c);
  }
  // probes for test_basketball.py: the first cell of a few boxes of each code, and a resting ball on each walkable roof
  // (not the backdrop's bld- roofs) inside the bounds, with the web's own answers there
  const probes = [], probe = (kind, x, y, z) => probes.push({ kind, at: webToUnreal([x, y, z]).map(r1), out: !walkable({ x, y, z }, false), outResting: !walkable({ x, y, z }, true) });
  for (const code of [1, 2]) merged.filter((b) => b.c === code).slice(0, 6)
    .forEach((b) => probe(`code ${code}`, bounds.x0 + (b.i0 + 0.5) * CELL, Y0 + (b.k0 + 0.5) * STEP, bounds.z0 + (b.j0 + 0.5) * CELL));
  for (const r of world.roofs?.surfaces ?? []) {
    if (String(r.id ?? '').startsWith('bld-') || typeof r.y !== 'number' || r.r != null) continue;
    const x = (r.x0 + r.x1) / 2, z = (r.z0 + r.z1) / 2;
    if (x > bounds.x0 && x < bounds.x1 && z > bounds.z0 && z < bounds.z1 && probes.filter((p) => p.kind.startsWith('roof')).length < 4) probe(`roof ${r.id}`, x, r.y + 0.12, z);
  }
  return { cell: CELL, step: STEP, y0: Y0, y1: Y1, bounds, boxes, codes: out, counts, probes, ms: Math.round(performance.now() - t0),
    source: 'src/basket.js#Basketball.isWalkable' };
}
