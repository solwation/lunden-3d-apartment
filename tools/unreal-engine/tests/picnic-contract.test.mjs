// #2700: picnic-contract.json is current and says what the roof picnic port (build_picnic.py, SharedPicnic.cs) relies on.
//   node --test tools/unreal-engine/tests/picnic-contract.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import fs from 'node:fs';
import { ROOF_PICNIC as C } from '../../../src/config.js';
import { picnicHome, newPicnic } from '../../../src/picnicwire.js';
import { unrealToWeb } from '../coordinates.mjs';

const contract = JSON.parse(fs.readFileSync(new URL('../picnic-contract.json', import.meta.url), 'utf8'));

test('the contract is current', () => {
  execFileSync(process.execPath, [new URL('../picnic-contract.mjs', import.meta.url).pathname, '--check'], { stdio: 'pipe' });
});

test('the homes are the room\'s own (picnicHome), the stock is newPicnic\'s, and the launcher\'s caps match', () => {
  contract.homes.forEach((h, i) => unrealToWeb(h.location).forEach((v, k) => assert(Math.abs(v - picnicHome(i)[k]) < .006, `${i}`)));
  const fresh = newPicnic();
  assert.deepEqual(fresh.food, [contract.rules.portions, contract.rules.portions]);
  assert.equal(fresh.objects[0].ml, contract.rules.glassMl);
  assert.equal(fresh.objects[2].ml, contract.rules.bottleMl);
  const launcher = fs.readFileSync(new URL('../../../unreal/Launcher/SharedPicnic.cs', import.meta.url), 'utf8');
  assert.match(launcher, new RegExp(`MaxMl = \\[${contract.rules.glassFullMl}, ${contract.rules.glassFullMl}, ${contract.rules.bottleMl}\\]`));
  assert.match(launcher, new RegExp(`Portions = ${C.portions};`));
});

test('six portions of each food on the board, the blanket on the roof', () => {
  assert.equal(contract.food[0].length, 6);
  assert.equal(contract.food[1].length, 6);
  const blanket = contract.boxes.find((b) => b.role === 'blanket');
  assert(Math.abs(blanket.centre[2] - (C.shared.roofY + C.lift / 2) * 100) < .01);
});
