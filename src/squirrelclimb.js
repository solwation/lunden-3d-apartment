import { SQUIRREL_CLIMB as K } from './config.js';

// The squirrels' climbing on the trees' real limbs (#2132), with no three.js so a node test can drive it. squirrels.js turns each tree's
// limbs in the world (sitetrees.js treeLimbs, #3585) into a plain `climbFrame`: the trunk as it bends and tapers, and its main limbs, each
// followed along its thickest branch to the crown's edge. Every point here lies on the
// bark: round the trunk at `cling` m from its surface (the body pressed to it), on top of a limb. squirrelbrain.js walks the polylines
// these build (`climbRoute` up the trunk in a loose spiral and out along a limb, its reverse down head first, `crownRoute` from limb to
// limb through the crown) and jumps only between branch points at most `hop` m apart (`bestHop`). SQUIRREL_CLIMB in config.js (*guess*).

const TAU = Math.PI * 2;
const lerp = (a, b, t) => a + (b - a) * t;
const wrap = (a) => Math.atan2(Math.sin(a), Math.cos(a));
const dist = (a, b) => Math.hypot(a.x - b.x, a.y - b.y, a.z - b.z);
const xyz = (p) => ({ x: p.x, y: p.y, z: p.z });

/** A polyline's length up to each point. */
const along = (pts) => { const cum = [0]; for (let i = 1; i < pts.length; i++) cum.push(cum[i - 1] + dist(pts[i - 1], pts[i])); return cum; };
/** The piece of `c` ({ pts, r, cum }) at `s` m: its direction and the point and radius there. */
function pieceAt(c, s) {
  let k = 0; while (k < c.pts.length - 2 && s > c.cum[k + 1]) k++;
  const a = c.pts[k], b = c.pts[k + 1], seg = c.cum[k + 1] - c.cum[k] || 1, t = Math.min(1, Math.max(0, (s - c.cum[k]) / seg));
  return { x: lerp(a.x, b.x, t), y: lerp(a.y, b.y, t), z: lerp(a.z, b.z, t), r: lerp(c.r[k], c.r[k + 1], t), dx: (b.x - a.x) / seg, dy: (b.y - a.y) / seg, dz: (b.z - a.z) / seg };
}

/** A tree's climbing frame from its limbs (sitetrees.js treeLimbs: { stem: { pts, r }, limbs: [{ pts, r }] }, world metres, {x, y, z} points):
 * { foot, top, len (m along the trunk), r0, stem, limbs: [{ pts, r (radii there), cum (m along it), len, h (where it leaves the trunk, 0 … 1 of its
 * length; `hs` level with its first bark point), s0 (m out to the bark's surface), ang (its direction round the trunk), tip }] }. */
export function climbFrame({ stem, limbs: given }) {
  const S = { pts: stem.pts.map(xyz), r: [...stem.r] }; S.cum = along(S.pts);
  const len = S.cum[S.cum.length - 1], foot = S.pts[0], cf = { foot, top: S.pts[S.pts.length - 1], len, r0: S.r[0], stem: S, limbs: [] };
  /** The share of the trunk's length at height `y`. */
  const level = (y) => { let k = 0; while (k < S.pts.length - 2 && y > S.pts[k + 1].y) k++; const a = S.pts[k], b = S.pts[k + 1]; return Math.min(1, Math.max(0, (S.cum[k] + (S.cum[k + 1] - S.cum[k]) * Math.min(1, Math.max(0, (y - a.y) / (b.y - a.y || 1)))) / len)); };
  for (const l of given) {
    const pts = l.pts.map(xyz), cum = along(pts), total = cum[cum.length - 1], h = level(pts[0].y), far = pieceAt({ pts, r: l.r, cum }, Math.min(total, 0.8)); // (the way it leaves the trunk)
    const out = Math.hypot(far.x - pts[0].x, far.z - pts[0].z) / (dist(pts[0], far) || 1);
    cf.limbs.push({ fine: !!l.fine, pts, r: [...l.r], cum, len: total, h, hs: h, s0: Math.min(total * 0.3, (pieceAt(S, h * len).r + K.cling) / Math.max(0.35, out)), ang: Math.atan2(far.z - pts[0].z, far.x - pts[0].x), tip: pts[pts.length - 1] });
  }
  // `hs`: the trunk's height level with the limb's first bark point (the spiral ends there, no step through the crotch)
  cf.limbs.forEach((L, i) => { L.hs = level(limbAt(cf, i, 0).y); });
  return cf;
}

