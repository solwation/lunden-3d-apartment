import { snowLies } from './snowcover.js';
import { modelURL } from './modelurl.js';
import { discoverCreature } from './bestiaryevents.js';
import { creature } from './bestiarymetadata.js';
import { playerLocalStorage as localStorage } from './playerprofiles.js';
import * as THREE from 'three';
import * as SkeletonUtils from 'three/addons/utils/SkeletonUtils.js';
import { PADDOCK as P, PONY_SURFACE as PS, PONY_MOTION as PM, PONY_VOICE as PV, SEASON } from './config.js';
import { outline, fenceLine, posts, gateSpan, stile, insideFence, insetRing, ringDist, centre } from './paddockgeo.js';
import { stileBase } from './farwalk.js';
import { riverAt } from './riverbridge.js';
import { sfx } from './audio.js';
import { sharedPuffs } from './avatarbreath.js';
import { wetEnv } from './avatarweather.js';
import { newPonyVoice, stepPonyVoice, stepPonyBreath, breathCold } from './ponysound.js';
import { Hearts } from './pingping.js';
import { registerSeasonal, seasonState } from './seasons.js';
import { shelterWinter } from './shelterwinter.js';
import { PaddockFeed } from './paddockfeed.js';
import { cutAtTerrain } from './roads.js';
import { ponyBlankets } from './ponyblanket.js';
import { shelterSpots, snowCovered, RainWatch, footprintGround, shelterSite, relocateShelter } from './paddockshelter.js';
import { siteWind } from './sitewind.js';
import { newPonyMotion, stepPonyMotion, ponyWind, flySeason, grazeDrift } from './ponymotion.js';

// #1280: the pony paddock on the kidney-shaped meadow south of the timber footbridge: a merged post-and-rail fence with a closed gate, a
// water trough and a three-sided shelter (ONE mesh, vertex colours, no textures), two C ponies (Zoey, white; Princess, brown) as ONE
// instanced fallback whose legs, neck, head and tail move in the original shader. The current GLB surface is2652 triangles/one draw per pony, and
// the worn track along the fence (merged into the south backdrop's land mesh, `paddockLandParts`). The plan geometry (fence line, posts,
// collision) lives in paddockgeo.js; sizes, speeds and colours in config.js PADDOCK (all *guess*).
// Behaviour: each pony grazes, stands or walks between waypoints (a 5 m grid of flat places clear of trees, the river and the fence);
// when the eye is within `curious` m the ponies walk to the places nearest to it and watch. Nothing is simulated or drawn beyond
// `viewDist` m. The ponies are not targets: their mesh has no raycast (like the gulls), so rays, Nerf darts and arrows pass through.

const mulberry = (a) => () => { a = (a + 0x6d2b79f5) | 0; let t = Math.imul(a ^ (a >>> 15), 1 | a); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
const V = (x, y, z) => new THREE.Vector3(x, y, z);

/** A triangle soup with flat faces: positions, normals, a colour per face and (for the ponies) the part id and pivot. */
class Soup {
  constructor() { this.pos = []; this.nor = []; this.col = []; this.part = []; this.pivot = []; this.m = null; this.partId = 0; this.pv = [0, 0, 0]; this.rot = new THREE.Matrix3(); }
  /** Transform everything added next by `m` (a Matrix4 of rotation + translation), or none. */
  at(m) { this.m = m; if (m) this.rot.setFromMatrix4(m); return this; }
  tri(a, b, c, color) {
    const n = new THREE.Vector3().subVectors(b, a).cross(new THREE.Vector3().subVectors(c, a)).normalize();
    for (const q of [a, b, c]) {
      const p = this.m ? q.clone().applyMatrix4(this.m) : q;
      this.pos.push(p.x, p.y, p.z);
      const nn = this.m ? n.clone().applyMatrix3(this.rot) : n;
      this.nor.push(nn.x, nn.y, nn.z); this.col.push(color[0], color[1], color[2]);
      this.part.push(this.partId); this.pivot.push(...this.pv);
    }
  }
  quad(a, b, c, d, center, color) { // wound so its normal points away from `center`
    const n = new THREE.Vector3().subVectors(b, a).cross(new THREE.Vector3().subVectors(d, a)), mid = a.clone().add(c).multiplyScalar(0.5).sub(center);
    if (n.dot(mid) >= 0) { this.tri(a, b, c, color); this.tri(a, c, d, color); } else { this.tri(a, c, b, color); this.tri(a, d, c, color); }
  }
  /** A box with centre `c` and half-extent vectors ex, ey, ez; `skip`: faces left out ('-y' the underside). */
  box(c, ex, ey, ez, color, skip = '') {
    const p = (i) => c.clone().addScaledVector(ex, i & 1 ? 1 : -1).addScaledVector(ey, i & 2 ? 1 : -1).addScaledVector(ez, i & 4 ? 1 : -1);
    const f = { '+x': [1, 5, 7, 3], '-x': [0, 2, 6, 4], '+y': [2, 3, 7, 6], '-y': [0, 4, 5, 1], '+z': [4, 6, 7, 5], '-z': [0, 1, 3, 2] };
    for (const [k, i] of Object.entries(f)) if (!skip.includes(k)) this.quad(p(i[0]), p(i[1]), p(i[2]), p(i[3]), c, color);
  }
  /** An axis-aligned box turned by `rx` about x (a neck leaning forward, a head pointing down). */
  boxA(cx, cy, cz, sx, sy, sz, color, rx = 0, skip = '') {
    const r = new THREE.Matrix4().makeRotationX(rx);
    this.box(V(cx, cy, cz), V(sx / 2, 0, 0).applyMatrix4(r), V(0, sy / 2, 0).applyMatrix4(r), V(0, 0, sz / 2).applyMatrix4(r), color, skip);
  }
  /** A bar from `a` to `b`, `w` wide (horizontal, across) and `h` thick, always level across. */
  beam(a, b, w, h, color, ends = true) {
    const d = new THREE.Vector3().subVectors(b, a), side = new THREE.Vector3(0, 1, 0).cross(d).normalize().multiplyScalar(w / 2);
    const up = d.clone().normalize().cross(side).normalize().multiplyScalar(h / 2), mid = a.clone().add(b).multiplyScalar(0.5), half = d.clone().multiplyScalar(0.5);
    this.box(mid, half, side, up, color, ends ? '' : '-z');
  }
  geometry(extra = false) {
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.Float32BufferAttribute(this.pos, 3));
    g.setAttribute('normal', new THREE.Float32BufferAttribute(this.nor, 3));
    g.setAttribute('color', new THREE.Float32BufferAttribute(this.col, 3));
    if (extra) { g.setAttribute('aPart', new THREE.Float32BufferAttribute(this.part, 1)); g.setAttribute('aPivot', new THREE.Float32BufferAttribute(this.pivot, 3)); }
    return g;
  }
}

const lin = (hex) => { const c = new THREE.Color(hex); return [c.r, c.g, c.b]; };

/** The fence, gate, trough and shelter as one geometry. `ground(x, z)` → y; `spots` = {trough, shelter}, each {x, z, yaw}. */
export function fenceGeometry(ground, spots = {}) {
  const s = new Soup(), rnd = mulberry(1280), wood = P.wood.map(lin), gateWood = lin(0xa98558), post = P.post, n = posts.length;
  const inward = (a, b) => { // the horizontal unit normal of the span a→b that points into the paddock
    const dx = b[0] - a[0], dz = b[1] - a[1], l = Math.hypot(dx, dz) || 1, nx = dz / l, nz = -dx / l, mx = (a[0] + b[0]) / 2, mz = (a[1] + b[1]) / 2;
    return insideFence(mx + nx * 0.6, mz + nz * 0.6) ? [nx, nz] : [-nx, -nz];
  };
  const gateA = gateSpan, gateB = (gateSpan + 1) % n;
  posts.forEach((a, i) => {
    const gate = i === gateA || i === gateB, h = post.h + (gate ? 0.18 : 0), y = ground(a[0], a[1]);
    s.boxA(a[0], y + h / 2 - 0.15, a[1], post.w, h + 0.3, post.w, gate ? gateWood : wood[Math.floor(rnd() * wood.length)], 0, '-y');
  });
  for (let i = 0; i < n; i++) {
    const a = posts[i], b = posts[(i + 1) % n], ya = ground(a[0], a[1]), yb = ground(b[0], b[1]), gate = i === gateSpan;
    const [ix, iz] = inward(a, b), off = gate ? 0 : post.w / 2 + P.rail.w / 2, col = gate ? gateWood : wood[i % wood.length];
    const at = (q, y, k) => V(q[0] + ix * off, y + k, q[1] + iz * off);
    const cut = stile && i === stile.span, along = (t) => [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t], yAt = (t) => ya + (yb - ya) * t; // the stile's opening leaves the rails short of it
    for (const r of (gate ? [0.25, 0.6, 0.95, 1.3] : P.rails)) {
      if (cut) { s.beam(at(a, ya, r), at(along(stile.t0), yAt(stile.t0), r), P.rail.w, P.rail.h, col); s.beam(at(along(stile.t1), yAt(stile.t1), r), at(b, yb, r), P.rail.w, P.rail.h, col); }
      else s.beam(at(a, ya, r), at(b, yb, r), P.rail.w, P.rail.h, col);
    }
    if (gate) s.beam(at(a, ya, 0.25), at(b, yb, 1.3), P.rail.w, 0.1, col); // the diagonal brace
  }
  if (stile) { // #1295: the stile: steep steps up both sides of the fence line to a small platform, stepped side cheeks and a post and rail at each side of the platform (local z = into the paddock)
    const S = P.stile, y0 = stileBase(), W = S.w / 2, col = wood[1], tread = wood[2];
    s.at(new THREE.Matrix4().makeRotationY(Math.atan2(stile.nx, stile.nz)).setPosition(stile.x, 0, stile.z));
    for (const side of [-1, 1]) for (let k = 1; k <= 3; k++) { // k 3 = the platform (its half-length `platform`), 2 and 1 the treads either side
      const s0 = k === 3 ? 0 : S.platform + (k === 2 ? 0 : S.tread), s1 = k === 3 ? S.platform : S.platform + (k === 2 ? 1 : 2) * S.tread, h = k * S.rise;
      if (k === 3 && side === 1) continue; // (the platform is drawn once, centred)
      const len = k === 3 ? S.platform * 2 : s1 - s0, mid = k === 3 ? 0 : side * (s0 + s1) / 2;
      s.boxA(0, y0 + h - 0.03, mid, S.w - 0.02, 0.06, len + 0.04, tread, 0); // the tread / platform plank
      for (const e of [-1, 1]) s.boxA(e * (W - 0.04), y0 + h / 2 - 0.03, mid, 0.07, h, len, col, 0, '-y'); // a stepped cheek under it, both edges
    }
    for (const e of [-1, 1]) for (const f of [-1, 1]) s.boxA(e * (W - 0.04), y0 + 3 * S.rise + S.post / 2 - 0.03, f * (S.platform - 0.04), 0.1, S.post, 0.1, wood[0], 0, '-y'); // four posts round the platform
    for (const e of [-1, 1]) s.boxA(e * (W - 0.04), y0 + 3 * S.rise + S.post - 0.06, 0, 0.07, 0.07, S.platform * 2 + 0.12, wood[0], 0); // the hand rail along each side
    s.at(null);
  }
  const dark = lin(0x5b4330), water = lin(0x56737c);
  if (spots.trough) { // a plank trough with water in it
    const { x, z, yaw } = spots.trough, T = P.trough, y = ground(x, z);
    s.at(new THREE.Matrix4().makeRotationY(yaw).setPosition(x, y, z));
    s.boxA(0, T.h / 2, 0, T.w, T.h, T.d, dark, 0, '+y');
    s.boxA(0, T.h - 0.03, 0, T.w - 0.1, 0.04, T.d - 0.1, water);
    for (const k of [-1, 1]) { s.boxA(k * (T.w / 2 - 0.1), 0.1, 0, 0.1, 0.2, T.d + 0.08, wood[0]); }
    s.at(null);
  }
  if (spots.shelter) { // the field shelter after the photo in #1293: dark heavy timber posts and beams, diagonal braces, plank walls (back and sides), a green sedum roof; open to the front (+z)
    const { x, z, yaw } = spots.shelter, S = P.shelter, fg = footprintGround(ground, x, z, yaw), y = fg.max, dn = fg.max - fg.min + S.sink, tim = lin(0x4b382b), plank = lin(0x5f3d2c), sedum = lin(0x6c8446), sedum2 = lin(0xb5703a), hs = S.h - 0.4; // #1335: floor at the highest ground under it, posts and sill down to the lowest
    s.at(new THREE.Matrix4().makeRotationY(yaw).setPosition(x, y, z));
    s.boxA(0, (0.14 - dn) / 2, -S.d / 2, S.w, 0.14 + dn, 0.08, plank, 0); // the sill boards under the walls: back …
    for (const k of [-1, 1]) s.boxA(k * (S.w / 2 - 0.04), (0.14 - dn) / 2, 0, 0.08, 0.14 + dn, S.d, plank, 0); // … and sides, reaching the ground on the downhill side
    for (let k = 0; k < 5; k++) s.boxA(0, 0.3 + k * 0.4, -S.d / 2, S.w, 0.36, 0.08, plank, 0); // plank walls: the back …
    for (const k of [-1, 1]) for (let r = 0; r < 5; r++) s.boxA(k * (S.w / 2 - 0.04), 0.3 + r * 0.4, 0, 0.08, 0.36, S.d, plank, 0); // … and the two sides
    for (const px of [-S.w / 2, 0, S.w / 2]) s.boxA(px, (hs - dn) / 2, S.d / 2 - 0.1, 0.22, hs + dn, 0.2, tim, 0, '-y'); // the front posts
    s.boxA(0, hs + 0.1, S.d / 2 - 0.1, S.w + 0.24, 0.28, 0.22, tim, 0); // the front beam
    for (const px of [-S.w / 2, S.w / 2]) s.boxA(px, (hs - dn) / 2, -S.d / 2 + 0.1, 0.22, hs + dn, 0.2, tim, 0, '-y'); // the back corner posts
    for (const sx of [-S.w / 4, S.w / 4]) for (const dir of [-1, 1]) s.beam(V(sx, hs - 0.05, S.d / 2 - 0.1), V(sx + dir * 0.7, hs - 0.7, S.d / 2 - 0.1), 0.14, 0.12, tim); // the diagonal braces under the beam
    for (let k = 0; k < 4; k++) s.boxA(-S.w / 2 + 0.3 + k * (S.w - 0.6) / 3, hs + 0.14, 0, 0.16, 0.16, S.d + 0.2, tim, 0); // the rafters
    s.beam(V(0, S.h - 0.06, -S.d / 2 - 0.2), V(0, S.h - 0.1, S.d / 2 + 0.35), S.w + 0.5, 0.1, tim); // the roof boards
    s.beam(V(0, S.h + 0.03, -S.d / 2 - 0.15), V(0, S.h, S.d / 2 + 0.3), S.w + 0.4, 0.1, sedum); // the sedum roof
    s.beam(V(0, S.h + 0.07, S.d / 2 + 0.3), V(0, S.h + 0.06, S.d / 2 + 0.35), S.w + 0.4, 0.06, sedum2); // a rim of red-brown sedum along the front edge
    s.at(null);
  }
  return s.geometry();
}

