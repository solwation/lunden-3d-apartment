// #3476: node --test src/deathscene.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { AVATAR_KNOCK, DEATH as D, FALL } from './config.js';
import { DeathScene, DEAD_AGE, deadPose, fallHeading, orbitReach } from './deathscene.js';
import { along } from './ridecrash.js';
import { Fall } from './fall.js';

const eye = { x: 0, y: 1.65, z: 0, yaw: 0, pitch: -0.2 }, free = () => true;
const run = (s, seconds, each = () => {}) => { for (let i = 0; i < Math.round(seconds * 60); i++) { s.update(1 / 60); each(s); } return s; };

test('one turn round the body, always looking at it, then still', () => {
  const s = new DeathScene({ at: { x: 0, y: 0, z: 0 }, lie: Math.PI / 2, eye, open: free });
  assert.equal(s.lead, D.wait + D.turn);
  let turned = 0, last = null, step = 0;
  run(s, s.lead, () => {
    const c = s.cam, a = Math.atan2(c.z - s.cz, c.x - s.cx);
    if (s.t > D.ease) {
      if (last !== null) { const d = Math.atan2(Math.sin(a - last), Math.cos(a - last)); turned += d; step = Math.max(step, Math.abs(d)); }
      assert.ok(Math.abs(Math.hypot(c.x - s.cx, c.z - s.cz) - D.back) < 1e-6);
      const ahead = [-Math.sin(c.yaw), -Math.cos(c.yaw)], to = [s.cx - c.x, s.cz - c.z], n = Math.hypot(...to);
      assert.ok((ahead[0] * to[0] + ahead[1] * to[1]) / n > 0.9999);
    }
    last = a;
  });
  assert.ok(Math.abs(turned) > Math.PI * 2 * 0.95 && Math.abs(turned) <= Math.PI * 2 + 1e-6, `${turned}`);
  assert.ok(step < 0.05, 'no jump');
  assert.equal(s.pose, DEAD_AGE);
});

test('it starts at the eye', () => {
  const s = new DeathScene({ at: { x: 0, y: 0, z: 0 }, lie: 0, eye, open: free }).update(0);
  assert.ok(Math.hypot(s.cam.x - eye.x, s.cam.y - eye.y, s.cam.z - eye.z) < 1e-9 && Math.abs(s.cam.pitch - eye.pitch) < 1e-9);
});

test('never past a wall, and more from above where it is tight', () => {
  const wall = (x, y) => x < 1.4 && y < 2.4, reach = orbitReach(0, 0, 0, wall);
  reach.forEach((r, i) => { const [dx] = along(i / reach.length * Math.PI * 2); assert.ok(dx * r < 1.4 + 1e-9, `${i}: ${dx * r}`); });
  const s = new DeathScene({ at: { x: 0, y: 0, z: 0 }, lie: Math.PI / 2, eye, open: wall });
  run(s, s.lead, () => assert.ok(s.cam.x < 1.4 && s.cam.y < 2.4, `${s.cam.x}`));
  const shut = new DeathScene({ at: { x: 0, y: 0, z: 0 }, lie: 0, eye, open: () => false });
  run(shut, shut.lead); assert.ok(Math.hypot(shut.cam.x - shut.cx, shut.cam.z - shut.cz) <= D.near + 1e-9 && shut.cam.pitch < -1);
});

test('reduced motion: one still picture, and shorter', () => {
  const s = new DeathScene({ at: { x: 0, y: 0, z: 0 }, lie: 0, eye, open: free, calm: true }); s.update(1 / 60);
  const { x, z, yaw } = s.cam; run(s, s.lead);
  assert.deepEqual([s.cam.x, s.cam.z, s.cam.yaw], [x, z, yaw]); assert.ok(s.lead < 2.5);
});

test('shot in the air: down to the ground first, then the collapse', () => {
  const s = new DeathScene({ at: { x: 0, y: 8, z: 0 }, ground: 0, lie: 0, eye: { ...eye, y: 9.65 }, open: free });
  assert.ok(s.drop > 1.2 && s.drop < 1.4); run(s, s.drop * 0.9); assert.ok(s.y > 0 && s.pose === 0);
  run(s, 1.2); assert.ok(s.y === 0 && s.pose === DEAD_AGE);
});

test('the body falls where it has room', () => {
  assert.equal(fallHeading(0, 0, 0.3, free), 0.3);
  const yaw = fallHeading(0, 0, 0, (x) => x < 0.5); assert.ok(Math.cos(yaw) * 1.75 < 0.5);
});

test('fall.js: the scene, black, the move in the dark, and never a black picture left', () => {
  const el = { style: {}, hidden: true, querySelector: () => ({ innerHTML: 'x', hidden: true }) }, player = { keys: new Set(), pos: { y: 0 }, camera: {} }, camera = { position: { y: 1.6 }, rotation: { x: 0 } };
  const f = new Fall({ el, player, camera }); f.onDeath = () => 6;
  let woke = null; const alpha = () => Number(/([\d.]+)\)$/.exec(el.style.background)[1]);
  f.hurt(0, true, { sound() {}, html: 'y', wake: () => { woke = alpha(); } });
  let t = 0, red = false; const step = () => { f.update(0.05); t += 0.05; red ||= !el.style.background.startsWith('rgba(0, 0, 0'); };
  while (t < 5.9) { step(); assert.equal(alpha(), 0); assert.ok(f.active); }
  while (woke === null && t < 20) step();
  assert.equal(woke, 1); assert.ok(t < 6 + FALL.red + FALL.black + FALL.hold + 0.2 && !red && !f.active);
  while (!el.hidden && t < 30) step(); assert.ok(el.hidden && f.t === -1);
});

test('the dead lie stretched out and stay there', () => {
  const p = deadPose(60, [0, 1]); assert.ok(p.crouch < 0.1 && Math.abs(p.lean) < 0.1 && p.tilt > 1.4 && p.lift > 0.1);
  assert.ok(deadPose(AVATAR_KNOCK.sink, [0, 1]).crouch > 0.95);
});
