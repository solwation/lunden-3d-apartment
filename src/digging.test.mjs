// node --test src/digging.test.mjs — digging for worms with the sandbox's spade (#3572). Needs three (node_modules)
import test from 'node:test';
import assert from 'node:assert/strict';
import * as THREE from 'three';
import { COURTYARD, DIGGING as D, ITEMS } from './config.js';
import { Items } from './items.js';
import { ActionSet } from './actions.js';
import { Digging, digRefusal } from './digging.js';
import { sandbox, inSandbox } from './sandbox.js';
import { LifeShare } from './lifeshare.js';
import { RoomLife } from '../cloudflare/life.js';

/** life.js `restock` in short (life.js itself needs a page; tools/sandspadebrowser.cjs runs the real one). */
function restock(store = null) {
  for (const [type, st, slot, when] of this.stock) {
    if ((store && st !== store) || (when && !when()) || this.items.all().some((i) => i.type === type && i.home?.store === st && i.home.slot === slot)) continue;
    const k = this.items.freeSlot(st, { type, home: { at: 'slot', store: st, slot } });
    if (k >= 0) this.create(type, { at: 'slot', store: st, slot: k }, { home: { at: 'slot', store: st, slot } });
  }
}

const world = { size: { x: 1, z: 1 } }, ground = () => 0;
function make({ rnd = () => 0.99, rain = 0 } = {}) {
  const items = new Items(ITEMS), said = [], parts = {};
  const life = { items, anchors: new Map(), stock: [], actions: new ActionSet(), view: () => null, options: () => [], run: () => false, keepPart: (id, p) => { parts[id] = p; },
    create: (type, place, props) => items.create(type, place, props), restock };
  const d = new Digging({ scene: new THREE.Scene(), camera: new THREE.PerspectiveCamera(), life, world, ground, rain: () => rain, say: (t) => said.push(t), rnd });
  let now = 1000; d.now = () => now; d.show = () => {};
  return { d, items, life, said, parts, run: (s) => { for (let t = 0; t < s; t += 0.5) { now += 0.5; d.update(0.5); } }, at: (x, z) => new THREE.Vector3(x, 0, z) };
}
const LAWN = [-41, 23];

test('worms are in lawns only, and the game says why not elsewhere', () => {
  const why = (x, z) => digRefusal(world, { x, y: 0, z }), s = COURTYARD.sandboxes[0], b = COURTYARD.beds[0], p = COURTYARD.paths[0];
  assert.equal(why(...LAWN), null);
  assert.match(why((s.x0 + s.x1) / 2, (s.z0 + s.z1) / 2), /sanden/);
  assert.match(why((b.x0 + b.x1) / 2, (b.z0 + b.z1) / 2), /odlingslådan/);
  assert.match(why((p.x0 + p.x1) / 2, (p.z0 + p.z1) / 2), /Plattorna/);
  assert.match(why(-35, 22.5), /gruset/);
});

test('each sandbox has its toys, within its boards, and takes them back', () => {
  const { d, life, items } = make();
  assert.deepEqual(life.stock.map(([t, s]) => `${s}:${t}`), ['sandbox0:sandSpade', 'sandbox0:sandBucket', 'sandbox0:sandMould', 'sandbox0:sandRake', 'sandbox1:sandSpade', 'sandbox1:sandBucket', 'sandbox1:sandMould']);
  for (const [, id, slot] of life.stock) { const p = life.anchors.get(id)(slot).position; assert.ok(inSandbox(p.x, p.z)); assert.ok(Math.abs(p.y - sandbox(+id.at(-1)).y(p.x, p.z)) < 0.01); }
  const spade = items.create('sandSpade', { at: 'slot', store: 'sandbox0', slot: 0 });
  assert.equal(items.check(spade, { at: 'slot', store: 'sandbox0', slot: 1 }), null);
  assert.match(items.check(items.create('earthworm', { at: 'hand' }), { at: 'slot', store: 'sandbox0', slot: 1 }), /hör inte hemma/);
  assert.equal(d.nearest(0, 0, 1e4), null);
});

test('half the digs give a worm, more in the rain; the hole is saved and the grass grows back', () => {
  const dry = make({ rnd: () => 0.6 }), wet = make({ rnd: () => 0.6, rain: 0.5 });
  wet.run(1); dry.run(1);
  dry.d.turn(dry.at(...LAWN)); wet.d.turn(wet.at(...LAWN));
  assert.equal(dry.d.worms.size, 0); assert.match(dry.said[0], /Ingen mask/);
  assert.equal(wet.d.worms.size, 1); assert.match(wet.said[0], /En mask/);
  const saved = JSON.parse(JSON.stringify(dry.parts.digs.save())), again = make();
  again.parts.digs.load(saved); assert.equal(again.d.holes.length, 1);
  dry.run(D.regrow + 2); assert.equal(dry.d.holes.length, 0); assert.equal(dry.parts.digs.save(), null);
  for (const bad of [null, 3, [[1]], [['x', 1, 2, 3]]]) { again.parts.digs.load(bad); assert.equal(again.d.holes.length, 0); }
});

