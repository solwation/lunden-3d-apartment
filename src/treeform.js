import { TREE_FORM as TF, SITE_TREES as ST } from './config.js';

// How the site's trees and shrubs stand (#2131, #3585): every tree gets a species from a deterministic draw on its position (TREE_FORM.mix per site
// kind: maple, linden, oak, birch, young maple; the weeping trees and the shrubs, #3586), and from that a height, a crown radius, a small lean and its own turn. Nothing here draws:
// Realism Foundry 3D grows the trees and src/sitetrees.js places them.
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

/** The site kind's envelope key (a key of TREE_FORM.mix). */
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
