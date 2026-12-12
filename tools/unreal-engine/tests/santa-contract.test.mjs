// #2710: santa-contract.json is current and says what BP_LundenSanta (python/build_santa.py) relies on.
//   node --test tools/unreal-engine/tests/santa-contract.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import fs from 'node:fs';

const C = JSON.parse(fs.readFileSync(new URL('../santa-contract.json', import.meta.url), 'utf8'));
const V = Object.fromEntries(C.visits.map((v) => [v.label, v.state]));

test('the contract is current', () => {
  execFileSync(process.execPath, [new URL('../santa-contract.mjs', import.meta.url).pathname, '--check'], { stdio: 'pipe' });
});

test('the visits: away before 15, sitting until 16, asleep until 21, away on other days', () => {
  assert.deepEqual([V.before, V.arrives, V.sitting, V.sleeps, V.sleeping, V.leaves], ['away', 'sitting', 'sitting', 'sleeping', 'sleeping', 'away']);
  assert.equal(V.christmasDay, 'away');
  assert.equal(V.dayBefore, 'away');
});

test('the timeline over 24 December has one arrival, one nap and one departure', () => {
  const runs = C.timeline.map((t) => t.state).filter((s, i, a) => i === 0 || s !== a[i - 1]);
  assert.deepEqual(runs, ['away', 'sitting', 'sleeping', 'away']);
  assert.equal(C.timeline.find((t) => t.state === 'sitting').hour, C.schedule.arrives);
  assert.equal(C.timeline.find((t) => t.state === 'sleeping').hour, C.schedule.sleeps);
  assert.equal(C.timeline.findLast((t) => t.state === 'sleeping').hour, C.schedule.leaves - 0.25);
});

test('the greeting, the gifts and the programme', () => {
  assert.ok(C.greeting.laughAtLeft < C.greeting.seconds);
  assert.deepEqual(C.greeting.words, ['HO HO HO', 'God jul']);
  assert.ok(C.gifts.pool.length >= 1);
  assert.match(C.gifts.words.got, /\{name\}/);
  for (const { position } of C.tv.clock) assert.ok(position >= 0 && position < C.tv.duration);
  assert.ok(C.tv.title.startsWith('Kalle Anka'));
});
