import * as THREE from 'three';
import { SITE, ELEVATION } from './config.js';
import { polygonCutter } from './polygoncut.js';

// The roads round Kv. Lunden (SITE.roads, #257): a road is a rectangle (`x0 x1 z0 z1`), a centre line (`path`: [x, z, r]
// points, the corner at a point rounded to an arc of radius r; `w` = the width at each point, interpolated along the
// road) or a set of `fillets` (asphalt filling a square corner between two road edges up to a quarter circle).
// Pure geometry: surroundings.js and street.js build the meshes, with their own ground height.

const TRIM_STEP = 0.25; // m: #1341, the pieces a footpath strip is cut into where it meets a road (pathStrip `trim`)
const STEP = 1.5; // m between the samples of a straight stretch (arcs: ~1 m)

/** Dense samples of a path road: { x, z, w, nx, nz, s } — (nx, nz) = the right-hand normal (+ = right of the
 * direction of travel along the path), s = distance along the centre line. Cached on the road object. */
export function samples(road) {
  if (road._samples) return road._samples;
  const P = road.path, W = Array.isArray(road.w) ? road.w : P.map(() => road.w);
  const pts = []; // { x, z, anchor: index of the control point it stands for (its arc's middle) }
  const dir = (a, b) => { const dx = b[0] - a[0], dz = b[1] - a[1], l = Math.hypot(dx, dz); return [dx / l, dz / l]; };
  let cur = [P[0][0], P[0][1]];
  pts.push({ x: cur[0], z: cur[1], anchor: 0 });
  const line = (to) => {
    const l = Math.hypot(to[0] - cur[0], to[1] - cur[1]), n = Math.max(1, Math.ceil(l / STEP));
    for (let k = 1; k <= n; k++) pts.push({ x: cur[0] + ((to[0] - cur[0]) * k) / n, z: cur[1] + ((to[1] - cur[1]) * k) / n });
    cur = to;
  };
  for (let i = 1; i < P.length; i++) {
    const r = P[i][2] || 0;
    if (i === P.length - 1 || !r) { line([P[i][0], P[i][1]]); pts[pts.length - 1].anchor = i; continue; }
    const d1 = dir(P[i - 1], P[i]), d2 = dir(P[i], P[i + 1]);
    const turn = d1[0] * d2[1] - d1[1] * d2[0], ang = Math.acos(THREE.MathUtils.clamp(d1[0] * d2[0] + d1[1] * d2[1], -1, 1));
    const t = r * Math.tan(ang / 2), side = Math.sign(turn) || 1;
    const A = [P[i][0] - d1[0] * t, P[i][1] - d1[1] * t];
    const C = [A[0] - d1[1] * side * r, A[1] + d1[0] * side * r]; // the right normal of d1 is (−dz, dx)
    line(A);
    const a0 = Math.atan2(A[1] - C[1], A[0] - C[0]), n = Math.max(2, Math.ceil(ang * r));
    for (let k = 1; k <= n; k++) {
      const a = a0 + side * ang * (k / n);
      pts.push({ x: C[0] + Math.cos(a) * r, z: C[1] + Math.sin(a) * r });
      if (k === Math.round(n / 2)) pts[pts.length - 1].anchor = i;
    }
    cur = [pts[pts.length - 1].x, pts[pts.length - 1].z];
  }
  let s = 0;
  pts.forEach((p, k) => { if (k) s += Math.hypot(p.x - pts[k - 1].x, p.z - pts[k - 1].z); p.s = s; });
  // widths: linear in s between the anchors
  const anchors = pts.filter((p) => p.anchor !== undefined);
  for (const p of pts) {
    let j = 0;
    while (j < anchors.length - 2 && anchors[j + 1].s < p.s) j++;
    const a = anchors[j], b = anchors[Math.min(j + 1, anchors.length - 1)];
    const f = b.s > a.s ? THREE.MathUtils.clamp((p.s - a.s) / (b.s - a.s), 0, 1) : 0;
    p.w = W[a.anchor] + (W[b.anchor] - W[a.anchor]) * f;
  }
  pts.forEach((p, k) => {
    const a = pts[Math.max(0, k - 1)], b = pts[Math.min(pts.length - 1, k + 1)];
    const dx = b.x - a.x, dz = b.z - a.z, l = Math.hypot(dx, dz) || 1;
    p.nx = -dz / l; p.nz = dx / l;
  });
  road._samples = pts;
  return pts;
}

