// #3482: the web's grown hairstyles (src/avatarhaircut.js, growHair) for Unreal's figures: one mesh per haircut with
// the portrait's morph targets, the hair length's two ends and the hair laid under a hat, each grown or fitted by the
// web's own code. avatar-parts.mjs writes the GLBs and lists them in avatar-parts.json as pieces of their own.
import zlib from 'node:zlib';
import * as T from 'three';
import { growHair, hairDye, hairHold, strandTexture } from '../../src/realism-foundry-3d/hair.js';
import * as C from '../../src/config.js';
import { EYE_Z, hatRoom, shoulders } from '../../src/avatarhaircut.js';
import * as portrait from './avatar-portrait.mjs';

export const MATERIAL_SLOT = 'M_LundenHair';
export const TEXTURE = 'T_LundenHairStrands';
/** LookValues' haircut value for the fixed portrait, whose own mesh has its hair: no grown piece has this value. */
export const FIXED_FACE = 9;
// M_LundenHair mixes the colours itself: colour → silver by grey ^ power, lifted for the strand picture. Its numbers are read out of Foundry's own `hairDye` (#3518).
const dyed = (colour, grey) => hairDye({ tones: [1] }, { colour, skin: 0, grey });
const round = (v) => Math.round(v * 1e4) / 1e4, lift = dyed(0xffffff, 0)[0], silver = dyed(0, 1);
const greyPower = Math.log(dyed(0, 0.5)[0] / silver[0]) / Math.log(0.5);
export const look = { slot: MATERIAL_SLOT, texture: TEXTURE, lift: round(lift), silver: '#' + new T.Color().setRGB(...silver.map((v) => v / lift)).getHexString(), greyPower: round(greyPower),
  alphaTest: 0.4, roughness: 0.56 }; // src/avatarhaircut.js material() and addHaircut()
/** Every haircut with hair to grow (the knitted cap has none of its own, 'Rakat' is shaved). */
export const haircuts = () => C.AVATAR_HAIRCUTS.flatMap((list, style) => list.map(([name], haircut) => ({ name, style, haircut })))
  .filter((h) => h.name !== 'none');
export const meshName = (name) => 'SKM_LundenHair_' + name.replace(/-/g, '_');

// The face sliders that move the skull or the neck; the eyes, brows and nose do not move the hair.
const poses = (face) => portrait.variants(face, []).filter(({ name }) => !/^face_(eye|brow|nose)|^nose/.test(name));

