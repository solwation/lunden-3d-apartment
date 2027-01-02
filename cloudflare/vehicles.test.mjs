// #3593: the vehicles shared by the room, with the client's half (src/vehiclesync.js). node --test cloudflare/vehicles.test.mjs
import test from 'node:test'; import assert from 'node:assert/strict';
import { RoomVehicles, cleanVehicle, yawOf } from './vehicles.js';
import { VehicleSync } from '../src/vehiclesync.js';
import { VEHICLE_SYNC as V } from '../src/config.js';
import { installRuntime, fakeNamespace } from './devws.mjs';
import worker, { PlayerRoom } from './worker.js';
import { CLOSE } from './players.js';

installRuntime();

const min = 60_000, J = JSON.stringify;

test('only known ids, real coordinates and a possible lean are accepted', () => {
  const ok = { t: 'vh', id: 'scooter-3', k: 'p', p: [1.23456, -3, 7], r: 1, l: 0.1 };
  assert.deepEqual(cleanVehicle(J({ ...ok, junk: 'x' })), { id: 'scooter-3', k: 'p', p: [1.235, -3, 7], r: 1, l: 0.1 });
  for (const id of ['jetpack', 'yard-0-2', 'courtyard-4', 'garage-1-12', 'storage-cage-12', 'storage-cage-A3-partial']) assert.deepEqual(cleanVehicle(J({ t: 'vh', id, k: 'r' })), { id, k: 'r' });
  for (const bad of [{ ...ok, id: 'scooter-' }, { ...ok, id: 'car-1' }, { ...ok, id: 3 }, { ...ok, id: '__proto__' }, { ...ok, p: [1, 2] }, { ...ok, p: [1, null, 2] }, { ...ok, p: [1, 2, V.bound + 1] }, { ...ok, r: '1' }, { ...ok, l: 3 }, { ...ok, k: 'x' }, { ...ok, t: 'sk' }]) assert.equal(cleanVehicle(J(bad)), null, J(bad));
  assert.equal(cleanVehicle('x'), null);
});

test('the yaw of a vanished rider\'s vehicle comes from the heading on the wire', () => {
  for (const yaw of [0, 1, 2.5, -2]) for (const k of ['bk', 'sc']) assert.ok(Math.abs(Math.sin(yawOf({ r: 9, [k]: Math.atan2(-Math.cos(yaw), Math.sin(yaw)) }) - yaw)) < 0.001);
});

