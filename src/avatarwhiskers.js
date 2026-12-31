// #3470: Foundry's beards and brows on the shared head (src/avatarhead.js), hair by hair. Where a beard grows, its lengths and how
// each hair lies come from Foundry (hair.js `beardAt` and `beardStyles`, people.js `bristles`). The hairs are part of the
// face's own mesh, so they cost no draw call and follow its speech, smile and kiss. The body mesh's old beard shell is left for the far figure.
// Millimetres from the middle of the eyes, as Foundry; `at` places are the head's rest pose, so sliders move a beard but never its outline.
import * as T from 'three';
import { AVATAR_AGE, beardCutOf, greyStepOf } from './config.js';
import { beardAt, beardStyles, ease, along, jitter, lipLow } from './realism-foundry-3d/hair.js';
import { lowMemory } from './lowmemory.js';

export const SILVER = new T.Color(0xb5afa6); // Foundry's grey in the shade under a beard (people.js skinTexture)
// Hairs drawn as one, as wide as their number's root: a player is seen from metres away (Foundry's own room detail draws 12 to 16). *guess*, by eye
const TOGETHER = lowMemory ? 8 : 3, BROW_HAIRS = lowMemory ? 40 : 110;
const mix = (a, b, t) => a + (b - a) * t, clamp = (v) => Math.min(1, Math.max(0, v));

/** Foundry's beard for a look, or null. Stubble is drawn in the skin (src/avatarbeard.js). */
export function beardStyleOf(look) {
  const cut = beardCutOf(look), f = Number(look?.facial ?? look?.facialHair) || 0;
  if (cut === 3) return beardStyles.goatee;
  if (cut === 2) return beardStyles.short;
  return [null, { ...beardStyles.full, lip: 0 }, beardStyles.moustache, beardStyles.full][f] ?? null;
}

const v = new T.Vector3(), lie = new T.Vector3(), side = new T.Vector3();
/** One hair from `root` (mm) along `flow`, bowed out from the root and in again towards the tip. `out`: the face's own arrays. */
function blade(out, root, normal, { flow, long, wide, lift, curl, tone }, colour, moves) {
  const { positions, colors, index, normals } = out, first = positions.length / 3;
  lie.set(...flow).addScaledVector(normal, -(flow[0] * normal.x + flow[1] * normal.y + flow[2] * normal.z)).normalize();
  side.crossVectors(lie, normal);
  const steps = lowMemory ? [[0, 0, 1], [1, .32, 0]] : [[0, 0, 1], [.5, .62, .8], [1, 1 - curl, 0]];
  for (const [t, stand, thin] of steps) for (const s of thin ? [-1, 1] : [0]) {
    v.copy(root).addScaledVector(lie, long * t).addScaledVector(normal, .1 + lift * stand).addScaledVector(side, s * wide * thin / 2);
    positions.push(v.x / 1000, v.y / 1000, v.z / 1000);
    const k = tone * (.84 + .3 * t);
    colors.push(colour.r * k, colour.g * k, colour.b * k);
    v.copy(normal).addScaledVector(side, s * .5).normalize(); normals.push(v.x, v.y, v.z);
    for (const [name, list] of Object.entries(out.moves)) list.push(...(moves?.[name] ?? [0, 0, 0]));
  }
  index.push(first, first + 1, first + 2);
  if (!lowMemory) index.push(first + 1, first + 3, first + 2, first + 2, first + 3, first + 4);
}

/** The skin's own shade of the beard at a place in the rest pose (mm from the eyes): how much is under it, 0 … 1. The neck keeps its bare lower rim. */
export const underBeard = (style, p, eyeX, seam) => Math.max(...beardAt(style, Math.abs(p[0]) / (2 * eyeX), (p[1] - seam) / (2 * eyeX), p[2])) * ease(p[1], -127, -114);
/** Shade the skin and grow the beard. `rest(i)`: a vertex in the head's rest pose; `out.normals` holds the skin's normals for the first `count` indices.
 * `grid` (Unreal's export, #3482): an object that keeps the first head's areas and how
 * its hairs lie, so that every other head gets the same hairs and none turns over under the chin. */
