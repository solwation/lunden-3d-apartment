// Bake the game's own periodic aggregate maps. Run with Node and Three r170, with --check to verify.
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { ROOT } from './sources.mjs';
import { png, unpng } from './rgba-png.mjs';
import { asphaltData } from '../../src/asphaltsurface.js';
import { ASPHALT_SURFACE, STREET_WEAR } from '../../src/config.js';

const out = path.join(ROOT, 'tools/unreal-engine/asphalt-textures');
const check = process.argv.includes('--check');
const { width, height, color, surface } = asphaltData();
if (!check) fs.mkdirSync(out, { recursive: true });

for (const [name, pixels] of Object.entries({ Colour: color, Surface: surface })) {
  const file = path.join(out, name + '.png');
  if (check) {
    const [w, h, saved] = unpng(fs.readFileSync(file));
    assert.deepEqual([w, h], [width, height], name + ' dimensions');
    assert.ok(Buffer.from(saved).equals(Buffer.from(pixels)), name + ' pixels differ from asphaltData()');
  } else {
    fs.writeFileSync(file, png(width, height, pixels));
  }
}
const { tile, broadStrength, broadScale } = ASPHALT_SURFACE;
const profile = { tile, broadStrength, broadScale, patchTone: STREET_WEAR.patch.tone, patchRoughness: STREET_WEAR.patch.roughness };
const file = path.join(out, 'profile.json');
if (check) assert.deepEqual(JSON.parse(fs.readFileSync(file)), profile);
else fs.writeFileSync(file, JSON.stringify(profile, null, 2) + '\n');
console.log(`ASPHALT_TEXTURES_OK ${width} × ${height} every ${tile} m`);
