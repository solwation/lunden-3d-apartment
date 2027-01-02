// #3399. Sample the live web head and the same two displacement maps used
// in the mirror. No second implementation of the skull, brows or hair fit.
import fs from 'node:fs';
import { gunzipSync } from 'node:zlib';
import * as T from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import * as C from '../../src/config.js';
import { assembleHead, decodeHead, whiskerPlaces } from '../../src/avatarhead.js';
import { fitHeadwear } from '../../src/avatarheadfit.js';
import { skinDetail } from '../../src/avatarheadskin.js';
import { bindAt, seasonalOlofLook } from '../../src/olof.js';
import { growBristles } from '../../src/realism-foundry-3d/hair.js';
import { brows } from './avatar-brows.mjs';

const data = decodeHead(gunzipSync(fs.readFileSync(new URL('../../models/avatar-head-desktop.bin', import.meta.url))));
export const codes = JSON.parse(fs.readFileSync(new URL('./avatar-portrait-codes.json', import.meta.url)));
export const name = 'SKM_LundenAvatarPortrait';
export const slots = ['AvatarFace', 'AvatarEyes'];
export const origin = bindAt('head').y + C.AVATAR_FACE.eye.at[1];
export const base = { skin: 0xffffff, eyes: 0x00ff00, hair: 0xffffff, gender: 0, bodyBuild: 4, age: 0 };
const last = C.AVATAR_SHAPE.steps - 1;
const expressions = ['speech', 'smile', 'blink', 'gaze_right', 'gaze_up'];
const heads = new Map();
export const BROW_SHADE = .45; // the skin's share of the shade under the brows
const templates = Array.from({length: 12}, (_, i) => ({
  gender: Math.floor(i / 6), age: Math.floor(i / 3) % 2 * (C.AVATAR_AGE.steps - 1),
  bodyBuild: [C.AVATAR_BUILD.mid, 0, C.AVATAR_BUILD.steps - 1][i % 3]
}));

// The sex, age and mass basis is the same trilinear mix as mixHead. Sample
// per-slider slopes about the neutral head. The additive skeletal morphs
// approximate products of multiple shape changes, especially at the ears.
export function variants(face, nose) {
  const cases = templates.map((look, i) => ({name: 'portrait_' + i, look, weight: 1}));
  for (const [name, a, b, minus, div] of face) {
    const field = name === 'head_jaw' || name === 'face_eye_y' ? b : a;
    const weight = (C.avatarShape(field, last) - minus) / div;
    cases.push({name, look: {[field]: last}, weight});
  }
  for (const [name, noseForm] of nose) cases.push({name, look: {noseForm}, weight: 1});
  return cases;
}

export const faceIndices = data.index.length;
/** The bare head's triangles in mm from the eyes, `eyeZ` mm behind them, as src/avatarhaircut.js growHaircut reads them. */
export function skinTriangles({ face }, eyeZ) {
  const p = face.geometry.attributes.position, ids = face.geometry.index, out = [];
  const at = (i) => [p.getX(i) * 1000, p.getY(i) * 1000, p.getZ(i) * 1000 - eyeZ];
  for (let i = 0; i < faceIndices; i += 3) out.push([at(ids.getX(i)), at(ids.getX(i + 1)), at(ids.getX(i + 2))]);
  return out;
}

/** The bare head of a look, with the soft shade under its brows (avatar-brows.mjs, `browHairs`). The beards: avatar-whiskers.mjs. */
export function headFor(change) {
  const look = {...base, ...change};
  const key = JSON.stringify(look);
  if (!heads.has(key)) {
    const head = assembleHead(data, look, undefined, undefined, { hairs: false }), g = head.face.geometry, { hairs, shade } = brows(look, head.face, head.eyeX);
    const n = shade.pos.length / 3, first = g.attributes.position.count;
    const colour = new T.Color(look.brows ?? look.hair).lerp(new T.Color(look.skin), BROW_SHADE).toArray();
    const add = (a, more) => Object.assign(new T.Float32BufferAttribute([...a.array, ...more], a.itemSize), { name: a.name });
    const each = (v) => Array.from({ length: n }, () => v).flat();
    for (const [name, more] of [['position', shade.pos], ['normal', shade.nor], ['color', each(colour)], ['complexion', each([0, 0, -1, 0])]]) g.setAttribute(name, add(g.attributes[name], more));
    g.morphAttributes.position = g.morphAttributes.position.map((a) => add(a, each([0, 0, 0])));
    g.setIndex([...g.index.array, ...shade.index.map((i) => first + i)]);
    heads.set(key, Object.assign(head, { browHairs: hairs }));
  }
  return heads.get(key);
}
/** Foundry's beard `style` on the head of a look, as the web grows it. */
export const beardOn = (change, style) => assembleHead(data, {...base, ...change}, undefined, undefined, { beard: style }).whiskers.beard;
/** Foundry's multiplier of white skin under a beard, per vertex of the template (red channel): where the beard, the moustache and the brows grow and their colours there. */
export function shadeUnder(style, colours, grey = 0) {
  const { rest, eyeX, seam } = whiskerPlaces(data);
  const { shade } = growBristles(style, { rest, skin: rest, eyeX, seam, skinColour: 0xffffff, colour: 0xffffff, grey, ...colours });
  return shade;
}

