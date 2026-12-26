import test from 'node:test';
import assert from 'node:assert/strict';
import { ITEMS, LIFE_SYNC } from './config.js';
import { Items } from './items.js';
import { LifeShare } from './lifeshare.js';
import { cleanLifeRecord, cleanLifeBatch, cleanLifePlace, lifeKey } from './lifesync.js';
import { RoomLife } from '../cloudflare/life.js';

// #1981: two / three clients with real Items against the real room logic (cloudflare/life.js), messages passed by hand.
const CARRIER = 'plate', FOOD = 'sausage'; // (a carrier and something it takes)
assert.ok(ITEMS[CARRIER].carrier && ITEMS[FOOD]);

function world({ storage = new Map() } = {}) {
  const peers = [], clock = { t: 1e6 };
  const ctx = { storage: { get: async (k) => structuredClone(storage.get(k)), put: async (k, v) => { if (ctx.fail) throw new Error('no'); storage.set(k, structuredClone(v)); } } };
  const room = new RoomLife(ctx, (ws, text) => ws.inbox.push(JSON.parse(text)), () => peers.filter((p) => p.open).map((p) => ({ ws: p, a: p.a })), () => clock.t);
  const join = async (name, seed = () => {}) => {
    const items = new Items(ITEMS);
    items.addStore({ id: 'shelf', name: 'hyllan', slots: Array.from({ length: 12 }, () => ({ size: 'xl' })) });
    seed(items);
    const p = { open: true, a: { i: name, s: { p: [1, 0, 1] } }, inbox: [], out: [], items };
    p.share = new LifeShare({ items, connected: () => p.open, send: (m) => { p.out.push(m); return true; }, me: () => name, say: (t) => (p.said = t), now: () => clock.t / 1000 });
    peers.push(p);
    p.share.receive({ t: 'li', k: 'reset' });
    await room.welcome(p, clock.t);
    return p;
  };
  /** Run until nothing moves: clients send, the room answers, clients receive. */
  const settle = async () => {
    for (let i = 0; i < 60; i++) {
      let moved = false;
      clock.t += 600;
      for (const p of peers) {
        if (!p.open) continue;
        for (const m of p.inbox.splice(0)) { p.share.receive(m); moved = true; }
        p.share.update();
        for (const m of p.out.splice(0)) { const c = cleanLifeBatch(JSON.parse(JSON.stringify(m))); assert.ok(c, 'the client sends valid batches'); assert.ok(JSON.stringify(m).length <= LIFE_SYNC.maxBytes); await room.handle(p, p.a, c, clock.t); moved = true; }
      }
      if (!moved) return;
    }
    assert.fail('never settles');
  };
  const leave = async (p) => { p.open = false; p.share.update(); await room.leave(p.a, clock.t); };
  return { room, peers, join, settle, leave, clock, ctx, storage };
}
const places = (items) => Object.fromEntries(items.all().map((i) => [i.id, JSON.stringify(i.place)]));

test('the wire: records are cleaned, anything not lying / stored / carried is "hand"', () => {
  assert.deepEqual(cleanLifePlace({ at: 'pocket', slot: 2 }), { at: 'hand' });
  assert.equal(cleanLifePlace({ at: 'world', pos: [0, 9999, 0] }), null);
  assert.equal(lifeKey({ at: 'slot', store: 'a', slot: 1 }), 's:a:1');
  assert.equal(cleanLifeRecord({ id: 'x#1', type: 'x', place: { at: 'on', parent: 'x#1', slot: 0 } }), null, 'not on itself');
  assert.equal(cleanLifeRecord({ id: 'x#1', type: 'x', place: { at: 'hand' }, machine: { a: { b: 1 } } }), null, 'flat machine fields only');
  assert.deepEqual(cleanLifeRecord({ id: 'x#1', type: 'x', place: { at: 'hand' }, machine: { plate: 'p#1', gone: null }, junk: 1 }), { id: 'x#1', type: 'x', place: { at: 'hand' }, machine: { plate: 'p#1' } });
  // #3325: a cooked topping's part keeps its own flat machine { cook, cooked }; anything deeper is still refused
  const bun = { id: 'hotdogBun#1', type: 'hotdogBun', place: { at: 'hand' }, prep: 'assembled' };
  assert.deepEqual(cleanLifeRecord({ ...bun, parts: [{ type: 'sausage', amount: 1, machine: { cook: 0.9, cooked: true, gone: null } }] }),
    { ...bun, parts: [{ type: 'sausage', amount: 1, machine: { cook: 0.9, cooked: true } }] });
  assert.deepEqual(cleanLifeRecord({ ...bun, parts: [{ type: 'sausage', amount: 1, machine: null }] }), { ...bun, parts: [{ type: 'sausage', amount: 1 }] });
  assert.equal(cleanLifeRecord({ ...bun, parts: [{ type: 'sausage', machine: { cook: { deep: 1 } } }] }), null, 'a part\'s machine is flat too');
  assert.equal(cleanLifeRecord({ ...bun, parts: [{ type: 'sausage', extra: { cooked: true } }] }), null, 'only machine may be an object in a part');
  assert.equal(cleanLifeRecord({ ...bun, parts: [{ type: 'sausage', machine: { a: 1, b: 2, c: 3, d: 4, e: 5 } }] }), null, 'a part\'s machine has few keys');
  assert.equal(cleanLifeRecord({ ...bun, parts: [{ type: 'sausage', machine: [1] }] }), null);
  assert.equal(cleanLifeRecord({ ...bun, parts: [{ a: 1, b: 2, c: 3, d: 4, e: 5, f: 6, g: 7, h: 8, machine: { cooked: true } }] }), null, 'machine counts among a part\'s keys');
  assert.equal(cleanLifeBatch({ t: 'li', n: 1, s: [{ id: 'x#1', type: 'x', place: { at: 'hand' } }], x: ['x#1'] }), null, 'no id twice');
  assert.equal(cleanLifeBatch({ t: 'li', n: 1 }), null);
});

