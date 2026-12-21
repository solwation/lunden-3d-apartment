// #2905: a web material that is `transparent` but fully opaque must not leave the export as glTF BLEND: Unreal then draws a
// solid surface with a translucent material, which renders dark (the fried egg's white). Only plain colours are
// checked: an image or vertex colours can carry their own alpha.
// node tools/unreal-engine/tests/opaque-blend-export.mjs EXPORT_DIR
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
const dir = process.argv[2];
assert.ok(dir, 'give the export directory');
const bad = new Set(), zones = fs.readdirSync(dir).filter((f) => f.endsWith('.glb'));
assert.ok(zones.length, `no GLB in ${dir}`);
for (const f of zones) {
  const fd = fs.openSync(path.join(dir, f)), head = Buffer.alloc(20);
  fs.readSync(fd, head, 0, 20, 0);
  const json = Buffer.alloc(head.readUInt32LE(12));
  fs.readSync(fd, json, 0, json.length, 20);
  fs.closeSync(fd);
  const g = JSON.parse(json.toString('utf8'));
  for (const mesh of g.meshes ?? []) for (const p of mesh.primitives) {
    const m = g.materials?.[p.material], pbr = m?.pbrMetallicRoughness ?? {};
    if (m?.alphaMode === 'BLEND' && !pbr.baseColorTexture && !('COLOR_0' in p.attributes) && (pbr.baseColorFactor?.[3] ?? 1) >= 1) bad.add(`${f}: ${m.name}`);
  }
}
console.log([...bad].join('\n'));
assert.equal(bad.size, 0, `${bad.size} opaque materials are exported as BLEND`);
console.log(`OPAQUE_BLEND_EXPORT_OK ${zones.length} zones`);
