// #2709: newyear-contract.json is current and says what BP_LundenNewYear (python/build_new_year.py) relies on.
//   node --test tools/unreal-engine/tests/newyear-contract.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import fs from 'node:fs';

const C = JSON.parse(fs.readFileSync(new URL('../newyear-contract.json', import.meta.url), 'utf8'));
const V = Object.fromEntries(C.visits.map((v) => [v.label, v]));

test('the contract is current', () => {
  execFileSync(process.execPath, [new URL('../newyear-contract.mjs', import.meta.url).pathname, '--check'], { stdio: 'pipe' });
});

test('the visits: no phase before, the countdown, the greeting, the flutes until 04:00', () => {
  assert.equal(V.before.phase, '');
  assert.equal(V.justBefore.phase, '');
  assert.deepEqual([V.count5.phase, V.count5.left, V.count1.left], ['count', 5, 1]);
  assert.equal(V.midnight.phase, 'cheer');
  assert.equal(V.cheer.phase, 'cheer');
  assert.equal(V.afterCheer.phase, '');
  assert.deepEqual([V.before.glasses, V.count5.glasses, V.afterCheer.glasses, V.glassesLast.glasses, V.glassesGone.glasses], [false, true, true, true, false]);
  assert.equal(V.otherDay.glasses, false);
  assert.equal(V.lastYearsEve.phase, '');
  assert.equal(V.count5.year, 2027);
  assert.equal(V.cheer.year, 2027);
});

test('the timeline: ten seconds of countdown, a minute of greeting', () => {
  const count = C.timeline.filter((t) => t.phase === 'count'), cheer = C.timeline.filter((t) => t.phase === 'cheer');
  assert.equal(count[0].seconds, -C.newYear.count);
  assert.equal(count.at(-1).seconds, -0.5);
  assert.equal(cheer[0].seconds, 0);
  assert.equal(cheer.at(-1).seconds, C.newYear.cheer - 0.5);
  assert.ok(count.every((t) => t.left >= 1 && t.left <= 10));
});

test('the flutes and the fireworks', () => {
  assert.equal(C.flutes.places.length, 4);
  for (const [, , z] of C.flutes.places) assert.equal(z, 47);
  assert.ok(C.flutes.liquid.at(-1)[1] < C.flutes.inner.at(-1)[1]);
  assert.ok(C.fireworks.slotFree > C.fireworks.rise[1] + C.fireworks.life);
  assert.equal(C.fireworks.palette.length, 7);
});

test('#3048: the flutes as glasses, the toast and the sounds', () => {
  const f = C.flutes;
  assert.deepEqual(f.levels, [0.85, 0.7, 0.55, 0.4, 0.25, 0.1]); // DRINKS.pour.glass.champagne.to, less DRINKS.sip a sip
  assert.equal(f.levelProfiles.length, f.levels.length);
  assert.deepEqual(f.levelProfiles[0], f.liquid); // the full flute is the table's champagne
  for (let k = 1; k < f.levels.length; k++) assert.ok(f.levelProfiles[k].at(-1)[1] < f.levelProfiles[k - 1].at(-1)[1]);
  const { hand, ...held } = f.held;
  assert.deepEqual(held, { pos: [0.17, -0.2, -0.4], rot: [0.05, 0, 0] }); // things.js HELD.glass
  assert.equal(hand.mode, 'grip'); // #3237: the hand round the stem (handview.js)
  for (const part of Object.values(hand.parts)) for (const axis of Object.values(part.axes)) assert.ok(Math.abs(Math.hypot(...axis) - 1) < 2e-3);
  assert.deepEqual(C.toast.newYear, ['Skål! Gott nytt år!', 'Gott nytt år!']);
  assert.deepEqual(C.toast.lines, ['Skål!']);
  assert.equal(C.sound.distance, C.fireworks.soundDistance);
  for (const key of ['sfxFirework', 'sfxClink', 'glass', 'flute', 'toastHandler', 'TOAST']) assert.match(C.transcribed[key], /^[0-9a-f]{64}$/);
});