/** A lofted tube through `secs` = [{p: [x, y, z], w: half-width (x), d: half-depth}] (rounded interpolated rings per section, capped ends): one colour per segment
 *  (`cols[i]` for secs i → i+1, else `cols[0]`). The ring's depth axis is perpendicular to the path and to x (necks, legs, tails, a barrel all use it). */
Soup.prototype.tube = function (secs, cols, radial=PS.radialSegments, steps=(this.partId>=3&&this.partId<=6?PS.legSteps:PS.longitudinalSteps)) {
  const RING=Array.from({length:radial},(_,i)=>[Math.sin(i*Math.PI*2/radial),Math.cos(i*Math.PI*2/radial)]),X=V(1,0,0);
  // Interpolate in the original section frame; clamp dimensions to their neighbours
  // so the standing body/rug envelope and ground-level hoof endpoints remain bounded.
  const original=secs,tones=[];
  const sample=(values,i,t)=>{
    const p0=values[Math.max(0,i-1)],p1=values[i],p2=values[i+1],p3=values[Math.min(values.length-1,i+2)];
    const m1=(p2-p0)*PS.splineTension,m2=(p3-p1)*PS.splineTension;
    const v=(2*t*t*t-3*t*t+1)*p1+(t*t*t-2*t*t+t)*m1+(-2*t*t*t+3*t*t)*p2+(t*t*t-t*t)*m2;
    return THREE.MathUtils.clamp(v,Math.min(p1,p2),Math.max(p1,p2));
  };
  const channels=[0,1,2].map(k=>original.map(s=>s.p[k])),widths=original.map(s=>s.w),depths=original.map(s=>s.d);
  secs=[];
  for(let i=0;i<original.length-1;i++)for(let j=0;j<steps;j++){
    const t=j/steps;secs.push({p:channels.map(a=>sample(a,i,t)),w:sample(widths,i,t),d:sample(depths,i,t)});tones.push(cols[i]??cols[0]);
  }
  secs.push(original.at(-1));
  const pts = (s, i) => {
    const a = V(...secs[Math.max(0, i - 1)].p), b = V(...secs[Math.min(secs.length - 1, i + 1)].p), t = b.sub(a).normalize(), v = X.clone().cross(t).normalize().multiplyScalar(s.d), c = V(...s.p);
    return RING.map(([k, l]) => c.clone().addScaledVector(X, k * s.w).addScaledVector(v, l));
  };
  const rings = secs.map(pts);
  for (let i = 0; i + 1 < secs.length; i++) {
    const mid = V(...secs[i].p).add(V(...secs[i + 1].p)).multiplyScalar(0.5), col = tones[i];
    for (let k = 0; k < radial; k++) this.quad(rings[i][k], rings[i][(k + 1) % radial], rings[i + 1][(k + 1) % radial], rings[i + 1][k], mid, col);
  }
  for (const [ri, s, out] of [[0, secs[0], V(...secs[0].p).sub(V(...secs[1].p))], [secs.length - 1, secs[secs.length - 1], V(...secs[secs.length - 1].p).sub(V(...secs[secs.length - 2].p))]]) {
    const c = V(...s.p);
    for (let k = 0; k < radial; k++) {
      const a = rings[ri][k], b = rings[ri][(k + 1) % radial], n = b.clone().sub(a).cross(c.clone().sub(a));
      if (n.dot(out) >= 0) this.tri(a, b, c, cols[0]); else this.tri(b, a, c, cols[0]);
    }
  }
};

/** One C pony (unit: m, nose +z, ground y 0, withers 1.32; the C-pony proportions after the photo in #1293): a lofted barrel, a crested neck with a
 *  mane, a long head with muzzle, forelock, eyes, a blaze-star mark and two ears, four jointed legs (hock, cannon, fetlock) with black hooves and a tail.
 *  Colour codes: 1 = coat, 0 = the accent (mane, tail, lower legs), 0.45 muzzle, 2 = black, 3 = the white star (only where `aMark`). `aPart` says which part moves:
 *  0 body, 1 neck + mane, 2 head, 3–6 legs, 7 tail, 8 ears. */
export function ponyGeometry() {
  const s = new Soup(), COAT = [1, 0, 0], ACC = [0, 0, 0], BLACK = [2, 0, 0], MUZ = [0.45, 0, 0], STAR = [3, 0, 0], neck = P.pony.neck, base = V(...neck);
  const lean = 0.66, dir = V(0, Math.cos(lean), Math.sin(lean)), back = V(0, Math.sin(lean), -Math.cos(lean)), at = (t, o = 0) => base.clone().addScaledVector(dir, t).addScaledVector(back, o);
  s.partId = 0; // the barrel: croup, loin, belly, withers, shoulder, chest (z, belly y, back y, half-width)
  s.tube([[-0.78, 0.78, 1.18, 0.14], [-0.64, 0.68, 1.30, 0.22], [-0.3, 0.62, 1.27, 0.26], [0.05, 0.6, 1.29, 0.26], [0.35, 0.66, 1.34, 0.24], [0.58, 0.76, 1.26, 0.2], [0.72, 0.9, 1.15, 0.12]]
    .map(([z, y0, y1, w]) => ({ p: [0, (y0 + y1) / 2, z], w, d: (y1 - y0) / 2 })), [COAT]);
  s.partId = 1; s.pv = neck; // the neck: thick at the shoulder, slim under the ears (about its base)
  s.tube(PS.neck.map(([t,o,w,d])=>({p:at(t,o).toArray(),w,d})),[COAT]);
  for(const x of PS.hair.offsets) s.tube(PS.hair.mane.map(([t,o],i)=>({p:at(t,o).add(V(x,0,0)).toArray(),w:i===PS.hair.mane.length-1?PS.hair.width/2:PS.hair.width,d:PS.hair.depth})),[ACC],PS.hair.radial,PS.hair.steps);
  const tip = at(0.72), pitch = 0.91, hd = V(0, -Math.sin(pitch), Math.cos(pitch)), hu = V(0, Math.cos(pitch), Math.sin(pitch));
  const hp = (k, o = 0, x = 0) => tip.clone().addScaledVector(hd, k).addScaledVector(hu, o).add(V(x, 0, 0)).toArray();
  s.partId = 2; s.pv = tip.toArray(); // the head, hanging about 50° below level (about the neck's top)
  s.tube(PS.head.map(([t,o,w,d])=>({p:hp(t,o),w,d})),[COAT,COAT,COAT,COAT,MUZ,MUZ]);
  s.tube(PS.star.map(([t,o,w,d])=>({p:hp(t,o),w,d})),[STAR]);
  for(const x of PS.hair.offsets) s.tube(PS.hair.forelock.map(([t,o],i)=>({p:hp(t,o,x),w:i===PS.hair.forelock.length-1?PS.hair.width/2:PS.hair.width,d:PS.hair.depth/2})),[ACC],PS.hair.radial,PS.hair.steps);
  // Shallow lenses sit on the side of the head; eyes/nostrils share the same draw.
  const lens=(spec,side)=>{
    const c=V(...hp(spec.at[0],spec.at[1],side*spec.at[2])),g=new THREE.SphereGeometry(1,...PS.faceSegments),p=g.attributes.position,index=g.index;
    const point=i=>c.clone().add(V(side*p.getX(i)*spec.scale[0],0,0)).addScaledVector(hu,p.getY(i)*spec.scale[1]).addScaledVector(hd,p.getZ(i)*spec.scale[2]);
    for(let i=0;i<index.count;i+=3){const a=point(index.getX(i)),b=point(index.getX(i+1)),d=point(index.getX(i+2));if(side>0)s.tri(a,b,d,BLACK);else s.tri(a,d,b,BLACK)}g.dispose();
  };
  for(const side of [-1,1]){lens(PS.eyes,side);lens(PS.nostrils,side);}
  s.partId = 8; // the ears (about their roots)
  for (const k of [-1, 1]) {
    const r=hp(-0.01,0.1,k*0.055),up=V(k*0.12,0.98,0.1).normalize();
    s.pv=r;s.tube(PS.ears.map(([t,w,d])=>({p:V(...r).addScaledVector(up,t).toArray(),w,d})),[COAT]);
  }
  // legs, swinging about the hip (pivot y 0.68): y, z range, half-width; the lower leg takes the accent, the hoof black
  const leg = (id, x, rows) => {
    s.partId = id; s.pv = [x, 0.68, (rows[0][1] + rows[0][2]) / 2];
    s.tube(rows.map(([y, z0, z1, w]) => ({ p: [x, y, (z0 + z1) / 2], w, d: (z1 - z0) / 2 })), [COAT, COAT, COAT, ACC, ACC, ACC, BLACK, BLACK]);
  };
  const fore = [[0.92, 0.34, 0.66, 0.1], [0.62, 0.42, 0.62, 0.075], [0.47, 0.43, 0.6, 0.07], [0.4, 0.46, 0.58, 0.05], [0.13, 0.47, 0.57, 0.045], [0.07, 0.45, 0.59, 0.058], [0.06, 0.45, 0.59, 0.065], [0, 0.42, 0.64, 0.08]];
  const hind = [[1.0, -0.78, -0.36, 0.12], [0.72, -0.74, -0.42, 0.095], [0.5, -0.8, -0.58, 0.07], [0.42, -0.74, -0.6, 0.05], [0.13, -0.68, -0.56, 0.045], [0.07, -0.7, -0.54, 0.058], [0.06, -0.7, -0.54, 0.065], [0, -0.72, -0.52, 0.08]];
  leg(3, -0.15, fore); leg(4, 0.15, fore); leg(5, -0.16, hind); leg(6, 0.16, hind);
  s.partId = 7; s.pv = [0, 1.2, -0.72]; // the tail, a dock and a hanging switch, swishing about its root
  for(const x of PS.hair.offsets) s.tube(PS.hair.tail.map(([y,z,w,d],i)=>({p:[x*(1+i/PS.hair.tail.length),y,z],w,d})),[ACC],PS.hair.radial,PS.hair.steps);
  const geometry=s.geometry(true),position=geometry.attributes.position,normal=geometry.attributes.normal,part=geometry.attributes.aPart;
  // Average coincident surface normals within each moving part, preserving colour
  // boundaries without a hard lighting seam or extra material/draw.
  const sums=new Map(),keys=[];
  for(let i=0;i<position.count;i++){
    const key=`${part.getX(i)}:${Math.round(position.getX(i)*1e5)},${Math.round(position.getY(i)*1e5)},${Math.round(position.getZ(i)*1e5)}`;
    keys.push(key);let n=sums.get(key);if(!n){n=new THREE.Vector3();sums.set(key,n)}n.add(new THREE.Vector3().fromBufferAttribute(normal,i));
  }
  for(let i=0;i<normal.count;i++){const n=sums.get(keys[i]).normalize();normal.setXYZ(i,n.x,n.y,n.z)}
  return geometry;
}

