import { test } from 'node:test';
import assert from 'node:assert/strict';
// The page's side of the account (#3477) against the real Worker code, with browsers made of plain storage.
class Store { constructor(m = new Map()) { this.m = m; } get length() { return this.m.size; } key(i) { return [...this.m.keys()][i] ?? null; } getItem(k) { return this.m.get(k) ?? null; } setItem(k, v) { this.m.set(k, String(v)); } removeItem(k) { this.m.delete(k); } }
globalThis.location = new URL('http://localhost/'); globalThis.addEventListener = () => {}; globalThis.document = { hidden: false, getElementById: () => null, addEventListener() {}, createElement: () => ({ style: {}, classList: { add() {}, remove() {} }, append() {} }), body: { append() {} } };
const every = globalThis.setInterval; globalThis.setInterval = (...a) => every(...a).unref(); // the save clock must not keep the test alive
globalThis.localStorage = new Store(); globalThis.sessionStorage = new Store();
const { default: worker } = await import('../cloudflare/worker.js');
const { record } = await import('../cloudflare/boards.js');
const { Account } = await import('./account.js');
const { stats, totalScore, ownScore, bump, statRows } = await import('./stats.js');
const { playerLocalStorage: local, playerSessionStorage: session, profiles } = await import('./playerprofiles.js');
const { evaluate } = await import('./medals.js');
const { MEDALS, thresholdOf } = await import('./medalcatalog.js');

const map = new Map(), kv = new Map();
const env = { boardStorage: { async get(k) { return structuredClone(map.get(k)); }, async put(k, v) { map.set(k, structuredClone(v)); }, async delete(k) { map.delete(k); }, async list(o) { return new Map([...map].filter(([k]) => k.startsWith(o.prefix))); } },
  LUNDEN: { async get(k, t) { const v = kv.get(k); return v === undefined ? null : t === 'json' ? JSON.parse(v) : v; }, async put(k, v) { kv.set(k, v); } } };
let online = true, calls = 0;
const fetch = (url, init) => { calls++; return online ? worker.fetch(new Request(url, { ...init, headers: { ...init.headers, 'CF-Connecting-IP': String(calls) } }), env) : Promise.reject(new Error('offline')); };
const other = (body) => fetch('https://w.test/account', { method: 'POST', body: JSON.stringify({ id: 'other-browser', name: 'olof', ...body }) }).then((r) => r.json());
const PLACE = { x: 3, z: 4, feetY: 0, yaw: 1, pitch: 0 }, FAR = { ...PLACE, x: 30 }, LOOK = '012340100', LOOK2 = '112340100', LOOK3 = '212340100';
const visit = async ({ newTab = true, name } = {}) => { if (newTab) sessionStorage.removeItem('lunden.accountVisit'); const a = new Account({ url: 'https://w.test', fetch, beacon: (url, b) => { b.text().then((body) => fetch(url, { method: 'POST', body, headers: {} })); return true; } }); await a.start(name); return a; };

test('a new visit takes over the look and place written last; a going visit and its reload do not', async () => {
  local.setItem('lunden.name', 'Olof'); local.setItem('lunden.avatar', LOOK);
  const first = await visit(); assert.equal(first.place, null); assert.equal(local.getItem('lunden.avatar'), LOOK);
  await first.tick(null); assert.equal(map.get('a:olof').look.code, LOOK); // the account had none: this browser's
  await other({ look: LOOK2, place: FAR });
  await first.post({}); // the going visit hears of the points, not of the look
  assert.equal(local.getItem('lunden.avatar'), LOOK); assert.equal(first.place, null);
  const reload = await visit({ newTab: false }); assert.equal(local.getItem('lunden.avatar'), LOOK); assert.equal(reload.place, null);
  session.setItem('lunden.session', '{}');
  const next = await visit(); assert.equal(local.getItem('lunden.avatar'), LOOK2); assert.equal(next.place.x, 30);
  assert.equal(session.getItem('lunden.session'), null); // the tab's own older place gives way
  await next.tick(FAR); assert.equal(map.get('a:olof').place.by !== undefined, true);
  const again = await visit(); assert.equal(again.place, null); // seen already
});

