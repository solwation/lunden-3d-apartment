// node --test tools/numberfield3480.test.mjs (#3480): what a slider's number field shows and takes.
import test from 'node:test';
import assert from 'node:assert/strict';
import { inRange, shownOf, stepOf } from '../src/numberfield.js';

test('a slider with a unit shows its value, the others 0 to 100', () => {
  assert.equal(shownOf(175, 160, 200, 'cm'), 175);
  assert.deepEqual([0, 1, 2, 4, 7, 8].map((v) => shownOf(v, 0, 8)), [0, 13, 25, 50, 88, 100]);
  assert.deepEqual([0, 5, 10].map((v) => shownOf(v, 0, 10)), [0, 50, 100]);
});
test('every shown number leads back to its own step', () => {
  for (const max of [8, 10]) for (let v = 0; v <= max; v++) assert.equal(stepOf(shownOf(v, 0, max), 0, max), v);
  assert.equal(stepOf(171, 160, 200, 'cm'), 171);
});
test('a typed number goes to the nearest allowed', () => {
  assert.equal(stepOf(inRange('40', 0, 100), 0, 8), 3);
  assert.equal(stepOf(inRange('400', 0, 100), 0, 8), 8);
  assert.equal(inRange('12,6', 0, 100), 13);
  assert.equal(inRange('', 0, 100), null);
});
