import { test } from 'node:test';
import assert from 'node:assert/strict';
import worker from './worker.js';
import { accountKey } from '../src/accountkey.js';
import { record, buildLists } from './boards.js';
import { accountRows, accountMedals, cleanPlace, mergeScores } from './accounts.js';
import { MEDALS, thresholdOf } from '../src/medalcatalog.js';

// One account per name (#3477).
function env() {
  const map = new Map(), kv = new Map();
  return { map, kv,
    boardStorage: { async get(k) { return structuredClone(map.get(k)); }, async put(k, v) { map.set(k, structuredClone(v)); }, async delete(k) { map.delete(k); },
      async list(o = {}) { return new Map([...map].filter(([k]) => k.startsWith(o.prefix ?? ''))); } },
    LUNDEN: { async get(k, type) { const v = kv.get(k); return v === undefined ? null : type === 'json' ? JSON.parse(v) : v; }, async put(k, v) { kv.set(k, v); } } };
}
let n = 0;
const call = (e, path, body) => worker.fetch(new Request('https://w.test' + path, { method: body ? 'POST' : 'GET', body: body && JSON.stringify(body),
  headers: { Origin: 'https://solwation.github.io', 'CF-Connecting-IP': `7.7.7.${++n % 250}` } }), e);
const post = async (e, path, body) => (await call(e, path, body)).json();
const A = 'browser-aaaa', B = 'browser-bbbb', C = 'browser-cccc', LOOK = '012340100', LOOK2 = '112340100q375';
const PLACE = { x: 1.23456, z: -4, feetY: 2.8, yaw: 1, pitch: -0.2 };

test('the same letters are the same account; nobody is no account', () => {
  assert.equal(accountKey('  Olof '), accountKey('OLOF'));
  assert.equal(accountKey('A\u030asa'), accountKey('\u00c5SA')); // decomposed and composed
  assert.notEqual(accountKey('Olof'), accountKey('Olof W'));
  assert.equal(accountKey('   '), ''); assert.equal(accountKey(null), '');
});

test('old rows with the same name are one account: points and counters add up, best values and first times do not', async () => {
  const e = env();
  e.kv.set('scores', JSON.stringify([{ id: A, name: 'Olof', score: 900, updated: 1 }, { id: B, name: 'olof', score: 300, updated: 2 }, { id: C, name: '', score: 5, updated: 1 }]));
  await record(e.boardStorage, { id: A, name: 'Olof', c: { doors: 10, scooterTopKmh: 60 } }, 1e12);
  await record(e.boardStorage, { id: B, name: 'OLOF', c: { doors: 7, scooterTopKmh: 45, taps: 2 } }, 1e12 + 5e6);
  await record(e.boardStorage, { id: C, name: 'Eva', c: { doors: 12 } }, 1e12 + 6e6);
  assert.deepEqual((await (await call(e, '/scores')).json()).map((r) => r.score), [1200, 5]);
  const lists = await buildLists(await accountRows(e.boardStorage));
  assert.deepEqual(lists['flest-doors'].map((r) => [r.name, r.value]), [['OLOF', 17], ['Eva', 12]]);
  const olof = (await accountRows(e.boardStorage)).find((r) => r.name === 'OLOF');
  assert.equal(olof.c.scooterTopKmh, 60); assert.equal(olof.f.doors, 1e12);
  // reading again adds nothing, and every browser's own row is as it was
  assert.deepEqual((await (await call(e, '/scores')).json()).map((r) => r.score), [1200, 5]);
  assert.equal(e.map.get(`b:${A}`).c.doors, 10); assert.equal(e.map.get(`b:${B}`).c.doors, 7);
});