function surface(head, neck = 0) {
  const {face, eyes} = head;
  const n = face.geometry.attributes.position.count + 2 * eyes[0].geometry.attributes.position.count;
  const pos = new Float32Array(n * 3), nor = new Float32Array(n * 3);
  const index = [], v = new T.Vector3(), transform = new T.Matrix3();
  let start = 0;
  for (const part of [face, ...eyes]) {
    part.updateMatrix();
    transform.getNormalMatrix(part.matrix);
    const {position, normal} = part.geometry.attributes;
    for (let i = 0; i < position.count; i++) {
      v.fromBufferAttribute(position, i).applyMatrix4(part.matrix);
      v.y += origin + neck;
      v.toArray(pos, (start + i) * 3);
      v.fromBufferAttribute(normal, i).applyNormalMatrix(transform).toArray(nor, (start + i) * 3);
    }
    for (const id of part.geometry.index.array) index.push(start + id);
    start += position.count;
  }
  return {pos, nor, index: Uint32Array.from(index), n};
}

const delta = (next, rest, weight) => next.map((x, i) => (x - rest[i]) / weight);
/** A morph target per sample after the first; `at(look)` gives a look's positions and normals, as `rest` holds the first's. */
export function slopes(samples, {pos, nor}, at) {
  return samples.slice(1).map(({name, look, weight}) => {
    const next = at(look);
    const offset = delta(next.pos, pos, weight), normal = delta(next.nor, nor, weight);
    if (name === 'face_eye_x') {
      // Changing eyeSize alone also changes the eyeSize × eyeShape axis.
      const vertical = at({eyeShape: last});
      const divisor = C.avatarShape('eyeShape', last) - 1;
      offset.forEach((v, i) => { offset[i] -= (vertical.pos[i] - pos[i]) / divisor; });
      normal.forEach((v, i) => { normal[i] -= (vertical.nor[i] - nor[i]) / divisor; });
    }
    return {name, pos: offset, nor: normal};
  });
}
function gaze(eyes, axis, sign) {
  const up = axis === 'gaze_up';
  for (const eye of eyes) {
    eye.rotation[up ? 'x' : 'y'] = sign * (up ? -1 : 1) * Math.asin(C.AVATAR_GAZE.eye[+up] / .0144);
  }
}

/** How much of Foundry's beard `style`, or of its moustache, is over each vertex of the bare head, 0 … 1: black hair leaves the rest of white skin. */
export const cover = (style, part) => shadeUnder(style, { [part + 'Colour']: 0 }).filter((_, i) => i % 3 === 0).map((v) => 1 - v);
const whole = (list) => { const most = list.reduce((a, b) => Math.max(a, b)); return list.map((v) => v / most); };