const IDS = ['scooter-0', 'scooter-1', 'yard-0-0', 'jetpack'];
/** Browsers and the room on one clock. A vehicle: where it stands ('home', [x, y, z, yaw, lean], 'gone'). */
function world() {
  let now = 1e12, next = 0;
  const store = new Map(), clients = [], away = [], W = { clients, away, store, wait: (ms) => { now += ms; for (const c of clients) c.sync.update(); } };
  const ctx = { storage: { get: async (k) => structuredClone(store.get(k)), put: async (k, v) => { store.set(k, structuredClone(v)); } } };
  W.open = async () => { W.room = new RoomVehicles(ctx, (ws, text) => ws.in.push(JSON.parse(text)), () => clients.filter((c) => c.a).map((ws) => ({ ws, i: ws.a.i })), () => away); await W.room.load(); };
  W.client = (ids = IDS) => {
    const c = { a: null, in: [], out: [], at: {}, riding: { bike: null, pack: null }, lost: [] };
    c.sync = new VehicleSync({ now: () => now, mine: () => c.riding, send: (m) => (c.a ? !!c.out.push(m) : false), unsend: (id) => { c.out = c.out.filter((m) => m.id !== id); }, ground: (x, z) => ({ y: 0.5, pitch: 0.2 }),
      vehicles: ids.map((id) => { const slot = id === 'jetpack' ? 'pack' : 'bike'; c.at[id] = 'home'; return { id, slot, shown: () => null,
        where: () => (Array.isArray(c.at[id]) ? { p: c.at[id].slice(0, 3), r: c.at[id][3], l: c.at[id][4] } : null),
        take: () => { c.at[id] = 'gone'; }, gone: () => c.at[id] === 'gone', stand: (p, r, l) => { c.at[id] = [p.x, p.y, p.z, r, l]; }, home: () => { c.at[id] = 'home'; },
        lose: () => { if (c.airborne) return false; if (c.riding[slot] === id) c.riding[slot] = null; return true; } }; }) });
    c.sync.onLost = (id) => c.lost.push(id);
    clients.push(c); return c;
  };
  W.connect = async (c, i = `p${next++}`, old = false) => { c.a = { i, s: null }; c.sync.receive({ list: old ? null : await W.room.list(now), me: i }); await W.settle(); };
  W.join = async (ids) => { const c = W.client(ids); await W.connect(c); return c; };
  W.vanish = async (c) => { const a = c.a; c.a = null; c.out = []; c.sync.offline(); await W.room.leave(a.i, a.s, now); await W.settle(); };
  W.settle = async () => { for (let n = 0; n < 4; n++) for (const c of clients) { c.sync.update(); for (const m of c.out.splice(0)) await W.room.handle(c, c.a, cleanVehicle(J(m)), now); for (const d of clients) for (const m of d.in.splice(0)) d.sync.receive(m); } };
  W.ride = async (c, id) => { c.riding[id === 'jetpack' ? 'pack' : 'bike'] = id; await W.settle(); };
  W.leave = async (c, id, at) => { c.at[id] = at; c.riding[id === 'jetpack' ? 'pack' : 'bike'] = null; await W.settle(); };
  W.state = async (c, s) => { c.a.s = s; await W.room.onState(c.a, now); };
  W.now = () => now;
  return W.open().then(() => W);
}
const spot = [10, 0, 20, 1, 0.1];

test('left at the same place, heading and lean for everybody, a late one too; ridden: gone from the old place', async () => {
  const W = await world(), a = await W.join(), b = await W.join();
  for (const id of IDS) {
    await W.ride(a, id); assert.equal(b.at[id], 'gone');
    await W.leave(a, id, spot); assert.deepEqual(b.at[id], spot);
  }
  await W.ride(b, 'scooter-0');
  const late = await W.join(), phone = await W.join(['scooter-0', 'jetpack']);
  assert.deepEqual(late.at, { 'scooter-0': 'gone', 'scooter-1': spot, 'yard-0-0': spot, jetpack: spot });
  assert.deepEqual(phone.at, { 'scooter-0': 'gone', jetpack: spot }, 'a phone ignores what it has not');
  await W.leave(b, 'scooter-0', 'home');
  assert.deepEqual([a, late, phone].map((c) => c.at['scooter-0']), ['home', 'home', 'home']);
});

test('one rider at a time: the first keeps it, the other gets off and sees it taken', async () => {
  const W = await world(), a = await W.join(), b = await W.join();
  a.riding.bike = b.riding.bike = 'scooter-0'; await W.settle();
  assert.deepEqual([a.riding.bike, b.riding.bike, b.at['scooter-0'], a.lost.length, b.lost.length], ['scooter-0', null, 'gone', 0, 1]);
  await W.leave(a, 'scooter-0', spot); assert.deepEqual(b.at['scooter-0'], spot);
  await W.ride(b, 'scooter-0'); assert.equal(b.riding.bike, 'scooter-0'); assert.equal(a.at['scooter-0'], 'gone');
});

test('a loser whose own question had not been sent yet does not get it afterwards', async () => {
  const W = await world(), a = await W.join(), b = await W.join();
  b.riding.bike = 'scooter-0'; b.sync.update(); // (waits in its outbox)
  await W.room.handle(a, a.a, { id: 'scooter-0', k: 'r' }, W.now()); a.riding.bike = 'scooter-0'; a.sync.had.bike = 'scooter-0';
  for (const m of b.in.splice(0)) b.sync.receive(m);
  assert.equal(b.riding.bike, null); await W.vanish(a);
  assert.deepEqual([(await W.room.list(W.now()))[0]?.k ?? 'h'], ['h']);
});

