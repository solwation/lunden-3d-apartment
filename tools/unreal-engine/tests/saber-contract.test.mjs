// #3064: saber-contract.json is current and says what BP_LundenSaber (python/build_saber.py) relies on.
//   node --test tools/unreal-engine/tests/saber-contract.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import fs from 'node:fs';
import { fileURLToPath } from 'node:url';

const C = JSON.parse(fs.readFileSync(new URL('../saber-contract.json', import.meta.url), 'utf8'));

test('the contract is current', () => {
  execFileSync(process.execPath, [fileURLToPath(new URL('../saber-contract.mjs', import.meta.url)), '--check'], { stdio: 'pipe' });
});

test('the model: the hilt along its own Z (0 … 30 cm), the blade above its base', () => {
  const z = Object.values(C.model.hilt).flat().flatMap((t) => [t[0][2], t[1][2], t[2][2]]);
  assert.ok(Math.min(...z) > -0.01 && Math.abs(Math.max(...z) - C.saber.hilt) < 0.01, `hilt ${Math.min(...z)}..${Math.max(...z)}`);
  const bz = C.model.core.flatMap((t) => [t[0][2], t[1][2], t[2][2]]);
  assert.ok(Math.min(...bz) > -0.01 && Math.abs(Math.max(...bz) - C.saber.blade) < 0.01);
  assert.deepEqual(Object.keys(C.model.looks).sort(), ['grip', 'metal', 'red']);
});

test('on its hooks, held and swung as the web', () => {
  assert.equal(C.hooks.length, 4);
  assert.deepEqual(C.home.axes.z, [0, 1, 0], 'the hilt lies along +Y (the web\'s south) across the hooks');
  assert.equal(C.carry.id, 'furn_saber'); assert.equal(C.carry.pocketable, true); assert.equal(C.carry.icon, '⚔️');
  assert.ok(C.carry.hand && C.carry.hand.mode === 'grip');
  assert.equal(C.swing.length, 21);
  assert.deepEqual(C.swing[0], C.carry.held.axes, 'k = 0 is the held pose');
  assert.equal(C.saber.cooldown, 0.3); assert.equal(C.saber.colors.length, 3);
});
