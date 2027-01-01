// Glasses and bottles behind a cabinet's glass doors (#3578): node --test tools/showcase.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { FURNITURE } from '../src/config.js';
import { showcasePlaces } from '../src/showcase.js';
import { cabinet } from '../src/realism-foundry-3d/cabinet.js';

// What BESTÅ has: 12 glasses and 6 bottles, in its own order.
const glass = { wide: .075, high: .22 }, bottle = { wide: .085, high: .3, bottle: true }, all = [...Array(8).fill(glass), ...Array(6).fill(bottle), ...Array(4).fill(glass)];
for (const type of ['tonstad', 'anjavitrin']) test(`${type}: everything stands on its shelves, apart, under the next shelf`, () => {
  const item = FURNITURE.find((f) => f.type === type), { shelves, doors } = cabinet({ width: item.w, depth: item.d, height: item.h, ...item.cabinet }), glazed = new Set(doors.filter((d) => d.userData.kind === 'glass').map((d) => d.userData.section));
  const mine = shelves.filter((s) => glazed.has(s.section)).map(({ x, y, z, room }) => ({ x0: x[0] + .02, x1: x[1] - .02, z0: z[0] + .02, z1: z[1] - .02, y, room }));
  assert.ok(mine.length >= 2); const at = showcasePlaces(mine, all);
  at.forEach((p, i) => { assert.ok(p, `no room for ${i}`); const s = mine.find((s) => s.y === p.y), r = all[i].wide / 2; assert.ok(all[i].high < s.room && p.x - r >= s.x0 - .02 && p.x + r <= s.x1 + .02 && p.z - r >= s.z0 - .02 && p.z + r <= s.z1 + .02, `${i}: ${JSON.stringify(p)}`);
    at.forEach((q, j) => { if (j < i && q.y === p.y) assert.ok(Math.hypot(p.x - q.x, p.z - q.z) >= r + all[j].wide / 2, `${i} stands in ${j}`); }); });
  const low = Math.min(...mine.map((s) => s.y)); assert.ok(all.every((t, i) => !t.bottle || at[i].y <= Math.min(...at.filter((_, j) => !all[j].bottle).map((q) => q.y)))); assert.equal(at[8].y, low, 'the bottles are lowest');
});
test('what is too tall or too much gets no place, and no shelf gives none', () => {
  const shelf = { x0: 0, x1: .5, z0: 0, z1: .3, y: 1, room: .25 }; assert.deepEqual(showcasePlaces([shelf], [bottle]), [null]); assert.deepEqual(showcasePlaces([], [glass]), [null]);
  const many = showcasePlaces([shelf], Array(20).fill(glass)); assert.ok(many.some((p) => p) && many.some((p) => !p));
});