/** The fillet's outline: the corner, then the quarter circle from one road edge to the other. */
export function filletOutline(f) {
  const out = [[f.x, f.z]];
  const cx = f.x + f.sx * f.r, cz = f.z + f.sz * f.r, n = Math.max(4, Math.ceil(f.r * 1.5));
  for (let k = 0; k <= n; k++) { const a = (Math.PI / 2) * (k / n); out.push([cx - f.sx * f.r * Math.sin(a), cz - f.sz * f.r * Math.cos(a)]); }
  return out;
}

const inFillet = (f, x, z, m) => {
  const u = (x - f.x) * f.sx, v = (z - f.z) * f.sz;
  if (u < -m || v < -m || u > f.r + m || v > f.r + m) return false;
  return Math.hypot(f.r - u, f.r - v) >= f.r - m || u < 0 || v < 0;
};

/** Is plan point (x, z) on asphalt (within `margin` m of it)? `skip` = a road to leave out. */
export function onRoad(x, z, margin = 0, skip = null) {
  for (const r of SITE.roads) {
    if (r === skip) continue;
    if (r.path) {
      const S = samples(r);
      for (let k = 1; k < S.length; k++) {
        const a = S[k - 1], b = S[k], dx = b.x - a.x, dz = b.z - a.z, l2 = dx * dx + dz * dz || 1;
        const t = THREE.MathUtils.clamp(((x - a.x) * dx + (z - a.z) * dz) / l2, 0, 1);
        if (Math.hypot(x - a.x - dx * t, z - a.z - dz * t) < (a.w + (b.w - a.w) * t) / 2 + margin) return true;
      }
    } else if (r.fillets) {
      if (r.fillets.some((f) => inFillet(f, x, z, margin))) return true;
    } else if (x > r.x0 - margin && x < r.x1 + margin && z > r.z0 - margin && z < r.z1 + margin) return true;
  }
  return false;
}

export const isVehicleWay = (p) => p.path && p.surface === 'asphalt' && (p.highway === 'service' || p.w >= 3.9); // #1433: explicit sourced service ways retain vehicle semantics at a narrow guessed width; old untyped roads keep #1341's width rule.
let vehicleWays = null;
/** #1341: is (x, z) on vehicle asphalt, `margin` m widened: the local roads (`SITE.roads`) or any carriageway of the backdrops (west/east/north/south)?
 * Footpath strips (pathStrip `trim`) keep off it. */
export function onVehicle(x, z, margin = 0) {
  if (onRoad(x, z, margin)) return true;
  vehicleWays ??= ['west', 'east', 'north', 'south'].flatMap((k) => [...(SITE[k].paths ?? []), ...(SITE[k].access ?? [])].filter(isVehicleWay)
    .map((p) => ({ p, x0: Math.min(...p.path.map((q) => q[0])) - p.w, x1: Math.max(...p.path.map((q) => q[0])) + p.w, z0: Math.min(...p.path.map((q) => q[1])) - p.w, z1: Math.max(...p.path.map((q) => q[1])) + p.w })));
  for (const { p, x0, x1, z0, z1 } of vehicleWays) {
    if (x < x0 - margin || x > x1 + margin || z < z0 - margin || z > z1 + margin) continue;
    for (let i = 1; i < p.path.length; i++) {
      const [ax, az] = p.path[i - 1], [bx, bz] = p.path[i], dx = bx - ax, dz = bz - az, l2 = dx * dx + dz * dz || 1, t = THREE.MathUtils.clamp(((x - ax) * dx + (z - az) * dz) / l2, 0, 1);
      if (Math.hypot(x - ax - dx * t, z - az - dz * t) < p.w / 2 + margin) return true;
    }
  }
  return false;
}

let cutVehicle = null;
/** Exact junction edges (#1351): subtract the drawn carriageway polygons rather
 * than discarding full-width 25 cm slices. `skip` optionally excludes a road;
 * `keep` preserves park paths beneath a bridge, as before. */
