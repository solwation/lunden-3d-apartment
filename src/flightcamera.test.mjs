// #3475: the jetpack's third-person camera.   node --test src/flightcamera.test.mjs
import test from 'node:test'; import assert from 'node:assert/strict';
import { FlightCamera, flightView } from './flightcamera.js';
import { JETPACK } from './config.js';

const V = JETPACK.view, eye = { x: 3, y: 20, z: -5 }, near = (a, b, e = 1e-9) => assert.ok(Math.abs(a - b) < e, `${a} ${b}`);
const camera = () => ({ position: { ...eye, set(x, y, z) { Object.assign(this, { x, y, z }); } }, rotation: { x: 0.2, y: 1, z: 0 } });
const fly = (c, dt, n, o = {}) => { for (let i = 0; i < n; i++) c.update(dt, eye, 1, 0.2, { flying: true, height: 5, ...o }); };

test('behind, to the right and above, with the cross on what the eye looks at', () => {
  const v = flightView(eye, 0, 0);
  near(v.z, eye.z + V.back); near(v.x, eye.x + V.side); near(v.y, eye.y + V.up);
  for (const [yaw, pitch] of [[0, 0], [2.4, 0.7], [-3, -1.4], [3.1, 1.3]]) {
    const c = flightView(eye, yaw, pitch), f = (y, p) => [-Math.sin(y) * Math.cos(p), Math.sin(p), -Math.cos(y) * Math.cos(p)];
    const goal = f(yaw, pitch).map((d, i) => [eye.x, eye.y, eye.z][i] + d * V.aim), way = goal.map((g, i) => g - [c.x, c.y, c.z][i]), n = Math.hypot(...way);
    f(c.yaw, c.pitch).forEach((d, i) => near(d, way[i] / n));
    near(Math.hypot(c.x - eye.x, c.y - eye.y, c.z - eye.z), Math.hypot(V.back, V.side, V.up));
    assert.ok(Math.abs(c.yaw - yaw) < 0.4, 'no turn round');
  }
  assert.deepEqual([flightView(eye, 1, 0.3, 0)].map((c) => [c.x, c.y, c.z]), [[eye.x, eye.y, eye.z]]);
});

test('slides out in the air and back on the ground; a kerb is no flight; calm changes at once', () => {
  const c = new FlightCamera(() => true);
  fly(c, 0.02, 20, { height: 0.1 }); assert.equal(c.t, 0);
  fly(c, 0.02, 5); assert.ok(c.t > 0 && c.t < 0.5);
  fly(c, 0.02, 100); assert.equal(c.t, 1);
  fly(c, 0.02, 5, { height: 0.1 }); assert.equal(c.t, 1); // still flying, close to a roof
  fly(c, 0.02, 5, { flying: false }); assert.ok(c.t > 0.5 && c.t < 1);
  fly(c, 0.02, 100, { flying: false }); assert.equal(c.t, 0);
  fly(c, 0.02, 1, { calm: true }); assert.equal(c.t, 1);
  fly(c, 0.02, 1, { calm: true, flying: false }); assert.equal(c.t, 0);
});

test('nearer in front of a wall at once, out again slowly, the ordinary view where it is tight', () => {
  let wall = Infinity;
  const far = (x, y, z) => Math.hypot(x - eye.x, y - eye.y, z - eye.z), c = new FlightCamera((x, y, z) => far(x, y, z) < wall);
  fly(c, 0.02, 100); wall = 2.5; fly(c, 0.02, 1);
  const v = flightView(eye, 1, 0.2, c.t); assert.ok(c.t > 0.3 && far(v.x, v.y, v.z) < wall);
  wall = Infinity; fly(c, 0.02, 1); assert.ok(c.t < 0.9); fly(c, 0.02, 100); assert.equal(c.t, 1);
  wall = 0.6; fly(c, 0.02, 1); assert.equal(c.t, 0);
});

test('only the drawing sees it', () => {
  const c = new FlightCamera(() => true), cam = camera();
  assert.equal(c.apply(cam), false); fly(c, 0.02, 100);
  assert.equal(c.apply(cam), true); assert.ok(c.figure && cam.position.x !== eye.x);
  c.apply(cam); c.restore(cam); c.restore(cam); // twice is no second step
  assert.deepEqual([cam.position.x, cam.position.y, cam.position.z, cam.rotation.x, cam.rotation.y], [3, 20, -5, 0.2, 1]);
  assert.equal(c.figure, false);
});
