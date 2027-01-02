// node --test src/digging.test.mjs — digging for worms with the sandbox's spade (#3572). Needs three (node_modules)
import test from 'node:test';
import assert from 'node:assert/strict';
import * as THREE from 'three';
import { COURTYARD, DIGGING as D, ITEMS } from './config.js';
import { Items } from './items.js';
import { ActionSet } from './actions.js';
import { Digging, digRefusal } from './digging.js';
import { sandbox, inSandbox } from './sandbox.js';

const world = { size: { x: 1, z: 1 } }, ground = () => 0;
function make({ rnd = () => 0.99, rain = 0 } = {}) {
  const items = new Items(ITEMS), said = [], parts = {};
  const life = { items, anchors: new Map(), stock: [], actions: new ActionSet(), view: () => null, options: () => [], run: () => false, keepPart: (id, p) => { parts[id] = p; },
    create: (type, place) => items.create(type, place) };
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
