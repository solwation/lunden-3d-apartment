import test from 'node:test';
import assert from 'node:assert/strict';
import { RIDE_CRASH as C, SCOOTER, BICYCLE } from './config.js';
import { CrashClock, crashPose, crashView, flight, landing, wallSpeed } from './ridecrash.js';
const wall = (x) => x < 1; // a wall along z at x = 1; heading 0 = +x
const deg = Math.PI / 180;

test('only the speed straight into the wall counts', () => {
  assert.equal(wallSpeed(6, 0.95, 0, 0, wall), 6);
  assert.equal(wallSpeed(6, 0, 0, Math.PI, wall), 0, 'riding away');
  assert.ok(Math.abs(wallSpeed(6, 0.98, 0, 45 * deg, wall) - 6 * Math.SQRT1_2) < 0.8);
  assert.ok(wallSpeed(6, 0.98, 0, 80 * deg, wall) < 1.8, 'a scrape along it');
  assert.equal(wallSpeed(0, 0.95, 0, 0, wall), 0); assert.equal(wallSpeed(-2, 0.95, 0, 0, wall), 0);
});
test('ordinary full speed head-on is a crash, rolling in is not, for each vehicle', () => {
  for (const v of [BICYCLE.speed, SCOOTER.untuned.speed, SCOOTER.tuned.speed]) assert.ok(wallSpeed(v, 0.95, 0, 0, wall) >= C.speed);
  assert.ok(wallSpeed(2.5, 0.95, 0, 0, wall) < C.speed);
  assert.ok(wallSpeed(SCOOTER.untuned.speed, 0.95, 0, 70 * deg, wall) < C.speed);
});
test('the rider lands on free ground, the whole body off the wall', () => {
  const clear = (x, z) => (x < 0.9 && z > -0.6 && z < 6 ? 0 : null), s = landing(0.5, 0, 0, clear); // a wall on the right too
  assert.ok(s && s.z > 0.5, JSON.stringify(s));
  for (const d of [0, ...C.land.body]) assert.equal(clear(s.x + Math.cos(s.lie) * d, s.z - Math.sin(s.lie) * d), 0);
  assert.equal(landing(0, 0, 0, () => null), null);
});
test('falls, lies, gets up; the slow motion is only the own fall and never with reduced motion', () => {
  const run = (calm) => { const c = new CrashClock({ calm }); let t = 0, down = null; while (!c.done && t < 60) { c.update(1 / 60); t += 1 / 60; if (down === null && c.age >= C.fall) down = t; } return [down, t]; };
  const [slow, all] = run(false), [quick, calm] = run(true);
  assert.ok(Math.abs(slow - C.fall / C.slow) < 0.05); assert.ok(Math.abs(quick - C.fall) < 0.05); assert.ok(calm < all && all < 9);
  const held = new CrashClock(); for (let i = 0; i < 1200; i++) held.update(1 / 60, true); assert.ok(held.lying, 'waits on the ground');
  assert.equal(crashPose(0, -1, [0, -1]).tilt, 0); assert.equal(crashPose(C.fall + 1, -1, [0, -1]).tilt, C.topple); assert.equal(crashPose(5, C.rise, [0, -1]), null);
  assert.ok(crashPose(5, C.rise * 0.98, [0, -1]).tilt < 0.05); assert.equal(flight(C.fall).k, 1); assert.ok(flight(C.fall).up < 0.02);
});
test('the camera takes a side with free sight', () => { const v = crashView(0, 0, 0, wall); assert.ok(v.x < 1 && v.d > 2); });