test('the loser in the air gets off when down, wherever it is by then', async () => {
  const W = await world(), a = await W.join(), b = await W.join();
  b.airborne = true; a.riding.pack = b.riding.pack = 'jetpack'; await W.settle();
  assert.equal(b.riding.pack, 'jetpack'); assert.equal(a.riding.pack, 'jetpack');
  await W.leave(a, 'jetpack', spot); b.airborne = false; await W.settle();
  assert.equal(b.riding.pack, null); assert.deepEqual(b.at.jetpack, spot); assert.deepEqual(a.at.jetpack, spot);
});

test('a rider who vanishes leaves it where they were, on the ground; away keeps it', async () => {
  const W = await world(), a = await W.join(), b = await W.join();
  await W.ride(a, 'scooter-1'); await W.state(a, { p: [5, 9, 6], r: 0, sc: Math.atan2(-Math.cos(1), Math.sin(1)) });
  W.away.push(a.a.i); await W.room.list(W.now()); assert.equal(b.at['scooter-1'], 'gone', 'away: still on it');
  W.away.length = 0; await W.vanish(a);
  assert.deepEqual(b.at['scooter-1'], [5, 0.5, 6, 1, 0.2]);
  await W.ride(a, 'scooter-1'); await W.connect(a); // still riding it here: has it again
  assert.equal(b.at['scooter-1'], 'gone'); assert.equal(a.riding.bike, 'scooter-1');
  await W.vanish(a); await W.ride(b, 'scooter-1'); await W.connect(a); // taken meanwhile
  assert.equal(a.riding.bike, null); assert.equal(a.at['scooter-1'], 'gone');
});

test('home after half an hour, in the room and in every browser; the room remembers when empty or restarted', async () => {
  const W = await world(), a = await W.join(), b = await W.join();
  await W.ride(a, 'yard-0-0'); W.wait(50 * min); await W.leave(a, 'yard-0-0', spot);
  W.wait(20 * min); await W.vanish(a); await W.vanish(b); await W.open();
  const late = await W.join(); assert.deepEqual(late.at['yard-0-0'], spot);
  W.wait(9 * min); assert.deepEqual(late.at['yard-0-0'], spot);
  W.wait(2 * min); assert.deepEqual([b, late].map((c) => c.at['yard-0-0']), ['home', 'home']);
  assert.deepEqual(await W.room.list(W.now()), []);
  await W.ride(late, 'scooter-0'); await W.state(late, { p: [1, 0, 2], r: 0, sc: 0 }); W.wait(2 * min); await W.state(late, { p: [3, 0, 4], r: 0, sc: 0 });
  late.a = null; await W.open(); // the object died under a rider: the saved place
  const c = await W.join(); assert.deepEqual(c.at['scooter-0'].slice(0, 3), [3, 0.5, 4]);
});

test('the room\'s places win over local ones; what was left without a connection is offered', async () => {
  const W = await world(), a = await W.join(), b = W.client();
  await W.ride(a, 'scooter-0'); await W.leave(a, 'scooter-0', spot);
  b.at['scooter-0'] = [1, 1, 1, 1, 0]; b.at.jetpack = [2, 2, 2, 2, 0]; // (kept from an earlier visit)
  await W.ride(b, 'scooter-1'); await W.leave(b, 'scooter-1', [7, 0, 7, 0, 0]);
  W.wait(60 * min); assert.deepEqual(b.at['scooter-1'], [7, 0, 7, 0, 0], 'alone nothing goes home by itself');
  await W.ride(a, 'scooter-0'); await W.leave(a, 'scooter-0', spot);
  await W.connect(b);
  assert.deepEqual([b.at['scooter-0'], b.at.jetpack, a.at['scooter-1']], [spot, 'home', [7, 0, 7, 0, 0]]);
});

