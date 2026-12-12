// #2708: slide-contract.json is current and says what BP_LundenSlideRide (python/slide_ride.py) relies on.
//   node --test tools/unreal-engine/tests/slide-contract.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import fs from 'node:fs';

const C = JSON.parse(fs.readFileSync(new URL('../slide-contract.json', import.meta.url), 'utf8'));

test('the contract is current', () => {
  execFileSync(process.execPath, [new URL('../slide-contract.mjs', import.meta.url).pathname, '--check'], { stdio: 'pipe' });
});

test('the path runs west to east: ladder foot, ladder top, deck, chute bottom, run-out', () => {
  const L = C.layout, xs = ['ladder', 'top', 'deck', 'bottom', 'runout'].map((k) => L[k].unreal[0]);
  for (let i = 1; i < xs.length; i++) assert.ok(xs[i] > xs[i - 1], `node ${i}`);
  assert.equal(L.deck.unreal[2], C.slide.h * 100);
  for (const k of ['ladder', 'top', 'deck', 'bottom', 'runout']) assert.equal(L[k].unreal[1], C.slide.z * 100);
});

test('the rides: phases in the web order, the seated eye on the slide, the standing eye before and after', () => {
  const [ladder, deck] = C.rides;
  const order = (r) => r.samples.map((s) => s.phase).filter((p, i, a) => p !== a[i - 1]);
  assert.deepEqual(order(ladder), ['approach', 'climb', 'sit', 'slide', 'runout', 'exit']);
  assert.deepEqual(order(deck), ['sit', 'slide', 'runout', 'exit']);
  const R = C.slide.ride;
  assert.ok(Math.abs(ladder.seconds - (R.approach + R.climb + R.settle + R.slide + R.runout + R.exit)) < 1e-6);
  const first = ladder.samples[0], last = ladder.samples.at(-1);
  assert.equal(first.eye, C.player.eye);
  assert.equal(last.eye, C.player.eye);
  const slid = ladder.samples.find((s) => s.phase === 'runout');
  assert.ok(slid.eye < C.player.eye && slid.eye >= C.player.seatEye - 1e-6);
  assert.deepEqual(last.eyeAt.slice(0, 2), C.exits[0].slice(0, 2));
});

test('picks, view and words', () => {
  assert.deepEqual(C.picks.map((p) => p.name), ['ladder', 'top']);
  assert.ok(C.view.pitch < -15 && C.view.pitch > -20);
  assert.equal(C.texts.blocked, 'Gå till stegen med tomma händer och utan annan utrustning');
});
