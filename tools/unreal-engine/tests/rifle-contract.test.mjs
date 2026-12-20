// #3069: rifle-contract.json is current and says what BP_LundenRifle (python/build_rifle.py) relies on.
//   node --test tools/unreal-engine/tests/rifle-contract.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import fs from 'node:fs';
import { fileURLToPath } from 'node:url';

const C = JSON.parse(fs.readFileSync(new URL('../rifle-contract.json', import.meta.url), 'utf8'));
const span = (tris, k) => { const v = tris.flatMap((t) => [t[0][k], t[1][k], t[2][k]]); return [Math.min(...v), Math.max(...v)]; };

test('the contract is current', () => {
  execFileSync(process.execPath, [fileURLToPath(new URL('../rifle-contract.mjs', import.meta.url)), '--check'], { stdio: 'pipe' });
});

test('the rifle along its own Y (the web\'s z: the muzzle brake at -55 cm), the magazine below the receiver', () => {
  const [y0, y1] = span(C.model.parts.steel, 1);
  assert.ok(Math.abs(y0 + 55) < 0.5 && Math.abs(y1 - 12) < 1, `steel ${y0}..${y1}`);
  assert.deepEqual(C.model.muzzle.location, [0, -60, 0.4]);
  assert.deepEqual(C.model.magHome, [0, -4, -2.6]);
  assert.equal(C.model.meshes, 20);
  assert.deepEqual(Object.keys(C.model.looks).sort(), ['mag', 'steel', 'wood']);
});

test('at home on its side in the NORDLI chest\'s wide bottom drawer', () => {
  assert.deepEqual(C.drawer.location, [470.1, 501, 332.4]);
  assert.deepEqual(C.home.location, [449.1, 512, 337]);
  assert.equal(C.drawer.out, 30);
  assert.equal(C.carry.id, 'furn_rifle'); assert.equal(C.carry.pocketable, true); assert.equal(C.carry.icon, '🔫');
  assert.ok(C.carry.hand && C.carry.hand.mode === 'grip');
  assert.equal(C.texts.name, 'AK-47:an'); assert.equal(C.texts.use, 'Skjut');
});

test('RIFLE in Unreal units', () => {
  const R = C.rifle;
  assert.equal(R.mag, 30); assert.equal(R.rpm, 600); assert.equal(R.range, 6000); assert.equal(R.reloadSeconds, 1.6);
  assert.equal(R.maxDrops, 6); assert.equal(C.holes.size, 3); assert.equal(C.holes.life, 90);
});
