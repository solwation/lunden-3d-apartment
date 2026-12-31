// #3482: the web's beards and brows, hair by hair (src/avatarwhiskers.js, growBeard and growBrow), for Unreal's figures: one
// mesh per beard and one for the two brows, taken out of the web's own head with the portrait's morph targets. The hairs
// keep their places on the skin through every morph (`grid`), so they follow the portrait's face. avatar-parts.mjs writes
// the GLBs and lists them in avatar-parts.json as pieces of their own, beside the hairstyles (avatar-hair.mjs).
import * as C from '../../src/config.js';
import { SILVER, beardStyleOf } from '../../src/avatarwhiskers.js';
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

const r6 = (v) => Math.round(v * 1e6) / 1e6;
// The skin under a beard, for M_LundenAvatarFace: the web's style per figure (0 none … 5 stubble) as (cheeks, chin, lip, paint).
const styleRow = (s) => (s ? [s.cheeks, s.chin, s.lip, s.paint] : [0, 0, 0, 0]);
export const look = {
  silver: '#' + SILVER.getHexString(), silverMix: 0.8, brighter: 1.25, // growBeard
  browShade: 0.45, roughness: C.AVATAR_SURFACE.finish.skin, // assembleHead's shade under the brow; the hairs are the face's own surface
  // per facial (0 … 3) x beard cut (0 … 3), as LookValues reads them; the web's stubble is drawn otherwise (src/avatarbeard.js), here as Foundry's
  under: [0, 1, 2, 3].flatMap((facial) => [0, 1, 2, 3].map((beardCut) =>
    styleRow(C.beardCutOf({ facial, beardCut }) === 1 ? beardStyles.stubble : beardStyleOf({ facial, beardCut })))),
  // the chin of a goatee (hair.js beardAt), over the eyes' half distance and the seam of the lips in the head's bind frame (metres)
  chin: { across: [0.34, 0.46], down: [0.05, 0.12], eye: r6(2 * neutral.eyes[1].position.x), seam: r6(neutral.mouth / 1000 + EYE_UP) },
};
if (look.under.length !== 16) throw new Error('avatar-whiskers: the beard table changed');

export function whiskerMeshes({ face, nose, joint, only }) {
  const samples = portrait.variants(face, nose);
  const sources = [...beards.map((b) => ({ ...b, change: { facial: b.facial.at(-1), beardCut: b.beardCut[0] }, part: 'beard', code: CODE.beard,
    any: [{ facial: b.facial, beardCut: b.beardCut, haircut: own }] })), { name: 'brows', change: {}, part: 'brow', code: CODE.brows, any: [{ haircut: own }] }];
  return sources.filter((s) => !only || only.includes(s.name)).map(({ name, change, part, code, any }) => {
    const grid = {};
    const at = (look) => {
      const { face: mesh } = portrait.grownHead({ ...look, ...change }, grid), { position, normal, color } = mesh.geometry.attributes;
      const made = grid.made.filter((m) => m.name === part), n = made.reduce((s, m) => s + m.to[0] - m.from[0], 0);
      const pos = new Float32Array(3 * n), nor = new Float32Array(3 * n), tone = new Float32Array(n), index = [], ids = [];
      const up = portrait.origin + C.avatarShape('neck', look.neck);
      for (const { from, to } of made) {
        const move = ids.length - from[0];
        for (let i = from[0]; i < to[0]; i++) ids.push(i);
        for (let i = from[1]; i < to[1]; i++) index.push(mesh.geometry.index.getX(i) + move);
      }
      ids.forEach((i, k) => {
        pos.set([position.getX(i), position.getY(i) + up, position.getZ(i)], 3 * k);
        nor.set([normal.getX(i), normal.getY(i), normal.getZ(i)], 3 * k);
        tone[k] = color.getX(i); // (white hair: the colour is the hair's own tone)
      });
      return { n, pos, nor, tone, index, ids, geometry: mesh.geometry };
    };
    const rest = at(samples[0].look), { n, pos, nor } = rest;
    const morphs = ['speech', 'smile'].filter(() => part === 'beard').map((move) => {
      const all = rest.geometry.morphAttributes.position.find((a) => a.name === move), d = new Float32Array(3 * n);
      rest.ids.forEach((i, k) => d.set([all.getX(i), all.getY(i), all.getZ(i)], 3 * k));
      return { name: move, pos: d, nor: new Float32Array(3 * n) };
    });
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