export function vehicleTrim(skip = null, keep = null) {
  const trim = (x, z) => !keep?.(x, z) && onVehicle(x, z);
  trim.cut = (positions) => {
    if (!cutVehicle) {
      const pieces = [];
      const roads = [...SITE.roads, ...['west', 'east', 'north', 'south'].flatMap(k =>
        [...(SITE[k].paths ?? []), ...(SITE[k].access ?? [])].filter(isVehicleWay))];
      for (const road of roads) {
        const add = poly => pieces.push({ owner: road, poly });
        if (road.path) {
          const s = samples(road), edge = (p, side) => [p.x + p.nx * p.w / 2 * side, p.z + p.nz * p.w / 2 * side];
          for (let i = 1; i < s.length; i++) {
            const a = edge(s[i - 1], -1), b = edge(s[i - 1], 1), c = edge(s[i], -1), d = edge(s[i], 1);
            // Match pathStrip's two triangles, including sharp control points.
            add([a, c, b]); add([b, c, d]);
          }
        } else if (road.fillets) for (const f of road.fillets) {
          const p = filletOutline(f);
          for (let i = 1; i + 1 < p.length; i++) add([p[0], p[i], p[i + 1]]);
        } else add([[road.x0, road.z0], [road.x1, road.z0], [road.x1, road.z1], [road.x0, road.z1]]);
      }
      // A road-width-sized cell keeps startup clipping local; no runtime work.
      cutVehicle = polygonCutter(pieces, Math.max(...SITE.roads.filter(r => typeof r.w === 'number').map(r => r.w)));
    }
    const result = [];
    for (let i = 0; i < positions.length; i += 9) {
      const triangle = [positions.slice(i, i + 3), positions.slice(i + 3, i + 6), positions.slice(i + 6, i + 9)];
      const x = triangle.reduce((s, p) => s + p[0], 0) / 3, z = triangle.reduce((s, p) => s + p[2], 0) / 3;
      const polygons = keep?.(x, z) ? [triangle] : cutVehicle(triangle, skip);
      for (const p of polygons) for (let j = 1; j + 1 < p.length; j++) {
        const a = p[0].map(Math.fround), b = p[j].map(Math.fround), c = p[j + 1].map(Math.fround);
        if (Math.abs((b[0] - a[0]) * (c[2] - a[2]) - (b[2] - a[2]) * (c[0] - a[0])) > 1e-9) result.push(...a, ...b, ...c);
      }
    }
    return result;
  };
  return trim;
}

/** Is (x, z) on a path road's pavement (`walks`), widened by `margin`? (#435: the trees keep off them.) */
export function onWalk(x, z, margin = 0) {
  for (const r of SITE.roads) {
    if (!r.path || !r.walks) continue;
    const S = samples(r);
    for (let k = 1; k < S.length; k++) {
      const a = S[k - 1], b = S[k], dx = b.x - a.x, dz = b.z - a.z, l = Math.hypot(dx, dz) || 1;
      const t = ((x - a.x) * dx + (z - a.z) * dz) / (l * l);
      if (t < 0 || t > 1) continue;
      const d = ((x - a.x) * -dz + (z - a.z) * dx) / l, half = (a.w + (b.w - a.w) * t) / 2; // + = right of the direction
      if (r.walks.some((wk) => d * wk.side > half - margin && d * wk.side < half + wk.w + margin)) return true;
    }
  }
  return false;
}

/** #2078: a narrow pavement against a sourced facade, including short returns to the existing road pavement.
 * The local road already extends beneath this facade: deliberately overlay only that road, trim other vehicle ways.
 * Heights/grid use the same rendered road ground as the caller's ordinary pavements; no raised collision obstacle. */
export function facadeWalkGeometries(ground) {
  const road = SITE.roads.find(r => r.name === 'Sankt Lars väg');
  return (SITE.facadeWalks ?? []).flatMap(k => {
    const b = SITE.east.buildings.find(b => b.source === k.source);
    const [a, c] = k.face.map(i => b.polygon[i]), len = Math.hypot(c[0]-a[0], c[1]-a[1]);
    const dx = (c[0]-a[0])/len, dz = (c[1]-a[1])/len;
    const strip = (path, lo, hi) => pathStrip({path, w: k.w}, () => lo, () => hi, k.lift, ground, false, undefined, vehicleTrim(road));
    return [strip([a,c], 0, k.w), ...[[a,-1],[c,1]].map(([p,side]) => {
      const q = [p[0]+dx*side*k.w, p[1]+dz*side*k.w];
      // Keep the facade's direction so its right-hand normal still points out towards the road.
      return strip(side < 0 ? [q,p] : [p,q], -k.return, k.w);
    })];
  });
}