test('a browser gets what the others have, never its own again; anonymous rows are never put together', async () => {
  const e = env();
  e.kv.set('scores', JSON.stringify([{ id: A, name: 'Olof', score: 900, updated: 1 }, { id: B, name: 'Olof', score: 300, updated: 2 }, { id: C, name: '', score: 50, updated: 1 }, { id: 'browser-dddd', name: '', score: 40, updated: 1 }]));
  await record(e.boardStorage, { id: A, name: 'Olof', c: { doors: 10 } }, 1e12);
  await record(e.boardStorage, { id: B, name: 'Olof', c: { doors: 7 } }, 1e12);
  const a = await post(e, '/account', { id: A, name: 'olof' }), fresh = await post(e, '/account', { id: 'browser-new1', name: 'olof' });
  assert.deepEqual([a.score, a.c.doors], [300, 7]); assert.deepEqual([fresh.score, fresh.c.doors], [1200, 17]);
  assert.equal((await call(e, '/account', { id: A, name: '  ' })).status, 400);
  assert.equal(mergeScores([{ id: C, name: '', score: 1 }, { id: B, name: '', score: 2 }]).length, 2);
});

test('the last writer decides look and place, each on its own; only reading changes nothing', async () => {
  const e = env();
  assert.equal((await post(e, '/account', { id: A, name: 'Olof' })).look, undefined); assert.equal(e.map.size, 0);
  await post(e, '/account', { id: A, name: 'Olof', look: LOOK, place: PLACE });
  await post(e, '/account', { id: B, name: 'OLOF', look: LOOK2, choice: true });
  const a = await post(e, '/account', { id: A, name: 'Olof' });
  assert.deepEqual([a.look.code, a.look.choice, a.look.own], [LOOK2, true, false]);
  assert.deepEqual([a.place.x, a.place.own], [1.235, true]);
  assert.ok(!JSON.stringify(a).includes(B) && !('by' in a.look)); // no other browser's id or key
  assert.equal((await post(e, '/account', { id: A, name: 'Eva' })).look, undefined);
});

test('bad looks and places are ignored', async () => {
  const e = env();
  await post(e, '/account', { id: A, name: 'Olof', look: '<svg>', place: { ...PLACE, x: 1e9 } });
  assert.equal(e.map.size, 0);
  for (const p of [null, 'x', {}, { ...PLACE, yaw: NaN }, { ...PLACE, pitch: 4 }]) assert.equal(cleanPlace(p), null);
});

test('medals: the earliest time stays, and a level reached only together gets one lasting time', async () => {
  const e = env(), s = e.boardStorage, medal = MEDALS.find((m) => m.counter === 'doors'), one = thresholdOf(medal, 1), t = 1e12;
  await record(s, { id: A, name: 'Olof', c: { doors: one } }, t);
  await record(s, { id: B, name: 'Olof', c: { doors: one } }, t + 1e6);
  assert.equal((await accountMedals(s, B, 'Olof', t + 2e6))[medal.id][0], t);
  const need = Math.ceil(thresholdOf(medal, 2) / 2);
  await record(s, { id: A, name: 'Olof', c: { doors: need } }, t + 1e8); await record(s, { id: B, name: 'Olof', c: { doors: need } }, t + 1e8);
  const first = (await accountMedals(s, B, 'Olof', t + 2e8))[medal.id];
  assert.equal(first.length >= 2, true);
  await record(s, { id: B, name: 'Olof', c: { doors: need + 1 } }, t + 3e8);
  assert.deepEqual((await accountMedals(s, A, 'Olof', t + 4e8))[medal.id].slice(0, 2), first.slice(0, 2));
});

test('a saved voice goes to the same account on a second device and can be reset (#3588)', async () => {
  const e = env(), name = 'Olof', look = LOOK + '_zrI0I1I2I3I4';
  await post(e, '/account', { id: A, name, look, choice: true });
  assert.equal((await post(e, '/account', { id: B, name })).look.code, look);
  await post(e, '/account', { id: B, name, look: LOOK, choice: true });
  assert.equal((await post(e, '/account', { id: A, name })).look.code, LOOK);
});