/** The point on the trunk's bark at height `h` (0 … 1 of the trunk) and angle `a` round it (x = cos a, z = sin a, as the brain's `ang`). */
export function trunkAt(cf, h, a, o = {}) {
  const c = pieceAt(cf.stem, h * cf.len);
  let nx = Math.cos(a), nz = Math.sin(a); const d = nx * c.dx + nz * c.dz; let ny = -d * c.dy; nx -= d * c.dx; nz -= d * c.dz;
  const l = Math.hypot(nx, ny, nz) || 1; nx /= l; ny /= l; nz /= l;
  const r = c.r + K.cling;
  o.x = c.x + nx * r; o.y = c.y + ny * r; o.z = c.z + nz * r; o.nx = nx; o.ny = ny; o.nz = nz; o.a = a; o.h = h; o.trunk = true; o.li = -1; o.f = 0; return o;
}

/** The point on top of limb `li` at `f` (0: where it leaves the trunk's bark, 1: its tip), with the limb's direction there (`yaw` outward,
 * `pitch` its slope). */
export function limbAt(cf, li, f, o = {}) {
  const L = cf.limbs[li], c = pieceAt(L, L.s0 + Math.min(1, Math.max(0, f)) * (L.len - L.s0)), { dx, dy, dz } = c;
  let ux = -dy * dx, uy = 1 - dy * dy, uz = -dy * dz; const ul = Math.hypot(ux, uy, uz); // (world up made square to the limb: its top)
  if (ul < 1e-3) { ux = 1; uy = 0; uz = 0; } else { ux /= ul; uy /= ul; uz /= ul; }
  const r = c.r + K.cling;
  o.nx = ux; o.ny = uy; o.nz = uz; o.x = c.x + ux * r; o.y = c.y + uy * r; o.z = c.z + uz * r;
  o.yaw = Math.atan2(dx, dz); o.pitch = Math.asin(Math.max(-1, Math.min(1, dy))); o.a = L.ang; o.trunk = false; o.li = li; o.f = f; return o;
}

/** The limb pointing most nearly towards angle `ang` round the trunk. */
export function limbFor(cf, ang) {
  let best = 0, bd = Infinity;
  cf.limbs.forEach((L, i) => { const d = Math.abs(wrap(L.ang - ang)); if (d < bd) { bd = d; best = i; } });
  return best;
}
/** How far out along its limb a squirrel perched at angle `ang` sits (deterministic from the angle). */
export function perchF(ang) {
  const h = Math.sin(ang * 12.9898 + 4.1414) * 43758.5453;
  return lerp(K.perch[0], K.perch[1], h - Math.floor(h));
}

const limbRun = (cf, li, f0, f1, out) => { // limb li from f0 to f1, through its bends
  const L = cf.limbs[li], fr = (s) => (s - L.s0) / (L.len - L.s0 || 1), lo = Math.min(f0, f1), hi = Math.max(f0, f1);
  const mid = L.cum.slice(1, -1).map(fr).filter((f) => f > lo && f < hi).sort((a, b) => (f1 > f0 ? a - b : b - a));
  for (const f of [f0, ...mid, f1]) out.push(limbAt(cf, li, f));
};
const helix = (cf, h0, a0, h1, a1, out) => { // round the trunk from (h0, a0) to (h1, a1), a1 already unwrapped
  const n = Math.max(2, Math.ceil(Math.abs(a1 - a0) / (Math.PI / 8)), Math.ceil(Math.abs(h1 - h0) * cf.len / 0.4));
  for (let i = 0; i <= n; i++) out.push(trunkAt(cf, lerp(h0, h1, i / n), lerp(a0, a1, i / n)));
};

/** Up from `from` (where it stands at the trunk's foot) round the trunk in a loose spiral (`turns` per m, ending at the limb's side) to
 * limb `li`'s attachment, then out along it to `f`: a polyline of bark points ({ x, y, z, trunk, a, li, f }). Reverse it to come down. */
export function climbRoute(cf, from, li, f) {
  const L = cf.limbs[li], a0 = Math.atan2(from.z - cf.foot.z, from.x - cf.foot.x), turns = K.turns * L.hs * cf.len;
  const d0 = (((L.ang - a0) % TAU) + TAU) % TAU - TAU; // (-1 … 0 turns: it winds one way round)
  const d = d0 - TAU * Math.max(0, Math.round(turns + d0 / TAU));
  const out = [{ x: from.x, y: from.y, z: from.z, trunk: true, a: a0, li: -1, f: 0 }];
  helix(cf, Math.min(0.03, L.hs), a0, L.hs, a0 + d, out);
  limbRun(cf, li, 0, f, out);
  return out;
}
/** Through the crown from limb `li` at `f0` to limb `lj` at `f1`: in along the first, round the trunk (the short way), out along the other. */
export function crownRoute(cf, li, f0, lj, f1) {
  const out = [];
  if (li === lj) { limbRun(cf, li, f0, f1, out); return out; }
  const A = cf.limbs[li], B = cf.limbs[lj];
  limbRun(cf, li, f0, 0, out);
  helix(cf, A.hs, A.ang, B.hs, A.ang + wrap(B.ang - A.ang), out);
  limbRun(cf, lj, 0, f1, out);
  return out;
}