export function growBeard(look, rest, eyeX, seam, count, out, grid) {
  const style = beardStyleOf(look);
  if (!style) return 0;
  const { positions, colors, index, normals } = out, colour = new T.Color(look.beard ?? look.hair), skin = new T.Color(look.skin);
  const under = colour.clone().lerp(SILVER, .8 * greyStepOf(look) / (AVATAR_AGE.steps - 1)), ratio = ['r', 'g', 'b'].map((k) => Math.min(1.25, under[k] / skin[k]));
  const cover = (p) => beardAt(style, Math.abs(p[0]) / (2 * eyeX), (p[1] - seam) / (2 * eyeX), p[2]);
  const covers = new Map(), at = (i) => { if (!covers.has(i)) covers.set(i, Math.max(...cover(rest(i)))); return covers.get(i); };
  const cells = [];
  for (let i = 0; i < count; i += 3) {
    const ids = [index[i], index[i + 1], index[i + 2]], home = [0, 1, 2].map((k) => ids.reduce((s, n) => s + rest(n)[k], 0) / 3);
    if (home[1] < -135 || home[1] > 32 || home[2] < -92 || Math.max(...ids.map(at)) <= .04) continue;
    const [a, b, c] = ids.map((n) => new T.Vector3().fromArray(positions, 3 * n).multiplyScalar(1000));
    cells.push([ids, b.sub(a).cross(c.sub(a)).length() / 2]);
  }
  if (grid?.areas) cells.forEach((cell, i) => { cell[1] = grid.areas[i]; });
  else if (grid) { grid.areas = cells.map((cell) => cell[1]); grid.lies = []; }
  for (const [i, c] of covers) { // the neck keeps its bare lower rim
    const w = c * ease(rest(i)[1], -127, -114) * style.paint;
    for (let k = 0; k < 3; k++) colors[3 * i + k] *= 1 + (ratio[k] - 1) * w;
  }
  const every = (style.stands ? 4.4 : 4) * TOGETHER, wider = Math.sqrt(TOGETHER), root = new T.Vector3(), normal = new T.Vector3();
  let left = 0, n = 0, grown = 0;
  for (const [ids, area] of cells) for (left += area / every; left > 0; left--, n++) {
    let a = jitter(n, 50), b = jitter(n, 51);
    if (a + b > 1) { a = 1 - a; b = 1 - b; }
    const w = [1 - a - b, a, b], blend = (list, k) => ids.reduce((s, i, j) => s + list[3 * i + k] * w[j], 0);
    const p = [0, 1, 2].map((k) => ids.reduce((s, i, j) => s + rest(i)[k] * w[j], 0)), d = Math.abs(p[0]) / (2 * eyeX), [cheek, lip] = cover(p);
    if (Math.max(cheek, lip) < .12 + .75 * jitter(n, 61)) continue;
    const out1 = Math.sign(p[0]) || 1, back = ease(d, .5, 1.05), uneven = .7 + .6 * jitter(n, 62), lean = .5 * (jitter(n, 63) - .5), tone = .72 + .5 * jitter(n, 64);
    let hair;
    if (lip > cheek) hair = { flow: [out1 * (.25 + 1.7 * d) + lean, -1, .1], wide: .5 * wider, lift: 1.1, curl: .4, tone,
      long: Math.min(Math.min(style.length, 8) * uneven * mix(.75, 1.15, ease(d, .1, .4)), Math.max(1.5, ((p[1] - seam) / (2 * eyeX) - along(lipLow, d)) * 2 * eyeX + 1)) };
    else {
      const long = style.length * mix(1, .5, back) * uneven * mix(.6, 1, cheek);
      hair = { flow: [out1 * (.12 + .3 * d) + lean, -1, -.7 * back], long, wide: .56 * wider, lift: (style.stands ? .42 : .2) * long, curl: .55, tone };
    }
    if (grid?.lies[grown]) hair.flow = grid.lies[grown];
    root.set(...[0, 1, 2].map((k) => 1000 * blend(positions, k))); normal.set(...[0, 1, 2].map((k) => blend(normals, k))).normalize();
    blade(out, root, normal, hair, colour, Object.fromEntries(Object.entries(out.moves).map(([name, list]) => [name, [0, 1, 2].map((k) => blend(list, k))])));
    if (grid && !grid.lies[grown]) grid.lies[grown] = lie.toArray();
    grown++;
  }
  return grown;
}

/** The hairs of one brow (`sign` ±1). `place(t, s)`: the skin (metres) at t 0 … 1 from its inner end and s −1 … 1 across it. */
export function growBrow(sign, place, colour, out) {
  const root = new T.Vector3(), normal = new T.Vector3();
  for (let i = 0; i < BROW_HAIRS; i++) {
    const n = i + (sign > 0 ? 0 : 500), t = jitter(n, 70) ** 1.15 * .96, s = 2 * jitter(n, 71) - 1, p = place(t, s);
    const angle = 1.15 * (1 - t) ** 2 - .42 * t + .3 * (jitter(n, 82) - .5);
    root.set(...p).multiplyScalar(1000); normal.set(sign * .25 * t, .05, 1).normalize();
    blade(out, root, normal, { flow: [sign * Math.cos(angle), Math.sin(angle), 0], long: (5.5 - 1.5 * t) * (.7 + .5 * jitter(n, 83)) * (lowMemory ? 1.1 : 1),
      wide: lowMemory ? .8 : .5, lift: .5, curl: .4, tone: .7 + .4 * jitter(n, 84) }, colour);
  }
}
