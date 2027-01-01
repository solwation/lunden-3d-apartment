// #3526: Foundry's bicycle in the game (src/bikemodel.js): its places against what the rides use, its turning parts and its budget.
// node --test tools/bikemodeltest.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import * as THREE from 'three';
import { bikeKit, bikeSolid, bikeSpokes, bikeFleet, bikeStall, bikeRail, bikeNose, bikePartMatrices, spokeMaterial } from '../src/bikemodel.js';
import { bicycleRack } from '../src/realism-foundry-3d/bicycle.js';
import { newBikeRide, stepBikeRide, bikeGrip, bikeFoot, bikeSeat } from '../src/bikeride.js';
import { BICYCLE as B, BICYCLE_GRIP as G, BIKE_MODEL as M, BIKE_RIDE as R } from '../src/config.js';

const near = (a, b, off = 1e-3, what = '') => { const gap = Math.hypot(...a.map((v, i) => v - b[i])); assert(gap <= off, `${what} ${a} is ${gap} m from ${b}`); };
const turned = (ride, part, steered, p) => new THREE.Vector3(...p).applyMatrix4(bikePartMatrices(ride)[2 * part + steered]).toArray();
const triangles = (g) => (g.index?.count ?? g.attributes.position.count) / 3;
const { pivots, places } = bikeKit(), rest = newBikeRide();

test('the hands, the steering axis, the pedals and the wheels of the rides are the model\'s own', () => {
  const [x, y, z] = places.hands.right; near([x + M.x, y, Math.abs(z)], [G.x, G.y, G.z], 1e-3, 'grip');
  const { at: [ax, ay], axis: [kx, ky] } = pivots.steer; near(R.steerAt, [ax, ay], 1e-3, 'steering'); near(R.steerAxis, [kx, ky], 1e-3, 'axis');
  near([R.pedals.z, R.pedals.arm, R.pedals.x], [pivots.crank[0], places.crank.arm, Math.abs(places.feet.left[2])], 1e-3, 'pedals');
  assert(R.pedals.y > pivots.crank[1] && R.pedals.y < pivots.crank[1] + 0.12, 'the ankle stands over the pedal');
  assert(Math.abs(R.wheelRadius - places.wheelRadius) < 1e-6);
  assert(Math.abs((pivots.rear[0] + pivots.front[0]) - (B.wheelRear + B.wheelFront)) < 0.002, 'the contacts and the wheels share their middle');
  const { hip } = bikeSeat(0); near([hip[1], hip[0]], [places.saddle[0] + M.x, places.saddle[1]], 0.07, 'hip over the saddle');
});

test('the turning model and the figure agree: grips, feet and level pedals', () => {
  for (const steer of [0, R.steerMax, -R.steerMax]) for (const side of [1, -1]) {
    const [x, y, z] = turned({ ...rest, steer }, 0, 1, [G.x, G.y, -side * G.z]); near(bikeGrip(side, steer), [-z, y, x], 1e-3, `grip ${side} at ${steer}`);
  }
  for (const crank of [0, -1, -2.5, -4]) for (const [side, part, at] of [[1, 4, pivots.left], [-1, 5, pivots.right]]) {
    const [x, y] = turned({ ...rest, crank }, part, 0, [...at, 0]), foot = bikeFoot(side, crank); near([foot[2], foot[1]], [x, y + R.pedals.y - pivots.crank[1]], 2e-3, `foot ${side} at ${crank}`);
    near(turned({ ...rest, crank }, part, 0, [at[0] + 0.05, at[1], 0]), [x + 0.05, y, 0], 1e-6, 'the pedal stays level');
  }
});

test('forward travel carries the top of the wheels, the crank and the upper pedal forward together', () => {
  const s = newBikeRide(); for (let i = 0; i < 6; i++) stepBikeRide(s, 1 / 60, 4, 0, 0);
  for (const [name, part, steered] of [['rear', 1, 0], ['front', 2, 1]]) assert(turned(s, part, steered, [pivots[name][0], 0.68, 0])[0] > pivots[name][0], name);
  const [right, left] = [5, 4].map((part) => turned(s, part, 0, [...pivots[part === 5 ? 'right' : 'left'], 0]));
  assert(right[1] > left[1] && right[0] > pivots.crank[0] && left[0] < pivots.crank[0]);
});

test('every vertex that turns is where its part is, and only the front end steers', () => {
  const g = bikeSolid(0x336699), { position: p, cyclePart: c } = g.attributes, seen = new Set();
  for (let i = 0; i < p.count; i++) {
    const part = c.getX(i), steers = c.getY(i), x = p.getX(i), y = p.getY(i); seen.add(`${part}${steers}`);
    if (part === 1 || part === 2) { const [hx, hy] = part === 1 ? pivots.rear : pivots.front; assert(Math.hypot(x - hx, y - hy) < 0.3501); assert.equal(steers, part - 1); }
    if (part === 4 || part === 5) { const [px, py] = part === 4 ? pivots.left : pivots.right; assert(Math.hypot(x - px, y - py) < 0.06 && Math.sign(p.getZ(i)) === (part === 5 ? 1 : -1)); }
    if (steers) assert(x > 0.1, `a steered vertex at ${x}`);
  }
  assert.deepEqual([...seen].sort(), ['00', '01', '10', '21', '30', '40', '50']);
  assert(new THREE.Box3().setFromBufferAttribute(p).min.y > -1e-3, 'on the ground');
});

test('no heavier than the bicycle it replaced, and the yard in three draws', () => {
  const near1 = triangles(bikeSolid(0)) + triangles(bikeSpokes()), far = triangles(bikeSolid(0, 0)) + triangles(bikeSpokes(0));
  assert(near1 <= 2424, `near ${near1}`); assert(far <= 800, `far ${far}`); assert(triangles(bikeStall()) <= 270 && triangles(bikeStall(0)) <= 110);
  const { meshes } = bikeFleet(4); assert.equal(meshes.length, 3); for (const m of meshes) assert(m.isInstancedMesh && m.count === 4 && !Array.isArray(m.material));
  const spokes = spokeMaterial(new THREE.MeshBasicMaterial()); assert(spokes.map && spokes.forceSinglePass && !spokes.depthWrite, 'one draw a wheel pair, behind nothing');
});

test('a parked bicycle stands with its front wheel between the hoops of its stall', () => {
  const box = new THREE.Box3().setFromBufferAttribute(bikeStall().attributes.position), at = bicycleRack({ detail: 'low' }).wheel?.[0] ?? 0;
  assert(box.min.x < bikeNose() + at + 0.35 && box.max.x > bikeNose() - 0.35 && box.min.z < -0.02 && box.max.z > 0.02 && box.max.y < 0.7);
  const rail = new THREE.Box3().setFromBufferAttribute(bikeRail(3).attributes.position); assert(Math.abs(rail.max.z - rail.min.z - 3) < 1e-6 && rail.min.y > -1e-3);
});

test('the game has no bicycle of its own any more', () => {
  assert(!fs.existsSync(new URL('../models/bicycle.glb', import.meta.url)));
  for (const file of fs.readdirSync(new URL('../src', import.meta.url))) if (file.endsWith('.js'))
    assert(!/bikeGeometry|standGeometry|bikeSpokeTexture|loadBicycleModel|bikeVertexParts/.test(fs.readFileSync(new URL(`../src/${file}`, import.meta.url), 'utf8')), file);
});