export function portrait(face, nose, joint) {
  const samples = variants(face, nose);
  const head = headFor(samples[0].look);
  const {n, pos, nor, index} = surface(head);
  const {position, color, complexion} = head.face.geometry.attributes;
  const lensFrom = head.face.geometry.index.count;
  const col = new Float32Array(n * 4), uv = new Float32Array(n * 2), uv1 = uv.slice(), uv2 = uv.slice(), uv3 = uv.slice();
  const jo = new Uint16Array(n * 4), we = new Float32Array(n * 4);
  // UV0 in the imported texture's top-left convention; UV1 lips and
  // fade; UV2 + UV3.x bind coordinates about head; UV3.y eyeliner mask, below 0 the
  // cover of a full beard (never the same places). Alpha: 0 skin (up to 0.2 under a
  // moustache), 0.5 the mouth's lining, 1 the shade under the brows.
  const liner = headFor({eyeMakeup: 2}).face.geometry.attributes.color;
  const [cap] = head.eyes;
  const iris = cap.geometry.attributes.color;
  const bare = (data.poses.length / 12 - 5) / 3; // the skin's own vertices, before the lining and the brows
  const under = { cheek: whole(cover('full-no-moustache', 'beard')), lip: whole(cover('moustache', 'moustache')) };
  for (let i = 0; i < n; i++) {
    jo[4 * i] = joint;
    we[4 * i] = 1;
    if (i < position.count) {
      const lips = Math.max(0, complexion.getZ(i)), shade = color.getX(i) / (1 + .07 * lips);
      const kind = complexion.getZ(i) >= 0 ? 0 : color.getX(i) < .1 ? .5 : 1;
      col.set([shade, lips, 0, i < bare ? .2 * under.lip[i] : kind], 4 * i);
      uv.set([complexion.getX(i), 1 - complexion.getY(i)], 2 * i);
      uv1.set([lips, complexion.getW(i)], 2 * i);
      uv2.set([position.getX(i), position.getY(i) + C.AVATAR_FACE.eye.at[1]], 2 * i);
      uv3.set([position.getZ(i), (1 - liner.getX(i) / color.getX(i)) / .72], 2 * i);
      if (i < bare && under.cheek[i] > .001) {
        if (uv3[2 * i + 1] > .01) throw Error('A beard over the eyeliner');
        uv3[2 * i + 1] = -under.cheek[i];
      }
    } else {
      const j = (i - position.count) % iris.count, mask = iris.getY(j) === 1;
      col.set(mask ? [1, 1, 1, 1] : [iris.getX(j), iris.getY(j), iris.getZ(j), 0], 4 * i);
    }
  }
  const morphs = expressions.map(name => {
    if (name.startsWith('gaze_')) {
      gaze(head.eyes, name, 1);
      const next = surface(head);
      gaze(head.eyes, name, 0);
      return {name, pos: delta(next.pos, pos, 1), nor: delta(next.nor, nor, 1)};
    }
    const change = new Float32Array(n * 3);
    change.set(head.face.geometry.morphAttributes.position.find(a => a.name === name).array);
    // The browser hides the caps at full closure. Pull both behind the
    // closed eyelids, so the iris cannot show through during a blink.
    if (name === 'blink') for (let i = position.count; i < n; i++) change[3 * i + 2] = -.004;
    return {name, pos: change, nor: new Float32Array(n * 3)};
  });
  morphs.push(...slopes(samples, {pos, nor}, look => surface(headFor(look), C.avatarShape('neck', look.neck))));
  return {name, n, pos, nor, index, col, uv, uv1, uv2, uv3, jo, we, lensFrom, morphs, slots};
}

export function cases() {
  return codes.map(code => {
    const look = C.decodeAvatarLook(code, 'portrait');
    if (C.encodeAvatarWireLook(look) !== code) throw Error('Portrait code did not round-trip: ' + code);
    return {code, ...skinDetail(look)};
  });
}

