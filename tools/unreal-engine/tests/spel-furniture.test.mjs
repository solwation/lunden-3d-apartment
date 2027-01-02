// #3096: SPEL's packed chairs, desk parts, LED lines and emblems, unpacked as Unreal places them, lie where the web draws them.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { COMPUTER_MEDIA as C, PLAYROOM as R } from '../../../src/config.js';
import { computerFurniture } from '../../../src/computerfurniture.js';
import { clubhouseLedPieces } from '../../../src/clubhouseleds.js';
import { clubhouseMeasurements } from '../export-clubhouse.js';
import { clubhouseBlocksMeasurements } from '../export-clubhouse-blocks.js';
import { spelFurniture } from '../spel-furniture.mjs';

const made = JSON.parse(fs.readFileSync(new URL('../spel-furniture.json', import.meta.url), 'utf8'));
const numbers = (text, Type) => { const b = Buffer.from(text, 'base64'); return new Type(b.buffer.slice(b.byteOffset, b.byteOffset + b.length)); };
/** Every triangle of a place in Unreal's world (cm): { points, normal, colour }. */
function placed(model, k) {
  const p = numbers(model.position, Int16Array), n = numbers(model.normal, Int8Array), index = numbers(model.index, Uint16Array), { at, yaw } = model.places[k];
  const c = Math.cos(yaw * Math.PI / 180), s = Math.sin(yaw * Math.PI / 180), turn = ([x, y, z]) => [x * c - y * s, x * s + y * c, z], out = [];
  const three = (a, i, f) => [0, 1, 2].map((j) => a[i * 3 + j] * f);
  let t = 0;
  for (const slot of model.slots) for (let i = 0; i < slot.triangles; i++, t++) {
    const corners = [0, 1, 2].map((j) => index[t * 3 + j]);
    out.push({ points: corners.map((v) => turn(three(p, v, model.step)).map((x, j) => x + at[j])), normal: turn(three(n, corners[0], 1 / 127)), colour: slot.colours[k] });
  }
  return out;
}
const near = (a, b, e) => a.every((x, i) => Math.abs(x - b[i]) <= e);
const key = (q) => q.map((x) => Math.round(x / 2)).join();

test('the file is what the generator makes from the web', () => assert.deepEqual(made, JSON.parse(JSON.stringify(spelFurniture()))));

test('every station has the web\'s triangles at the web\'s places, facing outward in Unreal', () => {
  const stations = C.stations.filter((s) => s.clubhouse), all = computerFurniture(), per = all.length / stations.length, model = made.models[0];
  assert.equal(model.places.length, 4);
  stations.forEach((station, k) => {
    const web = new Map();
    for (const g of all.slice(k * per, (k + 1) * per)) for (let i = 0, p = g.getAttribute('position'); i < p.count; i++) {
      const at = [p.getX(i) * 100, p.getZ(i) * 100, p.getY(i) * 100];
      web.has(key(at)) ? web.get(key(at)).push(at) : web.set(key(at), [at]);
    }
    for (const { points, normal } of placed(model, k)) {
      for (const at of points) {
        const around = []; for (const a of [-1, 0, 1]) for (const b of [-1, 0, 1]) for (const c of [-1, 0, 1]) around.push(...(web.get([Math.round(at[0] / 2) + a, Math.round(at[1] / 2) + b, Math.round(at[2] / 2) + c].join()) ?? []));
        assert(around.some((w) => near(w, at, 0.03)), `${station.id}: no web corner at ${at}`);
      }
      const [a, b, c] = points, u = c.map((x, i) => x - a[i]), v = b.map((x, i) => x - a[i]), cross = [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]];
      const size = Math.hypot(...cross), facing = cross.reduce((sum, x, i) => sum + x * normal[i], 0);
      assert(size < 1e-3 || facing > 0, `${station.id}: a triangle is turned inside out`);
    }
  });
});

test('the LED diamonds and the emblems face the room', () => {
  const inside = placed(made.models[1], 0), x0 = R.x * 100, z0 = R.z * 100, lines = clubhouseLedPieces().filter(({ geometry: g }) => { g.computeBoundingBox(); const b = g.boundingBox; return b.max.z - b.min.z < 1e-4 && b.min.y > 1.9 && b.max.y < 2.5 && b.max.z > 1; });
  const wall = inside.filter((t) => Math.abs(t.normal[1]) > 0.9), boxes = inside.filter((t) => Math.abs(t.normal[0]) > 0.9);
  assert.equal(wall.length, lines.length * 2); assert.equal(wall.length + boxes.length, inside.length); assert(boxes.length >= 16);
  for (const t of wall) assert(t.normal[1] < 0 && t.colour.emissive); // (north, into the room)
  const middle = (Math.min(...boxes.map((t) => t.points[0][0])) + Math.max(...boxes.map((t) => t.points[0][0]))) / 2;
  for (const t of boxes) assert((t.points[0][0] - middle) * t.normal[0] < 0);
  for (const t of inside) for (const p of t.points) assert(Math.abs(p[0] - x0) < 900 && Math.abs(p[1] - z0) < 900 && p[2] > 0 && p[2] < 260);
});

test('what the model replaces only stops the player', () => {
  const rows = [...clubhouseMeasurements().boxes, ...clubhouseBlocksMeasurements().boxes];
  for (const role of ['gamingChairSeat', 'gamingChairBack', 'limeKeyboard']) assert(rows.filter((r) => r.role === role).every((r) => r.hidden === true), role);
  for (const role of ['gamingChairBase', 'gamingKeyboard', 'gamingMat', 'spelLedLine']) assert(!rows.some((r) => r.role === role), role);
});