test('a shared new bag changes only the current empty fixed bin and old requests cannot replay', async () => {
  const w = world();
  let bin, other;
  const web = await w.join('Web', (I) => {
    I.addStore({ id: 'binsPack', name: 'kärlet', slots: [{ size: 'xl' }] });
    bin = I.create('binPack', { at: 'slot', store: 'binsPack', slot: 0 });
    I.set(bin, { machine: { nobag: 1, keep: 'same' } });
    other = I.create(CARRIER, { at: 'slot', store: 'shelf', slot: 0 });
  });
  await w.settle();
  const id = bin.id;
  const version = () => w.room.bagVersion(w.room.state.get(id)) ?? undefined;
  const send = (peer, n, v) => {
    const m = cleanLifeBatch({ t: 'li', n, nb: [id, v] });
    assert.ok(m);
    return w.room.handle(peer, peer.a, m, w.clock.t += 600);
  };
  const denial = (peer, n) => peer.inbox.find((m) => m.n === n && m.nb === id)?.no;
  const windows = { open: true, a: { i: 'Windows' }, inbox: [] };
  const another = { open: true, a: { i: 'Another' }, inbox: [] };

  const previous = version();
  assert.ok(previous);
  await w.room.welcome(windows, w.clock.t);
  const oldLauncherRow = (rows) => rows.find((row) => row.length === 2 && row[0].id === id);
  const page = windows.inbox.find((m) => m.bv?.[id]);
  assert.equal(page.bv[id], previous);
  assert.equal(oldLauncherRow(page.r)[0].machine.nobag, 1, 'the previous Launcher admits the welcome row');
  assert.equal(cleanLifeBatch({ t: 'li', n: 1, nb: [id, previous], x: [other.id] }), null);
  assert.equal(cleanLifeBatch({ t: 'li', n: 1, nb: [id, 'invalid'] }), null);
  web.items.setAmount(bin, 4);
  web.items.set(bin, { parts: [{ type: 'paper', amount: 4 }], machine: { nobag: null } });
  await w.settle();
  assert.equal(version(), undefined);
  await send(windows, 11, previous);
  assert.equal(denial(windows, 11), 'stale');
  assert.equal(w.room.state.get(id).e.amount, 4);

  web.items.setAmount(bin, 0);
  await w.settle();
  assert.equal(version(), undefined, 'zero amount with parts is not an empty bin');
  web.items.set(bin, { parts: [], machine: { nobag: 1 } });
  await w.settle();
  const latest = version();
  assert.ok(latest && latest !== previous);
  windows.inbox.length = another.inbox.length = 0;
  await send(windows, 12, previous);
  assert.equal(denial(windows, 12), 'stale', 'an identical later bagless cycle has a different version');
  const staleReply = windows.inbox.find((m) => m.n === 12);
  assert.equal(staleReply.bv[id], latest);
  assert.equal(oldLauncherRow(staleReply.s)[0].machine.nobag, 1, 'the versioned delta keeps the original row shape');
  w.ctx.fail = true;
  await send(windows, 13, latest);
  assert.equal(denial(windows, 13), 'save');
  assert.equal(version(), latest);
  w.ctx.fail = false;
  w.peers.push(windows, another);
  await Promise.all([send(windows, 14, latest), send(another, 15, latest)]);
  assert.equal(denial(another, 15), 'stale');
  const success = windows.inbox.find((m) => m.n === 14 && m.by === 'Windows');
  assert.deepEqual(success.s.map(([record]) => record.id), [id]);
  assert.equal(oldLauncherRow(success.s)[0].machine.nobag, undefined);
  assert.equal(w.room.bagVersion(w.room.state.get(id)), null);
  assert.ok(success.bv?.[id] && success.bv[id] !== latest, 'bagged bin gets a fresh action version');
  assert.deepEqual(success.x, []);
  // No synthetic Windows players are needed to drive the browser after the transaction.
  windows.open = another.open = false;
  await w.settle();
  assert.deepEqual(web.items.get(id).machine, { keep: 'same' });
  assert.equal(web.items.get(id).amount, 0);
  assert.ok(w.room.state.has(other.id));
  assert.equal(w.room.state.size, 2);
  const reopened = new RoomLife(w.ctx, () => {}, () => []);
  await reopened.ready;
  assert.deepEqual(reopened.state.get(id).e.machine, { keep: 'same' });
});

test('an empty room takes the first player\'s kitchen; the second player gets it instead of their own', async () => {
  const w = world();
  const a = await w.join('A', (I) => { I.create(CARRIER, { at: 'slot', store: 'shelf', slot: 0 }); I.create(FOOD, { at: 'world', pos: [1, 1, 1], yaw: 0 }); });
  await w.settle();
  assert.equal(w.room.state.size, 2);
  const b = await w.join('B', (I) => { I.create(FOOD, { at: 'slot', store: 'shelf', slot: 5 }); I.create(FOOD, { at: 'slot', store: 'shelf', slot: 6 }); I.create(FOOD, { at: 'slot', store: 'shelf', slot: 7 }); });
  await w.settle();
  assert.deepEqual(places(b.items), places(a.items));
  assert.equal(w.room.state.size, 2);
  assert.deepEqual(b.items.audit(), []);
});

test('moves, amounts, new and eaten things reach the other player; ids never collide', async () => {
  const w = world();
  const a = await w.join('A', (I) => { I.create(CARRIER, { at: 'world', pos: [0, 1, 0], yaw: 0 }); I.create(FOOD, { at: 'world', pos: [1, 1, 1], yaw: 0 }); });
  await w.settle();
  const b = await w.join('B'); await w.settle();
  const [plate, food] = a.items.all();
  a.items.move(food, { at: 'on', parent: plate.id, slot: 0 }); a.items.consume(food, food.amount / 2); a.items.set(plate, { clean: 'dirty' });
  const na = a.items.create(FOOD, { at: 'world', pos: [2, 1, 2], yaw: 1 }), nb = b.items.create(FOOD, { at: 'world', pos: [3, 1, 3], yaw: 1 });
  assert.notEqual(na.id, nb.id);
  await w.settle();
  assert.deepEqual(places(b.items), places(a.items));
  assert.equal(b.items.get(food.id).amount, a.items.get(food.id).amount);
  assert.equal(b.items.get(plate.id).clean, 'dirty');
  b.items.remove(b.items.get(na.id)); // B eats A's new thing
  await w.settle();
  assert.equal(a.items.get(na.id), null);
  assert.equal(w.room.state.size, 3);
});