/** The point on a path road nearest (x, z): its distance along the road. */
export function nearestS(road, x, z) {
  let best = Infinity, s = 0;
  for (const p of samples(road)) { const d = Math.hypot(p.x - x, p.z - z); if (d < best) { best = d; s = p.s; } }
  return s;
}

/** Points along a path road every `step` m between two plan points, `off(w)` m right of the centre line (negative =
 * left): [{ x, z, nx, nz }]. */
export function along(road, from, to, step, off) {
  const S = samples(road), s0 = nearestS(road, ...from), s1 = nearestS(road, ...to), out = [];
  for (let s = Math.min(s0, s1); s <= Math.max(s0, s1) + 1e-6; s += step) {
    let k = 1;
    while (k < S.length - 1 && S[k].s < s) k++;
    const a = S[k - 1], b = S[k], f = b.s > a.s ? THREE.MathUtils.clamp((s - a.s) / (b.s - a.s), 0, 1) : 0;
    const w = a.w + (b.w - a.w) * f, nx = a.nx + (b.nx - a.nx) * f, nz = a.nz + (b.nz - a.nz) * f, l = Math.hypot(nx, nz);
    const o = off(w);
    out.push({ x: a.x + (b.x - a.x) * f + (nx / l) * o, z: a.z + (b.z - a.z) * f + (nz / l) * o, nx: nx / l, nz: nz / l });
  }
  return out;
}

/** #1309: clip a convex polygon `poly` ([[x,z],…]) to the half-plane a*x+b*z <= c (Sutherland-Hodgman). */
function clipHalf(poly,a,b,c){
 const out=[];
 for(let i=0;i<poly.length;i++){const p=poly[i],q=poly[(i+1)%poly.length],dp=a*p[0]+b*p[1]-c,dq=a*q[0]+b*q[1]-c;
  if(dp<=0)out.push(p);
  if((dp<0&&dq>0)||(dp>0&&dq<0)){const t=dp/(dp-dq);out.push([p[0]+(q[0]-p[0])*t,p[1]+(q[1]-p[1])*t]);}}
 return out;
}
/** #1309: cut one convex triangle or quad along the terrain mesh's own grid lines and cell diagonals (surroundings.js `terrainGrid`), so every piece lies in
 * a single terrain triangle. Sampled at its corners with the exact rendered height, the asphalt is then parallel to the ground it covers
 * and never dips under a fold of the terrain (that showed as green slivers, thickest along the south edge). Returns triangles [[x,z]×3]. */
