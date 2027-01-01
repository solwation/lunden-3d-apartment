// The figures' GLBs for Unreal, on the skeleton of models/avatar-rigged.glb (same bones, same bind): avatar-parts.mjs (#2291) and
// avatar-person.mjs (#3530) write theirs with it.
import fs from 'node:fs';

const RIG = fs.readFileSync(new URL('../../models/avatar-rigged.glb', import.meta.url));
const rigJson = JSON.parse(RIG.subarray(20, 20 + RIG.readUInt32LE(12)).toString('utf8'));
const rigBin = RIG.subarray(28 + RIG.readUInt32LE(12));
const skin = rigJson.skins[0], ibmAcc = rigJson.accessors[skin.inverseBindMatrices], ibmView = rigJson.bufferViews[ibmAcc.bufferView];
export const ibm = rigBin.subarray((ibmView.byteOffset ?? 0) + (ibmAcc.byteOffset ?? 0), (ibmView.byteOffset ?? 0) + (ibmAcc.byteOffset ?? 0) + 64 * skin.joints.length);
export const jointOf = Object.fromEntries(skin.joints.map((n, j) => [rigJson.nodes[n].name, j]));

// InterchangeGenericMeshPipeline.MorphThresholdPosition = 0.015 cm.
// Keep the manifest in sync with what Unreal actually imports (#3399).
export function moves({ pos }) {
  for (let i = 0; i < pos.length; i += 3) if (pos[i] ** 2 + pos[i+1] ** 2 + pos[i+2] ** 2 > .00015 ** 2) return true;
  return false;
}

// The portrait and ordinary pieces share the exact rig, attribute layout,
// morph writer and two-section import path used for the glasses.
export function writeGlb({ name, n, pos, nor, col, uv, uv1, uv2, uv3, jo, we, lensFrom, morphs, index, slots, cuts }) {
  const min = [0, 1, 2].map((c) => Math.min(...pos.filter((_, i) => i % 3 === c))), max = [0, 1, 2].map((c) => Math.max(...pos.filter((_, i) => i % 3 === c)));
  const chunks = [], views = [], accessors = [];
  const add = (arr, type, ctype, extra = {}) => {
    const off = chunks.reduce((t, b) => t + b.length, 0), buf = Buffer.from(arr.buffer, arr.byteOffset, arr.byteLength);
    chunks.push(buf, Buffer.alloc((4 - (buf.length % 4)) % 4));
    views.push({ buffer: 0, byteOffset: off, byteLength: buf.length });
    accessors.push({ bufferView: views.length - 1, componentType: ctype, count: arr.length / { SCALAR: 1, VEC2: 2, VEC3: 3, VEC4: 4, MAT4: 16 }[type], type, ...extra });
    return accessors.length - 1;
  };
  const attributes = { POSITION: add(pos, 'VEC3', 5126, { min, max }), NORMAL: add(nor, 'VEC3', 5126), COLOR_0: add(col, 'VEC4', 5126),
    TEXCOORD_0: add(uv, 'VEC2', 5126), TEXCOORD_1: add(uv1, 'VEC2', 5126), TEXCOORD_2: add(uv2, 'VEC2', 5126),
    TEXCOORD_3: add(uv3, 'VEC2', 5126), JOINTS_0: add(jo, 'VEC4', 5123), WEIGHTS_0: add(we, 'VEC4', 5126) };
  const bounds = (a) => ({ min: [0, 1, 2].map((c) => a.reduce((t, v, i) => i % 3 === c && v < t ? v : t, 0)), max: [0, 1, 2].map((c) => a.reduce((t, v, i) => i % 3 === c && v > t ? v : t, 0)) });
  const targets = morphs.map((t) => ({ POSITION: add(t.pos, 'VEC3', 5126, bounds(t.pos)), NORMAL: add(t.nor, 'VEC3', 5126) }));
  const inv = add(new Float32Array(ibm.buffer.slice(ibm.byteOffset, ibm.byteOffset + ibm.byteLength)), 'MAT4', 5126);
  // #3530: `cuts`, where in `index` the second and later material slots start
  // #2348: a piece with clear lenses has two primitives over the same vertices (the triangle list split by index); others one, unindexed
  const range = (a, b) => Uint32Array.from({ length: b - a }, (_, i) => a + i);
  const prims = cuts ? [0, ...cuts].map((from, material) => ({ indices: add(index.slice(from, cuts[material] ?? index.length), 'SCALAR', 5125), material })) : index ? (lensFrom < index.length ? [index.slice(0, lensFrom), index.slice(lensFrom)] : [index]).map((ids, material) =>
    ({ indices: add(ids, 'SCALAR', 5125), material })) : lensFrom < n ? [{ indices: add(range(0, lensFrom), 'SCALAR', 5125), material: 0 }, { indices: add(range(lensFrom, n), 'SCALAR', 5125), material: 1 }] : [{ material: 0 }];
  const nodes = rigJson.nodes.map((x) => ({ name: x.name, ...(x.translation ? { translation: x.translation } : {}), ...(x.rotation ? { rotation: x.rotation } : {}), ...(x.children ? { children: x.children } : {}) }));
  const rootIdx = rigJson.scenes[0].nodes[0];
  nodes[rootIdx] = { ...nodes[rootIdx], name, mesh: 0, skin: 0 };
  const json = { asset: { version: '2.0', generator: 'lunden avatar-parts.mjs (#2291)' }, scene: 0, scenes: [{ nodes: [rootIdx] }], nodes,
    meshes: [{ name, primitives: prims.map((p) => ({ attributes, ...p, ...(targets.length ? { targets } : {}) })), ...(targets.length ? { extras: { targetNames: morphs.map((t) => t.name) }, weights: targets.map(() => 0) } : {}) }],
    materials: slots ? slots.map(name => ({ name })) : [{ name: 'M_LundenLook', pbrMetallicRoughness: { metallicFactor: 0, roughnessFactor: 0.8 } }, ...(lensFrom < n ? [{ name: 'M_LundenLookLens', pbrMetallicRoughness: { metallicFactor: 0, roughnessFactor: 0.1 } }] : [])],
    skins: [{ joints: skin.joints, inverseBindMatrices: inv, skeleton: skin.skeleton }], accessors, bufferViews: views, buffers: [{ byteLength: chunks.reduce((t, b) => t + b.length, 0) }] };
  let js = Buffer.from(JSON.stringify(json)); js = Buffer.concat([js, Buffer.alloc((4 - (js.length % 4)) % 4, 0x20)]);
  const bin = Buffer.concat(chunks), head = Buffer.alloc(12);
  head.writeUInt32LE(0x46546c67, 0); head.writeUInt32LE(2, 4); head.writeUInt32LE(12 + 8 + js.length + 8 + bin.length, 8);
  const jh = Buffer.alloc(8); jh.writeUInt32LE(js.length, 0); jh.writeUInt32LE(0x4e4f534a, 4);
  const bh = Buffer.alloc(8); bh.writeUInt32LE(bin.length, 0); bh.writeUInt32LE(0x004e4942, 4);
  return { buf: Buffer.concat([head, jh, js, bh, bin]), vertices: n, morphs: morphs.map((t) => t.name) };
}
