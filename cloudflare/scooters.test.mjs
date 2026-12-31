// #3473: tuned e-scooters shared by the room, and the client's half of it (src/scootertuning.js).
import test from 'node:test'; import assert from 'node:assert/strict';
import { RoomScooters, cleanScooter } from './scooters.js';
import { ScooterTuning } from '../src/scootertuning.js';
import { SCOOTER, SCOOTER_TUNING as T } from '../src/config.js';

const min = 60_000;

test('only a scooter number is accepted', () => {
  assert.deepEqual(cleanScooter('{"t":"sk","i":0,"ms":99999999}'), { i: 0 });
  for (const bad of ['{"t":"sk"}', '{"t":"sk","i":-1}', '{"t":"sk","i":1.5}', `{"t":"sk","i":${T.max}}`, '{"t":"sk","i":"1"}', '{"t":"dr","i":1}', 'x']) assert.equal(cleanScooter(bad), null, bad);
  assert.ok(SCOOTER.count <= T.max);
});

/** Two or more browsers and the room, on one clock. */
function world() {
  let now = 1e12;
  const store = new Map(), clients = [], ctx = { storage: { get: async (k) => structuredClone(store.get(k)), put: async (k, v) => { store.set(k, structuredClone(v)); } } };
  const send = (ws, text) => ws.receive(JSON.parse(text)), W = { clients, store };
  const open = async () => { W.room = new RoomScooters(ctx, send, () => clients.map((ws) => ({ ws }))); await W.room.load(); };
  W.open = open;
  W.wait = async (ms, step = min) => { for (let t = 0; t < ms; t += step) { now += step; for (const c of clients) c.tuning.update(c.riding); await W.settle(); } };
  W.settle = async () => { for (const c of clients) for (const m of c.out.splice(0)) { now += T.gap; await W.room.handle(c, c.a, cleanScooter(JSON.stringify(m)), now); } };
  W.join = () => {
    const c = { a: {}, out: [], riding: null, scooters: Array.from({ length: 3 }, (_, index) => ({ index, tuned: false, tuneProgress: 0 })) };
    c.tuning = new ScooterTuning({ scooters: c.scooters, send: (m) => c.out.push(m), now: () => now });
    c.receive = (m) => c.tuning.receive(m);
    clients.push(c); const list = W.room.list(now); if (list.length) c.receive({ t: 'sk', list });
    return c;
  };
  W.tune = async (c, i) => { c.scooters[i].tuned = true; c.tuning.use(c.scooters[i]); await W.settle(); };
  W.ride = async (c, i) => { c.riding = i === null ? null : c.scooters[i]; c.tuning.update(c.riding); await W.settle(); };
  return open().then(() => W);
}
const tuned = (c) => c.scooters.map((s) => +s.tuned).join('');

test('tuned for everybody, for half an hour after the last ride', async () => {
  const W = await world(), a = W.join(), b = W.join();
  await W.tune(a, 1);
  assert.equal(tuned(a) + tuned(b), '010010');
  await W.wait(20 * min);
  const late = W.join();
  assert.equal(tuned(late), '010', 'a late one sees it');
  await W.ride(b, 1); // somebody else's ride starts it again
  await W.wait(50 * min);
  assert.deepEqual([a, b, late].map(tuned), ['010', '010', '010'], 'never out while ridden');
  await W.ride(b, null);
  await W.wait(29 * min);
  assert.deepEqual([a, b, late].map(tuned), ['010', '010', '010']);
  await W.wait(2 * min);
  assert.deepEqual([a, b, late].map(tuned), ['000', '000', '000']);
  assert.equal(b.scooters[1].tuneProgress, 0); assert.deepEqual(W.room.list(1e13), []);
  await W.tune(late, 1);
  assert.equal(tuned(a), '010', 'and can be tuned again');
});

test('an untuned ride shares nothing; hopping between two tuned ones keeps both', async () => {
  const W = await world(), a = W.join(), b = W.join();
  await W.ride(a, 0); await W.ride(a, null);
  assert.equal(W.store.size, 0);
  await W.tune(a, 0); await W.tune(a, 2);
  await W.ride(a, 0); await W.wait(25 * min); await W.ride(a, 2); await W.wait(25 * min);
  assert.equal(tuned(b), '101');
  await W.wait(7 * min);
  assert.equal(tuned(b), '001');
});

test('the room remembers through hibernation and an empty room', async () => {
  const W = await world(), a = W.join();
  await W.tune(a, 2); W.clients.length = 0;
  await W.wait(10 * min); await W.open();
  const b = W.join();
  assert.equal(tuned(b), '001');
  await W.wait(19 * min); assert.equal(tuned(b), '001');
  await W.wait(2 * min); assert.equal(tuned(b), '000');
});

test('without the room the same half hour; a ride under way is told when the connection comes', async () => {
  const W = await world(), a = W.join();
  W.clients.length = 0; a.tuning.send = () => false;
  a.scooters[0].tuned = true; a.tuning.use(a.scooters[0]);
  a.riding = a.scooters[0]; a.tuning.update(a.riding);
  const sent = []; a.tuning.send = (m) => sent.push(m);
  a.tuning.receive({ t: 'sk', list: [] });
  assert.deepEqual(sent, [{ t: 'sk', i: 0 }]);
});

test('the real room answers, and tells the next one who comes', async () => {
  const { installRuntime, fakeNamespace } = await import('./devws.mjs'); const { default: worker, PlayerRoom } = await import('./worker.js'); installRuntime();
  const env = {}; env.PLAYERS = fakeNamespace(PlayerRoom, env);
  const settle = async () => { for (let i = 0; i < 6; i++) { await new Promise((r) => setTimeout(r, 0)); await env.PLAYERS.ctx('world').idle(); } };
  const connect = async () => {
    const r = await worker.fetch(new Request('https://w/players', { headers: { Upgrade: 'websocket', Origin: 'https://solwation.github.io' } }), env), c = { ws: r.webSocket, got: [] };
    c.ws.addEventListener('message', (e) => c.got.push(JSON.parse(e.data))); c.ws.accept?.(); await settle(); return c;
  };
  const a = await connect(), b = await connect();
  assert.equal(a.got[0].t, 'w'); assert.equal(a.got[0].scooters, undefined);
  a.ws.send(JSON.stringify({ t: 'sk', i: 4 })); await settle();
  for (const c of [a, b]) assert.deepEqual(c.got.find((m) => m.t === 'sk'), { t: 'sk', i: 4, ms: T.ms });
  const [[i, ms]] = (await connect()).got[0].scooters;
  assert.equal(i, 4); assert.ok(ms > T.ms - 5000 && ms <= T.ms);
});
