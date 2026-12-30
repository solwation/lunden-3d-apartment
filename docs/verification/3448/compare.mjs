// #3448. Compare the tree across two real L1007 exports, even when the mesh split changes.
import fs from 'node:fs';
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';

function tree(dir, woven) {
  const b = fs.readFileSync(dir + '/l1007.glb');
  const end = 20 + b.readUInt32LE(12);
  const g = JSON.parse(b.subarray(20, end).toString());
  const id = 'furn_xmastree_l0_x82_z846';
  const base = g.nodes.find(n => n.extras?.id === id);
  const points = [], roughness = [];
  let triangles = 0;
  for (const n of g.nodes) {
    if (n.extras?.parent !== id || n.mesh === undefined) continue;
    for (const p of g.meshes[n.mesh].primitives) {
      const a = g.accessors[p.attributes.POSITION], v = g.bufferViews[a.bufferView];
      const start = end + 8 + (v.byteOffset || 0) + (a.byteOffset || 0);
      assert.equal(a.componentType, 5126);
      assert.equal(a.type, 'VEC3');
      for (let i = 0; i < a.count; i++) {
        const pos = start + i * (v.byteStride || 12);
        points.push(b.subarray(pos, pos + 12).toString('hex'));
      }
      triangles += g.accessors[p.indices ?? p.attributes.POSITION].count / 3;
      const mat = g.materials[p.material];
      if (mat.name.startsWith('phys_')) roughness.push(mat.pbrMetallicRoughness.roughnessFactor);
    }
  }
  assert.deepEqual(roughness.sort(), woven ? [0.6198, 0.8997] : [0.62]);
  assert.equal(triangles, 56947);
  return { position: base.translation, rotation: base.rotation, season: base.extras.seasonal,
    triangles, points: points.length, sha256: createHash('sha256').update(points.sort().join()).digest('hex') };
}

const [before, after] = process.argv.slice(2);
const prev = tree(before, false), next = tree(after, true);
assert.deepEqual(next, prev);
const read = dir => JSON.parse(fs.readFileSync(dir + '/measurements.json', 'utf8'));
const a = read(before), b = read(after);
assert.deepEqual(a.furnishing.items, b.furnishing.items);
delete a.interaction.basketWalk.ms;
delete b.interaction.basketWalk.ms;
assert.deepEqual(a.interaction, b.interaction);
console.log(next, a.furnishing.items.length, 'items');