test('a hot dog and an egg sandwich reach the other player with their cooked toppings (#3325)', async () => {
  const w = world();
  const a = await w.join('A'); await w.settle();
  const b = await w.join('B'); await w.settle();
  const bun = a.items.create('hotdogBun', { at: 'world', pos: [0, 1, 0], yaw: 0 }), slice = a.items.create('breadSlice', { at: 'world', pos: [1, 1, 0], yaw: 0 });
  a.items.set(bun, { parts: [{ type: 'sausage', amount: 1, machine: { cook: 1, cooked: true } }], prep: 'assembled' });
  a.items.set(slice, { parts: [{ type: 'butter', amount: 5 }, { type: 'friedEgg', amount: 1, machine: { cook: 1, cooked: true } }], prep: 'assembled' });
  await w.settle();
  assert.deepEqual(b.items.get(bun.id)?.parts, [{ type: 'sausage', amount: 1, machine: { cook: 1, cooked: true } }]);
  assert.deepEqual(b.items.get(slice.id)?.parts.map((p) => p.type), ['butter', 'friedEgg']);
  assert.equal(b.items.get(slice.id).parts[1].machine.cooked, true);
  assert.ok(w.room.state.has(bun.id) && w.room.state.has(slice.id), 'the room keeps them');
});

test('what one player holds is gone for the others, with what lies on it; put down it is back', async () => {
  const w = world();
  const a = await w.join('A', (I) => { const p = I.create(CARRIER, { at: 'world', pos: [0, 1, 0], yaw: 0 }); I.create(FOOD, { at: 'on', parent: p.id, slot: 0 }); });
  await w.settle();
  const b = await w.join('B'); await w.settle();
  const plate = a.items.all()[0], food = a.items.all()[1];
  assert.equal(a.items.move(plate, { at: 'hand' }), null);
  await w.settle();
  assert.equal(b.items.all().length, 0, 'the plate and its food are in A\'s hand');
  a.items.consume(food, 1); // eaten from while held
  a.items.move(plate, { at: 'world', pos: [4, 1, 4], yaw: 0 });
  await w.settle();
  assert.deepEqual(places(b.items), places(a.items));
  assert.equal(b.items.get(food.id).amount, a.items.get(food.id).amount);
});

test('#3333: a thing just made on a carrier is not lost when somebody else takes the carrier before the room has it', async () => {
  const w = world();
  const a = await w.join('A', (I) => { I.create(CARRIER, { at: 'world', pos: [0, 1, 0], yaw: 0 }); });
  await w.settle();
  const b = await w.join('B'); await w.settle();
  const plate = a.items.all()[0].id;
  const food = b.items.create(FOOD, { at: 'on', parent: plate, slot: 0 }).id; // B makes it: dirty, not sent yet
  assert.equal(a.items.move(plate, { at: 'hand' }), null); // A takes the plate first
  w.clock.t += 600;
  a.share.update();
  for (const m of a.out.splice(0)) await w.room.handle(a, a.a, cleanLifeBatch(JSON.parse(JSON.stringify(m))), w.clock.t);
  for (const m of b.inbox.splice(0)) b.share.receive(m); // B hears of A's plate before its own batch has gone
  assert.equal(b.items.get(food)?.place.parent, plate, 'B keeps its food (and the plate under it) until the room has it');
  await w.settle();
  assert.equal(b.items.get(plate), null, 'then the plate in A\'s hand is out of sight for B, with the food');
  assert.equal(b.items.get(food), null);
  assert.equal(w.room.state.get(food)?.e.place.parent, plate, 'the room has B\'s food, on the plate A holds');
  assert.equal(a.items.get(food)?.place.parent, plate, 'A sees it on the plate in the hand');
  a.items.move(plate, { at: 'world', pos: [4, 1, 4], yaw: 0 });
  await w.settle();
  assert.equal(b.items.get(food)?.place.parent, plate, 'put down, B has the plate and the food on it again');
  assert.deepEqual(places(b.items), places(a.items));
});

test('two take the same thing at once: the room gives it to the first, the other loses it and is told', async () => {
  const w = world();
  const a = await w.join('A', (I) => { I.create(FOOD, { at: 'world', pos: [0, 1, 0], yaw: 0 }); });
  await w.settle();
  const b = await w.join('B'); await w.settle();
  const id = a.items.all()[0].id;
  a.items.move(id, { at: 'hand' }); b.items.move(id, { at: 'hand' });
  await w.settle();
  assert.equal(a.items.get(id).place.at, 'hand');
  assert.equal(b.items.get(id), null);
  assert.equal(b.said, 'Någon annan hann före');
  assert.equal(w.room.state.get(id).h, 'A');
});

test('two put things in the same slot at once: one stays, the other goes back where the room has it', async () => {
  const w = world();
  const a = await w.join('A', (I) => { I.create(FOOD, { at: 'world', pos: [0, 1, 0], yaw: 0 }); I.create(FOOD, { at: 'world', pos: [1, 1, 0], yaw: 0 }); });
  await w.settle();
  const b = await w.join('B'); await w.settle();
  const [x, y] = a.items.all().map((i) => i.id);
  a.items.move(x, { at: 'slot', store: 'shelf', slot: 3 }); b.items.move(y, { at: 'slot', store: 'shelf', slot: 3 });
  await w.settle();
  assert.deepEqual(places(b.items), places(a.items));
  assert.deepEqual(a.items.audit(), []);
  assert.equal(a.items.get(x).place.at, 'slot'); assert.equal(a.items.get(y).place.at, 'world');
});

