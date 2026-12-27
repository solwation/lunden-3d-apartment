// #3341: a contract is only out of date when a value or a transcribed web source differs. Run with
//   node --test tools/unreal-engine/tests/contract-sources.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import fs from 'node:fs';
import { settleSources } from '../contract-sources.mjs';

const G = 'tools/unreal-engine/x-contract.mjs';
const old = { sources: { 'src/config.js': 'a', 'src/x.js': 'b', [G]: 'c' }, value: [1, 2] };
const settle = (contract) => settleSources(contract, JSON.stringify(old), G);

test('config, audio parameters and the generator alone keep the stored contract', () => {
  assert.deepEqual(settle({ sources: { 'src/config.js': 'A', 'src/x.js': 'b', [G]: 'C' }, value: [1, 2] }), old);
});

test('a changed value or web source is still new, with every current hash', () => {
  for (const fresh of [
    { sources: { 'src/config.js': 'A', 'src/x.js': 'b', [G]: 'c' }, value: [1, 3] },
    { sources: { 'src/config.js': 'A', 'src/x.js': 'B', [G]: 'c' }, value: [1, 2] },
    { sources: { 'src/config.js': 'A', 'src/x.js': 'b', 'src/new.js': 'n', [G]: 'c' }, value: [1, 2] },
  ]) assert.equal(settle(fresh), fresh);
  const fresh = { sources: { 'src/config.js': 'A' }, value: 1 };
  assert.equal(settleSources(fresh, '', G), fresh);
});

const dir = new URL('../', import.meta.url);
for (const name of fs.readdirSync(dir).filter((f) => f.endsWith('.mjs') && fs.readFileSync(new URL(f, dir), 'utf8').includes('settleSources(') && f !== 'contract-sources.mjs').concat('avatar-contract.mjs')) {
  test(`${name} --check passes on the committed contract`, () => {
    const run = spawnSync(process.execPath, [new URL(name, dir).pathname, '--check'], { encoding: 'utf8' });
    assert.equal(run.status, 0, run.stderr);
  });
}
