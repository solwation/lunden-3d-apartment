// #3524: KULLEN gets its place between the daybed and the window wall once, and only in the arrangement it was made for.
import test from 'node:test';import assert from 'node:assert/strict';
import { KULLEN_ID, KULLEN_PLACE, migrateLayout } from '../src/layoutmigrations.js';
const q = Math.SQRT1_2, DAY = 'f-daybed-1-0.66-11.078700000000001-0-0', MALM = 'f-malm-1-0.7-2.83-0-0', POT = 'f-pot-malm-1-0';
const home = (change = {}) => ({ revision: 9, migrations: { daybedHead: 1 }, materials: {}, pieces: { [DAY]: { pos: [0.7, 3.25, 1.7], quat: [0, q, 0, q], revision: 1 },
  [MALM]: { pos: [0.7, 3.25, 3], quat: [0, 0, 0, 1], revision: 2 }, [POT]: { pos: [0.46, 4.49, 2.96], quat: [0, 0, 0, 1], revision: 3 }, other: { pos: [2, 3.25, 1.5], quat: [0, 0, 0, 1], revision: 4 }, ...change } });
test('the chest gets its place and the bed makes room, once', () => {
  const before = home(), after = migrateLayout(before);
  assert.deepEqual(after.pieces[KULLEN_ID], { ...KULLEN_PLACE, revision: 10 });
  const moved = [DAY, MALM, POT].map((id) => +(after.pieces[id].pos[2] - before.pieces[id].pos[2]).toFixed(6));
  assert.deepEqual(moved, [0.17, 0.17, 0.17]); assert.equal(after.pieces[DAY].revision, 10); assert.equal(after.pieces.other, before.pieces.other);
  assert.equal(migrateLayout(after), after);
  // 35 cm of chest between the wall (z .4652) and the daybed's head (half its 2.07 m from its middle)
  assert.ok(KULLEN_PLACE.pos[2] - 0.175 > 0.4652 && KULLEN_PLACE.pos[2] + 0.175 < after.pieces[DAY].pos[2] - 1.035);
});
test('another arrangement is left alone', () => {
  for (const change of [{ [DAY]: { pos: [0.7, 3.25, 1.9], quat: [0, q, 0, q], revision: 1 } }, { [DAY]: { pos: [0.7, 3.25, 1.7], quat: [0, -q, 0, q], revision: 1 } },
    { [MALM]: { pos: [2, 3.25, 3], quat: [0, 0, 0, 1], revision: 2 } }, { [MALM]: undefined }, { [DAY]: { pos: [0.7, 3.25, 1.7], quat: [0, q, 0, q], stored: true, revision: 1 } },
    { [KULLEN_ID]: { pos: [2, 3.25, 2], quat: [0, 0, 0, 1], revision: 5 } }]) {
    const state = home(change); assert.equal(migrateLayout(state), state);
  }
  const noPot = migrateLayout(home({ [POT]: { pos: [0.46, 4.1, 1], quat: [0, 0, 0, 1], revision: 3 } }));
  assert.equal(noPot.pieces[POT].pos[2], 1); assert.ok(noPot.pieces[KULLEN_ID]);
});
