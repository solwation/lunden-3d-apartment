// #3470: Foundry's hairstyles on the shared head (src/avatarhead.js). Each is grown strand by strand from the wearer's own mixed
// skull, so it fits every face, and rests on the wearer's own shoulders. One draw call per wearer; the
// body mesh's own hair is for hits, for the knitted cap and for the far figure. Units while growing: millimetres from the middle of the eyes, as the head and Foundry use.
import { topColour } from './avatarwear.js';
import * as T from 'three';
import { growHair, strandTexture } from './realism-foundry-3d/hair.js';
import { AVATAR_AGE, AVATAR_FACE, AVATAR_SHAPE, ageAt, avatarBuildStep, avatarShape, faceOf, greyStepOf, haircutName } from './config.js';
import { bodyOffset, bodyShape, classWeights } from './avatarbuild.js';
import { lowMemory } from './lowmemory.js';
import { lightShader } from './avatarheadskin.js';

export const EYE_Z = 76; // the eyes' depth in the head bone's frame (src/avatarhead.js), mm
export const SILVER = new T.Color(0xc4beb4), LIFT = 1.35; // Foundry's grey, and its lift for the strand picture's own darkness (people.js `dyed`)
export const HOLD = [-190, -70]; // mm: above the upper end the hair turns with the head, below the lower one it lies on the shoulders
const KEPT = 24, grown = new Map(); // the latest styles by head and body; a slider pull or another room visit reuses them

// The clothed torso and shoulders the hair must not enter: the body mesh's own triangles in its bind pose, shaped as its shader does.
export function shoulders(mesh, look, origin) {
  const { position, skinIndex, skinWeight, facePart } = mesh.geometry.attributes, shape = bodyShape(look), out = [], i4 = [0, 0, 0, 0], w4 = [0, 0, 0, 0];
  const names = mesh.skeleton.bones.map((b) => b.name), body = new Set(['torso', 'shoulderL', 'shoulderR'].map((n) => names.indexOf(n)));
  for (let i = 0; i < position.count; i += 3) {
    if (facePart.getX(i) || !body.has(skinIndex.getX(i)) || position.getY(i) * 1000 - origin < -620) continue;
    out.push([0, 1, 2].map((k) => {
      const p = [position.getX(i + k), position.getY(i + k), position.getZ(i + k)];
      for (let n = 0; n < 4; n++) { i4[n] = skinIndex.getComponent(i + k, n); w4[n] = skinWeight.getComponent(i + k, n); }
      const d = bodyOffset(p, classWeights(i4, w4, p[1]), shape);
      return [(p[0] + d[0]) * 1000, (p[1] + d[1]) * 1000 - origin, (p[2] + d[2]) * 1000 - EYE_Z];
    }));
  }
  return out;
}

/** Grow the look's style on `face` (the head mesh's first `count` indices; its first `skinned` vertices are skin, the rest brows and beard). `origin`: the eyes' height in the body's bind pose, mm. */
export function growHaircut(look, face, count, mesh, origin, skinned) {
  const name = haircutName(look), age = 25 + 65 * ageAt(look) / (AVATAR_AGE.steps - 1), length = avatarShape('hairLength', look.hairLength);
  const key = [name, length, lowMemory, look.gender ?? look.figure, ageAt(look), avatarBuildStep(look), faceOf(look), look.noseForm, look.cut, look.sleeves,
    ...Object.keys(AVATAR_SHAPE.fields).map((k) => look[k] ?? '')].join();
  if (grown.has(key)) { const g = grown.get(key); grown.delete(key); grown.set(key, g); return g; }
  const p = face.geometry.attributes.position, index = face.geometry.index, skin = [];
  const at = (i) => [p.getX(i) * 1000, p.getY(i) * 1000, p.getZ(i) * 1000 - EYE_Z];
  for (let i = 0; i < count; i += 3) skin.push([at(index.getX(i)), at(index.getX(i + 1)), at(index.getX(i + 2))]);
  const hair = growHair(name, { skin, shirt: shoulders(mesh, look, origin), age, figure: Number(look.gender ?? look.figure) === 1 ? 0 : 1,
    detail: lowMemory ? 'room' : 'low', length });
  if (hair) { // the hair's soft shade on the skin beside it
    const light = hair.light();
    hair.shade = Float32Array.from({ length: skinned }, (_, i) => light(...at(i)));
  }
  grown.set(key, hair);
  if (grown.size > KEPT) grown.delete(grown.keys().next().value);
  return hair;
}