/** The ponies' material: lit, vertex tones mixed per instance between a coat and an accent colour; `aAnim` = (leg phase, leg swing, neck pitch, tail sway),
 *  `aAnim2` = (ear flick, head turn, 0, 0), `aMark` = the star on the forehead (0 / 1). */
function ponyMaterial() {
  const m = new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.92, metalness: 0 });
  m.onBeforeCompile = (sh) => {
    const neck = V(...P.pony.neck), lean = 0.66;
    sh.uniforms.uNeck = { value: neck };
    sh.uniforms.uTip = { value: neck.clone().addScaledVector(V(0, Math.cos(lean), Math.sin(lean)), 0.72) };
    sh.vertexShader = sh.vertexShader
      .replace('#include <common>', `#include <common>
        attribute float aPart; attribute vec3 aPivot; attribute vec3 aCoat; attribute vec3 aAccent; attribute vec4 aAnim; attribute vec4 aAnim2; attribute float aMark; uniform vec3 uNeck; uniform vec3 uTip;
        vec3 rotX(vec3 v, float a) { float c = cos(a), s = sin(a); return vec3(v.x, v.y * c - v.z * s, v.y * s + v.z * c); }
        vec3 rotY(vec3 v, float a) { float c = cos(a), s = sin(a); return vec3(v.x * c + v.z * s, v.y, -v.x * s + v.z * c); }
        vec3 rotZ(vec3 v, float a) { float c = cos(a), s = sin(a); return vec3(v.x * c - v.y * s, v.x * s + v.y * c, v.z); }
        vec3 about(vec3 v, vec3 o, bool isPos, int axis, float a) { vec3 q = isPos ? v - o : v; q = axis == 0 ? rotX(q, a) : axis == 1 ? rotY(q, a) : rotZ(q, a); return isPos ? q + o : q; }
        vec3 animate(vec3 v, bool isPos) {
          float p = aPart;
          if (p < 0.5) return v;
          if (p < 1.5) return about(about(v, uNeck, isPos, 0, aAnim.z), uNeck, isPos, 1, aAnim2.y * 0.4);
          if (p < 2.5 || p > 7.5) { // head and ears: counter-pitch and turn about the neck's top, then the neck's own movement
            vec3 q = v;
            if (p > 7.5) q = about(q, aPivot, isPos, 0, -aAnim2.x);
            q = about(about(q, uTip, isPos, 0, -aAnim.z * 0.55), uTip, isPos, 1, aAnim2.y * 0.6);
            return about(about(q, uNeck, isPos, 0, aAnim.z), uNeck, isPos, 1, aAnim2.y * 0.4);
          }
          if (p < 6.5) { float ph = (p > 3.5 && p < 5.5) ? 3.14159 : 0.0; if (p > 4.5 && p < 5.5) ph = 3.14159; return about(v, aPivot, isPos, 0, sin(aAnim.x + ph) * aAnim.y); }
          return about(v, aPivot, isPos, 2, aAnim.w);
        }`)
      .replace('#include <color_vertex>', 'vColor = color.r > 2.5 ? mix(aCoat, vec3(0.9), aMark) : color.r > 1.5 ? vec3(0.03) : mix(aAccent, aCoat, clamp(color.r, 0.0, 1.0));')
      .replace('#include <beginnormal_vertex>', '#include <beginnormal_vertex>\n objectNormal = animate(objectNormal, false);')
      .replace('#include <begin_vertex>', '#include <begin_vertex>\n transformed = animate(transformed, true);');
  };
  return m;
}

/** #2127: the rigged pony's own material gets two uniforms: `uPonyMane` (local wind offset x, z in m, ripple m, seconds) moves the mane and
 *  forelock (the mane/points palette region of the GLB UVs, above the withers and ahead of the shoulder: not the tail or the legs) in
 *  bind space before skinning, so it rides on the neck; `uPonyTwitch` (bind-space centre, m) shivers the coat along its normal round
 *  that spot (a fly). One program for both ponies (same cache key), no new pass; the shadow keeps the unpatched depth shader. */
export function patchPonyMotion(material) {
  const u = { uPonyMane: { value: new THREE.Vector4() }, uPonyTwitch: { value: new THREE.Vector4() } };
  const prev = material.onBeforeCompile;
  material.onBeforeCompile = (sh, r) => {
    prev?.call(material, sh, r);
    Object.assign(sh.uniforms, u);
    sh.vertexShader = sh.vertexShader
      .replace('#include <common>', `#include <common>
        uniform vec4 uPonyMane; uniform vec4 uPonyTwitch;`)
      .replace('#include <begin_vertex>', `#include <begin_vertex>
        {
          float hair = step(0.2, uv.x) * step(uv.x, 0.4) * step(1.15, position.y) * step(0.35, position.z);
          float rip = sin(uPonyMane.w * 6.3 + position.z * 15.0) , rip2 = cos(uPonyMane.w * 4.7 + position.z * 11.0 + position.y * 7.0);
          transformed.xz += hair * (uPonyMane.xy + uPonyMane.z * vec2(rip, rip2));
          transformed.y += hair * 0.25 * length(uPonyMane.xy);
          vec3 dv = position - uPonyTwitch.xyz;
          float coat = 1.0 - step(0.2, uv.x);
          transformed += objectNormal * (coat * uPonyTwitch.w * exp(-dot(dv, dv) / ${(PM.flies.radius ** 2).toFixed(4)}) * sin(uPonyMane.w * 55.0));
        }`);
  };
  material.customProgramCacheKey = () => 'pony-motion-2127';
  material.needsUpdate = true;
  return u;
}

// --- Rigged GLB pony loader and dynamic canvas texture atlas -----------------------------------
let riggedPonyData = null;
let riggedPonyLoading = null;

export function loadRiggedPonyModel() {
  if (riggedPonyData) return Promise.resolve(riggedPonyData);
  if (riggedPonyLoading) return riggedPonyLoading;

  riggedPonyLoading = new Promise((resolve, reject) => {
    try {
      const isNode = typeof process !== 'undefined' && process?.versions?.node;
      if (isNode) {
        if (typeof self === 'undefined') globalThis.self = globalThis;
        Promise.all([
          import('node:fs'),
          import('node:path'),
          import('three/examples/jsm/loaders/GLTFLoader.js')
        ]).then(([fs, path, { GLTFLoader }]) => {
          const modelPath = path.resolve(process.cwd(), 'models/pony-rigged.glb');
          if (!fs.existsSync(modelPath)) {
            resolve(null);
            return;
          }
          const buf = fs.readFileSync(modelPath);
          const arrayBuffer = buf.buffer.slice(buf.byteOffset, buf.byteOffset + buf.byteLength);
          new GLTFLoader().parse(arrayBuffer, '', (gltf) => {
            riggedPonyData = gltf;
            resolve(gltf);
          }, reject);
        }).catch((err) => {
          console.warn('Node GLTF pony load fallback:', err);
          resolve(null);
        });
      } else {
        import('three/addons/loaders/GLTFLoader.js').then(({ GLTFLoader }) => {
          const url = modelURL('../models/pony-rigged.glb', import.meta.url).href;
          new GLTFLoader().load(url, (gltf) => {
            riggedPonyData = gltf;
            resolve(gltf);
          }, undefined, (err) => {
            console.warn('Could not load pony-rigged.glb:', err);
            resolve(null);
          });
        }).catch(reject);
      }
    } catch {
      resolve(null);
    }
  });

  return riggedPonyLoading;
}

if (typeof window !== 'undefined') {
  loadRiggedPonyModel().catch(() => {});
}

/** Five padded palette regions baked into the offline GLB UVs: coat, mane/points,
 * eyes/hooves, optional forehead star and muzzle. No overlapping UV painting. */
export function createPonyTexture({ coat, accent, star }) {
  if (typeof document === 'undefined') return null;
  const canvas=document.createElement('canvas');canvas.width=160;canvas.height=16;
  const ctx=canvas.getContext('2d');if(!ctx)return null;
  const muzzle=new THREE.Color(coat).lerp(new THREE.Color(0x292421),0.65);
  const palette=[coat,accent,0x151413,star?0xf3eee5:coat,muzzle];
  palette.forEach((value,i)=>{ctx.fillStyle='#'+new THREE.Color(value).getHexString();ctx.fillRect(i*32,0,32,16);});
  const texture=new THREE.CanvasTexture(canvas);texture.colorSpace=THREE.SRGBColorSpace;
  texture.generateMipmaps=false;texture.minFilter=THREE.LinearFilter;
  return texture;
}

/** The worn track just inside the fence (soil colour) as land-mesh geometry for southbackdrop.js: `ground(x, z)` → y. Empty when too short. */
export function paddockLandParts(ground) {
  const ring = insetRing(outline, P.inset + P.track.inset), pos = [], col = [], c = new THREE.Color(P.track.color), w = P.track.w / 2;
  const n = ring.length;
  for (let i = 0; i < n; i++) {
    const a = ring[i], b = ring[(i + 1) % n], dx = b[0] - a[0], dz = b[1] - a[1], l = Math.hypot(dx, dz);
    if (!l) continue;
    const nx = -dz / l * w, nz = dx / l * w, q = [[a[0] - nx, a[1] - nz], [a[0] + nx, a[1] + nz], [b[0] + nx, b[1] + nz], [b[0] - nx, b[1] - nz]];
    const grid = ground.surfaceGrid?.() ?? ground.grid?.(), triangles = grid ? cutAtTerrain(q, grid) : [[q[0], q[1], q[2]], [q[0], q[2], q[3]]];
    for (const t of triangles) for (const [x, z] of t) pos.push(x, ground(x, z) + 0.07, z); // #1420: same quad footprint/lift across every actual terrain fold
  }
  if (!pos.length) return [];
  for (let i = 0; i < pos.length / 3; i++) col.push(c.r, c.g, c.b);
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  g.computeVertexNormals();
  g.setAttribute('color', new THREE.Float32BufferAttribute(col, 3));
  return [g];
}