export function cutAtTerrain(tri,grid){
 let{X,Z}=grid;
 const xs=tri.map(p=>p[0]),zs=tri.map(p=>p[1]),span=(L,lo,hi)=>{let a=0;while(a<L.length-2&&L[a+1]<=lo)a++;let b=a;while(b<L.length-2&&L[b+1]<hi)b++;return[a,b];};
 X=[X[0]-1e3,...X,X[X.length-1]+1e3];Z=[Z[0]-1e3,...Z,Z[Z.length-1]+1e3]; // beyond the mesh `renderedTerrainY` holds the edge row/column, which stays planar between the same lines
 const[i0,i1]=span(X,Math.min(...xs),Math.max(...xs)),[j0,j1]=span(Z,Math.min(...zs),Math.max(...zs)),out=[];
 for(let j=j0;j<=j1;j++)for(let i=i0;i<=i1;i++){
  const c=clipHalf(clipHalf(clipHalf(clipHalf(tri,-1,0,-X[i]),1,0,X[i+1]),0,-1,-Z[j]),0,1,Z[j+1]);
  if(c.length<3)continue;
  // #1444: a cell under a sub-plane parking lot is drawn as its own convex pieces (planar each): cut along those instead.
  const pieces=grid.lotPieces?.(i-1,j-1);
  if(pieces){for(const t of pieces){const s=Math.sign((t[1][0]-t[0][0])*(t[2][1]-t[0][1])-(t[1][1]-t[0][1])*(t[2][0]-t[0][0]));let q=c;for(let e=0;e<t.length&&q.length>=3;e++){const a=t[e],b=t[(e+1)%t.length],A=s*(b[1]-a[1]),B=-s*(b[0]-a[0]);q=clipHalf(q,A,B,A*a[0]+B*a[1]);}if(q.length>=3)for(let m=1;m<q.length-1;m++){const u=[q[0],q[m],q[m+1]];if(Math.abs((u[1][0]-u[0][0])*(u[2][1]-u[0][1])-(u[1][1]-u[0][1])*(u[2][0]-u[0][0]))>1e-9)out.push(u);}}continue;}
  const subdivisions=grid.refined?.(i-1,j-1)??1; // #1420: explicitly requested emitted river cells only
  if(subdivisions>1){out.push(...cutAtTerrain(c,{X:Array.from({length:subdivisions+1},(_,k)=>X[i]+(X[i+1]-X[i])*k/subdivisions),Z:Array.from({length:subdivisions+1},(_,k)=>Z[j]+(Z[j+1]-Z[j])*k/subdivisions)}));continue;}
  // the cell's diagonal runs through (X[i+1],Z[j]) and (X[i],Z[j+1]); lower-left side first
  const dx=X[i+1]-X[i],dz=Z[j+1]-Z[j],a=1/dx,b=1/dz,k=1+X[i]/dx+Z[j]/dz;
  for(const h of[clipHalf(c,a,b,k),clipHalf(c,-a,-b,-k)])
   if(h.length>=3)for(let m=1;m<h.length-1;m++){const t=[h[0],h[m],h[m+1]];if(Math.abs((t[1][0]-t[0][0])*(t[2][1]-t[0][1])-(t[1][1]-t[0][1])*(t[2][0]-t[0][0]))>1e-9)out.push(t);}
 }
 return out;
}
/** #1313: where to cut a patch `P(u, v)` ([x, z], u and v in 0…1) along u: every crossing of its lines of constant v with the terrain mesh's grid
 * and diagonals, minus the kinks the ground stays within 1 cm of the straight piece over (checked on five lines and between the kinks). Returns the sorted u values. */
function terrainCuts(P, groundY, grid) {
  const o = P(0, 0.5), e = P(1, 0.5), ax = e[0] - o[0], az = e[1] - o[1], al = ax * ax + az * az || 1, V = [0, 0.25, 0.5, 0.75, 1], ts = new Set([0, 1]);
  for (const v of V) { // (a hair-thin triangle along the line)
    const a = P(0, v), b = P(1, v), hx = -(b[1] - a[1]) * 1e-5, hz = (b[0] - a[0]) * 1e-5;
    for (const t of cutAtTerrain([a, b, [a[0] + hx, a[1] + hz]], grid)) for (const [x, z] of t) ts.add(Math.min(1, Math.max(0, Math.round((((x - o[0]) * ax + (z - o[1]) * az) / al) * 1e5) / 1e5)));
  }
  if (ts.size === 2) return [0, 1];
  // Even indices are candidate cuts, odd indices are their midpoints. Longer
  // spans reuse the same probes, but a failed span may need only the first line.
  const U = [0], heights = V.map(() => []);
  for (const u of [...ts].sort((a, b) => a - b)) {
    if (u > 0) U.push((U[U.length - 1] + u) / 2, u);
  }
  const height = (line, i) => {
    const row = heights[line];
    if (row[i] !== undefined) return row[i];
    const [x, z] = P(U[i], V[line]);
    return row[i] = groundY(x, z);
  };
  const fits = (m, k) => {
    for (let line = 0; line < V.length; line++) {
      const y0 = height(line, m), y1 = height(line, k);
      for (let i = m + 1; i < k; i++) {
        const chord = y0 + (y1 - y0) * (U[i] - U[m]) / (U[k] - U[m]);
        if (Math.abs(chord - height(line, i)) > 0.01) return false;
      }
    }
    return true;
  };
  const T = [0];
  for (let m = 0; m < U.length - 1;) {
    let end = m + 2;
    while (end + 2 < U.length && fits(m, end + 2)) end += 2;
    T.push(U[end]); m = end;
  }
  return T;
}
/** A strip along a path road between offsets `a(w)` and `b(w)` (right of the centre line), lying `lift` m over the
 * ground (`groundY`); a quad whose corners all lie on another road is left out (`clip`). Non-indexed, with uvs.
 * Far from the block, where `groundY.grid()` gives the terrain mesh's grid lines (#1313), a sloping quad is cut along them instead. */
