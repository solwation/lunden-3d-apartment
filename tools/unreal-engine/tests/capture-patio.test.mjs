import test from 'node:test';
import assert from 'node:assert/strict';
import { Color } from 'three';
import { FURNITURE, PATIO } from '../../../src/config.js';
import { dayOfYear, sunDirection } from '../../../src/daycycle.js';
import { Patio, parasol, updateParasols } from '../../../src/patio.js';
import { settlePatioParasol, settlePatioStrings } from '../capture-patio.mjs';

test('a frozen daylight capture after a lit interior has no residual bulb or pool light (#2580)', () => {
  const strings = { mat: { color: new Color() }, lamps: [{}, {}], glow: 0 };
  const patio = { strings, supply: 1 };
  const read = (mode, daylight) => {
    settlePatioStrings(patio, mode, daylight);
    return [strings.glow, strings.mat.color.getHex(), ...strings.lamps.map(l => l.k)];
  };
  const day = read('none', 1);
  const lit = read('all', 1);
  assert.deepEqual(day.slice(2), [0, 0]);
  assert.deepEqual(lit.slice(2), [1, 1]);
  assert.notEqual(day[1], lit[1]);
  assert.deepEqual(read('none', 1), day);
  assert.deepEqual(read('dusk', 0), lit);
  assert.deepEqual(read('dusk', (PATIO.stringLights.on + PATIO.stringLights.off) / 2), day);
  assert.deepEqual(read('none', 0), day);
  patio.supply = 0;
  assert.equal(read('all', 1)[1], day[1]);
});

test('frozen captures use the current season and weather, and reject a saved manual fold (#2766)', () => {
  const patio = new Patio();
  parasol(FURNITURE.find(item => item.type === 'parasol'));
  const atTwo = (month, date) => ({month, sunDir: sunDirection(14, dayOfYear(2026, month, date)), overcast: 0});
  const winter = atTwo(12, 24), summer = atTwo(6, 21);
  const capture = day => settlePatioParasol(patio, day).open;
  assert.deepEqual(capture(winter), [0]);
  // The old two frozen steps and one frame left a near-folded fabric on a clear June afternoon.
  for (const dt of [0, 0, 1 / 60]) updateParasols(summer, dt, false);
  assert.deepEqual(patio.state.parasols, [1 / 120]);
  assert.deepEqual(capture(summer), [1]);
  assert.deepEqual(capture(winter), [0]);
  assert.deepEqual(capture(summer), [1]);
  assert.deepEqual(capture({...summer, overcast: 1}), [0]);
  assert.deepEqual(capture(summer), [1]);

  patio.targets[0].toggle();
  updateParasols(summer, 0.4, false);
  const saved = patio.saveState();
  assert.deepEqual(saved, [[0, 1]]);
  updateParasols(winter, 0, true);
  assert.equal(patio.saveState(), null);
  patio.loadState(saved);
  updateParasols(summer, 0, true);
  assert.deepEqual(patio.state.parasols, [0]);
  assert.throws(() => capture(summer), /manual parasol override/);
  assert.deepEqual(patio.saveState(), saved);
  updateParasols(winter, 0, true);
  assert.deepEqual(capture(summer), [1]);
});