function material(avatar) {
  const m = new T.MeshStandardMaterial({ vertexColors: true, roughness: .56, map: strandTexture(), alphaTest: .4, side: T.DoubleSide });
  m.customProgramCacheKey = () => 'portrait-hair-3470';
  m.onBeforeCompile = (shader) => { Object.assign(shader.uniforms, avatar.material.userData.u); lightShader(shader); };
  return m;
}

/** Give the assembled head `p` (src/avatarhead.js) the look's hairstyle; `count`: the bare head's indices. */
export function addHaircut(avatar, p, count) {
  if (!haircutName(avatar.look)) return;
  const { skeleton, bindMatrix } = avatar.mesh, names = skeleton.bones.map((b) => b.name), head = names.indexOf('head'), torso = names.indexOf('torso');
  // The eyes in the body's bind pose, where the head bone itself was bound.
  const y0 = 1000 * (AVATAR_FACE.eye.at[1] + avatar.material.userData.u.uNeck.value - skeleton.boneInverses[head].elements[13]);
  const look = avatar.look, hair = growHaircut(look, p.face, count, avatar.mesh, y0, p.skin);
  if (!hair) return; // shaved
  const n = hair.tones.length, geo = new T.BufferGeometry(), at = new Float32Array(3 * n), colour = new Float32Array(3 * n), bones = new Uint16Array(4 * n), weights = new Float32Array(4 * n);
  const base = new T.Color(look.hair).lerp(SILVER, (greyStepOf(look) / (AVATAR_AGE.steps - 1)) ** 1.4), skin = new T.Color(look.skin), band = new T.Color(topColour(look)), c = new T.Color();
  for (let i = 0; i < n; i++) {
    const [x, y, z] = hair.position.slice(3 * i, 3 * i + 3), w = T.MathUtils.smoothstep(y, ...HOLD);
    at.set([x / 1000, (y + y0) / 1000, (z + EYE_Z) / 1000], 3 * i);
    if (hair.band && i >= hair.band[0] && i < hair.band[1]) c.copy(band);
    else c.copy(base).multiplyScalar(hair.tones[i] * LIFT).lerp(skin, hair.scalp[i]);
    colour.set([c.r, c.g, c.b], 3 * i);
    bones.set([head, torso, 0, 0], 4 * i); weights.set([w, 1 - w, 0, 0], 4 * i);
  }
  geo.setAttribute('position', new T.BufferAttribute(at, 3));
  geo.setAttribute('color', new T.BufferAttribute(colour, 3));
  geo.setAttribute('uv', new T.Float32BufferAttribute(hair.uv, 2));
  geo.setAttribute('skinIndex', new T.BufferAttribute(bones, 4));
  geo.setAttribute('skinWeight', new T.BufferAttribute(weights, 4));
  geo.setIndex(hair.index);
  geo.computeVertexNormals();
  const shade = p.face.geometry.attributes.color;
  for (let i = 0; i < p.skin; i++) shade.setXYZ(i, shade.getX(i) * hair.shade[i], shade.getY(i) * hair.shade[i], shade.getZ(i) * hair.shade[i]);
  p.hair = new T.SkinnedMesh(geo, material(avatar));
  p.hair.name = 'hair';
  p.hair.userData.eyes = y0;
  p.hair.raycast = () => {}; // hits are read from the body's mesh alone
  p.hair.frustumCulled = false; // its place follows the bones, and the body's mesh decides whether the figure is drawn
  p.hair.bind(skeleton, bindMatrix);
  p.root.add(p.hair);
}

/** Move the hair's points through `move` ([x, y, z] in mm from the eyes): under a hat (src/avatarheadfit.js). */
export function layHair(mesh, move) {
  const p = mesh.geometry.attributes.position, y0 = mesh.userData.eyes;
  for (let i = 0; i < p.count; i++) {
    const [x, y, z] = move([p.getX(i) * 1000, p.getY(i) * 1000 - y0, p.getZ(i) * 1000]);
    p.setXYZ(i, x / 1000, (y + y0) / 1000, z / 1000);
  }
  mesh.geometry.computeVertexNormals();
}
