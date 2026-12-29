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

// #2868: where the web's asphalt cracks lie (src/streetwear.js asphaltGLSL), one texel per STREET_WEAR.cracks.cell m cell, first
// texel at cell (-CELLS / 2, -CELLS / 2). The shader's sine hash of such large arguments depends on the graphics card's
// rounding, so its places are worked out here in double precision. r: 0 none, 1-127 open, 128-255 sealed, and in it the half
// length between length[0] / 2 and length[1] / 2; g, b: the place in the cell; a: the angle.
const CELLS = 64, crackMap = new Uint8Array(CELLS * CELLS * 4);
{
  const C = STREET_WEAR.cracks, hash = (x, y) => { const v = Math.sin(x * 41.37 + y * 289.13) * 43758.5453; return v - Math.floor(v); };
  for (let j = 0; j < CELLS; j++) for (let i = 0; i < CELLS; i++) {
    const x = i - CELLS / 2 + C.seed % 97, y = j - CELLS / 2 + C.seed % 97, at = (n) => hash(x + n, y + n), byte = (v) => Math.round(v * 255);
    crackMap[(j * CELLS + i) * 4 + 3] = 255; // (never 0: Unreal's importer fills colour in where a PNG is clear)
    if (at(0) < C.share) crackMap.set([(at(7.7) < C.sealed ? 128 : 1) + Math.round(at(9.1) * 126), byte(0.25 + 0.5 * at(3.3)), byte(0.25 + 0.5 * at(5.7)), Math.max(1, byte(at(1.9)))], (j * CELLS + i) * 4);
  }
}
const maps = { Colour: [width, height, color], Surface: [width, height, surface], Cracks: [CELLS, CELLS, crackMap] };
for (const [name, [w0, h0, pixels]] of Object.entries(maps)) {
  const file = path.join(out, name + '.png');
  if (check) {
    const [w, h, saved] = unpng(fs.readFileSync(file));
    assert.deepEqual([w, h], [w0, h0], name + ' dimensions');
    assert.ok(Buffer.from(saved).equals(Buffer.from(pixels)), name + ' pixels differ from the web source');
  } else {
    fs.writeFileSync(file, png(w0, h0, pixels));
  }
}
const { tile, broadStrength, broadScale } = ASPHALT_SURFACE;
const { tracks, cracks, edge, paint } = STREET_WEAR; // #2868, #2571: src/streetwear.js
const profile = { tile, broadStrength, broadScale, patchTone: STREET_WEAR.patch.tone, patchRoughness: STREET_WEAR.patch.roughness,
  wear: { tracks, cracks, edge, paint }, crackCells: CELLS };
const file = path.join(out, 'profile.json');
if (check) assert.deepEqual(JSON.parse(fs.readFileSync(file)), profile);
else fs.writeFileSync(file, JSON.stringify(profile, null, 2) + '\n');
console.log(`ASPHALT_TEXTURES_OK ${width} × ${height} every ${tile} m`);
