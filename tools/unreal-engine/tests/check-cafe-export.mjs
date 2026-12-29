// #3412. Compare two --zones l1007-entre exports. Resolve the glTF indices before comparing:
// the three new meshes move later buffers, primitives and material indices.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';

const [before, after] = process.argv.slice(2);
assert(before && after, 'Usage: node check-cafe-export.mjs BEFORE_DIR AFTER_DIR');

function entrance(dir) {
  const bytes = readFileSync(join(dir, 'l1007-entre.glb'));
  const end = 20 + bytes.readUInt32LE(12);
  const gltf = JSON.parse(bytes.toString('utf8', 20, end));
  function accessor(i) {
    const { bufferView, ...format } = gltf.accessors[i];
    const v = gltf.bufferViews[bufferView];
    const offset = end + 8 + (v.byteOffset ?? 0);
    return { format, stride: v.byteStride, bytes: bytes.subarray(offset, offset + v.byteLength) };
  }
  const meshes = new Map();
  for (const { mesh, ...node } of gltf.nodes) {
    if (mesh === undefined) continue;
    assert(!meshes.has(node.name), node.name);
    const primitives = gltf.meshes[mesh].primitives.map(({ attributes, indices, material, ...rest }) => ({
      ...rest, material: gltf.materials[material], indices: indices === undefined ? null : accessor(indices),
      attributes: Object.fromEntries(Object.entries(attributes).map(([k, i]) => [k, accessor(i)])),
    }));
    meshes.set(node.name, { node, primitives });
  }
  return { meshes, nodes: gltf.nodes };
}

const old = entrance(before);
const current = entrance(after);
for (const [name, data] of old.meshes) assert.deepEqual(current.meshes.get(name), data, name);
const added = [...current.meshes.keys()].filter(name => !old.meshes.has(name));
const data = JSON.parse(readFileSync(join(after, 'measurements.json')));
const manifest = JSON.parse(readFileSync(new URL('../furniture-visibility.json', import.meta.url)));
const chairs = [];
for (const [kind, x, y, w, d] of [['table', 385, -33, 30, 30], ['chair', 328, -27, 21, 24], ['chair', 442, -27, 21, 24]]) {
  const id = `furn_aborg${kind}_l0_x${x}_zm${-y}`;
  if (kind === 'chair') chairs.push(id);
  const rows = data.furnishing.items.filter(row => row.id === id);
  assert.equal(rows.length, 1, id);
  assert.equal(rows[0].zone, 'l1007-entre');
  assert.deepEqual(rows[0].unreal.location, [x, y, 0]);
  assert.deepEqual(rows[0].footprint, [{ x: [-w, w], y: [-d, d] }]);
  assert.deepEqual(current.nodes.filter(n => n.name === id).map(n => n.translation), [[x / 100, 0, y / 100]]);
  assert(added.includes(id + '__1'));
  assert.equal(manifest.roots.filter(name => name === id).length, 1);
  assert.deepEqual(manifest.boxes.filter(box => box.root === id), [
    { root: id, center: [0, 0, 100], half: [w, d, 100], yaw: 0 },
  ]);
}
assert.equal(added.length, 3);
assert.deepEqual(data.spawn.rest.spots.slice(-2).map(s => s.item), chairs);
assert.deepEqual(data.spawn.rest.spots.slice(-2).map(s => s.aim.unreal), [[328, -29, 45], [442, -29, 45]]);
assert.equal(manifest.topMask[1], true);
console.log(JSON.stringify({ unchanged: [...old.meshes.keys()], added, chairs }, null, 2));
