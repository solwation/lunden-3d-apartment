// #2356: balloon-contract.json is current and says what BP_LundenBalloon (python/build_balloon.py) relies on.
//   node --test tools/unreal-engine/tests/balloon-contract.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import fs from 'node:fs';
import { fileURLToPath } from 'node:url';

const C = JSON.parse(fs.readFileSync(new URL('../balloon-contract.json', import.meta.url), 'utf8'));

test('the contract is current', () => {
  execFileSync(process.execPath, [fileURLToPath(new URL('../balloon-contract.mjs', import.meta.url)), '--check'], { stdio: 'pipe' });
});

test('the mesh: the basket floor at its origin, the envelope above it, every corner coloured', () => {
  const z = C.triangles.flatMap((t) => [t[0][2], t[1][2], t[2][2]]);
  assert.ok(Math.min(...z) >= -0.01 && Math.max(...z) > C.balloon.envLow + C.balloon.envR, `height ${Math.min(...z)}..${Math.max(...z)}`);
  assert.ok(C.triangles.every((t) => t.length === 9 && t.slice(6).every((c) => c.length === 3 && c.every((v) => v >= 0 && v <= 1))));
});

test('the schedule: hidden between windows, full in the middle, on the circle at the floor height', () => {
  const at = (t) => C.samples.find((s) => s.t === t);
  assert.equal(at(0).scale, 0);
  assert.equal(at(600).scale, 1);
  assert.equal(at(C.balloon.window + 100).scale, 0);
  for (const s of C.samples) {
    const r = Math.hypot(s.at[0] - C.balloon.center[0], s.at[1] - C.balloon.center[1]);
    assert.ok(Math.abs(r - C.balloon.radius) < 0.01 && s.at[2] === C.balloon.floor);
  }
});

test('the rides: carried mid window, let go early in the fade out', () => {
  assert.ok(C.rides.mid.rows.every((r) => r.aboard && Math.abs(r.feet[0] - r.basket[0] - 30) < 0.01));
  assert.ok(C.rides.end.rows[0].aboard && !C.rides.end.rows.at(-1).aboard && !C.rides.end.rows.at(-1).active);
});
