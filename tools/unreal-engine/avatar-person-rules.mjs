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

// --- what a look wears (avatar-person-pieces.json `wears`, `lacks`; python/avatar_person.py wear() does the same) ------------
/** A look's fields as the rules read them: numbers only, as Unreal's LookField gives them. */
export function fieldsOf(look, code = '') {
  const v = C.skinVarOf(look), paint = C.makeupOf(look), or0 = (k) => Number(look[k]) || 0, index = (list, c) => list.indexOf(c);
  return { child: +C.isChildLook(look), gender: Number(look.gender ?? look.figure) === 1 ? 1 : 0, height: C.avatarHeightCm(look), years: C.ageYears(look), bodyBuild: C.avatarBuildStep(look), noseForm: C.noseFormOf(look),
    ...Object.fromEntries(Object.keys(C.AVATAR_SHAPE.fields).map((k) => [k, look[k] ?? MID])),
    ...Object.fromEntries(['style', 'sleeves', 'legs', 'cut', 'glasses', 'hat', 'phones', 'necklace', 'earrings', 'ring', 'bracelet', 'watch'].map((k) => [k, or0(k)])),
    haircut: C.haircutOf(look), facial: Number(look.facial ?? look.facialHair) || 0, beardCut: C.beardCutOf(look), shoeModel: C.shoeModelOf(look), socks: C.socksOf(look), lipstick: paint.lip, eyeMakeup: paint.eye, blush: paint.blush, pattern: C.patternOf(look),
    extras: +(!!look.extras || code.includes('_')), portrait: +!!look.olofPortrait,
    skin: C.SKIN_TONES.findIndex((t) => t.c === look.skin), eyes: Math.max(0, index(C.EYES, look.eyes)), hair: index(C.HAIR, look.hair), brows: index(C.HAIR, look.brows ?? look.hair), beard: index(C.HAIR, look.beard ?? look.hair),
    grey: C.greyStepOf(look), freckles: v.freckles, marks: +!!v.marks };
}
const fits = (any, o) => any.some((box) => Object.entries(box).every(([k, list]) => list.includes(o[k])));
const mix = (a, b, t) => a.map((v, i) => v + (b[i] - v) * t);

/** { figure, lacks: [names] } for a look that keeps the earlier figure, else { figure, pieces, morphs, rise, skin, hair } of the person. */
export function wear(bodies, data, o) {
  const figure = o.child ? 'child' : o.gender === 1 ? 'woman' : 'man', lacks = data.lacks.filter((r) => fits(r.any, o) || r.over && o.child && o.height > r.over).map((r) => r.name);
  if (lacks.length) return { figure, lacks };
  const body = bodies.figures[figure], has = (w) => data.pieces.find((p) => p.figure === figure && p.kind === w.kind && p.name === w.name), worn = data.wears.filter((w) => fits(w.any, o) && has(w)), morphs = weightsOf({ ...body, sliders: [...body.sliders, ...data.sliders] }, o);
  for (const w of worn) for (const m of w.morphs ?? []) morphs[m] = 1;
  const M = data.makeup, mascara = o.child ? 0 : M.mascara[o.eyeMakeup], socks = worn.some((w) => w.kind === 'socks') ? o.socks : 0;
  if (mascara) morphs.mascara = 1;
  const style = data.beardPaint[worn.find((w) => w.kind === 'beard')?.name ?? (!o.child && o.beardCut === 1 ? 'stubble' : 'none')], grey = o.child ? 0 : o.grey / data.greySteps, P = bodies.palette, t = Math.min(1, Math.max(0, (o.years - data.old[0]) / (data.old[1] - data.old[0])));
  return { figure, pieces: worn.map((w) => has(w).mesh), morphs, rise: body.rise.base + Object.entries(morphs).reduce((s, [m, w]) => s + w * (body.rise[m] ?? 0), 0),
    skin: { Skin: P.skin[o.skin], Brow: mix(P.brow[o.brows], data.silver.picture, .8 * grey), Beard: mix(P.brow[o.beard], data.silver.picture, .8 * grey), BeardPaint: style, Old: o.child ? 0 : t * t * (3 - 2 * t), Marks: [1, 2, 3].map((k) => +(o.freckles === k)).concat(o.marks),
      Lips: M.lips[o.child ? 0 : o.lipstick], Makeup: o.child ? [0, 0, 0, 0] : [+(o.lipstick > 0), M.liner[o.eyeMakeup], M.blush[o.blush], mascara] }, cloth: { Leather: data.sockColours[socks] },
    eyes: { Iris: P.iris[o.eyes] }, hair: { Hair: P.brow[o.hair], Brow: P.brow[o.brows], Beard: P.brow[o.beard], Skin: P.skin[o.skin], Grey: grey ** 1.4 } };
}