test('a worm on grass goes down again after half a minute; on a table it stays, and a hedgehog on its way keeps it up', () => {
  const t = make(), worm = (pos) => t.items.create('earthworm', { at: 'world', pos, yaw: 0 });
  const grass = worm([LAWN[0], 0.01, LAWN[1]]), table = worm([LAWN[0], 0.75, LAWN[1]]), wanted = worm([LAWN[0] + 3, 0.01, LAWN[1]]);
  t.run(1);
  assert.equal(t.d.nearest(LAWN[0] + 0.5, LAWN[1], 2).id, grass.id);
  for (let s = 0; s < D.stay + D.spread + D.burrow + 2; s++) { t.run(1); t.d.nearest(LAWN[0] + 3, LAWN[1], 5, wanted.id); }
  assert.ok(!t.items.get(grass.id)); assert.ok(t.items.get(table.id)); assert.ok(t.items.get(wanted.id));
  t.d.eat(wanted.id); assert.ok(!t.items.get(wanted.id)); assert.equal(t.d.worms.size, 1);
});

// #3590: players with the sandboxes' toys against the real room (cloudflare/life.js), messages passed by hand
function playground() {
  const peers = [], clock = { t: 1e6 }, room = new RoomLife(null, (p, text) => p.inbox.push(JSON.parse(text)), () => peers.filter((p) => p.open).map((p) => ({ ws: p, a: p.a })), () => clock.t);
  const join = async (name) => {
    const t = make(), p = { ...t, name, open: true, a: { i: name, s: { p: [1, 0, 1] } }, inbox: [], out: [] };
    t.life.restock();
    p.share = new LifeShare({ items: t.items, connected: () => p.open, send: (m) => { p.out.push(JSON.parse(JSON.stringify(m))); return true; }, me: () => name, now: () => clock.t / 1000 });
    t.d.elsewhere = (...a) => p.share.elsewhere(...a); p.share.onWelcome = () => t.d.refill(); // as main.js
    peers.push(p); p.share.receive({ t: 'li', k: 'reset' }); await room.welcome(p, clock.t);
    return p;
  };
  const pass = async (s) => { // `s` seconds of play for everybody, and then until nothing moves
    for (let i = 0; i < s + 20; i++) {
      clock.t += 1000;
      for (const p of peers) if (p.open) {
        for (const m of p.inbox.splice(0)) p.share.receive(m);
        p.d.update(i < s ? 1 : 0); p.share.update();
        for (const m of p.out.splice(0)) await room.handle(p, p.a, { s: [], x: [], ...m }, clock.t);
      }
    }
  };
  const leave = async (p) => { p.open = false; await room.leave(p.a, clock.t); };
  return { room, join, pass, leave };
}
const inBox = (p, type = 'sandSpade') => p.items.ofType(type).filter((i) => i.place.at === 'slot').map((i) => i.place.store).sort();
const BOTH = ['sandbox0', 'sandbox1'];

test('#3590: a room kept since before the toys gets them from whoever joins, once', async () => {
  const g = playground();
  g.room.state.set('cucumber#1', { e: { id: 'cucumber#1', type: 'cucumber', place: { at: 'world', pos: [1, 1, 1], yaw: 0 } }, h: null, pv: null });
  const a = await g.join('a'), b = await g.join('b'); await g.pass(3);
  for (const p of [a, b]) { assert.deepEqual(inBox(p), BOTH); assert.equal(p.items.all().filter((i) => /^sand/.test(i.type)).length, 7); assert.ok(p.items.get('cucumber#1')); }
  assert.equal(g.room.state.size, 8);
});

test('#3590: a spade or bucket another player carries: the spade is made up for, the bucket waits; nothing gathers', async () => {
  const g = playground(), a = await g.join('a'); await g.pass(2);
  const spade = a.items.ofType('sandSpade').find((i) => i.place.store === 'sandbox0'), bucket = a.items.ofType('sandBucket').find((i) => i.place.store === 'sandbox0');
  a.items.move(spade, { at: 'hand' }); a.items.move(bucket, { at: 'pocket' }); await g.pass(200);
  assert.deepEqual(inBox(a), ['sandbox1'], 'alone with the spade in the hand no other is made');
  const b = await g.join('b'); await g.pass(3);
  assert.deepEqual(inBox(b), BOTH, 'the newcomer finds a spade at once'); assert.deepEqual(inBox(b, 'sandBucket'), ['sandbox1']);
  // laid on a lawn far away: gone in the end, and one in every sandbox for both
  a.items.move(spade, { at: 'world', pos: [-41, 0, 23], yaw: 0 }); await g.pass(5);
  assert.equal(b.items.ofType('sandSpade').length, 3);
  await g.pass(D.spade.tidy + 20);
  for (const p of [a, b]) { assert.deepEqual(inBox(p), BOTH); assert.equal(p.items.ofType('sandSpade').length, 2); }
  await g.leave(a); await g.pass(3);
  assert.deepEqual(inBox(b, 'sandBucket'), BOTH, 'who leaves gives it back');
});

test('#3590: a taken spade comes back for the others after a while, and never more than a few', async () => {
  const g = playground(), a = await g.join('a'), b = await g.join('b'); await g.pass(3);
  a.items.move(a.items.ofType('sandSpade').find((i) => i.place.store === 'sandbox0'), { at: 'hand' }); await g.pass(10);
  assert.deepEqual(inBox(b), ['sandbox1']);
  await g.pass(D.spade.back + D.spade.spread); assert.deepEqual(inBox(b), BOTH);
  for (let n = 0; n < 8; n++) { const s = a.items.ofType('sandSpade').find((i) => i.place.store === 'sandbox0'); if (s) a.items.move(s, { at: 'pocket' }); await g.pass(90); }
  assert.equal([...g.room.state.values()].filter((v) => v.e.type === 'sandSpade' && (v.e.home ?? v.e.place).store === 'sandbox0').length, D.spade.most);
});
