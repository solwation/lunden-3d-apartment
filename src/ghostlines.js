import * as THREE from 'three';
import { REARRANGE } from './config.js';

// #3521: the line drawing of a piece being moved in Möblera om (rearrange.js): its sharp and open edges, merged to one geometry.
const cache = new WeakMap(); // source geometry → its edges; a second move of the same piece only merges them

/** The edges of a geometry as [ax, ay, az, bx, by, bz, …] in its own frame: open ones and those bent more than `angles[0]`°, as
 * EdgesGeometry finds them, and the next angles for a body without such edges. Typed arrays instead of a string per corner. */
export function edgesOf(geometry, angles) { const work = findEdges(geometry, angles); let step; while (!(step = work.next()).done); return step.value; }

/** The same a little at a time: `next()` until it is done. */
function* findEdges(geometry, angles = REARRANGE.lines.angles) {
  const p = geometry.attributes.position, index = geometry.index, n = index ? index.count : p.count;
  const seen = cache.get(geometry), version = `${p.version ?? p.data?.version}|${index?.version}|${n}|${geometry.drawRange.start}|${geometry.drawRange.count}|${angles}`;
  if (seen?.version === version && seen.position === p) return seen.edges;
  const from = geometry.drawRange.start, to = Math.min(n, from + geometry.drawRange.count), steps = angles.map((d) => Math.cos(THREE.MathUtils.degToRad(d)));
  if (!geometry.boundingBox) geometry.computeBoundingBox();
  const box = geometry.boundingBox, cell = Math.max(box.min.distanceTo(box.max) * 2e-6, 1e-7);
  // corners at the same place are one corner, whatever their normals and uvs
  let size = 16; while (size < p.count * 2) size *= 2;
  const table = new Int32Array(size).fill(-1), same = new Int32Array(p.count), qx = new Int32Array(p.count), qy = new Int32Array(p.count), qz = new Int32Array(p.count);
  for (let i = 0; i < p.count; i++) {
    if (i % 4096 === 4095) yield;
    const x = qx[i] = Math.round((p.getX(i) - box.min.x) / cell), y = qy[i] = Math.round((p.getY(i) - box.min.y) / cell), z = qz[i] = Math.round((p.getZ(i) - box.min.z) / cell);
    let h = (Math.imul(x, 73856093) ^ Math.imul(y, 19349663) ^ Math.imul(z, 83492791)); h = (h ^ (h >>> 15)) & (size - 1);
    for (;; h = (h + 1) & (size - 1)) { const j = table[h]; if (j < 0) { table[h] = same[i] = i; break; } if (qx[j] === x && qy[j] === y && qz[j] === z) { same[i] = j; break; } }
  }
  size = 16; while (size < (to - from) * 2) size *= 2;
  const lo = new Int32Array(size).fill(-1), hi = new Int32Array(size), normal = new Float32Array(size * 3), closed = new Uint8Array(size), used = [];
  const a = [], b = [], sharp = [], t = [0, 0, 0], emit = (s, e, step) => { a.push(s); b.push(e); sharp.push(step); };
  const body = Int32Array.from(same), root = (i) => { while (body[i] !== i) i = body[i] = body[body[i]]; return i; }; // what hangs together
  for (let i = from; i + 2 < to; i += 3) {
    if ((i - from) % 4098 === 4095) yield;
    for (let k = 0; k < 3; k++) t[k] = same[index ? index.getX(i + k) : i + k];
    const [u, v, w] = t;
    if (u === v || v === w || w === u) continue;
    const ux = p.getX(v) - p.getX(u), uy = p.getY(v) - p.getY(u), uz = p.getZ(v) - p.getZ(u), vx = p.getX(w) - p.getX(u), vy = p.getY(w) - p.getY(u), vz = p.getZ(w) - p.getZ(u);
    let nx = uy * vz - uz * vy, ny = uz * vx - ux * vz, nz = ux * vy - uy * vx; const l = Math.hypot(nx, ny, nz);
    if (!l) continue;
    nx /= l; ny /= l; nz /= l; body[root(v)] = root(u); body[root(w)] = root(u);
    for (let k = 0; k < 3; k++) {
      const s = Math.min(t[k], t[(k + 1) % 3]), e = Math.max(t[k], t[(k + 1) % 3]);
      let h = Math.imul(s, 73856093) ^ Math.imul(e, 19349663); h = (h ^ (h >>> 15)) & (size - 1);
      while (lo[h] >= 0 && (lo[h] !== s || hi[h] !== e || closed[h])) h = (h + 1) & (size - 1);
      if (lo[h] < 0) { lo[h] = s; hi[h] = e; normal[h * 3] = nx; normal[h * 3 + 1] = ny; normal[h * 3 + 2] = nz; used.push(h); continue; }
      closed[h] = 1; // (a third face on the same edge starts over, as in EdgesGeometry)
      const dot = normal[h * 3] * nx + normal[h * 3 + 1] * ny + normal[h * 3 + 2] * nz, step = steps.findIndex((c) => dot <= c);
      if (step >= 0) emit(s, e, step);
    }
  }
  for (const h of used) if (!closed[h]) emit(lo[h], hi[h], 0);
  // A body whose sharp edges do not reach its own ends (a rounded box, a cushion, a globe) shows its softer bends too
  const bodies = new Map(), at = new THREE.Vector3(), size3 = new THREE.Vector3(), reach = new THREE.Vector3();
  const of = (i) => { const r = root(same[i]); let o = bodies.get(r); if (!o) bodies.set(r, o = { all: new THREE.Box3(), edges: steps.map(() => new THREE.Box3()), step: 0 }); return o; };
  yield;
  for (let i = from; i < to; i++) { if (i % 8192 === 8191) yield; const k = index ? index.getX(i) : i; of(k).all.expandByPoint(at.fromBufferAttribute(p, k)); }
  yield;
  for (let i = 0; i < a.length; i++) { const o = of(a[i]).edges[sharp[i]]; o.expandByPoint(at.fromBufferAttribute(p, a[i])); o.expandByPoint(at.fromBufferAttribute(p, b[i])); }
  for (const o of bodies.values()) {
    const got = new THREE.Box3(); o.all.getSize(size3);
    for (o.step = 0; o.step < steps.length; o.step++) { got.union(o.edges[o.step]); got.getSize(reach); if (reach.x >= size3.x * 0.9 && reach.y >= size3.y * 0.9 && reach.z >= size3.z * 0.9) break; }
  }
  yield;
  const out = [];
  for (let i = 0; i < a.length; i++) if (sharp[i] <= of(a[i]).step) out.push(p.getX(a[i]), p.getY(a[i]), p.getZ(a[i]), p.getX(b[i]), p.getY(b[i]), p.getZ(b[i]));
  const edges = new Float32Array(out);
  cache.set(geometry, { version, position: p, edges });
  return edges;
}