test('a holder who leaves: the thing is back where it was taken from, or at their feet; saved, and read again by a new room', async () => {
  const w = world();
  const a = await w.join('A', (I) => { I.create(FOOD, { at: 'slot', store: 'shelf', slot: 2 }); I.create(FOOD, { at: 'slot', store: 'shelf', slot: 4 }); });
  await w.settle();
  const b = await w.join('B'); await w.settle();
  const [x, y] = b.items.all().map((i) => i.id);
  b.items.move(x, { at: 'hand' }); await w.settle();
  a.items.move(y, { at: 'slot', store: 'shelf', slot: 2 }); await w.settle(); // x's old slot is taken meanwhile
  await w.leave(b); await w.settle();
  assert.deepEqual(a.items.get(x).place, { at: 'world', pos: [1, 0, 1], yaw: 0 });
  const again = new RoomLife(w.ctx, () => {}, () => []);
  await again.ready;
  assert.deepEqual([...again.state.keys()].sort(), [x, y].sort());
  assert.deepEqual(again.state.get(y).e.place, { at: 'slot', store: 'shelf', slot: 2 });
});

test('a failed save refuses the batch: nothing changes for anybody, and the sender goes back', async () => {
  const w = world();
  const a = await w.join('A', (I) => { I.create(FOOD, { at: 'world', pos: [0, 1, 0], yaw: 0 }); });
  await w.settle();
  const b = await w.join('B'); await w.settle();
  const id = a.items.all()[0].id;
  w.ctx.fail = true;
  a.items.move(id, { at: 'slot', store: 'shelf', slot: 1 });
  await w.settle();
  assert.equal(b.items.get(id).place.at, 'world');
  assert.equal(a.items.get(id).place.at, 'world', 'back after the retries');
});

test('a big kitchen arrives in pages and a mass change goes in several batches, carriers first', async () => {
  const w = world();
  const a = await w.join('A', (I) => { for (let i = 0; i < 75; i++) { const p = I.create(CARRIER, { at: 'world', pos: [i, 1, 0], yaw: 0 }); I.create(FOOD, { at: 'on', parent: p.id, slot: 0 }); } });
  await w.settle();
  assert.equal(w.room.state.size, 150);
  const b = await w.join('B'); await w.settle();
  assert.equal(b.items.all().length, 150);
  for (const i of b.items.all()) if (!ITEMS[i.type].carrier) continue; else b.items.remove(i, { cascade: true });
  await w.settle();
  assert.equal(a.items.all().length, 0);
  assert.equal(w.room.state.size, 0);
});

test('offline nothing is sent and the own kitchen stays; a reconnect takes the room\'s again but keeps what is in the hand', async () => {
  const w = world();
  const a = await w.join('A', (I) => { I.create(FOOD, { at: 'world', pos: [0, 1, 0], yaw: 0 }); I.create(FOOD, { at: 'world', pos: [1, 1, 0], yaw: 0 }); });
  await w.settle();
  const b = await w.join('B'); await w.settle();
  const [x, y] = a.items.all().map((i) => i.id);
  b.items.move(x, { at: 'hand' }); await w.settle();
  await w.leave(b); await w.settle(); // the room puts x down again
  assert.equal(b.items.get(x).place.at, 'hand', 'still in B\'s hand offline');
  a.items.remove(y); await w.settle();
  b.open = true; b.a = { i: 'B2', s: { p: [0, 0, 0] } }; b.share.me = () => 'B2';
  b.share.receive({ t: 'li', k: 'reset' }); await w.room.welcome(b, w.clock.t); await w.settle();
  assert.equal(b.items.get(y), null);
  assert.equal(w.room.state.get(x).h, 'B2');
  assert.equal(a.items.get(x), null, 'A sees it taken again');
});

// --- the home's state that is no instance (LifeParts) ---------------------------------------------------------------
import { LifeParts } from './lifeshare.js';
import { cleanPartText } from './lifesync.js';

function partsWorld(storage = new Map()) {
  const peers = [], clock = { t: 5e6 };
  const ctx = { storage: { get: async (k) => structuredClone(storage.get(k)), put: async (k, v) => { storage.set(k, structuredClone(v)); } } };
  const room = new RoomLife(ctx, (ws, text) => ws.inbox.push(JSON.parse(text)), () => peers.filter((p) => p.open).map((p) => ({ ws: p, a: p.a })), () => clock.t);
  const join = async (name, home) => {
    const p = { open: true, a: { i: name }, inbox: [], out: [], home };
    p.parts = new LifeParts({ connected: () => p.open, send: (m) => { p.out.push(m); return true; }, now: () => clock.t / 1000 });
    p.parts.add('beds', { save: () => (home.beds.length ? home.beds : null), load: (v) => { home.beds = Array.isArray(v) ? v : []; }, sig: (v) => JSON.stringify([...(v ?? [])].sort()) });
    p.parts.add('dishwasher', { save: () => home.dw, load: (v) => { home.dw = v; home.loads = (home.loads ?? 0) + 1; }, sig: (v) => (v?.s ? `${v.s}|${(v.ids ?? []).join()}` : 'idle') });
    p.parts.add('watering', {
      save: () => home.watering ?? null,
      load: (v) => { home.watering = v; },
      sig: (v) => JSON.stringify([...(v ?? [])].sort()),
    });
    p.parts.add('secret', { save: () => 1, load: () => {} }); // (not a name the room takes: never registered)
    peers.push(p);
    p.parts.receive({ t: 'lx', k: 'reset' });
    await room.partsWelcome(p);
    return p;
  };
  const settle = async () => {
    for (let i = 0; i < 40; i++) {
      let moved = false; clock.t += 600;
      for (const p of peers) {
        if (!p.open) continue;
        for (const m of p.inbox.splice(0)) { p.parts.receive(m); moved = true; }
        p.parts.update();
        for (const m of p.out.splice(0)) { const c = cleanPartText(JSON.stringify(m)); assert.ok(c, 'valid part messages'); await room.part(p, p.a, c, clock.t); moved = true; }
      }
      if (!moved) return;
    }
    assert.fail('never settles');
  };
  return { room, join, settle, ctx, storage, clock };
}