/** `body(look)`: the web figure's geometry; `bones`: its bone names in skinIndex order (src/olof.js NAMES). */
export function hairMeshes({ face, body, bones, jointOf, only }) {
  const shirts = new Map(), skins = new Map();
  const at = (change) => {
    const full = { ...portrait.base, ...change };
    const neck = C.avatarShape('neck', full.neck), y0 = 1000 * (portrait.origin + neck);
    const head = portrait.headFor(change);
    const key = JSON.stringify(full);
    if (!skins.has(key)) skins.set(key, portrait.skinTriangles(head, EYE_Z));
    const torso = [full.gender, full.bodyBuild, neck].join();
    if (!shirts.has(torso)) shirts.set(torso, shoulders({ geometry: body(full), skeleton: { bones: bones.map((name) => ({ name })) } }, full, y0));
    return { head, y0, skin: skins.get(key), shirt: shirts.get(torso), age: 25 + 65 * C.ageStepOf(full) / (C.AVATAR_AGE.steps - 1),
      figure: Number(full.gender) === 1 ? 0 : 1 };
  };
  const grow = (name, w, length = 1, hat) => {
    const hair = growHair(name, { skin: w.skin, shirt: w.shirt, age: w.age, figure: w.figure, detail: 'low', length, grid: 1, hat });
    if (!hair) throw new Error('avatar-hair: no hair grown for ' + name);
    return hair;
  };
  // mm from the eyes -> the body's bind pose in metres
  const place = (points, y0) => Float32Array.from(points, (v, i) => (i % 3 === 1 ? v + y0 : i % 3 === 2 ? v + EYE_Z : v) / 1000);
  const normals = (pos, index) => {
    const g = new T.BufferGeometry();
    g.setAttribute('position', new T.BufferAttribute(pos, 3));
    g.setIndex(index);
    g.computeVertexNormals();
    return g.attributes.normal.array;
  };
  const [rest, ...others] = poses(face);
  const HL = C.AVATAR_SHAPE.fields.hairLength;
  return haircuts().filter((h) => !only || only.includes(h.name)).map((cut) => {
    const base = at(rest.look), hair = grow(cut.name, base);
    const index = Uint32Array.from(hair.index), n = hair.tones.length;
    const pos = place(hair.position, base.y0), nor = normals(pos, Array.from(index));
    const morph = (name, next, weight) => {
      if (next.length !== pos.length) throw new Error(`avatar-hair: ${cut.name} ${name} changes the mesh (${next.length / 3} of ${n})`);
      const to = normals(next, Array.from(index));
      return { name, pos: next.map((v, i) => (v - pos[i]) / weight), nor: to.map((v, i) => (v - nor[i]) / weight) };
    };
    const morphs = others.map(({ name, look: change, weight }) => {
      const w = at(change), grown = grow(cut.name, w);
      if (grown.index.length !== hair.index.length) throw new Error(`avatar-hair: ${cut.name} ${name} changes the triangles`);
      return morph(name, place(grown.position, w.y0), weight);
    });
    morphs.push(morph('hair_short', place(grow(cut.name, base, HL.min).position, base.y0), 1));
    morphs.push(morph('hair_long', place(grow(cut.name, base, HL.max).position, base.y0), 1));
    morphs.push(morph('hair_hat', place(grow(cut.name, base, 1, hatRoom(base.skin, 1)).position, base.y0), 1)); // pressed by Foundry
    const col = new Float32Array(4 * n), uv = Float32Array.from(hair.uv), uv1 = new Float32Array(2 * n), uv2 = new Float32Array(2 * n),
      uv3 = new Float32Array(2 * n), jo = new Uint16Array(4 * n), we = new Float32Array(4 * n);
    for (let i = 0; i < n; i++) {
      const w = hairHold(hair.position[3 * i + 1]);
      col[4 * i + 3] = 1;
      uv1.set([hair.tones[i], hair.scalp[i]], 2 * i);
      uv2[2 * i] = hair.band && i >= hair.band[0] && i < hair.band[1] ? 1 : 0;
      jo.set([jointOf.head, jointOf.torso, 0, 0], 4 * i);
      we.set([w, 1 - w, 0, 0], 4 * i);
    }
    return { ...cut, mesh: meshName(cut.name), triangles: index.length / 3,
      glb: { name: meshName(cut.name), n, pos, nor, col, uv, uv1, uv2, uv3, jo, we, lensFrom: index.length, morphs, index, slots: [MATERIAL_SLOT] } };
  });
}

export const strandPixels = () => strandTexture().image.data;

/** The web's strand picture as a PNG: row 0 is v = 0, as three.js samples its DataTexture (no flip). */
export function strandPng() {
  const { data, width, height } = strandTexture().image;
  const rows = Buffer.alloc(height * (4 * width + 1));
  for (let y = 0; y < height; y++) Buffer.from(data.buffer, 4 * width * y, 4 * width).copy(rows, y * (4 * width + 1) + 1);
  const chunk = (type, body) => {
    const head = Buffer.alloc(4), tail = Buffer.alloc(4), named = Buffer.concat([Buffer.from(type), body]);
    head.writeUInt32BE(body.length);
    tail.writeUInt32BE(zlib.crc32(named) >>> 0);
    return Buffer.concat([head, named, tail]);
  };
  const header = Buffer.alloc(13);
  header.writeUInt32BE(width, 0); header.writeUInt32BE(height, 4); header.set([8, 6, 0, 0, 0], 8);
  return Buffer.concat([Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]), chunk('IHDR', header),
    chunk('IDAT', zlib.deflateSync(rows)), chunk('IEND', Buffer.alloc(0))]);
}