/** The grass tufts (#1315, #1342): ONE instanced mesh, each tuft two crossed quads (4 triangles); the fine blades are cut out in the fragment shader (alpha test), the height comes from the mask texture in the vertex shader. */
function grassGeometry() {
  const G = P.grass, pos = [], col = [], nor = [], uvs = [], a = new THREE.Color(G.colors[0]), b = new THREE.Color(G.colors[1]);
  for (let k = 0; k < 2; k++) {
    const ang = k * Math.PI / 2 + 0.3, c = Math.cos(ang) * G.w / 2, s = Math.sin(ang) * G.w / 2;
    const q = [[-c, 0, -s, a, 0, 0], [c, 0, s, a, 1, 0], [c, 1, s, b, 1, 1], [-c, 1, -s, b, 0, 1]];
    for (const i of [0, 1, 2, 0, 2, 3]) { pos.push(q[i][0], q[i][1], q[i][2]); col.push(q[i][3].r, q[i][3].g, q[i][3].b); nor.push(0, 1, 0); uvs.push(q[i][4] + k * 7.31, q[i][5]); }
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.setAttribute('normal', new THREE.Float32BufferAttribute(nor, 3)); g.setAttribute('color', new THREE.Float32BufferAttribute(col, 3));
  g.setAttribute('gUv', new THREE.Float32BufferAttribute(uvs, 2));
  return g;
}

function grassMaterial(mask, box) {
  const G = P.grass, m = new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 1, metalness: 0, side: THREE.DoubleSide });
  m.onBeforeCompile = (sh) => {
    sh.uniforms.uMask = { value: mask }; sh.uniforms.uBox = { value: box }; sh.uniforms.uLen = { value: new THREE.Vector2(G.short, G.long) };
    sh.vertexShader = sh.vertexShader
      .replace('#include <common>', '#include <common>\n uniform sampler2D uMask; uniform vec4 uBox; uniform vec2 uLen; attribute vec2 gUv; varying vec2 vGu; varying float vGl;')
      .replace('#include <begin_vertex>', `#include <begin_vertex>
        vec2 gp = instanceMatrix[3].xz; float gm = texture2D(uMask, (gp - uBox.xy) * uBox.zw).r;
        vGu = gUv; vGl = gm; transformed.y *= mix(uLen.x, uLen.y, smoothstep(0.1, 0.9, gm));`);
    sh.fragmentShader = sh.fragmentShader
      .replace('#include <common>', `#include <common>
        varying vec2 vGu; varying float vGl;
        float gh(float n) { return fract(sin(n * 91.3458) * 47453.5453); }`)
      .replace('#include <alphatest_fragment>', `{ bool keep = false; // three overlapping rows of triangular blades: a dense shaggy carpet from 4 triangles
          for (int r = 0; r < 3; r++) { float fr = float(r), s = vGu.x * ${G.blades.toFixed(1)} + fr * 0.37, id = floor(s), tip = 0.5 + 0.5 * gh(id + fr * 31.0 + floor(vGu.x * 0.14) * 17.0), hw = 0.5 * (1.0 - vGu.y / tip) * (1.0 + 0.3 * fr);
            if (vGu.y < tip && abs(fract(s) - 0.5) < hw) keep = true; }
          if (!keep) discard; }`);
  };
  return m;
}

const GRASS_KEY = 'lunden.paddockGrass';
// #1644: the shared paddock. The room (cloudflare/paddock.js) makes ONE player near the paddock the leader: its client simulates as
// before and, while others are near, sends a pony snapshot every `NET.every` s and the grass mask on request / every `NET.grass` s.
// The others follow: they draw the ponies gliding to the latest snapshot (one interval behind), animate legs / neck / ears locally,
// graze the mask locally where a pony grazes and take the leader's mask when it comes. A pat from a follower goes to the leader.
// Without the room (offline, solo, a stale leader) everything runs locally exactly as before.
export const PONY_STATES = ['idle', 'graze', 'walk', 'watch', 'pet', 'feed'];
const NET = { every: 1, grass: 30, stale: 3500, jump: 6 }; // s between snapshots / masks, ms without a snapshot before simulating locally again, m beyond which a pony is placed, not glided
const B64 = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/';

function treeNear(trees, x, z, r) {
  return trees.some(t => Math.abs(t.x - x) < r && Math.abs(t.z - z) < r && Math.hypot(t.x - x, t.z - z) < r);
}

/** Shared placement for the web paddock and the static Unreal export. */
export function paddockLayout(ground, trees) {
  const xs = fenceLine.map((q) => q[0]), zs = fenceLine.map((q) => q[1]), x0 = Math.min(...xs), x1 = Math.max(...xs), z0 = Math.min(...zs), z1 = Math.max(...zs);
  const nearbyTrees = trees.filter((t) => t.x > x0 - 5 && t.x < x1 + 5 && t.z > z0 - 5 && t.z < z1 + 5);
  const waypoints = [];
  const g = P.waypoint, h = 0.5;
  for (let x = Math.ceil(x0 / g) * g; x < x1; x += g) for (let z = Math.ceil(z0 / g) * g; z < z1; z += g) {
    if (!insideFence(x, z, P.keep) || treeNear(nearbyTrees, x, z, P.treeClear)) continue;
    const r = riverAt(x, z);
    if (r.distance < r.width / 2 + P.riverClear) continue;
    const sx = (ground(x + h, z) - ground(x - h, z)) / (2 * h), sz = (ground(x, z + h) - ground(x, z - h)) / (2 * h);
    if (Math.hypot(sx, sz) <= P.maxSlope) waypoints.push([x, z]);
  }
  // the gate, the trough and the shelter stand on waypoints near the footpath side
  const a = posts[gateSpan], b = posts[(gateSpan + 1) % posts.length], gm = [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2];
  const dx = b[0] - a[0], dz = b[1] - a[1], l = Math.hypot(dx, dz) || 1;
  let nx = dz / l, nz = -dx / l; if (!insideFence(gm[0] + nx, gm[1] + nz)) { nx = -nx; nz = -nz; }
  const gate = { x: gm[0], z: gm[1], nx, nz };
  const near = (px, pz, not) => waypoints.filter((w) => !not || Math.hypot(w[0] - not[0], w[1] - not[1]) > 9).sort((u, v) => Math.hypot(u[0] - px, u[1] - pz) - Math.hypot(v[0] - px, v[1] - pz))[0];
  const tw = near(gm[0] + nx * 9, gm[1] + nz * 9);
  // #1335/#1336: the shelter stands on flat ground well inside the fence (not on the slope), in view from the gate: the nearest flat site to the old spot, within 45 m of the gate
  const clearSite = (x, z) => !treeNear(nearbyTrees, x, z, P.shelter.edge - 1) && (() => { const r = riverAt(x, z); return r.distance >= r.width / 2 + P.riverClear + 3; })();
  const sw = shelterSite(ground, { target: [gm[0] + nx * 12 - nz * 16, gm[1] + nz * 12 + nx * 16], face: gm, not: tw, bbox: [gm[0] - 45, gm[1] - 45, gm[0] + 45, gm[1] + 45], clear: clearSite });
  const face = (w) => Math.atan2(gm[0] - w[0], gm[1] - w[1]);
  const spots = relocateShelter(ground, { trough: tw && { x: tw[0], z: tw[1], yaw: face(tw) + Math.PI / 2 }, shelter: sw && { x: sw.x, z: sw.z, yaw: sw.yaw } }, clearSite);
  const start = [near(gm[0] + nx * 14, gm[1] + nz * 14), near(gm[0] + nx * 18 + nz * 12, gm[1] + nz * 18 - nx * 12)];
  return { trees: nearbyTrees, waypoints, gate, spots, start };
}

