import * as THREE from 'three';
import { TREE_FORM as TF, SITE_TREES as ST } from './config.js';

// How the site's trees stand (#2131, #3585): every tree gets a species from a deterministic draw on its position (TREE_FORM.mix per site
// kind: maple, linden, oak, birch, young maple), and from that a height, a crown radius, a small lean and its own turn. Nothing here draws:
// Realism Foundry 3D grows the trees and src/sitetrees.js places them.
//
// `trunkLayout(bark, phone)` is the branch architecture of the older shared trunk geometry (foliage.js trunkGeometry), which only the weeping
// trees by the bridges and the park's understory twigs still use: stem and leader (order 0), main limbs (1), second limbs (2) and fine
// twigs (3, desktop only), in the trunk's local units (x/z in trunk-width units, y in stem heights).
//
// The site's own random stream (surroundings.js `rand`) is NOT used here, so nothing here shifts any later random draw; every value comes
// from `treeRand(x, z)`.

/** A small seeded generator (mulberry32) for one tree, from its position (cm) and a salt. */
export function treeRand(x, z, salt = 0) {
  let a = (Math.imul(Math.round(x * 100) | 0, 73856093) ^ Math.imul(Math.round(z * 100) | 0, 19349663) ^ Math.imul(TF.seed + salt, 83492791)) >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

/** The site kind's envelope key ('tree' | 'young' | 'birch' | 'big'). */
const envelope = (kind) => (TF.mix[kind] ? kind : 'tree');

/** The species of a tree of site `kind` standing at (x, z): a deterministic draw from TREE_FORM.mix. */
export function treeSpecies(kind, x, z) {
  const mix = Object.entries(TF.mix[envelope(kind)]);
  let pick = treeRand(x, z, 7)();
  for (const [name, share] of mix) { if ((pick -= share) < 0) return name; }
  return mix[mix.length - 1][0];
}

/**
 * How one tree stands (#3585): `t` = { x, y, z, s, kind } as surroundings.js spots it, `flowers` when it is one of those that bloom.
 * Returns what src/sitetrees.js `add` takes: { x, y, z, kind, species, height, r, yaw, lean, leanTo } (m, radians). The height and
 * the crown's radius are the means of the crowns before #3585 (SITE_TREES.size), each tree a little its own.
 */
export function treeStand(t, flowers = false) {
  const kind = envelope(t.kind), species = flowers && kind === 'tree' ? 'cherry' : treeSpecies(t.kind, t.x, t.z), [h, w] = ST.size[kind][species];
  const r = treeRand(t.x, t.z, 1), own = () => 1 + (r() - 0.5) * 2 * ST.jitter;
  return { x: t.x, y: t.y, z: t.z, kind: t.kind, species, height: h * t.s * own(), r: w * t.s * own(), yaw: r() * Math.PI * 2, leanTo: r() * Math.PI * 2, lean: ST.lean[species] * (0.25 + 0.75 * r()) };
}

const lerp = (a, b, t) => a + (b - a) * t;

const layouts = new Map();
/**
 * The branch architecture of the shared trunk geometry of `bark` ('bark' | 'birch'), local units (stem 0…1 high, x/z in
 * trunk-width units). [{ a: [x, y, z], b: [x, y, z], r0, r1, order, sides }]; order 0 = stem and leader, 1 main limbs,
 * 2 second limbs (the first continuing the main limb), 3 fine twigs (desktop only; phones also one main limb fewer and one
 * second limb per main). `aspect`: the y : x/z ratio the cross-sections are made round for (foliage.js trunkGeometry).
 */
export function trunkLayout(bark = 'bark', phone = false) {
  const key = `${bark}|${phone}`;
  if (layouts.has(key)) return layouts.get(key);
  const B = TF.branch[bark], out = [];
  let seed = bark === 'birch' ? 131 : 97; const r = () => ((seed = (seed * 16807) % 2147483647) / 2147483647);
  const limb = (a, b, r0, r1, order, sides = 3) => out.push({ a, b, r0, r1, order, sides });
  const towards = (p, a, len, dy) => [p[0] + Math.cos(a) * len, p[1] + dy, p[2] + Math.sin(a) * len];
  limb([0, 0, 0], [0, 1, 0], B.base, B.top, 0, 5);
  limb([0, 0.98, 0], [0.02, B.leader, 0], B.top, B.top * 0.05, 0);
  const main = phone ? B.main - 1 : B.main, second = phone ? 1 : B.second, third = phone ? 0 : B.third;
  for (let i = 0; i < main; i++) {
    const a = (i / main) * Math.PI * 2 + (r() - 0.5) * 1.0, y0 = B.from + ((i + r() * 0.8) / main) * (0.95 - B.from);
    const k = lerp(B.reach[0], B.reach[1], r()), rise = lerp(B.rise[0], B.rise[1], r());
    const start = [0, y0, 0], end = towards(start, a, k, rise);
    limb(start, end, B.top * 0.7, B.top * 0.3, 1);
    // second limbs: the first carries the main limb on past its end (no blunt tip), the others leave it halfway, to the side
    for (let j = 0; j < second; j++) {
      const p = j ? start.map((v, n) => lerp(v, end[n], 0.45 + 0.1 * j)) : end;
      const b = a + (j ? (j % 2 ? 1 : -1) * (0.5 + r() * 0.5) : (r() - 0.5) * 0.6), len = k * (j ? 0.5 : 0.6) * (0.8 + r() * 0.4);
      const e2 = towards(p, b, len, rise * 0.6 - B.droop * 0.6);
      limb(p, e2, B.top * (j ? 0.26 : 0.3), B.top * 0.04, 2);
      for (let q = 0; q < third; q++) { // fine twigs off the second limb (the bare winter crown's fringe)
        const p3 = p.map((v, n) => lerp(v, e2[n], 0.55)), c = b + (r() < 0.5 ? -1 : 1) * (0.4 + r() * 0.5);
        limb(p3, towards(p3, c, len * 0.55, rise * 0.45 - B.droop), B.top * 0.1, B.top * 0.012, 3);
      }
    }
  }
  layouts.set(key, out);
  return out;
}

/**
 * The far-LOD trunk's limbs (#1958; one geometry for both bark kinds): the bark stem (4-sided) and leader, and on desktop (#2131)
 * every other main limb (1.6 x as thick), so a distant bare winter tree still reads as branched instead of a pole (phones: stem and leader only).
 */
export function farTrunkLayout(phone = false) {
  const L = trunkLayout('bark', phone), mains = L.filter((l) => l.order === 1);
  // (the far limbs are drawn thicker, so they still cover a pixel or two where the near ones would vanish)
  return [...L.filter((l) => l.order === 0).map((l) => (l.sides === 5 ? { ...l, sides: 4 } : l)), ...(phone ? [] : mains.filter((_, i) => i % 2 === 0).map((l) => ({ ...l, r0: l.r0 * 1.6, r1: l.r1 * 1.6 })))];
}

/** Triangles of the trunk geometry built from a layout (open cylinders: 2 per side), or of the far trunk (`far`). */
export function trunkTriangles(bark = 'bark', phone = false, far = false) {
  return (far ? farTrunkLayout(phone) : trunkLayout(bark, phone)).reduce((n, l) => n + 2 * l.sides, 0);
}