test('parts: the wire takes only the listed names and JSON text', () => {
  assert.deepEqual(cleanPartText('{"t":"lx","k":"beds","d":"[\\"a\\"]"}'), { k: 'beds', d: '["a"]' });
  assert.equal(cleanPartText('{"t":"lx","k":"tasks","d":"1"}'), null);
  assert.equal(cleanPartText('{"t":"lx","k":"beds","d":"{oops"}'), null);
  assert.equal(cleanPartText(`{"t":"lx","k":"beds","d":"${'1'.repeat(LIFE_SYNC.part + 1)}"}`), null);
});

test('parts: ours is told to a room that has none; a newcomer gets the room\'s; a change reaches the other; saved', async () => {
  const w = partsWorld();
  const a = await w.join('A', { beds: ['b1'], dw: null });
  await w.settle();
  assert.equal(w.room.parts.get('beds'), '["b1"]');
  assert.equal(w.room.parts.has('dishwasher'), false, 'an idle machine says nothing');
  assert.equal(w.room.parts.has('secret'), false);
  const b = await w.join('B', { beds: ['b7', 'b8'], dw: null });
  await w.settle();
  assert.deepEqual(b.home.beds, ['b1'], 'the room\'s word, not B\'s own');
  b.home.beds = []; // B makes the bed
  await w.settle();
  assert.deepEqual(a.home.beds, []);
  const again = new RoomLife(w.ctx, () => {}, () => []); await again.ready;
  assert.equal(again.parts.get('beds'), 'null');
});

test('parts: watering round-trips accented and supplementary characters, then keeps syncing', async () => {
  const w = partsWorld();
  const a = await w.join('A', { beds: [], dw: null });
  const b = await w.join('B', { beds: [], dw: null });
  await w.settle();

  a.home.watering = ['thing:yuccapalmen:sekretären', 'thing:blomkrukan:byrå', 'kruka:ö🌱'];
  await w.settle();
  assert.deepEqual(b.home.watering, a.home.watering);

  a.home.watering.push('sill:0:0');
  await w.settle();
  assert.deepEqual(b.home.watering, a.home.watering);

  const late = await w.join('C', { beds: [], dw: null });
  await w.settle();
  assert.deepEqual(late.home.watering, a.home.watering);
});

test('parts: an oversized wire payload stays unsent and leaves other parts free to sync', async () => {
  const w = partsWorld();
  const a = await w.join('A', { beds: [], dw: null });
  const b = await w.join('B', { beds: [], dw: null });
  await w.settle();

  // The inner JSON fits after escaping, but the outer JSON adds another slash for
  // each escaped character. The room applies separate bounds to both strings.
  a.home.watering = ['ä'.repeat(450)];
  const wateringSignature = a.parts.last.get('watering');
  a.home.dw = { s: 'running', left: 100, ids: ['plate#1'] };
  await w.settle();
  assert.equal(w.room.parts.has('watering'), false);
  assert.equal(a.parts.last.get('watering'), wateringSignature);
  assert.deepEqual(b.home.dw, a.home.dw);

  a.home.watering = ['thing:kaktusen:byrån'];
  await w.settle();
  assert.deepEqual(b.home.watering, a.home.watering);
});

test('parts: a programme is told when it starts and ends, not while its time runs down', async () => {
  const w = partsWorld();
  const a = await w.join('A', { beds: [], dw: null }), b = await w.join('B', { beds: [], dw: null });
  await w.settle();
  a.home.dw = { s: 'running', left: 100, ids: ['plate#1'] };
  await w.settle();
  assert.deepEqual(b.home.dw, { s: 'running', left: 100, ids: ['plate#1'] });
  const loads = b.home.loads;
  for (let i = 0; i < 5; i++) { a.home.dw = { ...a.home.dw, left: a.home.dw.left - 7 }; b.home.dw = { ...b.home.dw, left: b.home.dw.left - 6 }; await w.settle(); }
  assert.equal(b.home.loads, loads, 'no message while both count down');
  a.home.dw = { s: 'done' }; b.home.dw = { s: 'done' }; // both finish by themselves
  await w.settle();
  assert.equal(w.room.parts.get('dishwasher'), '{"s":"done"}');
  b.home.dw = null; await w.settle(); // B empties it
  assert.equal(a.home.dw, null);
});

// --- #1990: crumbs and dust (MessShare) ------------------------------------------------------------------------------
import { MessShare } from './lifeshare.js';
import { cleanMessText, cleanMessMessage } from './lifesync.js';

function messWorld(storage = new Map()) {
  const peers = [], clock = { t: 9e6 };
  const ctx = { storage: { get: async (k) => structuredClone(storage.get(k)), put: async (k, v) => { if (ctx.fail) throw new Error('no'); storage.set(k, structuredClone(v)); } } };
  const room = new RoomLife(ctx, (ws, text) => ws.inbox.push(JSON.parse(text)), () => peers.filter((p) => p.open).map((p) => ({ ws: p, a: p.a })), () => clock.t);
  const spot = (kind, x, z, amt) => ({ kind, level: 0, x, y: 0, z, surf: 'floor', room: 'kök', amt, rot: 1 });
  const join = async (name, spots = []) => {
    const p = { open: true, a: { i: name }, inbox: [], out: [], mess: { spots, redraw() { p.drawn = (p.drawn ?? 0) + 1; } } };
    p.share = new MessShare({ mess: p.mess, connected: () => p.open, send: (m) => { p.out.push(m); return true; }, now: () => clock.t / 1000 });
    peers.push(p);
    p.share.receive({ t: 'lm', k: 'reset' });
    await room.messWelcome(p);
    return p;
  };
  const settle = async () => {
    for (let i = 0; i < 40; i++) {
      let moved = false; clock.t += 600;
      for (const p of peers) {
        if (!p.open) continue;
        for (const m of p.inbox.splice(0)) { p.share.receive(m); moved = true; }
        p.share.update();
        for (const m of p.out.splice(0)) { const c = cleanMessText(JSON.stringify(m)); assert.ok(c, 'valid mess messages'); await room.messy(p, p.a, c, clock.t); moved = true; }
      }
      if (!moved) return;
    }
    assert.fail('never settles');
  };
  const view = (p) => p.mess.spots.map((s) => `${s.kind}@${s.x},${s.z}=${Math.round(s.amt * 100)}`).sort().join(' ');
  return { room, join, settle, spot, view, ctx, clock };
}