test('an older room changes nothing here', async () => {
  const W = await world(), a = W.client(); a.at['scooter-0'] = spot;
  await W.connect(a, 'x', true); await W.ride(a, 'scooter-1');
  assert.deepEqual(a.at['scooter-0'], spot); assert.equal(W.store.size, 0);
});

test('left right after a teleport, before the room has the new state; no more rows than the cap', async () => {
  const W = await world(), a = await W.join(), b = await W.join(); await W.ride(a, 'jetpack'); await W.state(a, { p: [500, 0, 0], r: 0, jp: 1 });
  await W.leave(a, 'jetpack', spot); assert.deepEqual([a.at.jetpack, b.at.jetpack], [spot, spot]);
  for (let i = 0; i < 2 * V.max; i++) await W.room.handle(a, a.a, { id: `garage-9-${i}`, k: 'p', p: [0, 0, 0], r: 0, l: 0 }, W.now());
  assert.equal(W.room.rows.size, V.max);
});

test('the real room: every welcome has the vehicles, a hidden tab keeps its ride, a reloaded one and a lost one leave it', async () => {
  const env = { ADMIN_TOKEN: 'tok' }; env.PLAYERS = fakeNamespace(PlayerRoom, env);
  const settle = async () => { for (let i = 0; i < 5; i++) { await new Promise((r) => setTimeout(r, 0)); await env.PLAYERS.ctx('world').idle(); } };
  const connect = async (n, a) => {
    const r = await worker.fetch(new Request(`https://w/players?${new URLSearchParams({ n, ...(a ? { a } : {}) })}`, { headers: { Upgrade: 'websocket', Origin: 'https://solwation.github.io' } }), env), c = { ws: r.webSocket, got: [] };
    c.ws.addEventListener('message', (e) => { if (e.data !== 'q') c.got.push(JSON.parse(e.data)); });
    c.say = async (m) => { c.ws.send(J(m)); await settle(); }; c.vh = () => c.got.filter((m) => m.t === 'vh').at(-1);
    await settle(); c.w = c.got.find((m) => m.t === 'w'); return c;
  };
  const TOK = 'annatoken000001', b = await connect('Bo'); let a = await connect('Anna', TOK);
  assert.deepEqual(a.w.vehicles, []);
  await a.say({ t: 'vh', id: 'scooter-2', k: 'r' }); await a.say({ p: [3, 0, 4], r: 0, score: 0, sc: 0 });
  assert.deepEqual(b.vh(), { t: 'vh', id: 'scooter-2', k: 'r', i: a.w.i });
  await b.say({ t: 'vh', id: 'scooter-2', k: 'r' }); assert.equal(b.vh().k, 'n'); assert.equal(b.vh().row.i, a.w.i);
  await b.say({ t: 'vh', id: 'scooter-2', k: 'p', p: [0, 0, 0], r: 0, l: 0 }); assert.equal(b.vh().k, 'n', 'nor moved by another');
  const seen = b.got.length; await a.say({ t: 'vh', id: 'car-1', k: 'p', p: [9, 9, 9], r: 0, l: 0 });
  assert.equal(b.got.slice(seen).some((m) => m.t === 's' || m.t === 'vh'), false, 'a refused one tells nobody anything and moves nobody');
  a.ws.close(CLOSE.away, 'away'); await settle();
  assert.deepEqual((await connect('Cecilia')).w.vehicles, [{ id: 'scooter-2', k: 'r', i: a.w.i }], 'the tab is hidden: still on it');
  a = await connect('Anna', TOK); // (reloaded, or back)
  const row = a.w.vehicles[0]; assert.deepEqual([row.k, row.p, row.d], ['p', [3, 0, 4], 1]); assert.deepEqual(b.vh().p, [3, 0, 4]);
  await a.say({ t: 'vh', id: 'scooter-2', k: 'r' }); await a.say({ p: [5, 0, 6], r: 0, score: 0, sc: 0 });
  a.ws.close(1000, 'bye'); await settle();
  assert.deepEqual([b.vh().k, b.vh().p], ['p', [5, 0, 6]]);
});
