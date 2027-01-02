// #3482, #3518: the web's beards, grown by Foundry on the web's own head (src/avatarwhiskers.js), for Unreal's figures: one mesh per beard and
// one for the two brows, with the portrait's morph targets. Foundry grows the same hairs on every head, so they stay on the skin and follow the
// portrait's face. The brows are avatar-brows.mjs's. avatar-parts.mjs writes the GLBs and lists them in avatar-parts.json as
// pieces of their own, beside the hairstyles (avatar-hair.mjs).
import * as T from 'three';
import * as C from '../../src/config.js';
import { beardStyleOf } from '../../src/avatarwhiskers.js';
import { beardStyles } from '../../src/realism-foundry-3d/hair.js';
import { FIXED_FACE, MATERIAL_SLOT } from './avatar-hair.mjs';
import * as portrait from './avatar-portrait.mjs';

const neutral = portrait.headFor(portrait.variants([], [])[0].look);
const EYE_UP = C.AVATAR_FACE.eye.at[1];
const own = Array.from({ length: FIXED_FACE }, (_, i) => i); // LookValues' haircut for every face but the fixed portrait
/** A piece per beard: the looks that wear it (beardCutOf's values) and the web's look that grows it. */
export const beards = [
  { name: 'beard', facial: [1], beardCut: [0] },
  { name: 'moustache', facial: [2], beardCut: [0] },
  { name: 'full', facial: [3], beardCut: [0] },
  { name: 'short', facial: [1, 3], beardCut: [2] },
  { name: 'goatee', facial: [1, 3], beardCut: [3] },
];
export const meshName = (name) => 'SKM_LundenWhiskers_' + name;
/** UV2.x in M_LundenHair: whose colour the hairs have (1 = the band of a gathered tail, avatar-hair.mjs). */
export const CODE = { beard: 2, brows: 3 };

const r6 = (v) => Math.round(v * 1e6) / 1e6, r4 = (v) => Math.round(v * 1e4) / 1e4;
const most = (list) => list.reduce((a, b) => Math.max(a, b));
// The skin under a beard, for M_LundenAvatarFace: Foundry's style per figure as (cheeks, chin, lip, paint), with how dark Foundry paints it at the most.
const styleRow = (name) => {
  const s = beardStyles[name];
  if (!s) return [0, 0, 0, 0];
  const beard = s.cheeks || s.chin ? most(portrait.cover(name, 'beard')) : 0, lip = s.lip ? most(portrait.cover(name, 'moustache')) : 0, paint = beard || lip;
  return [s.cheeks, s.chin, lip / paint, paint].map(r4);
};
// The material mixes the colours itself: a grey beard's shade goes towards silver, and never more than `brighter` times the skin. Read out of Foundry's own shade.
const at = portrait.cover('short', 'beard').reduce((best, v, i, all) => (v > all[best] ? i : best), 0), covered = portrait.cover('short', 'beard')[at];
const ratio = (beardColour, grey, skinColour = 0xffffff) => [0, 1, 2].map((k) => 1 + (portrait.shadeUnder('short', { beardColour, skinColour }, grey)[3 * at + k] - 1) / covered);
const black = ratio(0, 1), silverMix = 1 - (ratio(0xffffff, 1)[0] - black[0]);
export const look = {
  silver: '#' + new T.Color().setRGB(...black.map((v) => v / silverMix)).getHexString(), silverMix: r4(silverMix), brighter: r4(ratio(0xffffff, 0, 0x404040)[0]),
  browShade: portrait.BROW_SHADE, roughness: C.AVATAR_SURFACE.finish.skin, // (the hairs are the face's own surface on the web)
  // per facial (0 … 3) x beard cut (0 … 3), as LookValues reads them; the web's stubble is drawn otherwise (src/avatarbeard.js), here as Foundry's
  under: [0, 1, 2, 3].flatMap((facial) => [0, 1, 2, 3].map((beardCut) =>
    styleRow(C.beardCutOf({ facial, beardCut }) === 1 ? 'stubble' : beardStyleOf({ facial, beardCut })))),
  // the chin of a goatee (hair.js beardAt), over the eyes' half distance and the seam of the lips in the head's bind frame (metres)
  chin: { across: [0.34, 0.46], down: [0.05, 0.12], eye: r6(2 * neutral.eyes[1].position.x), seam: r6(neutral.mouth / 1000 + EYE_UP) },
};
if (look.under.length !== 16) throw new Error('avatar-whiskers: the beard table changed');

const PALE = new T.Color(0.5, 0.5, 0.5); // (linear; Foundry's colour / this = the hair's own tone, without reaching white)
function beardOf(look, style) {
  const { position, normal, color, index, moves } = portrait.beardOn({ ...look, hair: PALE, skin: 0xffffff }, style);
  return { pos: position, nor: normal, tone: color.filter((_, i) => i % 3 === 0).map((v) => v / PALE.r), index, moves };
}

export function whiskerMeshes({ face, nose, joint, only }) {
  const samples = portrait.variants(face, nose);
  const sources = [...beards.map((b) => ({ ...b, style: beardStyleOf({ facial: b.facial.at(-1), beardCut: b.beardCut[0] }), code: CODE.beard,
    any: [{ facial: b.facial, beardCut: b.beardCut, haircut: own }] })), { name: 'brows', code: CODE.brows, any: [{ haircut: own }] }];
  return sources.filter((s) => !only || only.includes(s.name)).map(({ name, style, code, any }) => {
    const at = (look) => {
      const { pos, nor, tone, index, moves } = style ? beardOf(look, style) : portrait.headFor(look).browHairs;
      const up = portrait.origin + C.avatarShape('neck', look.neck);
      return { n: tone.length, pos: Float32Array.from(pos, (v, i) => (i % 3 === 1 ? v + up : v)), nor: Float32Array.from(nor), tone, index, moves };
    };
    const rest = at(samples[0].look), { n, pos, nor } = rest;
    const morphs = ['speech', 'smile'].filter(() => style).map((name) => ({ name, pos: rest.moves[name], nor: new Float32Array(3 * n) }));
    morphs.push(...portrait.slopes(samples, rest, (look) => {
      const next = at(look);
      if (next.n !== n || next.index.length !== rest.index.length) throw new Error(`avatar-whiskers: ${name} changes the mesh (${next.n} of ${n})`);
      return next;
    }));
    const col = new Float32Array(4 * n), uv = new Float32Array(2 * n), uv1 = uv.slice(), uv2 = uv.slice(), uv3 = uv.slice(), jo = new Uint16Array(4 * n), we = new Float32Array(4 * n);
    for (let i = 0; i < n; i++) {
      col[4 * i + 3] = we[4 * i] = 1; jo[4 * i] = joint;
      uv.set([pos[3 * i], pos[3 * i + 1] - portrait.origin + EYE_UP], 2 * i); // the bind place about the head, for the grey hairs (UV0, UV2.y)
      uv1[2 * i] = rest.tone[i];
      uv2.set([code, pos[3 * i + 2]], 2 * i);
    }
    const mesh = meshName(name), index = Uint32Array.from(rest.index);
    return { name, mesh, any, triangles: index.length / 3,
      glb: { name: mesh, n, pos, nor, col, uv, uv1, uv2, uv3, jo, we, lensFrom: index.length, morphs, index, slots: [MATERIAL_SLOT] } };
  });
}
