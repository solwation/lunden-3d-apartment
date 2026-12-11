// #2687: tv-contract.json is current and says what the home TV port (build_lounge_tv.py, home_tv.hlsl) relies on.
//   node --test tools/unreal-engine/tests/tv-contract.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import fs from 'node:fs';

const contract = JSON.parse(fs.readFileSync(new URL('../tv-contract.json', import.meta.url), 'utf8'));

test('the contract is current', () => {
  execFileSync(process.execPath, [new URL('../tv-contract.mjs', import.meta.url).pathname, '--check'], { stdio: 'pipe' });
});

test('the seven programmes keep their web order, with 2-6 after the two #2354 ported first', () => {
  assert.deepEqual(contract.programmes.map((p) => p.name),
    ['färgvirvlar', 'rymdresa', 'undervattensvärld', 'superhjältar', 'enhörningssagan', 'neonracet', 'naturfilm']);
  const shader = fs.readFileSync(new URL('../python/home_tv.hlsl', import.meta.url), 'utf8');
  const order = [...shader.matchAll(/colour = tv\.(\w+)\(p/g)].map((m) => m[1]);
  assert.deepEqual(order, ['swirls', 'space', 'underwater', 'heroes', 'unicorn', 'neon', 'nature'],
    'the shader draws programme index n as the web\'s PROGRAMS[n]');
});

test('tune never repeats the programme and snows 0.35 s; the glow samples cover every programme', () => {
  for (const fx of contract.tune.fixtures) assert.notEqual(fx.channel, fx.from);
  assert.equal(contract.tune.snowSeconds, 0.35);
  assert.deepEqual(contract.tune.snowGlow, [0, 0, 0.25]);
  assert.deepEqual([...new Set(contract.glow.samples.map((s) => s.channel))], [0, 1, 2, 3, 4, 5, 6]);
});

test('the three home TVs: the living room and both bedrooms, each with its canvas and Ambilight', () => {
  assert.deepEqual(contract.tvs.map((t) => [t.id, t.px.join('x'), t.ambilight]),
    [['lounge', '384x216', true], ['bedroom1', '320x180', true], ['bedroom3', '256x144', true]]);
  assert.equal(contract.remote.reachCm, 900);
});