/** One line geometry for many meshes: [{ geometry, matrix, instances? }] → their edges in the common frame. */
export function* mergedEdges(parts, limit = REARRANGE.lines.max) {
  const jobs = [], m = new THREE.Matrix4();
  let length = 0;
  for (const { geometry, matrix, instances } of parts) {
    const edges = yield* findEdges(geometry);
    if (!edges.length) continue;
    for (let i = 0; i < (instances?.count ?? 1); i++) {
      const at = matrix.clone();
      if (instances) { instances.getMatrixAt(i, m); at.multiply(m); }
      jobs.push([edges, at.elements]); length += edges.length;
    }
  }
  const out = new Float32Array(length);
  let o = 0;
  for (const [edges, e] of jobs) for (let i = 0; i < edges.length; i += 3) {
    const x = edges[i], y = edges[i + 1], z = edges[i + 2];
    out[o++] = e[0] * x + e[4] * y + e[8] * z + e[12]; out[o++] = e[1] * x + e[5] * y + e[9] * z + e[13]; out[o++] = e[2] * x + e[6] * y + e[10] * z + e[14];
  }
  return new THREE.BufferGeometry().setAttribute('position', new THREE.BufferAttribute(longest(out, limit), 3));
}

/** At most `limit` segments, the longest ones: a plant's thousands of leaves are still a plant with fewer of them. */
function longest(points, limit) {
  const n = points.length / 6;
  if (n <= limit) return points;
  const length = new Float32Array(n);
  for (let i = 0; i < n; i++) length[i] = Math.hypot(points[i * 6] - points[i * 6 + 3], points[i * 6 + 1] - points[i * 6 + 4], points[i * 6 + 2] - points[i * 6 + 5]);
  const least = Float32Array.from(length).sort()[n - limit], out = new Float32Array(limit * 6);
  let k = 0;
  for (let i = 0; i < n && k < limit; i++) if (length[i] >= least) out.set(points.subarray(i * 6, i * 6 + 6), k++ * 6);
  return out.subarray(0, k * 6);
}

