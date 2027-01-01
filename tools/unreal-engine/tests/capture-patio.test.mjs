import test from 'node:test';
import assert from 'node:assert/strict';
import { Color } from 'three';
import { PATIO } from '../../../src/config.js';
import { settlePatioStrings } from '../capture-patio.mjs';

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
