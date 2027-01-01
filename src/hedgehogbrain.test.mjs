// node --test src/hedgehogbrain.test.mjs — what a hedgehog does (#3572)
import test from 'node:test';
import assert from 'node:assert/strict';
import { COURTYARD, HEDGEHOGS as C } from './config.js';
import { HedgehogBrain, nightRound, shyOf } from './hedgehogbrain.js';

const trees = COURTYARD.trees.map(([x, z]) => ({ x, z })), START = C.epoch + 5000;
const make = (i = 0) => new HedgehogBrain(C.animals[i], i, { trees });
/** Run `seconds`; people(t, brain) → who is about; returns the states passed and what it said. */
function run(b, seconds, { people = () => [], worm, night = true, unseen = true, from = START } = {}) {
  const states = [], said = []; let most = 0;
  for (let t = 0; t < seconds; t += 1 / 30) {
    const x = b.x, z = b.z, was = b.st, r = b.update(1 / 30, { now: from + t, night, people: people(t, b), worm, unseen });
    if (states.at(-1) !== b.st) states.push(b.st);
    if (r) said.push(r);
    if (was !== 'in') most = Math.max(most, Math.hypot(b.x - x, b.z - z) * 30);
  }
  return { states, said, most };
}
const walker = (b, off, speed = 1.4) => ({ x: b.x + off, z: b.z, speed, still: 0, low: false });

test('every hedgehog has a round on its own lawn, clear of the trees and home again', () => {
  C.animals.forEach((spec, id) => {
    const { legs } = nightRound(spec, id, trees), a = spec.area;
    assert.ok(legs.length >= 6, `${spec.name}: ${legs.length} stops`);
    for (const g of legs) {
      assert.ok(g.ax >= a.x0 && g.ax <= a.x1 && g.az >= a.z0 && g.az <= a.z1, spec.name);
      for (let k = 0; k <= 20; k++) for (const t of trees) assert.ok(Math.hypot(g.ax + (g.bx - g.ax) * k / 20 - t.x, g.az + (g.bz - g.az) * k / 20 - t.z) > C.margin - 0.01);
    }
    assert.deepEqual([legs.at(-1).bx, legs.at(-1).bz], spec.home);
  });
});

test('left alone it goes its round without a jump, in the same place for everybody', () => {
  const a = make(), b = make(), r = run(a, 400);
  assert.deepEqual(r.states, ['round']);
  assert.ok(r.most < 1, `${r.most} m/s`);
  run(b, 100, { from: START + 300 });
  assert.ok(Math.hypot(a.x - b.x, a.z - b.z) < 0.15);
});

test('somebody walking up makes it freeze, run and curl up; sitting still they may be near', () => {
  assert.ok(shyOf({ speed: 0, still: 5, low: true }) < shyOf({ speed: 0, still: 5 }) && shyOf({ speed: 0, still: 5 }) < shyOf({ speed: 0.6, still: 0 }) && shyOf({ speed: 1.4, still: 0 }) < shyOf({ speed: 4, still: 0 }));
  const a = make(); run(a, 5);
  assert.deepEqual(run(a, 1, { people: (t, b) => [walker(b, 3.5)] }).states.at(-1), 'freeze');
  assert.ok(run(a, 4, { people: (t, b) => [walker(b, 3.5)] }).states.includes('flee'));
  assert.ok(run(a, 3, { people: (t, b) => [walker(b, 1)] }).states.join().endsWith('curl,ball'));
  const back = run(a, 90);
  assert.deepEqual(back.states.slice(0, 3), ['ball', 'uncurl', 'round']);
  assert.ok(back.most < 1);
  const sitter = { x: a.x + 0.8, z: a.z, speed: 0, still: 9, low: true };
  assert.deepEqual(run(make(1), 30, { people: () => [sitter] }).states, ['round']);
});

test('it runs up to a worm, takes its end in the mouth and eats it', () => {
  const b = make(); run(b, 5);
  const w = { id: 'w', x: b.x + 1.8, z: b.z + 0.6, yaw: 1, length: 0.1 }; let there = true;
  const worm = (x, z, reach, id) => (there && Math.hypot(w.x - x, w.z - z) < reach && (id == null || id === w.id) ? w : null);
  for (const [people, ends] of [[() => [{ x: w.x + 1, z: w.z, speed: 1.2, still: 0, low: false }], []], [() => [{ x: w.x + 1, z: w.z, speed: 0, still: 9, low: true }], ['bite', 'fed']]]) {
    const r = run(b, 25, { worm, people });
    assert.deepEqual(r.said.slice(0, 2), ends);
    if (ends.length) { assert.deepEqual(r.states.slice(r.states.indexOf('wait'), r.states.indexOf('wait') + 4), ['wait', 'food', 'eat', 'round']); assert.ok(r.most < 1); }
  }
  // gone before it gets there: back to the round
  const c = make(); run(c, 5); w.x = c.x + 3; w.z = c.z; run(c, 2, { worm }); there = false;
  assert.equal(run(c, 1, { worm }).states.at(-1), 'round');
});

test('in the morning it goes home and stays there', () => {
  const b = make(); run(b, 60);
  const r = run(b, 120, { night: false, unseen: false });
  assert.deepEqual(r.states, ['home', 'in']);
  assert.ok(Math.hypot(b.x - b.spec.home[0], b.z - b.spec.home[1]) < 0.2 && !b.out);
});
