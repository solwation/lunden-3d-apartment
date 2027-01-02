// #3205, #3209: SPEL's wall decor, rug, PC towers and wing monitors as the web builds them, shared by export-clubhouse.js
// (the clubhouse rows: shelf parts and the baked panels' places) and export-spel-textures.mjs (the baked pictures).
// Every shelf, item and gap poster comes from src/clubhouseshelves.js wallDecor run with a recording frame, so a change
// there reaches Unreal without a second copy of the layout. All coordinates are web world metres.
import * as THREE from 'three';
import { COMPUTER_MEDIA as C } from '../../src/config.js';
import { Acc, SHELF, poster, rug, wallDecor, wallFrame } from '../../src/clubhouseshelves.js';
import { curvedPanel, gamingPc } from '../../src/computerfurniture.js';

export const SPEL_PX_PER_M = { poster: 640, rug: 192, pc: 640, wing: 320 }; // the baked pictures' resolution (our choice)

/** A colour of the web's decor as an Unreal row colour: sRGB hex; an LED value above 1.0 (#1598) glows (emissive). */
export function rowColour(hex) {
  if (!(hex instanceof THREE.Color)) return { colour: new THREE.Color(hex).getHex(), emissive: false };
  const m = Math.max(hex.r, hex.g, hex.b);
  return m > 1 ? { colour: hex.clone().multiplyScalar(1 / m).getHex(), emissive: true } : { colour: hex.getHex(), emissive: false };
}

const stations = () => C.stations.filter(s => s.clubhouse);
const sides = () => [-1, 1].map(side => {
  const mine = stations().filter(s => (s.yaw > 0 ? -1 : 1) === side);
  return { side, mine, face: side < 0 ? mine[0].bounds[0] : mine[0].bounds[1] };
});
const yawOf = (n) => Math.atan2(n[2], n[0]);
const station = (s) => new THREE.Matrix4().makeRotationY(s.yaw).setPosition(s.x, 0, s.z);

/** A vertical picture facing `normal` (web) at `centre`: image right is (-normal) x up, image top is up. */
function upright(centre, normal, size) {
  const n = new THREE.Vector3(...normal).normalize(), up = new THREE.Vector3(0, 1, 0);
  return { centre, normal: n.toArray(), right: n.clone().negate().cross(up).toArray(), up: up.toArray(), size };
}

/**
 * The shelves, their items and the gap posters' frames as primitives ({ role, shape, bounds [x0,x1,y0,y1,z0,z1], colour,
 * emissive, radii? }) and the gap posters' places. The frame records each web box, cylinder (a cone or frustum when its
 * radii differ) and ellipsoid; the game boxes' small emblem polygons are `emblems` (spel-furniture.mjs).
 */
export function spelShelfParts() {
  const parts = [], posters = [], emblems = [];
  let role = 'spelShelfDecor';
  for (const { side, mine, face } of sides()) {
    const frame = () => {
      const X = w => face + (side < 0 ? w : -w);
      const put = (shape, hex, [x0, x1, y0, y1, z0, z1], extra = {}) =>
        parts.push({ role, shape, bounds: [Math.min(x0, x1), Math.max(x0, x1), y0, y1, z0, z1], ...rowColour(hex), ...extra });
      return {
        box: (u0, u1, y0, y1, w0, w1, hex) => put('box', hex, [X(w0), X(w1), y0, y1, u0, u1]),
        cyl: (u, y0, y1, w, r0, r1, hex) => {
          const r = Math.max(r0, r1), same = Math.abs(r0 - r1) < 1e-9;
          put(same ? 'cylinder' : 'frustum', hex, [X(w) - r, X(w) + r, y0, y1, u - r, u + r], same ? {} : { radii: [r0 / r, r1 / r] });
        },
        ball: (u, y, w, rx, ry, rz, hex) => put('sphere', hex, [X(w) - rx, X(w) + rx, y - ry, y + ry, u - rz, u + rz]),
        poly: (pts, w, hex) => emblems.push({ points: pts.map(([u, y]) => [X(w), y, u]), normal: side < 0 ? 1 : -1, ...rowColour(hex) }),
      };
    };
    const drawPoster = (F, u, hex) => { // the frame as a box; the picture is the baked panel
      const [pw, ph] = SHELF.poster, y0 = SHELF.posterY - ph / 2;
      role = 'spelGapPosterFrame';
      F.box(u - pw / 2 - .02, u + pw / 2 + .02, y0 - .02, y0 + ph + .02, 0, .018, 0x15171d);
      role = 'spelShelfDecor';
      posters.push({ side, face, u, hex });
    };
    wallDecor(null, side, face, mine, frame, drawPoster);
  }
  return { parts, posters, emblems };
}