test('mess: a new room takes ours; a newcomer gets the room\'s instead of their own', async () => {
  const w = messWorld();
  const a = await w.join('A', [w.spot('crumb', 1, 1, 0.5), w.spot('dust', 2, 2, 0.35)]);
  await w.settle();
  assert.equal(w.room.mess.size, 2);
  const b = await w.join('B', [w.spot('crumb', 9, 9, 1)]);
  await w.settle();
  assert.equal(w.view(b), w.view(a));
  assert.equal(w.view(a), 'crumb@1,1=50 dust@2,2=35');
});

test('mess: crumbs added by one lie at the other; wiped by one they are gone for both; both adding at once adds up', async () => {
  const w = messWorld();
  const a = await w.join('A', [w.spot('crumb', 1, 1, 0.25)]); await w.settle();
  const b = await w.join('B'); await w.settle();
  b.mess.spots.push(w.spot('smear', 3, 3, 0.5)); await w.settle();
  assert.equal(w.view(a), 'crumb@1,1=25 smear@3,3=50');
  a.mess.spots[0].amt += 0.25; b.mess.spots.find((s) => s.kind === 'crumb').amt += 0.25; // both crumble at the same spot
  await w.settle();
  assert.equal(w.view(a), 'crumb@1,1=75 smear@3,3=50'); assert.equal(w.view(b), w.view(a));
  a.mess.spots = a.mess.spots.filter((s) => s.kind !== 'crumb'); // A wipes the crumbs away
  b.mess.spots.find((s) => s.kind === 'smear').amt -= 0.2; // B wipes a bit of the smear
  await w.settle();
  assert.equal(w.view(a), 'smear@3,3=30'); assert.equal(w.view(b), w.view(a));
  const again = new RoomLife(w.ctx, () => {}, () => []); await again.ready;
  assert.equal(again.mess.size, 1, 'saved');
});

test('mess: the room keeps at most its cap of a kind; a spot past it does not stay', async () => {
  const w = messWorld();
  const a = await w.join('A', Array.from({ length: LIFE_SYNC.messMax.smear }, (_, i) => w.spot('smear', i, 0, 0.5))); await w.settle();
  assert.equal(w.room.mess.size, LIFE_SYNC.messMax.smear);
  a.mess.spots.push(w.spot('smear', 99, 99, 0.5)); await w.settle();
  assert.equal(a.mess.spots.length, LIFE_SYNC.messMax.smear, 'the one too many is gone again');
  assert.equal(cleanMessText('{"t":"lm","o":[["goo",0,1,0,1,"floor",null,0.5,0]]}'), null);
  assert.equal(cleanMessText('{"t":"lm","o":[["crumb",0,1,0,1,"floor",null,2,0]]}'), null);
});

test('mess: a failed save changes nothing for the others and the sender goes back to the room\'s word', async () => {
  const w = messWorld();
  const a = await w.join('A', [w.spot('crumb', 1, 1, 0.5)]); await w.settle();
  const b = await w.join('B'); await w.settle();
  w.ctx.fail = true;
  a.mess.spots[0].amt = 1; await w.settle();
  assert.equal(w.view(b), 'crumb@1,1=50');
  assert.equal(w.view(a), 'crumb@1,1=50');
});

test('mess: crumbs and dust alone keep a shared kitchen from starting over; a kitchen nobody touches still does (#2005)', async () => {
  const day = 864e5, t0 = 5e9, keep = LIFE_SYNC.keepDays * day;
  const op = cleanMessText('{"t":"lm","o":[["crumb",0,1,0,1,"floor",null,0.5,0]]}');
  assert.ok(op);
  const kitchen = async (crumbAt) => {
    const storage = new Map([['lim', { v: 1, at: t0 }]]);
    const ctx = { storage: { get: async (k) => structuredClone(storage.get(k)), put: async (k, v) => { storage.set(k, structuredClone(v)); } } };
    const room = new RoomLife(ctx, () => {}, () => []); await room.ready;
    room.state.set('cup', { e: { id: 'cup' }, h: null, pv: 0 }); // something kept in the kitchen
    if (crumbAt) { await room.messy({}, { i: 'A' }, op, crumbAt); assert.equal(storage.get('lim').at, crumbAt, 'a saved crumb counts as a touch'); }
    await room.welcome({}, t0 + keep + day / 2);
    return room;
  };
  const used = await kitchen(t0 + keep - day);
  assert.equal(used.state.size, 1); assert.equal(used.mess.size, 1);
  const left = await kitchen(0);
  assert.equal(left.state.size, 0, 'untouched past keepDays: starts over');
  // too fast: nothing saved, no touch
  const storage = new Map([['lim', { v: 1, at: t0 }]]);
  const room = new RoomLife({ storage: { get: async (k) => structuredClone(storage.get(k)), put: async (k, v) => { storage.set(k, structuredClone(v)); } } }, () => {}, () => []); await room.ready;
  const a = { i: 'A', lmAt: t0 + 2 * day };
  await room.messy({}, a, op, t0 + 2 * day + 10);
  assert.equal(storage.get('lim').at, t0); assert.equal(room.mess.size, 0);
});

