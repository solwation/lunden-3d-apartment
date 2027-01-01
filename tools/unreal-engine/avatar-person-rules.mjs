// #3530: what a look's fields mean for the person of avatar-person.mjs. No file access, so that avatar-person.html uses it too.
import * as C from '../../src/config.js';

const MID = C.AVATAR_SHAPE.mid;
/** A look in the everyday clothes, with nothing else chosen. */
export const plain = (o) => ({ ...C.avatarLook('avatar-person'), ...C.defaultFaceLook(), facial: 0, legs: 0, cut: 0, sleeves: 0, style: 0, pattern: 0, glasses: 0, hat: 0, phones: 0, necklace: 0, earrings: 0, ring: 0, bracelet: 0, watch: 0, shoeModel: 0, socks: 0,
  skinSeed: 0, freckles: 0, marks: 0, blotch: 0, face: 0, brows: undefined, skin: C.SKIN_TONES[1].c, hair: C.HAIR[1], eyes: C.EYES[0], ...o });

/** The morph weights of a look's fields, from the JSON's rules alone (python/avatar_person.py weights() does the same). */
export function weightsOf(figure, o) {
  const w = {};
  for (const { field, at } of figure.axes) {
    const v = Math.min(at.at(-1).v, Math.max(at[0].v, o[field]));
    for (let i = 0; i + 1 < at.length; i++) if (v >= at[i].v && v <= at[i + 1].v) {
      const t = (v - at[i].v) / (at[i + 1].v - at[i].v);
      if (at[i].morph && t < 1) w[at[i].morph] = 1 - t;
      if (at[i + 1].morph && t > 0) w[at[i + 1].morph] = t;
      break;
    }
  }
  for (const { name, of: [a, b] } of figure.corners) if (w[a] && w[b]) w[name] = w[a] * w[b];
  for (const { field, min, max } of figure.sliders) { const v = (o[field] ?? MID) - MID; if (v && (v < 0 ? min : max)) w[v < 0 ? min : max] = Math.abs(v) / MID; }
  const nose = figure.noseForms[o.noseForm ?? 0];
  if (nose) w[nose] = 1;
  return w;
}
