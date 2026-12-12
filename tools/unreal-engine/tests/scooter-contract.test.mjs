// #2703: scooter-contract.json is current and its fixtures are the web's own speed rule.
//   node --test tools/unreal-engine/tests/scooter-contract.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import fs from 'node:fs';
import { SCOOTER, BICYCLE } from '../../../src/config.js';
import { scooterSpeed } from '../../../src/scootermotion.js';

const contract = JSON.parse(fs.readFileSync(new URL('../scooter-contract.json', import.meta.url), 'utf8'));

test('the contract is current', () => {
  execFileSync(process.execPath, [new URL('../scooter-contract.mjs', import.meta.url).pathname, '--check'], { stdio: 'pipe' });
});

test('the fixtures follow scooterSpeed (untuned) and stop at the 20 km/h cap', () => {
  let v = 0;
  for (let i = 0; i < 60; i++) v = scooterSpeed(v, 1, 0, false, 1 / 60, false);
  assert.ok(Math.abs(v * 100 - contract.fixtures.pedalling[1][1]) < .1);
  assert.ok(contract.fixtures.topCm <= SCOOTER.untuned.motion.maxSpeed * 100 + 1e-6);
  assert.equal(contract.profile.kmh, 20);
  // the scooter rides the bicycle's hull and wheel base (bicycle-contract.json)
  assert.ok(Math.abs(BICYCLE.wheelFront - BICYCLE.wheelRear - .92) < 1e-9);
});
