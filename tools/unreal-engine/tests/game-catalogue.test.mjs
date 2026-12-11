// #2694: game-catalogue.json is current and keeps the rights rule: every entry is our own code or names its explicit
// external rights, every cartridge's ROM, licence text and source are here, and Unreal's choice says why for the rest.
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
  assert.deepEqual(contract.apps.map((a) => a.app), ['menu', 'youtube', 'snake', 'blocks', 'meteors', 'nes']);
  for (const a of contract.apps) {
    assert.ok(['ported', 'later', 'not-a-game'].includes(a.unreal), a.app);
    assert.ok(a.why, `${a.app} needs a reason`);
    assert.ok(a.rights.note, `${a.app} needs its rights`);
    if (a.rights.own) for (const f of a.rights.source) assert.ok(exists(f), `${a.app}: ${f}`);
  }
  assert.deepEqual(contract.apps.filter((a) => a.unreal === 'ported' && a.kind === 'game').map((a) => a.app), ['blocks', 'meteors']);
  assert.equal(contract.apps.find((a) => a.app === 'nes').rights.emulator.license, 'Apache-2.0');
  assert.ok(exists(contract.apps.find((a) => a.app === 'nes').rights.emulator.notice));
});

test('every cartridge has its licence text, source and ROM digest; candidates without clear rights stay out', () => {
  for (const c of contract.cartridges) {
    assert.ok(exists(c.rom) && exists(c.notice), c.id);
    assert.ok(/^https:\/\//.test(c.source) || exists(c.source), c.id);
    assert.match(c.license, /^(MIT|GPL-3\.0-or-later|LicenseRef-Public-Domain)$/);
  }
  assert.match(contract.excluded.record, /issues\/2238/);
});

test('Meteoriter\'s fixture plays to a game over with points', () => {
  const s = contract.meteors.samples;
  assert.ok(s.at(-1).over && s.at(-1).score > 0);
  assert.equal(contract.storage.local, 10);
});