export class Paddock {
  /** `ground(x, z)` → the surface y; `trees`: [{x, z}] trunks to keep clear of (surroundings' treeFeet). */
  constructor({ scene, camera, ground, trees = [] }) {
    Object.assign(this, { camera, ground, time: 0 });
    const { trees: nearbyTrees, waypoints, gate, spots, start } = paddockLayout(ground, trees);
    Object.assign(this, { trees: nearbyTrees, waypoints, gate, spots });
    this.fence = new THREE.Mesh(fenceGeometry(ground, this.spots), new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.9, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2 }));
    this.fence.name = 'paddock-fence'; this.fence.raycast = () => {}; this.fence.userData.noDetail = true; // the fence is seen from afar; fence collision is farwalk.js's
    scene.add(this.fence);
    // the ponies: one instanced mesh, two instances
    const animals = P.pony.animals, n = animals.length, geo = ponyGeometry();
    geo.setAttribute('aCoat', new THREE.InstancedBufferAttribute(new Float32Array(animals.flatMap((q) => lin(q.coat))), 3));
    geo.setAttribute('aMark', new THREE.InstancedBufferAttribute(new Float32Array(animals.map((q) => q.star ? 1 : 0)), 1));
    geo.setAttribute('aAccent', new THREE.InstancedBufferAttribute(new Float32Array(animals.flatMap((q) => lin(q.accent))), 3));
    this.anim = new THREE.InstancedBufferAttribute(new Float32Array(n * 4), 4); this.anim.setUsage(THREE.DynamicDrawUsage);
    geo.setAttribute('aAnim', this.anim);
    this.anim2 = new THREE.InstancedBufferAttribute(new Float32Array(n * 4), 4); this.anim2.setUsage(THREE.DynamicDrawUsage);
    geo.setAttribute('aAnim2', this.anim2);
    this.mesh = new THREE.InstancedMesh(geo, ponyMaterial(), n);
    this.mesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
    this.mesh.name = 'paddock-ponies'; this.mesh.raycast = () => {}; this.mesh.userData.noDetail = true; this.mesh.userData.warmDraw = true; // not a target; drawn once by the warm-up
    this.mesh.boundingSphere = new THREE.Sphere(new THREE.Vector3(centre.x, 0, centre.z), centre.r + 10); // (the whole paddock: culled by the frustum as one)
    this.mesh.boundingSphere.center.y = ground(centre.x, centre.z);
    this.mesh.visible = false;
    scene.add(this.mesh);
    this.blankets = ponyBlankets(this.mesh); // #1397: shared actual torso matrices and parent culling.
    this.ponies = animals.map((a, i) => {
      const w = start[i] ?? this.waypoints[i] ?? [centre.x, centre.z], rnd = mulberry(a.seed * 1000 + 1280);
      return { name: a.name, rnd, x: w[0], z: w[1], y: ground(w[0], w[1]), yaw: rnd() * 6.283, state: 'graze', left: 2 + rnd() * 8, target: null, goal: null, phase: rnd() * 6.283, amp: 0, neck: 1.2, tail: 0, tailT: rnd() * 6, chew: rnd() * 6, ear: 0, earP: -1, earT: 2 + rnd() * 6, headYaw: 0, petT: 0, scale: P.pony.withers / 1.32, motion: newPonyMotion(a.seed), windL: { x: 0, z: 0, power: 0 }, drift: null, legSpeed: P.pony.speed }; // motion: #2127
    });
    // "Klappa" (#1293): an invisible pick box per pony, kept out of the scene (so darts and other rays never see it); only main.js's focus ray tests them
    this.picks = this.ponies.map((p, i) => {
      const pick = new THREE.Mesh(new THREE.BoxGeometry(0.75, 1.5, 2.1), new THREE.MeshBasicMaterial()); pick.visible = false;
      pick.userData.door = { name: p.name, kind: 'pony', verb: 'klappa', pickable: pick, pet: () => this.pet(i) };
      return pick;
    });
    this.hearts = this.ponies.map(() => new Hearts(scene, P.pony.hearts, P.pony.heartScale)); // #1320: pink hearts rise from a petted pony's head
    this.onPet = null; // set by main.js: scores a pat (#1320)
    this.matrix = new THREE.Matrix4(); this.quat = new THREE.Quaternion(); this.pos = new THREE.Vector3(); this.scl = new THREE.Vector3(); this.up = new THREE.Vector3(0, 1, 0);
    this.fwd = new THREE.Vector3(0, 0, 1); this.axisX = new THREE.Vector3(1, 0, 0); this.rollQ = new THREE.Quaternion(); // #2127
    this.initGrass(scene, ground);
    this.initShelter();
    this.feed = new PaddockFeed(scene, ground, this.spots.shelter, this.sheds);
    this.winterDecor = shelterWinter(ground, this.spots.shelter); scene.add(this.winterDecor);
    this.net = null; this.lead = false; this.followers = 0; this.followUntil = 0; this.netT = 0; this.grassT = 0; // #1644: set by main.js: { ready(), send(m) }

    this.riggedPonies = null;
    if (riggedPonyData) {
      this.setupRiggedPonies(riggedPonyData, scene);
    } else {
      loadRiggedPonyModel().then((gltf) => {
        if (gltf) this.setupRiggedPonies(gltf, scene);
      }).catch(() => {});
    }

    this.write();
  }

  setupRiggedPonies(gltf, scene) {
    if (!gltf || this.riggedPonies) return;
    this.riggedPonies = [];
    const animals = P.pony.animals;

    for (let i = 0; i < animals.length; i++) {
      const a = animals[i];
      const clonedScene = SkeletonUtils.clone(gltf.scene);
      let skinnedMesh = null;
      clonedScene.traverse((obj) => {
        if (obj.isSkinnedMesh) {
          skinnedMesh = obj;
          skinnedMesh.castShadow = true;
          skinnedMesh.receiveShadow = false;
        }
      });

      const tex = createPonyTexture(a);
      if (tex && skinnedMesh) {
        skinnedMesh.material = skinnedMesh.material.clone();
        skinnedMesh.material.map = tex;
        skinnedMesh.material.roughness = 0.85;
        skinnedMesh.material.needsUpdate = true;
      }
      const motionUniforms = skinnedMesh ? patchPonyMotion(skinnedMesh.material) : null; // #2127: mane in the wind, skin twitches

      let mixer = null;
      const actions = {};
      let activeAction = null;
      if (gltf.animations && gltf.animations.length > 0) {
        mixer = new THREE.AnimationMixer(clonedScene);
        for (const clip of gltf.animations) {
          actions[clip.name] = mixer.clipAction(clip);
        }
        if (actions['idle']) {
          activeAction = actions['idle'];
          activeAction.play();
        }
      }

      const headBone = clonedScene.getObjectByName('Joint_Head');
      const neckBone = clonedScene.getObjectByName('Joint_Neck');
      // #2127: the bones that get procedural offsets, each with its clean (clip-only) pose
      const J = (n) => clonedScene.getObjectByName('Joint_' + n), bones = { head: headBone, earL: J('Ear_L'), earR: J('Ear_R'), tail: ['Base', 'Mid', 'Tip'].map((n) => J('Tail_' + n)) };
      for (const f of ['Front', 'Back']) for (const sd of ['L', 'R']) { bones['leg' + f + sd] = J(`Leg_${f}_${sd}`); bones['knee' + f + sd] = J(`Knee_${f}_${sd}`); bones['hoof' + f + sd] = J(`Hoof_${f}_${sd}`); }
      const clean = new Map();
      for (const b of [bones.earL, bones.earR, ...bones.tail, ...Object.keys(bones).filter((k) => /^(leg|knee|hoof)/.test(k)).map((k) => bones[k])]) if (b) clean.set(b, b.quaternion.clone());

      clonedScene.name = 'paddock-pony-' + a.name;
      scene.add(clonedScene);
      this.riggedPonies.push({
        object: clonedScene,
        skinnedMesh,
        headBone,
        neckBone,
        mixer,
        actions,
        activeAction,
        currentClip: 'idle',
        baseHeadQ: headBone?.quaternion.clone(),
        baseNeckQ: neckBone?.quaternion.clone(),
        bones, clean, motionUniforms
      });
    }

    if (this.mesh && this.mesh.material) {
      this.mesh.material.visible = false;
    }
  }

  /** The grass-length mask (#1315) and its tufts: random grazed patches per session, the places the ponies stand most grazed short. */
  initGrass(scene, ground) {
    const G = P.grass, xs = fenceLine.map((q) => q[0]), zs = fenceLine.map((q) => q[1]), x0 = Math.min(...xs) - 2, z0 = Math.min(...zs) - 2;
    const W = Math.ceil((Math.max(...xs) + 2 - x0) / G.cell), H = Math.ceil((Math.max(...zs) + 2 - z0) / G.cell);
    this.gm = { x0, z0, W, H, v: new Float32Array(W * H).fill(1), t: 0, dirty: false, acc: 0 };
    const rnd = mulberry((Math.random() * 1e9) | 0), eat = (x, z, r, lvl) => this.eatAt(x, z, r, lvl, 1);
    this.gm.real = Date.now(); this.gm.saved = 0;
    if (!this.loadGrass()) for (let i = 0; i < G.patches && this.waypoints.length; i++) { const w = this.waypoints[Math.floor(rnd() * this.waypoints.length)]; eat(w[0] + (rnd() - 0.5) * 4, w[1] + (rnd() - 0.5) * 4, G.radius[0] + rnd() * (G.radius[1] - G.radius[0]), G.level); }
    if (!this.gm.loaded) for (const sp of [this.spots.trough, this.spots.shelter]) if (sp) eat(sp.x, sp.z, G.around, G.level);
    addEventListener('pagehide', () => this.saveGrass());
    this.maskTex = new THREE.DataTexture(new Uint8Array(W * H), W, H, THREE.RedFormat, THREE.UnsignedByteType);
    this.maskTex.minFilter = this.maskTex.magFilter = THREE.LinearFilter; this.maskTex.wrapS = this.maskTex.wrapT = THREE.ClampToEdgeWrapping;
    this.uploadGrass();
    const spots = [];
    for (let x = Math.ceil(x0 / G.spacing) * G.spacing; x < x0 + W * G.cell; x += G.spacing) for (let z = Math.ceil(z0 / G.spacing) * G.spacing; z < z0 + H * G.cell; z += G.spacing) {
      const px = x + (rnd() - 0.5) * G.spacing * 0.9, pz = z + (rnd() - 0.5) * G.spacing * 0.9;
      if (!insideFence(px, pz, G.margin)) continue;
      const r = riverAt(px, pz); if (r.distance < r.width / 2 + 2) continue;
      spots.push([px, pz, rnd() * 6.283, 0.75 + rnd() * 0.6]);
    }
    const mesh = new THREE.InstancedMesh(grassGeometry(), grassMaterial(this.maskTex, new THREE.Vector4(x0, z0, 1 / (W * G.cell), 1 / (H * G.cell))), Math.max(1, spots.length));
    const m = new THREE.Matrix4(), q = new THREE.Quaternion(), v = new THREE.Vector3(), sc = new THREE.Vector3(), up = new THREE.Vector3(0, 1, 0);
    spots.forEach((t, i) => mesh.setMatrixAt(i, m.compose(v.set(t[0], ground(t[0], t[1]) + 0.02, t[1]), q.setFromAxisAngle(up, t[2]), sc.set(t[3], t[3], t[3]))));
    mesh.count = spots.length; mesh.name = 'paddock-grass'; mesh.raycast = () => {}; mesh.userData.noDetail = true; mesh.userData.warmDraw = true; mesh.visible = false;
    mesh.boundingSphere = this.mesh.boundingSphere.clone(); mesh.castShadow = false; mesh.receiveShadow = false;
    registerSeasonal((month) => { this.snowy = snowLies(month); });
    this.grass = mesh; scene.add(mesh);
  }
  /** #1342: the mask survives reloads (localStorage, with its time stamp); the time away regrows it like time played. Returns whether a saved mask was used. */
  loadGrass() {
    const g = this.gm;
    try {
      const d = JSON.parse(localStorage.getItem(GRASS_KEY) ?? 'null');
      if (!d || d.W !== g.W || d.H !== g.H || typeof d.t !== 'number') return false;
      const bin = atob(d.v); if (bin.length !== g.v.length) return false;
      const up = Math.max(0, Date.now() - d.t) / 1000 * P.grass.regrow;
      for (let k = 0; k < bin.length; k++) g.v[k] = Math.min(1, bin.charCodeAt(k) / 255 + up);
      return g.loaded = true;
    } catch { return false; }
  }
  saveGrass() {
    const g = this.gm; let bin = ''; for (let k = 0; k < g.v.length; k++) bin += String.fromCharCode(Math.round(g.v[k] * 255));
    try { localStorage.setItem(GRASS_KEY, JSON.stringify({ W: g.W, H: g.H, t: Date.now(), v: btoa(bin) })); } catch { /* private mode / full */ }
    g.saved = Date.now();
  }
  /** Regrow the whole mask by the larger of the simulated and the real time since the last call (hidden tabs, being far away), save now and then. */
  growGrass(dt) {
    const g = this.gm; g.acc += dt;
    if (g.acc < 1) return;
    const now = Date.now(), up = Math.max(g.acc, Math.min(now - g.real, 864e5 * 4) / 1000) * P.grass.regrow; g.acc = 0; g.real = now;
    for (let k = 0; k < g.v.length; k++) if (g.v[k] < 1) g.v[k] = Math.min(1, g.v[k] + up);
    g.dirty = true;
    if (now - g.saved > P.grass.save * 1000) this.saveGrass();
  }
  inside(x, z) { return insideFence(x, z, P.grass.margin); }
  /** The mask value (0 grazed .. 1 long) at a world point; 1 outside the mask. */
  grassAt(x, z) {
    const g = this.gm, i = Math.floor((x - g.x0) / P.grass.cell), j = Math.floor((z - g.z0) / P.grass.cell);
    return i < 0 || j < 0 || i >= g.W || j >= g.H ? 1 : g.v[j * g.W + i];
  }
  /** Graze the mask round (x, z): cells within `r` m lose `amount` (`lvl` mode: set at most to `amount`), softer towards the rim. */
  eatAt(x, z, r, amount, mode = 0) {
    const g = this.gm, c = P.grass.cell, i0 = Math.max(0, Math.floor((x - r - g.x0) / c)), i1 = Math.min(g.W - 1, Math.floor((x + r - g.x0) / c)), j0 = Math.max(0, Math.floor((z - r - g.z0) / c)), j1 = Math.min(g.H - 1, Math.floor((z + r - g.z0) / c));
    for (let j = j0; j <= j1; j++) for (let i = i0; i <= i1; i++) {
      const d = Math.hypot(g.x0 + (i + 0.5) * c - x, g.z0 + (j + 0.5) * c - z); if (d > r) continue;
      const k = j * g.W + i, f = 1 - 0.6 * (d / r);
      g.v[k] = mode ? Math.min(g.v[k], amount + (1 - amount) * (d / r) ** 4) : Math.max(0, g.v[k] - amount * f);
    }
    g.dirty = true;
  }
  uploadGrass() { const g = this.gm, a = this.maskTex.image.data; for (let i = 0; i < g.v.length; i++) a[i] = Math.round(g.v[i] * 255); this.maskTex.needsUpdate = true; g.dirty = false; }

  /** #1316: the sheltered places (paddockshelter.js) and the rain / snow state. */
  initShelter() {
    this.shelterPlaces = shelterSpots(this.spots.shelter, (x, z) => insideFence(x, z, P.keep - 0.8));
    this.sheds = this.shelterPlaces.filter((q) => q.kind === 'shed');
    this.rainWatch = new RainWatch(); this.rainy = false; this.winter = false; this.winterSeen = false;
    this.month = seasonState().month > 0 ? seasonState().month : 7; this.rain = 0;
    registerSeasonal((month) => { this.winter = snowCovered(month); this.month = month; }); // #2127: the fly months
    for (const p of this.ponies) { p.spot = null; p.seek = false; p.gone = false; }
  }
  stable(i) { return this.sheds.length ? this.sheds[i % this.sheds.length] : null; }
  /** #1352: winter uses the two actual places under the visible shed's roof. */
  restInShed(p, i) {
    const sp = this.stable(i);
    if (sp) { p.x = sp.x; p.z = sp.z; p.y = this.ground(p.x, p.z); p.yaw = this.spots.shelter.yaw; }
    p.gone = false; p.state = 'idle'; p.left = 1 + i * 4; p.goal = null; p.target = null; p.spot = sp; p.eat = false;
  }
  /** Send a pony (not one being patted) to decide again in `after` s. */
  nudge(p, after) { if (p.state === 'pet') return; p.state = 'idle'; p.left = after; p.goal = null; p.eat = false; }
  /** Per frame: the rain watch and the snow months. `show` false = nobody can see the paddock, so things change at once. */
  shelterTick(dt, rain, show) {
    const ev = this.rainWatch.update(dt, rain);
    this.rainy = this.rainWatch.wanted;
    if (ev > 0) { // a shower begins: each pony goes under cover with probability `chance` (at least one does)
      this.ponies.forEach((p) => { p.seek = p.rnd() < P.rain.chance; });
      if (!this.ponies.some((p) => p.seek)) this.ponies[0].seek = true;
      this.ponies.forEach((p, i) => { if (!p.gone) this.nudge(p, 0.3 + i * 1.5); });
    } else if (ev < 0 && !this.winter) this.ponies.forEach((p, i) => { if (p.spot) { p.spot = null; this.nudge(p, 0.5 + i * 2.5); } }); // dry again: out into the paddock (unless winter keeps them in the shed)
    if (this.winter !== this.winterSeen) {
      this.winterSeen = this.winter;
      this.ponies.forEach((p, i) => {
        if (this.winter && !show) this.restInShed(p, i);
        else { p.gone = false; p.spot = null; this.nudge(p, 0.3 + i * 3); }
      });
    }
  }
  /** Called first by `decide`: true when the rain / snow has decided what pony `p` does next. */
  shelterDecide(p, i) {
    const r = p.rnd;
    if (this.winter) { // walk into the visible shelter and remain there
      const sp = this.stable(i);
      if (!sp || Math.hypot(sp.x - p.x, sp.z - p.z) < 0.5) { this.restInShed(p, i); return true; }
      const t = this.hop(p, sp.x, sp.z);
      if (!t) { p.state = 'idle'; p.left = 1; p.eat = false; return true; } // retry a route; never disappear in the open
      p.goal = null; p.target = t; p.state = 'walk'; p.eat = false; return true;
    }
    if (!this.rainy || !p.seek) { p.spot = null; return false; }
    const taken = this.ponies.filter((q) => q !== p && q.spot).map((q) => q.spot);
    if (!p.spot || taken.includes(p.spot)) { // the best free place: near, with some choice (a tree, or the roof)
      let best = null, bs = Infinity;
      for (const sp of this.shelterPlaces) { if (taken.some((t) => Math.hypot(t.x - sp.x, t.z - sp.z) < P.pony.gap)) continue; const sc = Math.hypot(sp.x - p.x, sp.z - p.z) + r() * 25; if (sc < bs) { bs = sc; best = sp; } }
      p.spot = best;
    }
    if (!p.spot) return false;
    if (Math.hypot(p.spot.x - p.x, p.spot.z - p.z) < 0.9) { p.state = 'idle'; p.left = 3 + r() * 4; p.goal = null; return true; } // standing in the dry
    const t = this.hop(p, p.spot.x, p.spot.z);
    if (!t) return false;
    p.goal = null; p.target = t; p.state = 'walk'; p.eat = false; return true;
  }

  /** What E can aim at: the ponies' pick boxes while the paddock is within view distance. */
  targets() { return this.mesh.visible ? this.picks.filter((_, i) => !this.ponies[i].gone) : []; }
  /** Pat pony `i`: it stops, turns its head to the hand, flicks its ears, lowers its muzzle and nickers (a short sound), its tail swishes. */
  pet(i, from = null) {
    const p = this.ponies[i]; if (!p) return false;
    const fresh = p.state !== 'pet'; // a pat while it is already being petted renews it but scores and nickers once
    if (this.following()) { // #1644: the leader's pony stops; here the pat shows at once and is scored
      if (fresh) this.petShow(p, i);
      p.state = 'pet'; p.petT = P.pony.pet; p.petAt = performance.now(); p.earP = 0; p.earT = 0.5;
      if (fresh) { discoverCreature(`pony:${p.name}`, 'pet'); this.onPet?.(p.name); }
      this.net?.send({ t: 'pk', k: 'pet', i });
      return true;
    }
    p.state = 'pet'; p.petT = p.left = P.pony.pet; p.target = null; p.goal = null; p.earP = 0; p.earT = 0.5; p.feedGoal = null;
    p.face = from; // #1644: a follower's pat (from = its feet [x, z]): the pony turns to that player instead of this camera
    if (fresh) {
      this.petShow(p, i);
      if (!from) { discoverCreature(`pony:${p.name}`, 'pet'); this.onPet?.(p.name); }
    }
    return true;
  }
  petShow(p, i) { const head = this.headPos(p); sfx.whinny(head, i ? 0.92 : 1.08); this.hearts[i].burst(head); } // a happy whinny and hearts (#1320)
  /** #2188: the pony's muzzle (world) into `to` and the way the head points into `dir`, from the head bone (so a grazing pony's puff is down in the
   *  grass and a watching one's is level); without the rig a point in front of the body. */
  muzzle(p, i, to, dir = null) {
    const hb = this.riggedPonies?.[i]?.headBone, B = PV.breath;
    if (hb) {
      to.set(...B.muzzle); hb.localToWorld(to);
      if (dir) dir.set(...B.snout).transformDirection(hb.matrixWorld);
    } else {
      to.set(p.x + Math.sin(p.yaw) * B.front * p.scale, p.y + (P.pony.neck[1] - B.down) * p.scale, p.z + Math.cos(p.yaw) * B.front * p.scale);
      dir?.set(Math.sin(p.yaw), 0, Math.cos(p.yaw));
    }
    return to;
  }
  /** #2188: per pony and frame: its ambient sound (snort, hoof beats, shuffles, tearing grass, a greeting nicker; audio.js caps the voices) and,
   *  in the cold, its exhales as vapour in the avatars' shared puff pool (one nostril each side; no meshes, no extra draw call). */
  voices(dt) {
    const cold = breathCold(wetEnv.temp, wetEnv.kind), puffs = cold > 0.02 ? sharedPuffs() : null, c = this.camera.position;
    this.ponies.forEach((p, i) => {
      if (p.gone) return;
      const v = p.voice ??= newPonyVoice(), b = p.exhale ??= {}, d = Math.hypot(c.x - p.x, c.z - p.z);
      const ev = stepPonyVoice(v, dt, p.state, d, cold);
      if (ev) sfx.ponySound(this.muzzle(p, i, this.vTmp ??= new THREE.Vector3()), ev, i ? 0.92 : 1.08);
      const k = stepPonyBreath(b, dt, p.state, d < PV.range ? cold : 0, ev === 'snort');
      if (!k || !puffs) return;
      this.vDir ??= new THREE.Vector3(); this.vAt ??= new THREE.Vector3();
      const m = this.muzzle(p, i, this.vTmp ??= new THREE.Vector3(), this.vDir), side = PV.breath.nostril * p.scale, nx = this.vDir.z, nz = -this.vDir.x, nl = Math.hypot(nx, nz) || 1;
      for (const e of [-1, 1]) for (let j = 0; j < PV.breath.plume.length; j++) { // a short plume per nostril: puffs trailing out along the head's line
        const f = j * PV.breath.gap, z = PV.breath.plume[j];
        puffs.emit(this.vAt.set(m.x + nx / nl * e * side + this.vDir.x * f, m.y + this.vDir.y * f, m.z + nz / nl * e * side + this.vDir.z * f), this.vDir, Math.min(1, PV.breath.alpha * k), 1, 1, PV.breath.size * z);
      }
    });
  }
  /** World point just above pony `p`'s head (the muzzle end of the neck, lifted a little so hearts rise clear of it). */
  headPos(p) {
    const s = p.scale, n = P.pony.neck, c = this.lookAt(p), d = Math.hypot(c.x - p.x, c.z - p.z) || 1; // it turns to face the visitor while petted, so its head ends up on that side
    return new THREE.Vector3(p.x + (c.x - p.x) / d * n[2] * s, p.y + (n[1] + 0.25) * s, p.z + (c.z - p.z) / d * n[2] * s);
  }
  /** What pony `p` faces while watched / petted: the player who patted it (#1644), else this camera. */
  lookAt(p) { return p.state === 'pet' && p.face ? { x: p.face[0], z: p.face[1] } : this.camera.position; }
  /** Is the straight walk (x0, z0) → (x1, z1) inside the fence (at least `keep` - 0.8 m from it) and clear of trunks? */
  clear(x0, z0, x1, z1) {
    const len = Math.hypot(x1 - x0, z1 - z0), k = Math.max(1, Math.ceil(len / 1.5));
    for (let i = 1; i <= k; i++) { const x = x0 + (x1 - x0) * i / k, z = z0 + (z1 - z0) * i / k; if (!insideFence(x, z, P.keep - 0.8) || treeNear(this.trees, x, z, 1.6)) return false; }
    return true;
  }
  /** The next place to walk to on the way to (gx, gz): the goal itself when the way is clear, else the clear waypoint that gets nearest. */
  hop(p, gx, gz) {
    if (this.clear(p.x, p.z, gx, gz)) return [gx, gz];
    let best = null, bd = Math.hypot(gx - p.x, gz - p.z) - 1;
    for (const w of this.waypoints) { const d = Math.hypot(gx - w[0], gz - w[1]); if (d < bd && Math.hypot(w[0] - p.x, w[1] - p.z) < 30 && this.clear(p.x, p.z, w[0], w[1])) { bd = d; best = w; } }
    if (best) return best;
    for (let i = 0; i < 8; i++) { const w = this.waypoints[Math.floor(p.rnd() * this.waypoints.length)]; if (w && Math.hypot(w[0] - p.x, w[1] - p.z) < 35 && this.clear(p.x, p.z, w[0], w[1])) return w; }
    return null;
  }
  /** Pick what a pony does next: walk to the nearest place to the visitor (when near), else graze / stand / wander. */
  decide(p, i) {
    if (this.feed.decide(p, i, this)) return; // #1396: only feed under the roof when shelter rules permit it
    if (this.shelterDecide(p, i)) return; // #1316: rain / snow
    const c = this.camera.position, R = P.pony, r = p.rnd, d = Math.hypot(c.x - p.x, c.z - p.z), curious = d < P.curious && this.waypoints.length;
    if (curious) {
      const taken = this.ponies.filter((q, j) => j !== i && q.goal).map((q) => q.goal);
      let best = null, bd = Infinity;
      for (const w of this.waypoints) { const dd = Math.hypot(w[0] - c.x, w[1] - c.z); if (dd < bd && taken.every((t) => Math.hypot(t[0] - w[0], t[1] - w[1]) > R.gap * 2.5)) { bd = dd; best = w; } }
      if (best && Math.hypot(best[0] - p.x, best[1] - p.z) > 1.2) { p.goal = best; p.target = this.hop(p, best[0], best[1]); if (p.target) { p.state = 'walk'; return; } }
      p.goal = best; p.state = 'watch'; p.left = 5 + r() * 6; return;
    }
    p.goal = null;
    const u = r();
    const G = P.grass, mx = p.x + Math.sin(p.yaw) * G.reach * p.scale, mz = p.z + Math.cos(p.yaw) * G.reach * p.scale;
    if (u < 0.5 && this.grassAt(mx, mz) >= G.hungry) { p.state = 'graze'; p.left = R.graze[0] + r() * (R.graze[1] - R.graze[0]); return; }
    if (u < 0.5) { const w = this.longPlace(p); if (w) { const t = this.hop(p, w[0], w[1]); if (t) { p.state = 'walk'; p.target = t; p.eat = true; return; } } p.state = 'graze'; p.left = R.graze[0] + r() * (R.graze[1] - R.graze[0]); return; } // the grass here is short: walk to a longer place to graze (#1315)
    if (u < 0.7) { p.state = 'idle'; p.left = R.idle[0] + r() * (R.idle[1] - R.idle[0]); return; }
    const w = this.longPlace(p) ?? this.waypoints[Math.floor(r() * this.waypoints.length)];
    const t = w && Math.hypot(w[0] - p.x, w[1] - p.z) < 40 ? this.hop(p, w[0], w[1]) : null;
    if (t) { p.state = 'walk'; p.target = t; } else { p.state = 'idle'; p.left = 2; }
  }
  /** The longest-grass waypoint among a few random ones within walking range (#1315), or null. */
  longPlace(p) {
    let best = null, bv = -1;
    for (let k = 0; k < P.grass.tries && this.waypoints.length; k++) {
      const w = this.waypoints[Math.floor(p.rnd() * this.waypoints.length)], d = Math.hypot(w[0] - p.x, w[1] - p.z);
      if (d < 2 || d > 40) continue;
      const v = this.grassAt(w[0], w[1]) - d * 0.004; if (v > bv) { bv = v; best = w; }
    }
    return best;
  }
  stepPony(p, i, dt) {
    const R = P.pony, c = this.lookAt(p);
    p.left -= dt;
    let walking = false;
    if (p.state === 'walk') {
      const tx = p.target[0] - p.x, tz = p.target[1] - p.z, dist = Math.hypot(tx, tz);
      if (dist < (p.feedGoal === i ? P.feed.arrive : 0.5)) { if (p.goal && Math.hypot(p.goal[0] - p.x, p.goal[1] - p.z) > 1.2) { p.target = this.hop(p, p.goal[0], p.goal[1]); if (!p.target) { p.state = 'idle'; p.left = 1; } } else { p.state = p.goal ? 'watch' : p.eat ? 'graze' : 'idle'; p.eat = false; p.left = p.state === 'graze' ? P.pony.graze[0] + p.rnd() * (P.pony.graze[1] - P.pony.graze[0]) : 3 + p.rnd() * 5; } }
      else {
        let da = Math.atan2(tx, tz) - p.yaw; da = Math.atan2(Math.sin(da), Math.cos(da));
        p.yaw += Math.max(-R.turn * dt, Math.min(R.turn * dt, da));
        if (Math.abs(da) < 0.7) {
          const s = R.speed * Math.min(1, dist / 1.5 + 0.3) * dt, nx = p.x + Math.sin(p.yaw) * s, nz = p.z + Math.cos(p.yaw) * s;
          if (insideFence(nx, nz, P.keep - 1) || !insideFence(p.x, p.z, P.keep - 1)) { p.x = nx; p.z = nz; walking = true; } else { p.state = 'idle'; p.left = 1; }
        }
        walking ||= Math.abs(da) >= 0.7;
      }
    } else if (p.state === 'watch' || p.state === 'pet') { // facing the visitor
      let da = Math.atan2(c.x - p.x, c.z - p.z) - p.yaw; da = Math.atan2(Math.sin(da), Math.cos(da));
      const turn = p.state === 'pet' ? 1.4 : 0.8;
      p.yaw += Math.max(-turn * dt, Math.min(turn * dt, da));
    }
    walking = this.driftPony(p, dt) || walking; // #2127: grazing ponies step slowly on to the next bite
    p.legSpeed = p.drift ? PM.drift.speed : R.speed;
    this.feed.step(p, i, dt, this); // #1396: arrival, head alignment and consumption; petting pauses feeding
    if (p.state !== 'walk' && p.left <= 0) this.decide(p, i);
    if (p.state !== 'pet') p.face = null;
    // Keep apart in the field. Winter occupants and active feeding stalls are
    // closer than the field gap; do not push an eater away from its portion.
    if (!(this.winter && p.spot === this.stable(i)) && p.state !== 'feed') for (let j = 0; j < this.ponies.length; j++) {
      if (j === i) continue;
      const q = this.ponies[j], dx = p.x - q.x, dz = p.z - q.z, d = Math.hypot(dx, dz);
      if (d < R.gap && d > 1e-3) { const k = (R.gap - d) * Math.min(1, 1.5 * dt) * 0.5, nx = p.x + dx / d * k, nz = p.z + dz / d * k; if (insideFence(nx, nz, P.keep - 1.2)) { p.x = nx; p.z = nz; } }
    }
    this.animate(p, dt, walking);
  }
  /** #2127: while grazing in the open (not in rain cover, the winter shed or at the hay) on a cropped bite, every few seconds a slow step,
   *  turning a little, head down; only where the way stays inside the fence and clear of trunks. Returns true while stepping. */
  driftPony(p, dt) {
    const grazing = p.state === 'graze' && !this.winter && !p.spot && p.neck > 1.1;
    if (!grazing) { p.drift = null; grazeDrift(p.motion, dt, false); return false; }
    if (!p.drift) {
      const G = P.grass, e = G.reach * p.scale; // move on only once the bite under the muzzle is cropped short
      const d = grazeDrift(p.motion, dt, this.grassAt(p.x + Math.sin(p.yaw) * e, p.z + Math.cos(p.yaw) * e) < G.hungry); if (!d) return false;
      const yaw = p.yaw + d.turn, x = p.x + Math.sin(yaw) * d.dist, z = p.z + Math.cos(yaw) * d.dist;
      if (!insideFence(x, z, P.keep - 0.8) || !this.clear(p.x, p.z, x, z)) return false;
      p.drift = { left: d.dist, turn: d.turn };
    }
    const D = PM.drift, a = Math.max(-P.pony.turn * 0.5 * dt, Math.min(P.pony.turn * 0.5 * dt, p.drift.turn)), s = Math.min(p.drift.left, D.speed * dt);
    p.yaw += a; p.drift.turn -= a;
    const nx = p.x + Math.sin(p.yaw) * s, nz = p.z + Math.cos(p.yaw) * s;
    if (!insideFence(nx, nz, P.keep - 1)) { p.drift = null; return false; }
    p.x = nx; p.z = nz; p.drift.left -= s;
    if (p.drift.left <= 1e-3) p.drift = null;
    return true;
  }
  /** #1644: a follower's pony glides from where it was drawn to the latest snapshot over one snapshot interval. */
  followPony(p, dt) {
    const f = p.net; if (!f) return;
    f.t = Math.min(1, f.t + dt / NET.every);
    const ox = p.x, oz = p.z;
    p.x = f.x0 + (f.x1 - f.x0) * f.t; p.z = f.z0 + (f.z1 - f.z0) * f.t; p.yaw = f.a0 + f.da * f.t;
    const moved = Math.hypot(p.x - ox, p.z - oz); p.legSpeed = dt > 0 ? Math.min(P.pony.speed, moved / dt) : P.pony.speed; // #2127: a leader's slow grazing step reads as a slow step here too
    this.animate(p, dt, moved > 0.08 * dt);
  }
  /** The local part of a pony's look, the same for the leader and a follower: head turn, ears, legs, neck, tail; and its grazing of the mask. */
  animate(p, dt, walking) {
    const R = P.pony, c = this.lookAt(p);
    p.tailT += dt; p.chew += dt;
    {
      let da = Math.atan2(c.x - p.x, c.z - p.z) - p.yaw; da = Math.atan2(Math.sin(da), Math.cos(da));
      const t = (p.state === 'pet' ? 1 : p.state === 'watch' ? 0.6 : 0) * Math.max(-0.8, Math.min(0.8, da));
      p.headYaw += (t - p.headYaw) * Math.min(1, dt * 3); // the head turns to the visitor while it is petted or watching
    }
    if (p.petT > 0) p.petT -= dt;
    if (p.earP >= 0) { p.earP += dt / 0.35; if (p.earP > 1) p.earP = -1; } else { p.earT -= dt; if (p.earT <= 0) { p.earP = 0; p.earT = p.state === 'pet' ? 0.6 : 3 + p.rnd() * 7; } }
    p.ear = p.earP >= 0 ? 0.6 * Math.sin(p.earP * Math.PI) : 0;
    p.y = this.ground(p.x, p.z);
    // poses: legs swing while walking (diagonal pairs); the neck is down while grazing; the tail swishes now and then
    const k = Math.min(1, dt * 4), moving = walking ? 1 : 0;
    const legSpeed = walking ? Math.max(0.15, p.legSpeed ?? R.speed) : 0; // #2127: a slow grazing step swings the legs less and slower
    p.amp += (moving * 0.5 * Math.min(1, legSpeed / R.speed + 0.3) - p.amp) * k;
    p.phase += dt * (legSpeed / 0.95) * 6.2832;
    const feeding = p.state === 'feed', grazing = p.state === 'graze' || feeding;
    const neckT = p.state === 'pet' ? 0.5 + Math.sin(p.petT * 7) * 0.06 : grazing ? 1.5 + Math.sin(p.chew * 6) * 0.04 : walking ? 0.12 : 0.08 + Math.sin(p.tailT * 0.8) * 0.03;
    p.neck += (neckT - p.neck) * Math.min(1, dt * (grazing ? 1.4 : 2.2));
    if (grazing && !feeding && p.neck > 1.1) { const G = P.grass, e = G.reach * p.scale; this.eatAt(p.x + Math.sin(p.yaw) * e, p.z + Math.cos(p.yaw) * e, G.bite, G.rate * dt); } // hay never consumes the grass mask (#1396)
    p.tail = Math.sin(p.tailT * (p.state === 'pet' ? 5 : 2.3)) * (p.state === 'pet' ? 0.4 : Math.max(0, Math.sin(p.tailT * 0.45)) * 0.35);
    // #2127: weight shift, chewing, ears, wind in mane and tail, summer flies (local, derived from the synced state; no new net fields)
    stepPonyMotion(p.motion, dt, { state: p.state, walking, headDown: p.neck > 1.1, wind: ponyWind(siteWind, p.x, p.z, p.yaw, p.windL), flies: flySeason(this.month, this.rain) && !this.winter });
  }
  write(dt = 0) {
    const a = this.anim.array, b = this.anim2.array, e = this.mesh.instanceMatrix;
    this.ponies.forEach((p, i) => {
      const roll = -p.motion.lean * PM.shift.roll; // #2127: the weight shift rolls the body about its ground line; the rug shares this matrix
      this.quat.setFromAxisAngle(this.up, p.yaw).multiply(this.rollQ.setFromAxisAngle(this.fwd, roll)); this.pos.set(p.x, p.y, p.z); this.scl.setScalar(p.gone ? 0 : p.scale); // Winter occupants retain their normal scale (#1352).
      this.mesh.setMatrixAt(i, this.matrix.compose(this.pos, this.quat, this.scl));
      a[i * 4] = p.phase; a[i * 4 + 1] = p.amp; a[i * 4 + 2] = p.neck; a[i * 4 + 3] = p.tail + p.motion.tail[0].z;
      b[i * 4] = p.ear; b[i * 4 + 1] = p.headYaw;
      const pk = this.picks[i], s = Math.sin(p.yaw), c = Math.cos(p.yaw);
      pk.position.set(p.x + s * 0.15, p.y + 0.8, p.z + c * 0.15); pk.rotation.y = p.yaw; pk.updateMatrixWorld(true);

      if (this.riggedPonies && this.riggedPonies[i]) {
        const rp = this.riggedPonies[i];
        rp.object.position.set(p.x, p.y, p.z);
        rp.object.rotation.set(0, p.yaw, roll);
        const sc = p.gone ? 0 : p.scale;
        rp.object.scale.set(sc, sc, sc);
        rp.object.visible = !p.gone && this.mesh.visible;

        let targetClip = 'idle';
        if (p.state === 'walk') targetClip = 'walk';
        else if (p.state === 'graze' || p.state === 'feed') targetClip = 'graze';
        else if (p.state === 'watch') targetClip = 'watch';
        else if (p.state === 'pet') targetClip = 'pet';

        // Remove last frame's look offset before the mixer; idle clips need not
        // key these bones, so adding Euler yaw repeatedly would spin the head.
        if (rp.baseHeadQ) rp.headBone.quaternion.copy(rp.baseHeadQ);
        if (rp.baseNeckQ) rp.neckBone.quaternion.copy(rp.baseNeckQ);
        for (const [b, q] of rp.clean) b.quaternion.copy(q); // #2127: the same for the procedural offsets below
        if (rp.mixer && rp.actions) {
          if (rp.currentClip !== targetClip) {
            const nextAction = rp.actions[targetClip] || rp.actions['idle'];
            if (nextAction && nextAction !== rp.activeAction) {
              if (rp.activeAction) rp.activeAction.fadeOut(0.2);
              nextAction.reset().fadeIn(0.2).play();
              rp.activeAction = nextAction;
              rp.currentClip = targetClip;
            }
          }
          if (dt > 0) rp.mixer.update(dt);
        }
        rp.baseHeadQ?.copy(rp.headBone.quaternion);
        rp.baseNeckQ?.copy(rp.neckBone.quaternion);
        for (const [b, q] of rp.clean) q.copy(b.quaternion);
        this.ponyOffsets(p, rp);
        if (p.headYaw) {
          if (rp.neckBone) rp.neckBone.rotation.y += p.headYaw * 0.5;
          if (rp.headBone) rp.headBone.rotation.y += p.headYaw * 0.5;
        }
      }
    });
    e.needsUpdate = true; this.anim.needsUpdate = true; this.anim2.needsUpdate = true;
  }
  /** #2127: the procedural offsets on top of the clip pose (local post-rotations; undone before the next mixer update) and the
   *  mane / skin-twitch uniforms of the pony's own material. */
  ponyOffsets(p, rp) {
    const m = p.motion, B = rp.bones, S = PM.shift, X = this.axisX, Y = this.up, Z = this.fwd;
    const rot = (b, axis, a) => { if (b && a) b.quaternion.multiply(this.rollQ.setFromAxisAngle(axis, a)); };
    rot(B.head, X, m.chew * PM.chew.nod); rot(B.head, Z, m.grind * PM.chew.grind);
    rot(B.earL, Y, m.ears[0].y); rot(B.earL, X, -m.ears[0].x); rot(B.earR, Y, -m.ears[1].y); rot(B.earR, X, -m.ears[1].x);
    for (let k = 0; k < 3; k++) { rot(B.tail[k], Z, m.tail[k].z); rot(B.tail[k], X, m.tail[k].x); }
    // the unloaded hind leg (weight on the left, lean > 0 → the right one) rests on its toe
    for (const [side, k] of [['R', Math.max(0, m.lean)], ['L', Math.max(0, -m.lean)]]) {
      const a = k * m.rest; if (a < 1e-3) continue;
      rot(B['legBack' + side], X, -S.hip * a); rot(B['kneeBack' + side], X, S.rest * a); rot(B['hoofBack' + side], X, S.toe * a);
    }
    // a slow grazing step: the clip has no leg keys, so swing the legs like the walk clip (diagonal pairs), scaled by `amp`
    if (rp.currentClip !== 'walk' && p.amp > 0.02) {
      const g = Math.min(1, p.amp * 2);
      for (const [name, ph] of [['FrontL', 0], ['BackR', Math.PI / 2], ['FrontR', Math.PI], ['BackL', 3 * Math.PI / 2]]) {
        const v = Math.sin(p.phase + ph);
        rot(B['leg' + name], X, v * 0.16 * g); rot(B['knee' + name], X, Math.max(0, -v) * 0.16 * g); rot(B['hoof' + name], X, -v * 0.1 * g);
      }
    }
    const u = rp.motionUniforms;
    if (u) { u.uPonyMane.value.set(m.mane.x, m.mane.z, m.mane.ripple, m.t); u.uPonyTwitch.value.set(m.twitch.x, m.twitch.y, m.twitch.z, m.twitch.a * PM.flies.twitch); }
  }
  /** #1644: following a leader's snapshots (fresh within NET.stale ms) instead of simulating here. */
  following() { return !this.lead && performance.now() < this.followUntil; }
  /** Back to the local simulation (now leading, or the snapshots stopped): every pony decides afresh from where it stands. */
  resume() {
    this.followUntil = 0;
    this.ponies.forEach((p, i) => { p.net = null; p.face = null; p.target = p.goal = null; p.feedGoal = null; p.eat = false; if (p.state !== 'pet') { p.state = 'idle'; p.left = 0.3 + i; } else p.left = Math.max(0.3, p.petT); });
  }
  /** A message from the room (#1644): { t: 'pk', k: 'L' | 's' | 'pet', … } or the grass { t: 'pkg', W, H, v }. */
  onNet(m) {
    if (m.t === 'pkg') return this.takeGrass(m);
    if (m.k === 'L') {
      if (m.off) { this.lead = false; this.followers = 0; return; }
      if (!this.lead) { this.lead = true; this.resume(); }
      this.followers = m.n | 0;
      if (m.need) this.netT = this.grassT = 0; // somebody arrived: snapshot and grass at once
      return;
    }
    if (m.k === 'pet') { if (this.lead && this.ponies[m.i]) this.pet(m.i, [m.x, m.z]); return; }
    if (m.k !== 's' || this.lead || !Array.isArray(m.p)) return;
    const now = performance.now();
    this.followUntil = now + NET.stale;
    m.p.forEach((q, i) => {
      const p = this.ponies[i]; if (!p || !Array.isArray(q)) return;
      const state = PONY_STATES[q[3]] ?? 'idle';
      if (state === 'pet' && p.state !== 'pet' && !(now - (p.petAt ?? -1e9) < P.pony.pet * 1000) && this.mesh.visible) { this.petShow(p, i); p.earP = 0; p.earT = 0.5; } // somebody else patted it
      if (state === 'pet' && p.state !== 'pet') p.petT = P.pony.pet;
      p.state = state; p.gone = q[4] === 1; p.target = p.goal = null;
      let da = q[2] - p.yaw; da = Math.atan2(Math.sin(da), Math.cos(da));
      const jump = !p.net || Math.hypot(q[0] - p.x, q[1] - p.z) > NET.jump;
      p.net = jump ? { x0: q[0], z0: q[1], a0: q[2], x1: q[0], z1: q[1], da: 0, t: 1 } : { x0: p.x, z0: p.z, a0: p.yaw, x1: q[0], z1: q[1], da, t: 0 };
      if (jump) { p.x = q[0]; p.z = q[1]; p.yaw = q[2]; p.y = this.ground(p.x, p.z); }
    });
    if (Array.isArray(m.h)) m.h.forEach((v, i) => { if (i < this.feed.amount.length && Number.isFinite(v)) this.feed.amount[i] = v; }), this.feed.level.needsUpdate = true;
  }
  /** The leader's grass mask (6 bits a cell) replaces this one. */
  takeGrass(m) {
    const g = this.gm;
    if (this.lead || m.W !== g.W || m.H !== g.H || typeof m.v !== 'string' || m.v.length !== g.v.length) return;
    for (let k = 0; k < g.v.length; k++) { const n = B64.indexOf(m.v[k]); if (n >= 0) g.v[k] = n / 63; }
    this.uploadGrass();
  }
  grassMessage() { const g = this.gm; let v = ''; for (let k = 0; k < g.v.length; k++) v += B64[Math.round(Math.min(1, Math.max(0, g.v[k])) * 63)]; return { t: 'pkg', W: g.W, H: g.H, v }; }
  snapshot() {
    const r2 = (v) => Math.round(v * 100) / 100;
    return { t: 'pk', k: 's', p: this.ponies.map((p) => [r2(p.x), r2(p.z), r2(Math.atan2(Math.sin(p.yaw), Math.cos(p.yaw))), Math.max(0, PONY_STATES.indexOf(p.state)), p.gone ? 1 : 0]), ...(this.feed.amount.length ? { h: Array.from(this.feed.amount, r2) } : {}) };
  }
  /** The leader's share: a snapshot every NET.every s and the mask every NET.grass s, only while somebody else is near. */
  netTick(dt) {
    if (this.lead && !this.net?.ready()) { this.lead = false; this.followers = 0; } // (the room went away: a new welcome decides again)
    if (!this.lead || this.followers <= 0) return;
    this.netT -= dt; this.grassT -= dt;
    if (this.grassT <= 0) { this.grassT = NET.grass; this.net.send(this.grassMessage()); }
    else if (this.netT <= 0) { this.netT = NET.every; this.net.send(this.snapshot()); }
  }
  /** Per frame: nothing is simulated or drawn beyond PADDOCK.viewDist m from the paddock, or underground. No allocations. */
  update(dt, hidden = false, rain = 0) {
    for (const h of this.hearts) h.update(dt);
    this.rain = rain;
    const c = this.camera.position, show = !hidden && Math.hypot(c.x - centre.x, c.z - centre.z) < P.viewDist;
    this.shelterTick(dt, rain, show); // #1316
    this.winterDecor.visible = show && this.winter; // #1345: same snow months and distance/underground culling as the occupants
    this.mesh.visible = show && this.ponies.some((q) => !q.gone);
    this.grass.visible = show && !this.snowy;
    if (this.riggedPonies) {
      if (this.mesh.material) this.mesh.material.visible = false;
      this.riggedPonies.forEach((rp, i) => {
        rp.object.visible = show && !this.ponies[i].gone;
      });
    } else if (this.mesh.material) {
      this.mesh.material.visible = true;
    }
    this.feed.update(Math.min(dt, 0.1), show); // #1396: same distance/underground gate as the ponies
    this.growGrass(Math.min(dt, 0.1)); // #1342: 72 h regrowth in real time, also while far away
    if (!show) return;
    dt = Math.min(dt, 0.1); this.time += dt;
    const follow = this.following();
    if (!follow && this.ponies.some((p) => p.net)) this.resume(); // #1644: the leader's snapshots stopped: simulate here again
    this.ponies.forEach((p, i) => { if (!p.gone) { if (follow) this.followPony(p, dt); else this.stepPony(p, i, dt); } });
    this.voices(dt);
    this.netTick(dt);
    const g = this.gm; g.t += dt;
    if (g.dirty && g.t >= P.grass.period) { g.t = 0; this.uploadGrass(); }
    this.write(dt);
  }
}

const PONY_NUMBERS={Zoey:58,Princess:59};
for(const p of P.pony.animals) creature({id:`pony:${p.name}`,no:PONY_NUMBERS[p.name],name:p.name,family:'ponies',modelVersion:2,variant:p.star?'Brun med stjärna':'Gråvit',model:{kind:'pony',name:p.name},info:{size:`${P.pony.withers??1.32} m mankhöjd (modell)`,weight:'250–400 kg (uppskattning)',where:'Hagen vid ån',when:'Betar och vilar under dagen',likes:'Morötter och klappar'},facts:['Kan bli klappad genom staketets öppningar. Höet finns under taket.','Päls och teckning hör till samma individuella ponny.']});

export { ponyMaterial };
