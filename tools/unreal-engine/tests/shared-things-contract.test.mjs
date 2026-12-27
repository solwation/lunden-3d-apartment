// #3343: shared-things-contract.json is current: the web's #1975 weapon groups and the rifle's world.things index.
//   node --test tools/unreal-engine/tests/shared-things-contract.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import fs from 'node:fs';
import { fileURLToPath } from 'node:url';

const C = JSON.parse(fs.readFileSync(new URL('../shared-things-contract.json', import.meta.url), 'utf8'));

test('the contract is current', () => {
  execFileSync(process.execPath, [fileURLToPath(new URL('../shared-things-contract.mjs', import.meta.url)), '--check'], { stdio: 'pipe' });
});

test('the rifle is one of world.things and the weapon groups are the room\'s', () => {
  assert.equal(C.rifle.id, 'furn_rifle');
  assert.equal(C.rifle.room, `t${C.rifle.thing}`);
  assert.ok(C.rifle.thing >= 0 && C.rifle.thing < C.things && C.things <= 160);
  assert.deepEqual(Object.values(C.groups), ['s', 'b', 'w', 'f', 'a', 'h', 'k', 'c']);
});

test('#3352: the secretary\'s trinkets and its owl and cactus are world.things, its finds stay local', () => {
  const ids = Object.keys(C.secretary);
  assert.equal(ids.filter((id) => /^furn_secretary_trinket_\d_\d$/.test(id)).length, 11);
  assert.ok(ids.includes('furn_secretary_owl') && ids.includes('furn_secretary_cactus'));
  assert.ok(!ids.some((id) => id.startsWith('furn_secretary_find_')));
  const rooms = Object.values(C.secretary);
  assert.equal(new Set(rooms).size, rooms.length);
  for (const r of rooms) assert.ok(/^t\d+$/.test(r) && +r.slice(1) < C.things && r !== C.rifle.room);
});
