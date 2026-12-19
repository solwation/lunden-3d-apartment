// #2685: basket-contract.json is current and its fixtures say what the PIE test relies on.
//   node --test tools/unreal-engine/tests/basket-contract.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import fs from 'node:fs';

const contract = JSON.parse(fs.readFileSync(new URL('../basket-contract.json', import.meta.url), 'utf8'));

test('the contract is current', () => {
  execFileSync(process.execPath, [new URL('../basket-contract.mjs', import.meta.url).pathname, '--check'], { stdio: 'pipe' });
});

test('the web scores the made shots, not the miss, and returns an out-of-bounds ball to the court', () => {
  const [two, miss, three] = contract.fixtures.shots;
  assert.deepEqual(two.scored, [{ points: 2, kind: 'two' }]);
  assert.deepEqual(three.scored, [{ points: 3, kind: 'three' }]);
  assert.deepEqual(miss.scored, []);
  assert.ok(two.aim.every((v, i) => Math.abs(v - contract.hoop.rimCentre[i]) < 1e-6), 'a look at the rim aims at its centre');
  const end = contract.fixtures.returns[0].path.at(-1);
  assert.deepEqual(end.c, contract.court.returnSpot);
  assert.equal(end.returning, false);
});

test('the hoop stands on the exported court and faces it', () => {
  assert.deepEqual(contract.hoop.axisY, [0, 0, 1]);
  assert.ok(contract.hoop.parts.length > 20 && contract.hoop.net.strands.length === 24);
  for (const c of contract.fixtures.collisions.filter((x) => x.name !== 'clear')) assert.ok(c.hit > 0, c.name);
});

test('#3008: a hit on the hoop keeps the ball\'s speed but for the bounce loss of the piece it hit', () => {
  const k = contract.constants, e = { 'rim front': k.rimBounce, 'rim side': k.rimBounce, board: k.boardBounce, pole: k.poleBounce };
  const speed2 = (v) => v.reduce((sum, n) => sum + n * n, 0);
  for (const c of contract.fixtures.collisions) { // only the normal part (c.hit) loses speed: v1² = v² − (1 − e²)·hit²
    const want = Math.sqrt(speed2(c.v) - (1 - (e[c.name] ?? 1) ** 2) * c.hit ** 2);
    assert.ok(Math.abs(Math.sqrt(speed2(c.v1)) - want) < 0.5, `${c.name}: ${Math.sqrt(speed2(c.v1))} cm/s, expected ${want}`);
  }
});

test('#3007: a free throw scores one; a dribble comes back up into the hand and counts', () => {
  const free = contract.fixtures.shots.find((s) => s.free);
  assert.deepEqual(free.scored, [{ points: 1, kind: 'freeThrow' }]);
  assert.ok(free.aim.every((v, i) => Math.abs(v - contract.hoop.rimCentre[i]) < 1e-6), 'a free throw aims at the rim');
  const [d] = contract.fixtures.dribbles;
  assert.ok(d.caughtAt > 0 && d.dribbles === 1, `caught at ${d.caughtAt}, ${d.dribbles} dribbles`);
  assert.equal(d.v[2], -contract.constants.dribble);
  assert.ok(contract.blocks.length > 0 && contract.blocks.every((b) => !/^Hus [ABC]$/.test(b.name)));
});
