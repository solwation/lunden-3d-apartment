// #3078: spray-contract.json is current and says what BP_LundenSpray (python/build_spray.py) relies on.
//   node --test tools/unreal-engine/tests/spray-contract.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import fs from 'node:fs';
import { fileURLToPath } from 'node:url';

const C = JSON.parse(fs.readFileSync(new URL('../spray-contract.json', import.meta.url), 'utf8'));
const span = (tris, k) => { const v = Object.values(tris).flat().flatMap((t) => [t[0][k], t[1][k], t[2][k]]); return [Math.min(...v), Math.max(...v)]; };

test('the contract is current', () => {
  execFileSync(process.execPath, [fileURLToPath(new URL('../spray-contract.mjs', import.meta.url)), '--check'], { stdio: 'pipe' });
});

test('six cans of the web\'s colours, 23.7 cm tall (the button over the cap), on the shelf behind the shut hinged door', () => {
  assert.equal(C.cans.length, 6);
  assert.deepEqual(C.cans.map((c) => c.colour), ['#d7262e', '#1f5bd6', '#2e9e45', '#f3c814', '#1b1b1d', '#f3f3f1']);
  for (const c of C.cans) {
    assert.ok(c.colour in c.triangles, `can ${c.index} has its paint colour`);
    const [z0, z1] = span(c.triangles, 2);
    assert.ok(Math.abs(z1 - z0 - 23.7) < 0.1, `can ${c.index} ${z0}..${z1}`);
    assert.equal(c.carry.id, `furn_spray_${c.index}`); assert.equal(c.carry.icon, '🎨'); assert.equal(c.carry.pocketable, true);
    assert.ok(c.carry.hand && c.carry.hand.mode === 'grip');
    // on the shelf: inside the cabinet's footprint, above its bottom
    const d = c.home.location.map((x, i) => x - C.cabinet.pose.location[i]);
    assert.ok(Math.hypot(d[0], d[1]) < 35 && d[2] > 50 && d[2] < 80, `can ${c.index} home ${d}`);
  }
  assert.equal(C.door.row.id, 'furn_spray_door'); assert.equal(C.door.row.mode, 'hinge'); assert.equal(C.door.row.initiallyOpen, false);
});

test('SPRAY in Unreal units', () => {
  const S = C.spray;
  assert.equal(S.range, 250); assert.equal(S.size, 20); assert.equal(S.grow, 6); assert.equal(S.every, 0.05);
  assert.ok(Math.abs(S.gap - 3.5) < 1e-9); assert.equal(S.jitter, 0.012); assert.equal(S.hiss, 0.28);
});
