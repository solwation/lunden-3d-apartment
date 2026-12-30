// #2581/#2582/#2936: Långlampan's shade carries its glow picture, and the microwave's display is dark glass (Unreal draws the digits).
//   node tools/unreal-engine/tests/glow-export.test.mjs <DIR>/l1007.glb   (DIR: an export-world.mjs output with zone l1007)
import assert from 'node:assert/strict';
import fs from 'node:fs';

const bytes = fs.readFileSync(process.argv[2]);
const gltf = JSON.parse(bytes.subarray(20, 20 + bytes.readUInt32LE(12)));
const materialsOf = (test) => gltf.nodes.filter((n) => n.mesh != null && test(n))
  .flatMap((n) => gltf.meshes[n.mesh].primitives.map((p) => gltf.materials[p.material]));
const picture = (ref) => gltf.textures[ref.index].source;

const shades = materialsOf((n) => /^furn_tubelamp_/.test(n.name)).filter((m) => m.pbrMetallicRoughness.baseColorTexture && m.emissiveFactor);
assert.ok(shades.length, 'no lit textured tube lamp shade in the export');
for (const m of shades) {
  assert.ok(m.emissiveTexture, `${m.name}: the glow picture is lost, the shade would glow evenly`);
  assert.notEqual(picture(m.emissiveTexture), picture(m.pbrMetallicRoughness.baseColorTexture), `${m.name}: the glow must be its own picture`);
}
const display = materialsOf((n) => n.name === 'mesh_l0_x495_z100_y173');
assert.equal(display.length, 1, 'the microwave display plane');
assert.ok(!display[0].emissiveFactor?.some((v) => v > 0), `${display[0].name}: the display plane must not glow`);
assert.ok(display[0].pbrMetallicRoughness.baseColorFactor.slice(0, 3).every((v) => v < 0.01), `${display[0].name}: the display plane must be dark`);
console.log(`ok: ${shades.length} shade(s) with a glow picture, dark microwave display (${display[0].name})`);