test('a changed look goes up at once, the place when it has moved, and the last writer wins for the next visit', async () => {
  const me = await visit(), t = map.get('a:olof').look.t;
  await me.tick(null); assert.equal(map.get('a:olof').look.t, t); // nothing chosen: nothing written
  local.setItem('lunden.avatar', LOOK3); await new Promise((r) => setTimeout(r, 3)); await me.tick(null);
  assert.equal(map.get('a:olof').look.code, LOOK3);
  await other({ look: LOOK }); assert.equal((await visit(), local.getItem('lunden.avatar')), LOOK);
  me.sentLook = LOOK; me.sentAt = 0; me.sentPlace = PLACE;
  const before = map.get('a:olof').place.t; await me.tick({ ...PLACE, x: 3.5 }); assert.equal(map.get('a:olof').place.t, before);
  me.sentAt = 0; await me.tick({ ...PLACE, x: 9 }); assert.equal(map.get('a:olof').place.x, 9);
  await me.tick({ ...PLACE, x: 12 }, true); await new Promise((r) => setTimeout(r, 20)); assert.equal(map.get('a:olof').place.x, 12); // leaving: a beacon
});

test('points: the others are added on top, never saved or sent as ours; best values are not summed', async () => {
  kv.set('scores', JSON.stringify([{ id: 'other-browser', name: 'OLOF', score: 700, updated: 1 }, { id: profiles.id, name: 'Olof', score: 55, updated: 1 }]));
  await record(env.boardStorage, { id: 'other-browser', name: 'Olof', c: { doors: 40, scooterTopKmh: 50 } }, 1e12);
  await visit(); bump('doors', 2, 'a'); stats.scooterTopKmh = 30;
  assert.equal(totalScore(), 700 + ownScore()); assert.ok(ownScore() > 0 && ownScore() < 700);
  const row = (t) => statRows().find((r) => r[0].includes(t))[1];
  assert.equal(row('Dörrar'), '42');
  assert.ok(!JSON.stringify(stats).includes('account')); assert.equal(stats.doors, 2);
  const medal = MEDALS.find((m) => m.counter === 'doors'), need = thresholdOf(medal, 1);
  stats.account.c.doors = need - 2; let paid = 0;
  const { gained } = evaluate(stats, { seeded: true, pay: (n) => { paid += n; } });
  assert.ok(gained.some((g) => g.id === medal.id) && paid > 0); // reached together
});

test('an answer that comes too late brings the points, not the look or the place; the next visit gets them', async () => {
  local.setItem('lunden.avatar', LOOK); await other({ look: LOOK3, place: FAR });
  sessionStorage.removeItem('lunden.accountVisit');
  let go; const held = new Promise((r) => { go = r; }), a = new Account({ url: 'https://w.test', fetch: async (...x) => { await held; return fetch(...x); } });
  const started = a.start(), t = Date.now(); await a.ready(started); assert.ok(Date.now() - t < 6000);
  go(); await started; assert.equal(local.getItem('lunden.avatar'), LOOK); assert.equal(a.place, null); assert.ok(totalScore() > 700);
  await a.tick(null); assert.equal(map.get('a:olof').look.code, LOOK3); // and this one's look does not go up over it
  assert.equal((await visit()).place.x, 30); assert.equal(local.getItem('lunden.avatar'), LOOK3); local.setItem('lunden.avatar', LOOK); await other({ look: LOOK }); await visit();
});

test('offline: the last known sum and the own look stay; a new browser does not put its default look over the account\'s', async () => {
  const known = totalScore(); online = false;
  await visit(); assert.equal(totalScore(), known);
  local.removeItem('lunden.avatar'); local.removeItem('lunden.account');
  const a = await visit(); local.setItem('lunden.avatar', LOOK3); // what ghosts.js saves for a new player
  online = true; await a.tick(null); assert.equal(map.get('a:olof').look.code, LOOK);
  local.setItem('lunden.avatar', LOOK2); await a.tick(null); assert.equal(map.get('a:olof').look.code, LOOK2); // a real choice
});

test('an anonymous visitor asks for nothing; the start screen\'s name brings the account; another name another account', async () => {
  local.setItem('lunden.name', ''); const n = calls, a = await visit(); await a.tick(PLACE); assert.equal(calls, n); assert.equal(totalScore(), ownScore());
  await other({ look: LOOK, place: FAR });
  const got = await a.login('oLOF'); assert.equal(got.look, LOOK); assert.equal(got.place.x, 30);
  assert.deepEqual(await a.login('Eva'), { look: null, place: null }); assert.equal(totalScore(), ownScore());
});
