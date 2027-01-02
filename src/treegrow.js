// The site's trees as plain arrays (#3585): what src/treeworker.js runs beside the page, and src/sitetrees.js itself where a
// worker cannot start. Realism Foundry 3D grows the tree (realism-foundry-3d/tree-parts.js); here it is only packed for the
// game: limbs as one list, and for the light levels wood and leaves as one mesh. No three.js here (a worker has no import map).
import { levels, treeParts } from './realism-foundry-3d/tree-parts.js';
import { drain } from './realism-foundry-3d/steps.js';

const linear = (v) => (v /= 255, v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4);

/** The mean of an sRGB picture, as linear light. */
export function meanColour(px) {
  const c = [0, 0, 0]; let n = 0;
  for (let i = 0; i < px.length; i += 4) { for (let k = 0; k < 3; k++) c[k] += linear(px[i + k]); n++; }
  return c.map((v) => v / n);
}

/**
 * Wood and leaves as one mesh: the wood first, at uv (-1, -1), which the site's material draws plain (its vertex colours take
 * the bark's mean colour). `leafStart` is where the leaves begin in the index. The leaves' corners start at a multiple of four,
 * so that a vertex shader can tell the cards apart.
 */
export function oneMesh(wood, leaves, bark) {
  const nw = wood.position.length / 3, pad = Math.ceil(nw / 4) * 4, n = pad + leaves.position.length / 3, out = {};
  for (const [name, size] of [['position', 3], ['normal', 3], ['uv', 2], ['color', 3]]) {
    out[name] = new Float32Array(n * size);
    out[name].set(name === 'uv' ? new Float32Array(nw * 2).fill(-1) : name === 'color' ? wood.color.map((v, i) => v * bark[i % 3]) : wood[name]);
    out[name].set(leaves[name], pad * size);
  }
  for (let i = nw; i < pad; i++) { out.normal[i * 3 + 1] = 1; out.uv[i * 2] = out.uv[i * 2 + 1] = -1; }
  out.index = new (n > 65535 ? Uint32Array : Uint16Array)(wood.index.length + leaves.index.length);
  out.index.set(wood.index); for (let i = 0; i < leaves.index.length; i++) out.index[wood.index.length + i] = leaves.index[i] + pad;
  return { mesh: out, leafStart: wood.index.length };
}

const barkMean = new Map();
/**
 * One job for one species: `form` (height, spread, pruned, seed as Foundry's `tree` takes them), `detail` and `season`. `bones`
 * asks for the limbs only, as the near level draws them; `one` packs a near level as one mesh too (a shrub's thin stems need no bark picture). `pictures` says which are wanted: { bark, twigs } (the page has the others already).
 */
export function growTree({ species, form, detail, season, bones, one = false, pictures = {} }) {
  const options = { ...form, species, detail: bones ? 'light' : detail, season };
  if (bones) { const { skeleton, crown } = drain(treeParts({ ...options, pictures: false })); return { skeleton, crown }; }
  const far = one || levels[detail].bark < 256, known = barkMean.has(species), paint = pictures.bark || pictures.twigs || (far && !known);
  const made = drain(treeParts({ ...options, pictures: paint })), out = { wood: made.wood, leaves: made.leaves };
  if (paint && !known && far) barkMean.set(species, meanColour(made.bark.colour));
  if (far) Object.assign(out, oneMesh(made.wood, made.leaves, barkMean.get(species)), { wood: undefined, leaves: undefined });
  if (pictures.bark) out.bark = made.bark;
  if (pictures.twigs) out.twigs = made.twigs;
  return out;
}

/** The buffers of a grown tree, to hand over instead of copying. */
export const buffersOf = (o, list = []) => { for (const v of Object.values(o ?? {})) if (ArrayBuffer.isView(v)) list.push(v.buffer); else if (v && typeof v === 'object' && !Array.isArray(v)) buffersOf(v, list); return list; };