const view = new THREE.Vector4(), shear = new THREE.Matrix4(), own = new THREE.Matrix4();

/** The drawing: one geometry drawn a few times. WebGL's lines are one pixel wide, so a dark copy is moved a pixel to either side of
 * the coloured one (readable on a white wall and on a dark floor), and a faint copy shows what stands behind or inside something. */
export class GhostLines extends THREE.Group {
  constructor() {
    super();
    const P = REARRANGE.lines;
    // MeshBasicMaterial, as the preview's fill: lines with it use a program the scene already has (#1586: none is made on a phone)
    const material = (o) => new THREE.MeshBasicMaterial({ transparent: true, depthWrite: false, ...o });
    this.color = material({ opacity: P.opacity }); this.through = material({ opacity: P.through, depthTest: false }); this.dark = material({ color: P.dark, opacity: P.darkOpacity });
    const [x, y] = P.darkOffset;
    for (const [m, dx, dy, order] of [[this.through, 0, 0, 1], [this.dark, x, y, 2], [this.dark, -x, -y, 2], [this.color, 0, 0, 3]]) {
      const lines = new THREE.LineSegments(new THREE.BufferGeometry(), m);
      lines.renderOrder = REARRANGE.lines.order + order; lines.raycast = () => {}; lines.visible = false;
      if (dx || dy) { lines.onBeforeRender = (renderer, scene, camera) => this.shift(lines, renderer, camera, dx, dy); lines.onAfterRender = () => lines.matrixWorld.copy(own); }
      this.add(lines);
    }
  }
  /** Moved (dx, dy) pixels on the screen, equally at every depth: a shear along the view's depth. */
  shift(lines, renderer, camera, dx, dy) {
    own.copy(lines.matrixWorld); renderer.getCurrentViewport(view);
    const e = camera.projectionMatrix.elements; shear.identity();
    shear.elements[8] = -2 * dx / (view.z * e[0]); shear.elements[9] = -2 * dy / (view.w * e[5]);
    lines.matrixWorld.premultiply(camera.matrixWorldInverse).premultiply(shear).premultiply(camera.matrixWorld);
  }
  get geometry() { return this.children[0].geometry; }
  /** The lines of these meshes: found a few ms a frame (`work`), so that picking up a piece never stops a phone. */
  show(parts) { this.empty(); this.job = mergedEdges(parts); this.work(); }
  work(ms = REARRANGE.lines.budget) {
    const until = performance.now() + ms; let step;
    while (this.job) {
      if (!(step = this.job.next()).done) { if (performance.now() >= until) return; continue; }
      this.job = null;
      for (const l of this.children) { l.geometry = step.value; l.visible = true; }
    }
  }
  empty() {
    this.job = null; this.geometry.dispose();
    const none = new THREE.BufferGeometry();
    for (const l of this.children) { l.geometry = none; l.visible = false; }
  }
  tint(color) { this.color.color.set(color); this.through.color.set(color); }
}