// Collect all pieces for one accessory choice in a single fitted mesh. The
// source skull comes from the real merged avatar, before isolating pieces.
export function fitting(parts, reference, P, face, nose) {
  const samples = variants(face, nose).filter(({name}) => !name.startsWith('face_eye_') && !name.startsWith('face_brow_'));
  const poses = [...samples,
    {name: 'hair_short', look: {hairLength: 0}, weight: 1},
    {name: 'hair_long', look: {hairLength: last}, weight: 1},
    {name: 'hair_hat', look: {hat: 1}, weight: 1}];
  const result = new Map(), groups = new Map();
  fitHeadwear({mesh: {geometry: reference.clone()}, look: base}, headFor(base), origin, P, data.index.length);
  for (const {piece, geos} of parts) {
    const rule = piece.any[0], selector = {};
    for (const key of ['style','glasses','earrings','phones','hat','beardCut']) {
      if (rule[key]) selector[key] = rule[key][0];
    }
    const key = JSON.stringify(selector);
    for (const g of geos) {
      const fp = g.attributes.facePart.getX(0);
      if (fp < P.hair || fp >= P.chain || fp === P.phoneNeck || fp === P.iris) continue;
      if (fp === P.cowlHide && g.attributes.region.getX(0) !== 8) continue;
      if (!groups.has(key)) groups.set(key, {selector, list: []});
      groups.get(key).list.push(g);
    }
  }
  for (const {selector, list} of groups.values()) {
    const geometry = mergeGeometries(list);
    const count = geometry.attributes.position.count;
    const raw = geometry.attributes.position.array;
    const isHair = selector.style !== undefined;
    const isGlasses = selector.glasses !== undefined;
    // The sunglass piece and clear lens share a rim. Keep both lens
    // positions in the same frame whether the dark cover is shown or not.
    const targets = {};
    for (const {name, look, weight} of poses) {
      if (name.startsWith('hair_') && !(isHair || (selector.phones && name === 'hair_hat'))) continue;
      const head = headFor(look);
      const avatar = {hairShell: true, mesh: {geometry}, look: {...base, ...selector, ...look}};
      fitHeadwear(avatar, head, origin, P, data.index.length);
      const attr = geometry.attributes.armPump, xyz = new Float32Array(count * 3);
      for (let i = 0; i < count; i++) {
        if (attr.getW(i) !== 1) throw Error('Attachment not fitted: ' + JSON.stringify(selector));
        xyz[3*i] = attr.getX(i);
        xyz[3*i+1] = attr.getY(i) + C.avatarShape('neck', look.neck);
        xyz[3*i+2] = attr.getZ(i);
      }
      targets[name] = name === 'portrait_0' ? xyz : delta(xyz, targets.portrait_0, weight);
    }
    if (isGlasses) {
      // Olof's glasses still take the original faceShape calibration
      // before the portrait-specific temple and bridge offsets.
      const adjusted = raw.slice(), look = seasonalOlofLook(0);
      const value = k => C.avatarVisualShape(k, look[k]);
      const {jaw} = C.PVP_RIFLE_HEAD, warp = C.AVATAR_FACE.warp;
      const bind = bindAt('head'), chin = jaw.centre[1] - jaw.radius * jaw.scale[1];
      for (let i = 0; i < count; i++) {
        const x = raw[3*i] - bind.x, y = raw[3*i+1] - bind.y, z = raw[3*i+2] - bind.z;
        const low = (1 - T.MathUtils.smoothstep(y, warp.y[1], warp.y[0])) * T.MathUtils.smoothstep(z, ...warp.z);
        adjusted[3*i] = bind.x + x * value('headWidth') * (1 + value('jaw') * low);
        adjusted[3*i+1] = bind.y + chin + (y - chin) * value('headLength') - .004 * T.MathUtils.smoothstep(raw[3*i+2], .03, .112);
        adjusted[3*i+2] -= .021;
      }
      targets.olof_specs = delta(adjusted, targets.portrait_0, 1);
    }
    let start = 0;
    for (const g of list) {
      const end = start + g.attributes.position.array.length;
      const slice = Object.fromEntries(Object.entries(targets).map(([name, v]) => [name, v.subarray(start, end)]));
      result.set(g, slice);
      start = end;
    }
  }
  return result;
}

// Compare the actual portrait buffers with the six independently evaluated
// web looks before writing to disk. A small additive-morph residual remains.
export function checkPortrait(head, shapeOf) {
  const {n, pos, col, uv3, index, lensFrom, morphs} = head;
  const eye = index[lensFrom];
  if (!index.slice(0, lensFrom).every(i => i < eye) || !index.slice(lensFrom).every(i => i >= eye && i < n))
    throw Error('Portrait material sections overlap');
  if (!uv3.some((v, i) => i % 2 && v > .5) || !col.some((v, i) => i >= eye * 4 && i % 4 === 3 && v === 1))
    throw Error('Missing eyeliner or iris mask');
  for (const m of morphs) {
    if (!m.pos.every(Number.isFinite) || !m.nor.every(Number.isFinite) || !m.pos.some(v => Math.abs(v) > 1e-4))
      throw Error('Empty or invalid morph ' + m.name);
  }
  for (const code of codes) {
    const look = C.decodeAvatarLook(code, 'portrait');
    const {morphs: weights} = shapeOf(look, true);
    const age = C.ageStepOf(look) / (C.AVATAR_AGE.steps - 1);
    const mass = C.avatarBuildStep(look) / C.AVATAR_BUILD.mid - 1;
    templates.forEach(({gender, age: old}, i) => {
      const byMass = [1 - Math.abs(mass), Math.max(-mass, 0), Math.max(mass, 0)];
      weights['portrait_' + i] = gender === look.gender ? byMass[i % 3] * (old ? age : 1 - age) : 0;
    });
    const target = surface(headFor(look), C.avatarVisualShape('neck', look.neck));
    const actual = pos.slice();
    for (const m of morphs) {
      if (!weights[m.name]) continue;
      for (let j = 0; j < actual.length; j++) actual[j] += weights[m.name] * m.pos[j];
    }
    const error = actual.map((v, j) => 1000 * (v - target.pos[j]));
    const rms = Math.sqrt(error.reduce((sum, mm) => sum + mm * mm, 0) / n);
    let peak = 0;
    for (let j = 0; j < error.length; j += 3) peak = Math.max(peak, Math.hypot(error[j], error[j + 1], error[j + 2]));
    if (!(rms < .65 && peak < 4.2)) throw Error(code + ': portrait error ' + rms + ' mm RMS, ' + peak + ' mm peak');
  }
}
