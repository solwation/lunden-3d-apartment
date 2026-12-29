// #3413: lounge-beer-contract.json is current and says what BP_LundenLoungeBeer (python/build_lounge_beer.py) relies on.
//   node --test tools/unreal-engine/tests/lounge-beer-contract.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import fs from 'node:fs';
import { fileURLToPath } from 'node:url';

const C = JSON.parse(fs.readFileSync(new URL('../lounge-beer-contract.json', import.meta.url), 'utf8'));

test('the contract is current', () => {
  execFileSync(process.execPath, [...process.execArgv.filter((a) => !a.startsWith('--test')), fileURLToPath(new URL('../lounge-beer-contract.mjs', import.meta.url)), '--check'], { stdio: 'pipe' });
});

test('seven seats, each with its beer on the lounge table top', () => {
  assert.equal(C.seats.length, 7);
  for (const { home } of C.seats) {
    assert.ok(Math.abs(home.location[0] - C.table[0]) < 30 && Math.abs(home.location[1] - C.table[1]) < 22.5, `${home.location}`);
    assert.equal(home.location[2], 40);
  }
});

test('the tankard stands on its bottom, the levels fall and an empty one shows no beer', () => {
  const z = C.parts.glass.flatMap((t) => t.slice(0, 3).map((p) => p[2]));
  assert.ok(Math.min(...z) >= -0.01 && Math.abs(Math.max(...z) - C.beer.height) < 0.5, `${Math.min(...z)}..${Math.max(...z)}`);
  assert.ok(C.levels.every((l, i) => i === 0 || l.foamZ < C.levels[i - 1].foamZ));
  assert.deepEqual(C.levels.map((l) => l.visible), [true, true, true, true, true, false]);
});
