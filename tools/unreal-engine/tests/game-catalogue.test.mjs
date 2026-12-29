//   node --test tools/unreal-engine/tests/game-catalogue.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import fs from 'node:fs';

const contract = JSON.parse(fs.readFileSync(new URL('../game-catalogue.json', import.meta.url), 'utf8'));
const exists = (path) => fs.existsSync(new URL(`../../../${path}`, import.meta.url));

test('the contract is current', () => {
  execFileSync(process.execPath, [new URL('../game-catalogue.mjs', import.meta.url).pathname, '--check'], { stdio: 'pipe' });
});

test('the computer\'s apps in the panel\'s order, each with rights and an Unreal decision that says why', () => {
  assert.deepEqual(contract.apps.map((a) => a.app), ['menu', 'youtube', 'blocks']);
  for (const a of contract.apps) {
    assert.ok(['ported', 'not-a-game'].includes(a.unreal), a.app);
    assert.ok(a.why, `${a.app} needs a reason`);
    assert.ok(a.rights.note, `${a.app} needs its rights`);
    if (a.rights.own) for (const f of a.rights.source) assert.ok(exists(f), `${a.app}: ${f}`);
  }
  assert.deepEqual(contract.apps.filter((a) => a.unreal === 'ported' && a.kind === 'game').map((a) => a.app), ['blocks']);
  assert.equal(contract.apps.find((a) => a.app === 'blocks').board, 'klossar');
  assert.equal(contract.storage.local, 10);
});