export function pathStrip(road, a, b, lift, groundY, clip = false, grid = groundY.grid?.(), trim = null) {
  const S = samples(road), pos = [];
  const at = (p, o) => [p.x + p.nx * o, p.z + p.nz * o];
  const lerp = (u, v, f) => [u[0] + (v[0] - u[0]) * f, u[1] + (v[1] - u[1]) * f];
  /** #1341: `trim(x, z)` = a point of vehicle asphalt the strip must not lie on (a footpath meeting or crossing a road). A quad that touches it is cut into
   * TRIM_STEP m pieces and the pieces whose centre is on the asphalt are left out, so the strip ends at the road's edge instead of overlapping it. */
  const emit = (c, plen) => {
    // #1432: explicit opt-in for new service roads. Keep each face in one actually
    // emitted terrain triangle, including refined cells, without changing old strips.
    if (road.terrain === 'triangles' && grid) {
      for (const tri of cutAtTerrain([c[0], c[2], c[3], c[1]], grid))
        for (const [x, z] of tri) pos.push(x, groundY(x, z) + lift, z);
      return;
    }
    // where the ground slopes, 10 cm pieces, so the strip stays on it through the slope's kinks
    const sloped = c.some(([x, z]) => Math.abs(groundY(x, z) - groundY(...c[0])) > 1e-4);
    // (#1305: outside ELEVATION.protect the ground is smooth: the strip is cut into the fewest equal pieces (1…16) whose edge midpoints lie within 1 cm of the chord, not always 10 cm ones)
    const P = ELEVATION.protect, far = c[0][0] < P.x0 - 5 || c[0][0] > P.x1 + 5 || c[0][1] < P.z0 - 5 || c[0][1] > P.z1 + 5, full = Math.ceil(plen / 0.1);
    if (sloped && far && grid) { // (#1313: cut where the quad crosses the terrain mesh's own grid lines and diagonals, so it lies on the ground instead of dipping into a fold between samples; kinks the ground stays within 1 cm of the straight piece over are dropped, which keeps the triangle count low)
      const pt = (t, s) => lerp(lerp(c[0], c[2], t), lerp(c[1], c[3], t), s);
      const sc = terrainCuts((s, t) => pt(t, s), groundY, grid);
      for (let m = 0; m + 1 < sc.length; m++) {
        const sub = (t, s) => pt(t, sc[m] + (sc[m + 1] - sc[m]) * s), tc = terrainCuts((t, s) => sub(t, s), groundY, grid);
        const at3 = (t, s) => { const [x, z] = sub(t, s); return [x, groundY(x, z) + lift, z]; };
        // (#1314: each piece overlaps its neighbours by 1.5 cm over the cut lines, so the hairline cracks where a neighbour is cut differently, and the ground differs by up to 1 cm, are covered; no extra triangles)
        const ds = 0.015 / (Math.hypot(c[1][0] - c[0][0], c[1][1] - c[0][1]) * (sc[m + 1] - sc[m]) || 1), dt = 0.015 / (Math.hypot(c[2][0] - c[0][0], c[2][1] - c[0][1]) || 1);
        const sa = m > 0 ? -ds : 0, sb = m + 2 < sc.length ? 1 + ds : 1;
        for (let k = 0; k + 1 < tc.length; k++) { const ta = tc[k] - dt, tb = tc[k + 1] + dt, v0 = at3(ta, sa), v1 = at3(ta, sb), v2 = at3(tb, sa), v3 = at3(tb, sb); pos.push(...v0, ...v2, ...v1, ...v1, ...v2, ...v3); }
      }
      return;
    }
    let n = sloped ? full : 1;
    if (sloped && far) for (const m of [1, 2, 4, 8, 16]) {
      if (m >= full) break;
      const ok = [[c[0], c[2]], [c[1], c[3]]].every(([u, w]) => { for (let j = 0; j < m; j++) { const e0 = [u[0] + (w[0] - u[0]) * j / m, u[1] + (w[1] - u[1]) * j / m], e1 = [u[0] + (w[0] - u[0]) * (j + 1) / m, u[1] + (w[1] - u[1]) * (j + 1) / m]; if (Math.abs(groundY((e0[0] + e1[0]) / 2, (e0[1] + e1[1]) / 2) - (groundY(...e0) + groundY(...e1)) / 2) > 0.01) return false; } return true; });
      if (ok) { n = m; break; }
    }
    for (let j = 0; j < n; j++) {
      const v = [lerp(c[0], c[2], j / n), lerp(c[1], c[3], j / n), lerp(c[0], c[2], (j + 1) / n), lerp(c[1], c[3], (j + 1) / n)]
        .map(([x, z]) => [x, groundY(x, z) + lift, z]);
      pos.push(...v[0], ...v[2], ...v[1], ...v[1], ...v[2], ...v[3]);
    }
  };
  for (let k = 1; k < S.length; k++) {
    const p = S[k - 1], q = S[k];
    const c = [at(p, a(p.w)), at(p, b(p.w)), at(q, a(q.w)), at(q, b(q.w))], plen = Math.hypot(q.x - p.x, q.z - p.z);
    if (typeof clip==='function' ? clip(c) : clip && c.every(([x, z]) => onRoad(x, z, -0.05, road))) continue;
    if (trim && !trim.cut && plen > 0 && [c[0], c[1], c[2], c[3], lerp(c[0], c[3], 0.5), lerp(c[0], c[2], 0.5), lerp(c[1], c[3], 0.5)].some(([x, z]) => trim(x, z))) {
      const m = Math.max(2, Math.ceil(plen / TRIM_STEP));
      for (let j = 0; j < m; j++) {
        const u0 = j / m, u1 = (j + 1) / m, d = [lerp(c[0], c[2], u0), lerp(c[1], c[3], u0), lerp(c[0], c[2], u1), lerp(c[1], c[3], u1)];
        if (!trim(...lerp(lerp(d[0], d[3], 0.5), lerp(d[1], d[2], 0.5), 0.5))) emit(d, plen / m);
      }
      continue;
    }
    emit(c, plen);
  }
  if (trim?.cut) {
    const clipped = trim.cut(pos);
    // New road-edge vertices must lie on the same rendered terrain as the path.
    // The old mesh tolerates 1 cm between terrain cuts; interpolating a cut edge
    // can expose that error above the 2.5 cm surface lift.
    for (let i = 0; i < clipped.length; i += 3) clipped[i + 1] = groundY(clipped[i], clipped[i + 2]) + lift;
    return finish(clipped);
  }
  return finish(pos);
}

/** A fillet's asphalt (a fan from its corner), `lift` m over the ground. */
export function filletGeometry(f, lift, groundY) {
  const o = filletOutline(f), pos = [];
  // the region is star-shaped from its corner: a fan from there
  for (let k = 1; k < o.length - 1; k++) for (const [x, z] of [o[0], o[k], o[k + 1]]) pos.push(x, groundY(x, z) + lift, z);
  return finish(pos);
}

export function finish(pos) {
  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  geo.setAttribute('uv', new THREE.Float32BufferAttribute(new Array((pos.length / 3) * 2).fill(0), 2));
  geo.computeVertexNormals();
  // the winding depends on the path's direction: make every face point up
  const n = geo.attributes.normal, p = geo.attributes.position;
  for (let i = 0; i < p.count; i += 3) {
    if (n.getY(i) >= 0) continue;
    const x = p.getX(i + 1), y = p.getY(i + 1), z = p.getZ(i + 1);
    p.setXYZ(i + 1, p.getX(i + 2), p.getY(i + 2), p.getZ(i + 2));
    p.setXYZ(i + 2, x, y, z);
  }
  geo.computeVertexNormals();
  return geo;
}
