// The board's toys from Foundry in this home's frame (#3567): node --test tools/nerfmodels.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import * as THREE from 'three';
import { SABER, TOYS } from '../src/config.js';
import { blasterModel, dartModel, gearModel, hiltModel } from '../src/nerfmodels.js';

const N = TOYS.nerf, cost = (o) => { let calls = 0, tris = 0; o.traverse((m) => { if (m.isMesh) { calls++; tris += (m.geometry.index ?? m.geometry.attributes.position).count / 3; } }); return [calls, tris]; };
const crossings = (loops, u) => loops.flatMap((l) => l.flatMap(([a, v], i) => { const [b, w] = l[(i + 1) % l.length]; return (a - u) * (b - u) <= 0 && a !== b ? [v + (w - v) * (u - a) / (b - a)] : []; })).sort((a, b) => a - b);

for (const [i, name] of N.models.entries()) test(`${name}: points ahead from its grip, hangs on its pegs and costs little`, () => {
  const far = blasterModel(i, { light: true, merged: true }), { muzzle, outline } = far.userData, box = new THREE.Box3().setFromObject(far);
  assert.ok(muzzle.z < -.1 && Math.abs(box.min.z - muzzle.z) < .002, 'the barrel is along −z'); assert.ok(Math.abs(box.min.x + box.max.x) < .003);
  assert.ok(box.min.y < N.grip[1] && N.grip[1] < 0 && box.min.z < N.grip[2] && N.grip[2] < box.max.z, 'the grip is in the blaster');
  const [calls, tris] = cost(far); assert.equal(calls, 1); assert.ok(tris < 4500, `${tris} triangles`);
  for (const [u, v] of N.hooks[i]) { const over = crossings(outline, u).find((y) => y > v); assert.ok(over - v > .003 && over - v < .009, `the peg at ${u} is ${over - v} m under it`); assert.equal(crossings(outline, u).filter((y) => y > v).length % 2, 0, 'and not inside it'); }
});
test('in the hand the trigger, the slide and the drum move', () => {
  const near = blasterModel(1), at = (n) => near.getObjectByName(n), was = ['Trigger', 'Slide'].map((n) => at(n).position.z);
  near.userData.move({ trigger: 1, slide: 1, turn: N.drumStep });
  assert.ok(at('Trigger').position.z < was[0] && at('Slide').position.z < was[1]); assert.ok(Math.abs(at('Drum').rotation.z - Math.PI / 4) < 1e-6);
});
test('the dart flies with its tip first, and all share one shape', () => {
  const a = dartModel(), b = dartModel(), box = new THREE.Box3().setFromObject(a); assert.equal(a.children[0].geometry, b.children[0].geometry); assert.ok(Math.abs(box.max.z - box.min.z - .072) < .002);
  const g = a.children[0].geometry, c = g.attributes.color, p = g.attributes.position; let tip = -1; for (let i = 0; i < p.count; i++) if (c.getX(i) > c.getZ(i)) tip = Math.max(tip, p.getZ(i) + a.children[0].position.z); assert.ok(tip > .03, 'orange in front');
});
test('the hilt is as long as the sabre expects, and the gear fits the board', () => {
  const box = new THREE.Box3().setFromObject(hiltModel({ light: true })); assert.ok(Math.abs(box.max.y - SABER.hilt) < .002 && Math.abs(box.min.y) < .001);
  for (const item of ['goggles', 'bandolier']) { const b = new THREE.Box3().setFromObject(gearModel(item, { light: true })), [a, v] = N[item]; assert.ok(Math.abs(b.min.z) < .002 && v + b.min.y > -N.board[1] / 2 && v + b.max.y < N.board[1] / 2 && Math.abs(a) + b.max.x < N.board[0] / 2, item); }
});