test('room bag moves keep contents, require the current holder and cannot recreate a discarded bag', async () => {
  const w = world(), web = await w.join('Web'), game = await w.join('Game');
  const id = 'rubbishBag#7', floor = { at: 'world', pos: [1, 0, 1], yaw: 0 }, hand = { at: 'hand' };
  const item = { id, type: 'rubbishBag', place: floor, machine: { sort: 'package' }, amount: 2, parts: [{ type: 'package', amount: 1 }] };
  await w.room.handle(web, web.a, cleanLifeBatch({ t: 'li', n: 1, s: [item] }), w.clock.t += 600);
  const first = game.inbox.at(-1).bv[id];
  const move = async (p, n, v, dest) => {
    const m = cleanLifeBatch({ t: 'li', n, mb: [id, v, dest] });
    assert.ok(m);
    await w.room.handle(p, p.a, m, w.clock.t += 600);
    const reply = p.inbox.at(-1);
    assert.equal(reply.n, n);
    assert.equal(reply.mb, id);
    return reply;
  };
  for (const dest of [{ at: 'other' }, { at: 'world', pos: [0, 500, 0] }, { at: 'bin', sort: 'wrong' }])
    assert.equal(cleanLifeBatch({ t: 'li', n: 2, mb: [id, first, dest] }), null);
  for (const extra of [{ x: [id] }, { s: [item] }, { nb: [id, first] }])
    assert.equal(cleanLifeBatch({ t: 'li', n: 2, mb: [id, first, hand], ...extra }), null);
  const take = await move(game, 2, first, hand);
  assert.deepEqual(take.s, [[{ ...item, place: hand }, 'Game']]);
  assert.deepEqual(web.inbox.at(-1), take);
  const held = take.bv[id];
  assert.notEqual(held, first);
  assert.equal((await move(web, 3, first, hand)).no, 'stale');
  assert.equal((await move(web, 4, held, floor)).no, 'held');
  assert.equal((await move(game, 5, held, { at: 'bin', sort: 'food' })).no, 'bad');
  w.ctx.fail = true;
  assert.equal((await move(game, 6, held, floor)).no, 'save');
  w.ctx.fail = false;
  const put = await move(game, 7, held, floor);
  assert.deepEqual(put.s, [[item, 0]]);
  assert.notEqual(put.bv[id], first);
  const again = await move(game, 8, put.bv[id], hand);
  const discard = await move(game, 9, again.bv[id], { at: 'bin', sort: 'package' });
  assert.deepEqual(discard.x, [id]);
  assert.equal((await move(web, 10, put.bv[id], hand)).no, 'stale');
  assert.equal(w.room.state.has(id), false);
});

test('shared bin sort and tie move contents atomically into a held bag and sync to web clients', async () => {
  const w = world();
  let bin;
  const web = await w.join('Web', (I) => {
    I.addStore({ id: 'binsPack', name: 'förpackningskärlet', slots: [{ size: 'xl' }] });
    bin = I.create('binPack', { at: 'slot', store: 'binsPack', slot: 0 });
  });
  await w.settle();
  const game = { open: true, a: { i: 'Game', s: { p: [2, 0, 2] } }, inbox: [] };
  const other = { open: true, a: { i: 'Other', s: { p: [3, 0, 2] } }, inbox: [] };
  w.peers.push(game, other);
  await w.room.welcome(game, w.clock.t);
  const id = bin.id;
  const binVer = () => w.room.binVersion(w.room.state.get(id));
  const firstVer = game.inbox.find((m) => m.bv?.[id])?.bv[id];
  assert.equal(firstVer, binVer());

  // Wire validation rejects malformed or mixed sb/tb batches.
  assert.equal(cleanLifeBatch({ t: 'li', n: 1, sb: [id, firstVer, 'wrong'] }), null);
  assert.equal(cleanLifeBatch({ t: 'li', n: 1, sb: [id, firstVer, 'package'], x: [id] }), null);
  assert.equal(cleanLifeBatch({ t: 'li', n: 1, tb: [id, 'bad-uuid'] }), null);
  assert.equal(cleanLifeBatch({ t: 'li', n: 1, tb: [id, firstVer], nb: [id, firstVer] }), null);

  const sendSort = async (peer, n, v, kind) => {
    const m = cleanLifeBatch({ t: 'li', n, sb: [id, v, kind] });
    assert.ok(m);
    await w.room.handle(peer, peer.a, m, w.clock.t += 600);
    return peer.inbox.at(-1);
  };
  const sendTie = async (peer, n, v) => {
    const m = cleanLifeBatch({ t: 'li', n, tb: [id, v] });
    assert.ok(m);
    await w.room.handle(peer, peer.a, m, w.clock.t += 600);
    return peer.inbox.at(-1);
  };

  // Empty bin cannot be tied; wrong kind is refused under strict sorting.
  assert.equal((await sendTie(game, 1, firstVer)).no, 'bad');
  assert.equal((await sendSort(game, 2, firstVer, 'food')).no, 'bad');

  // Sort one package (volume 2, count 1); storage failure keeps bin unchanged.
  w.ctx.fail = true;
  assert.equal((await sendSort(game, 3, firstVer, 'package')).no, 'save');
  assert.equal(w.room.state.get(id).e.amount ?? 0, 0);
  w.ctx.fail = false;

  const sorted = await sendSort(game, 4, firstVer, 'package');
  assert.equal(sorted.sb, id);
  assert.equal(sorted.by, 'Game');
  assert.equal(sorted.s[0][0].amount, 2);
  assert.deepEqual(sorted.s[0][0].parts, [{ type: 'package', amount: 1 }]);
  const afterSortVer = sorted.bv[id];
  assert.ok(afterSortVer && afterSortVer !== firstVer);
  assert.equal((await sendSort(other, 5, firstVer, 'package')).no, 'stale');

  // Fill to capacity (12 = 6 packages total) and verify overflow returns 'full'.
  let v = afterSortVer;
  for (let i = 0; i < 5; i++) {
    const r = await sendSort(game, 10 + i, v, 'package');
    assert.equal(r.no, undefined);
    v = r.bv[id];
  }
  assert.equal(w.room.state.get(id).e.amount, 12);
  assert.equal((await sendSort(game, 20, v, 'package')).no, 'full');

  // Failed save during tie leaves bin full and mints no bag.
  w.ctx.fail = true;
  assert.equal((await sendTie(game, 21, v)).no, 'save');
  assert.equal(w.room.state.get(id).e.amount, 12);
  assert.equal(w.room.state.size, 1);
  w.ctx.fail = false;

  // Two players race to tie the same bin: first wins, second gets stale.
  game.inbox.length = other.inbox.length = 0;
  await Promise.all([sendTie(game, 22, v), sendTie(other, 23, v)]);
  assert.equal(other.inbox.find((m) => m.n === 23 && m.tb === id)?.no, 'stale');
  const tied = game.inbox.find((m) => m.n === 22 && m.tb === id && m.by === 'Game');
  assert.ok(tied);
  const bagRow = tied.s.find(([r]) => r.type === 'rubbishBag');
  assert.ok(bagRow && bagRow[1] === 'Game');
  assert.equal(bagRow[0].amount, 12);
  assert.deepEqual(bagRow[0].parts, [{ type: 'package', amount: 6 }]);
  assert.equal(bagRow[0].machine.sort, 'package');
  const newBagVer = tied.bv[id];
  assert.equal(newBagVer, w.room.bagVersion(w.room.state.get(id)));
  assert.ok(tied.bv[bagRow[0].id], 'minted bag immediately has a move version');

  // Web client adopts the empty bagless bin and does not see the bag while Game holds it.
  game.open = other.open = false;
  await w.settle();
  assert.equal(web.items.get(id).amount, 0);
  assert.deepEqual(web.items.get(id).parts, []);
  assert.equal(web.items.get(id).machine.nobag, 1);
  assert.equal(web.items.get(bagRow[0].id), null);

  // Persisted across Durable Object restart.
  const reopened = new RoomLife(w.ctx, () => {}, () => []);
  await reopened.ready;
  assert.equal(reopened.state.get(id).e.machine.nobag, 1);
  assert.equal(reopened.state.get(bagRow[0].id).e.amount, 12);
});

