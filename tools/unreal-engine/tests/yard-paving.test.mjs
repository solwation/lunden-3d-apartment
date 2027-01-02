// #3096: the two bike-yard surfaces use the same canvas and geometry UV scale but different tints.
// Run with node tools/unreal-engine/tests/yard-paving.test.mjs [export directory].
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { PATIO } from '../../../src/config.js';
import { glbJson } from '../json-schema.mjs';

const here = path.dirname(fileURLToPath(import.meta.url));
const dir = process.argv[2] ?? path.join(here, '../../../unreal/Lunden/Import');
const glb = glbJson(fs.readFileSync(path.join(dir, 'omgivning.glb')));
const table = JSON.parse(fs.readFileSync(path.join(here, '../material-map.json'), 'utf8'));
const paving = PATIO.paving;
const joint = paving.jointColor.slice(1).match(/../g).map(hex => parseInt(hex, 16));

function tinted(channels, factors) {
  return '#' + channels.map((byte, i) => {
    const s = byte / 255;
    const linear = (s <= 0.04045 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4) * factors[i];
    const out = linear <= 0.0031308 ? 12.92 * linear : 1.055 * linear ** (1 / 2.4) - 0.055;
    return Math.round(out * 255).toString(16).padStart(2, '0');
  }).join('');
}
for (const [id, material] of [
  ['mesh_l0_xm5617_z305_y1', 'MI_LundenStreetPaving'],
  ['mesh_l0_xm5605_z485_y2', 'MI_LundenBikePlacePaving'],
]) {
  const mesh = glb.meshes[glb.nodes.find(node => node.name === id).mesh];
  assert.equal(mesh.primitives.length, 1, id);
  const primitive = mesh.primitives[0];
  const source = glb.materials[primitive.material];
  const rule = table.rules.find(r => new RegExp(r.match).test(source.name) && (!r.mesh || new RegExp(r.mesh).test(id)));
  assert.equal(rule?.material.split('.').at(-1), material, id);
  const { parent, params } = table.materials[rule.material.split('.')[0]];
  assert.equal(parent, '/Game/Lunden/Materials/M_LundenTiled');
  const pos = glb.accessors[primitive.attributes.POSITION], uv = glb.accessors[primitive.attributes.TEXCOORD_0];
  for (const [uvAxis, posAxis] of [[0, 0], [1, 2]]) {
    const metresPerUV = (pos.max[posAxis] - pos.min[posAxis]) / (uv.max[uvAxis] - uv.min[uvAxis]);
    assert.ok(Math.abs(metresPerUV - 2.4) < 1e-5, id);
    assert.equal(params.Size[uvAxis], paving.slab, id); // six cells per canvas repeating every six slabs in raw UVs
  }
  assert.equal(params.Bond, 0.5);
  const texel = Math.max(1, Math.round(paving.joint * 160)) / 160;
  assert.deepEqual([params.Joint, params.TexelBlur], [1.152 * texel, 2 * texel]); // one joint texel drawn across two (shader-floor.mjs)
  assert.equal(params.Color, tinted(paving.color.map(v => v * .98), source.pbrMetallicRoughness.baseColorFactor)); // the slabs' mean, .93-1.03
  assert.equal(params.JointColor, tinted(joint, source.pbrMetallicRoughness.baseColorFactor));
  assert.equal(params.Roughness, source.pbrMetallicRoughness.roughnessFactor);
}
console.log('YARD_PAVING_OK two factor-tinted surfaces, 0.96 m slabs');
