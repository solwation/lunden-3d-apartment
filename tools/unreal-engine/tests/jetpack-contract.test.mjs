// #3041: jetpack-contract.json is current and says what BP_LundenJetpack (python/build_jetpack.py) relies on.
//   node --test tools/unreal-engine/tests/jetpack-contract.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import fs from 'node:fs';
import { fileURLToPath } from 'node:url';

const C = JSON.parse(fs.readFileSync(new URL('../jetpack-contract.json', import.meta.url), 'utf8'));

test('the contract is current', () => {
  execFileSync(process.execPath, [fileURLToPath(new URL('../jetpack-contract.mjs', import.meta.url)), '--check'], { stdio: 'pipe' });
});

test('the model: six paint colours, the flames, all in the pack\'s own frame (nozzle tips at the bottom)', () => {
  assert.equal(Object.keys(C.pack).length, 6);
  const z = Object.values(C.pack).flat().flatMap((t) => [t[0][2], t[1][2], t[2][2]]);
  assert.ok(Math.min(...z) > -0.01 && Math.max(...z) < 69, `pack height ${Math.min(...z)}..${Math.max(...z)}`);
  assert.ok(C.flames.length > 0 && C.flames.every((t) => t[0][2] <= 0.01));
});

test('the flights: the climb rises, the cruise moves forward, the hop lands softly', () => {
  const by = Object.fromEntries(C.flights.map((f) => [f.name, f]));
  assert.ok(by.climb.top > 15 && by.climb.samples.at(-1).along === 0);
  assert.ok(by.cruise.samples.at(-1).along > 10);
  assert.ok(by.hop.landed && by.hop.landed.drop < 3, 'the hop must not hurt (FALL.hurt 3 m)');
  for (const f of C.flights) assert.equal(f.dt, 0.05);
});
