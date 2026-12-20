// #3066: harpoon-contract.json is current and says what BP_LundenHarpoon (python/build_harpoon.py) relies on.
//   node --test tools/unreal-engine/tests/harpoon-contract.test.mjs
import { Box3, Matrix4, Vector3 } from 'three';
import { PATIO } from '../../../src/config.js';
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import fs from 'node:fs';
import { fileURLToPath } from 'node:url';

const C = JSON.parse(fs.readFileSync(new URL('../harpoon-contract.json', import.meta.url), 'utf8'));
const span = (tris, k) => { const v = Object.values(tris).flat().flatMap((t) => [t[0][k], t[1][k], t[2][k]]); return [Math.min(...v), Math.max(...v)]; };

test('the contract is current', () => {
  execFileSync(process.execPath, [fileURLToPath(new URL('../harpoon-contract.mjs', import.meta.url)), '--check'], { stdio: 'pipe' });
});

test('the gun along its own Y (the web\'s z: the muzzle at -60 cm), the spear 80 cm from its tail', () => {
  const [y0, y1] = span(C.model.gun, 1);
  assert.ok(Math.abs(y0 + 63) < 0.5 && Math.abs(y1 - 15) < 0.5, `gun ${y0}..${y1}`);
  assert.deepEqual(C.model.muzzle, [0, -60, 2.6]);
  const [s0, s1] = span(C.model.spear, 1);
  assert.ok(Math.abs(s0) < 0.01 && Math.abs(s1 - C.harpoon.spear) < 0.01, `spear ${s0}..${s1}`);
  assert.equal(Object.keys(C.model.gun).length, 6);
});

test('the box, its lid as a shut flap and the gun in it, as the web places them', () => {
  assert.equal(C.box.lid.row.id, 'furn_harpoon_lid');
  assert.equal(C.box.lid.row.mode, 'flap'); assert.equal(C.box.lid.row.initiallyOpen, false);
  assert.deepEqual(Object.keys(C.box.looks).sort(), ['body', 'dark']);
  // #3250: the origin can be inside while the loaded spear sticks through the end.
  const transform = ({ location, axes: { x, y, z } }) => new Matrix4()
    .makeBasis(new Vector3(...x), new Vector3(...y), new Vector3(...z)).setPosition(...location);
  const gun = transform(C.box.pose).invert().multiply(transform(C.home));
  const spear = gun.clone().multiply(transform(C.model.docked));
  const bounds = new Box3();
  for (const [parts, pose] of [[C.model.gun, gun], [C.model.spear, spear]]) {
    for (const triangle of Object.values(parts).flat()) {
      for (const point of triangle.slice(0, 3)) bounds.expandByPoint(new Vector3(...point).applyMatrix4(pose));
    }
  }
  const { L, D, hb } = C.box.inner, wall = PATIO.dynbox.wall * 100;
  const inside = new Box3(new Vector3(-L / 2 + wall, -D / 2 + wall, 5), // top of the bottom board, cm (patio.js)
                          new Vector3(L / 2 - wall, D / 2 - wall, hb));
  assert.ok(inside.containsBox(bounds), JSON.stringify(bounds));
  assert.equal(C.carry.id, 'furn_harpoon'); assert.equal(C.carry.pocketable, true); assert.equal(C.carry.icon, '🔱');
  assert.ok(C.carry.hand && C.carry.hand.mode === 'grip');
});

test('HARPOON in Unreal units', () => {
  const H = C.harpoon;
  assert.equal(H.speed, 2400); assert.equal(H.line, 1000); assert.equal(H.reel, 1400); assert.equal(H.gravity, 981);
  assert.equal(H.flight, 2.5); assert.equal(H.stuck, 0.35); assert.equal(H.hitFish, 20); assert.equal(H.hitLen, 0.4);
});