/**
 * Every baked SPEL picture: { name, centre, normal, right, up, size [w, h] m, flat?, glow? } plus how to paint it:
 * `geometry()` (the web's own triangles, seen along -normal within `depth` [near, far] of the plane) or `pixel(u, v)`.
 */
export function spelPictures() {
  const out = [];
  for (const { side, face, u, hex } of spelShelfParts().posters) { // #3205: the framed game posters between the stations
    const [pw, ph] = SHELF.poster, w = .018, x = face + (side < 0 ? w : -w);
    out.push({ name: `SpelGapPoster${side < 0 ? 'W' : 'E'}`, ...upright([x, SHELF.posterY, u], [side < 0 ? 1 : -1, 0, 0], [pw, ph]),
      px: SPEL_PX_PER_M.poster, depth: [-.001, .04], background: 0x15171d,
      geometry: () => { const acc = new Acc(); poster(wallFrame(acc, side, face), u, hex); return [acc.build()]; } });
  }
  const R = SHELF.rug; // #3209: the pattern rug, seen from above (image top west, image right north: the flat panel's axes)
  out.push({ name: 'SpelRug', centre: [R.x, R.base, R.z], normal: [0, 1, 0], right: [0, 0, -1], up: [-1, 0, 0], size: [2 * R.hz, 2 * R.hx],
    flat: true, px: SPEL_PX_PER_M.rug, depth: [-.001, .02], background: 0x10142a,
    geometry: () => { const acc = new Acc(); rug(acc, stations()); return [acc.build()]; } });
  for (const s of stations()) { // #3209: the PC's two glass sides and the two wing monitors' pictures
    const P = C.pc, D = C.desk, [pw, ph] = P.pedestal, [cw, ch, cd] = P.case, m = station(s), px = D.width / 2 + P.gap + pw / 2;
    const at = (lx, ly, lz) => new THREE.Vector3(lx, ly, lz).applyMatrix4(m).toArray();
    const dir = (lx, lz) => new THREE.Vector3(lx, 0, lz).applyAxisAngle(new THREE.Vector3(0, 1, 0), s.yaw).toArray();
    const pc = () => gamingPc(s), id = s.id.replace(/-/g, '_');
    out.push({ name: `SpelPc_${id}_Front`, ...upright(at(px, ph + ch / 2, P.z + cd / 2), dir(0, 1), [cw, ch]),
      px: SPEL_PX_PER_M.pc, depth: [-cd, .01], background: 0x0f1014, glow: true, geometry: pc });
    out.push({ name: `SpelPc_${id}_Side`, ...upright(at(px + cw / 2, ph + ch / 2, P.z), dir(1, 0), [cd, ch]),
      px: SPEL_PX_PER_M.pc, depth: [-cw, .01], background: 0x0f1014, glow: true, geometry: pc });
    const W = D.wing, wa = W.angle, ww = W.width, wh = D.monitorHeight - .02, base = new THREE.Color(s.color).getHSL({}).h;
    for (const sd of [-1, 1]) {
      const lcx = sd * (D.monitorWidth / 2 + .016 + ww / 2 * Math.cos(wa)), lcz = ww / 2 * Math.sin(wa), a = s.yaw - sd * wa;
      const n = [Math.sin(a), 0, Math.cos(a)], c = at(lcx, D.monitorY, lcz).map((v, i) => v + n[i] * .0125);
      out.push({ name: `SpelWing_${id}_${sd < 0 ? 'L' : 'R'}`, ...upright(c, n, [ww - .02, wh]), px: SPEL_PX_PER_M.wing, glow: true,
        pixel: wingPicture(curvedPanel(ww - .02, wh, .002, W.radius, true, base, sd)) });
    }
  }
  return out.map(p => ({ ...p, yaw: p.flat ? 0 : yawOf(p.normal) * 180 / Math.PI }));
}

/** src/computerfurniture.js curvedPanel's picture grid (nx 10, ny 6 cells, vertex colours) as a bilinear (u, v) lookup. */
function wingPicture(g) {
  const col = g.getAttribute('color'), nx = 10, ny = 6;
  return (u, v) => {
    const fx = Math.min(u * nx, nx - 1e-6), fy = Math.min(v * ny, ny - 1e-6), i = Math.floor(fx), j = Math.floor(fy), tx = fx - i, ty = fy - j;
    const k = (a, b) => b * (nx + 1) + a, out = [0, 0, 0];
    for (const [a, b, wgt] of [[i, j, (1 - tx) * (1 - ty)], [i + 1, j, tx * (1 - ty)], [i, j + 1, (1 - tx) * ty], [i + 1, j + 1, tx * ty]])
      for (let c = 0; c < 3; c++) out[c] += col.getComponent(k(a, b), c) * wgt;
    return out;
  };
}