test('mess: only the sender gets the durable, capacity-bounded vacuum result', async () => {
  const values = new Map(), a = {}, b = {}, peers = [a, b];
  const events = new Map(peers.map(ws => [ws, []]));
  let lim2Fails = false, touchFails = false, releaseSave;
  const ctx = { storage: {
    get: async k => structuredClone(values.get(k)),
    put: async (k, v) => {
      if (k === 'lim2' && lim2Fails || k === 'lim' && touchFails) throw new Error('test write failure');
      if (k === 'lim2' && releaseSave) await releaseSave.promise;
      values.set(k, structuredClone(v));
    },
  } };
  const makeRoom = () => new RoomLife(ctx, (ws, text) => events.get(ws).push(JSON.parse(text)), () => peers.map(ws => ({ ws })));
  const room = makeRoom();
  const floor = ['crumb', 0, 3, 0, 3.7, 'floor', 'kitchen', 0.751, 0];
  const table = ['crumb', 0, 4, 0.9, 3.7, 'table', 'kitchen', 0.25, 1];
  const delta = (row, change) => [...row.slice(0, 7), change, row[8]];
  const take = (ws, at, n, ...o) => {
    const m = cleanMessMessage(JSON.stringify({ t: 'lm', n, o }));
    assert.ok(m);
    return room.messy(ws, {}, m.o, at, m.n);
  };
  const ack = ws => events.get(ws).findLast(m => m.ack)?.ack;
  const amount = () => values.get('lim2').s.find(row => row[2] === 3)?.[7] ?? 0;
  const t = 864e5 * 10;
  await room.messy(b, {}, [floor, table], t);
  await room.messWelcome(a);
  assert.equal(events.get(a).at(-1).vacuum, 1);
  assert.equal(cleanMessMessage(JSON.stringify({ t: 'lm', n: 1, o: [delta(floor, 0.25)] })), null);
  assert.equal(cleanMessMessage(JSON.stringify({ t: 'lm', n: 1, o: [delta(table, -0.25)] })), null);
  assert.equal(cleanMessMessage(JSON.stringify({ t: 'lm', n: 1, o: [delta(floor, -0.25), delta(floor, -0.25)] })), null);

  let finish;
  releaseSave = { promise: new Promise(resolve => { finish = resolve; }) };
  const first = take(a, t + 500, 1, delta(floor, -0.75), delta([...table.slice(0, 5), 'floor', ...table.slice(6)], -0.25));
  await Promise.resolve();
  await Promise.resolve();
  assert.equal(ack(a), undefined);
  const retry = take(a, t + 1000, 1, delta(floor, -0.75));
  const other = take(b, t + 1000, 1, delta(floor, -0.25));
  finish();
  releaseSave = undefined;
  await first;
  await retry;
  await other;
  assert.deepEqual(events.get(a).filter(m => m.ack).map(m => m.ack), [[1, 749], [1, 0]]);
  assert.deepEqual(events.get(b).filter(m => m.ack).map(m => m.ack), [[1, 2]]);
  assert.equal(amount(), 0);
  assert.deepEqual(values.get('lim2').s, [table]);
  await take(b, t + 1500, 2, delta(floor, -1));
  assert.deepEqual(ack(b), [2, 0]);
  await room.messy(a, {}, [floor], t + 1500);
  await take(a, t + 1600, 2, delta(floor, -0.25));
  assert.deepEqual(ack(a), [2, 0]);
  assert.equal(amount(), 0.751);

  lim2Fails = true;
  await take(a, t + 2000, 3, delta(floor, -0.25));
  assert.deepEqual(ack(a), [3, 0]);
  assert.equal(amount(), 0.751);
  lim2Fails = false;
  touchFails = true;
  await take(a, t + 2 * 864e5, 4, delta(floor, -0.25));
  assert.deepEqual(ack(a), [4, 250]);
  assert.deepEqual(events.get(b).at(-1).s, [delta(floor, 0.501)]);
  assert.equal(events.get(b).at(-1).ack, undefined);
  await makeRoom().messWelcome(b);
  assert.equal(events.get(b).at(-1).s.find(row => row[2] === 3)[7], 0.501);
});