/** A polyline as a path: { pts, cum, total }. */
export function pathOf(pts) {
  const cum = [0]; for (let i = 1; i < pts.length; i++) cum.push(cum[i - 1] + dist(pts[i - 1], pts[i]));
  return { pts, cum, total: cum[cum.length - 1], k: 0 };
}
/** The point `s` m along path `p`, with the direction of travel (dx, dy, dz, unit), `trunk` (on the stem), `a` (round it), `li` / `f`. */
export function pathAt(p, s, o = {}) {
  const { pts, cum } = p; s = Math.min(p.total, Math.max(0, s));
  let k = Math.min(p.k, pts.length - 2); while (k > 0 && s < cum[k]) k--; while (k < pts.length - 2 && s > cum[k + 1]) k++; p.k = k;
  const a = pts[k], b = pts[k + 1] ?? a, seg = cum[k + 1] - cum[k] || 1, t = Math.min(1, Math.max(0, (s - cum[k]) / seg));
  o.x = lerp(a.x, b.x, t); o.y = lerp(a.y, b.y, t); o.z = lerp(a.z, b.z, t);
  o.dx = (b.x - a.x) / seg; o.dy = (b.y - a.y) / seg; o.dz = (b.z - a.z) / seg;
  o.trunk = a.trunk && b.trunk; o.a = lerp(a.a, b.a, t); o.li = b.li >= 0 ? b.li : a.li; o.f = lerp(a.f, b.f, t);
  return o;
}

/** The pose for a point on a path: on the stem it is upright (head up climbing, head first coming down) with its belly to the bark, on
 * a limb it follows the limb's slope. { yaw, pitch } in squirrels.js' convention (forward = (sin yaw, ·, cos yaw); pitch > 0 nose up). */
export function climbPose(o, out = {}) {
  if (o.trunk) {
    const up = o.dy >= 0, c = Math.cos(o.a), s = Math.sin(o.a);
    out.pitch = up ? Math.PI / 2 : -Math.PI / 2; out.yaw = up ? Math.atan2(-c, -s) : Math.atan2(c, s);
  } else { out.yaw = Math.atan2(o.dx, o.dz); out.pitch = Math.atan2(o.dy, Math.hypot(o.dx, o.dz)); }
  return out;
}

const OUTER = Array.from({ length: 5 }, (_, i) => lerp(K.outer[0], K.outer[1], i / 4)), hopCache = new WeakMap();
/** The branch points a jump may leave from or land on (the limbs' outer parts), once per frame. */
const hopPoints = (cf) => { let p = hopCache.get(cf); if (!p) hopCache.set(cf, p = cf.limbs.flatMap((_, i) => OUTER.map((f) => limbAt(cf, i, f)))); return p; };
/** The nearest pair of branch points (the limbs' outer parts) of frames `a` and `b` (the same frame: two different limbs of one crown):
 * { li, f, lj, fj, d } or null. A jump is only taken when `d` <= SQUIRREL_CLIMB.hop. */
export function bestHop(a, b) {
  const pa = hopPoints(a), pb = a === b ? pa : hopPoints(b); let best = null, bd = Infinity;
  for (const p of pa) for (const q of pb) {
    if (a === b && p.li === q.li) continue;
    const d = (p.x - q.x) ** 2 + (p.y - q.y) ** 2 + (p.z - q.z) ** 2; if (d < bd) { bd = d; best = { li: p.li, f: p.f, lj: q.li, fj: q.f, d: 0 }; }
  }
  if (best) best.d = Math.sqrt(bd);
  return best;
}
/** How far a limb reaches out from the trunk's foot at most (m, horizontal): a cheap bound before `bestHop`. */
export const reachOf = (cf) => Math.max(...cf.limbs.map((L) => Math.hypot(L.tip.x - cf.foot.x, L.tip.z - cf.foot.z)));
/** The weight of the crown's wind sway on a squirrel at `f` out along a limb (0 near the trunk, 1 at the tip). */
export const swayWeight = (f) => { const k = Math.max(0, Math.min(1, (f - K.swayFrom) / (1 - K.swayFrom))); return k * k; };
