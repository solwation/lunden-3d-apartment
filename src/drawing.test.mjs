// #3503: the drawing paper goes where its desk goes, on a stand-in desk.   node --test src/drawing.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import * as T from 'three';
import { DRAWING as D, FURNITURE, LEVELS } from './config.js';

const ctx = new Proxy({}, { get: (o, k) => o[k] ?? (k === 'getImageData' ? () => ({ data: [] }) : () => {}), set: (o, k, v) => { o[k] = v; return true; } });
globalThis.document ??= { createElement: () => ({ getContext: () => ctx, toDataURL: () => '' }) };
globalThis.localStorage ??= { getItem: () => null, setItem() {} };
const { Drawing } = await import('./drawing.js');

const item = FURNITURE.find((f) => f.type === 'alex' && f.level === D.level), top = LEVELS[D.level].floor + item.h;
function room() {
  const scene = new T.Scene(), camera = new T.PerspectiveCamera(50, 1.5, 0.01, 50), desk = new T.Group();
  desk.position.set(item.x, LEVELS[D.level].floor, item.z); desk.rotation.y = T.MathUtils.degToRad(item.rot + 180); scene.add(camera, desk);
  const drawing = new Drawing(scene, camera); scene.updateMatrixWorld(true);
  return { scene, camera, desk, drawing };
}
const near = (v, a) => assert.ok(Math.hypot(v.x - a[0], v.y - a[1], v.z - a[2]) < 1e-6, `${v.toArray()} is ${a}`);
const el = { getBoundingClientRect: () => ({ left: 0, top: 0, width: 900, height: 600 }) };
/** In drawing mode, where the middle and the right of the screen are on the sheet. */
function aims({ camera, drawing }) {
  drawing.begin(); drawing.update(1);
  const mid = drawing.pixelAt(450, 300, el), right = drawing.pixelAt(600, 300, el);
  drawing.active = false; camera.position.set(0, 0, 0); camera.rotation.set(0, 0, 0);
  return { mid, right };
}
const centred = ({ mid, right }) => {
  assert.ok(mid && Math.abs(mid.x - D.px / 2) < 1 && Math.abs(mid.y - D.px * D.h / D.w / 2) < 1, JSON.stringify(mid));
  assert.ok(right.x > mid.x + 50 && Math.abs(right.y - mid.y) < 1, 'the sheet is the right way up'); };

test('lying on its desk changes nothing where the desk stands', () => {
  const r = room(); r.drawing.lieOn(r.desk);
  near(r.drawing.spot, [D.x, top + 0.002, D.z]); near(r.drawing.view.pos, [D.x, top + 0.002 + D.eye, D.z]);
  assert.ok(Math.abs(r.drawing.view.yaw) < 1e-6); centred(aims(r));
});

test('the desk moved, turned and raised has the paper along, and it can be drawn on there', () => {
  const r = room(), { desk, drawing } = r; drawing.lieOn(desk);
  const local = desk.worldToLocal(drawing.spot);
  for (const [x, y, z, turn] of [[4, 3.25, 2, Math.PI / 2], [1, 3.4, 3, 0.3], [2, 3.25, 1.2, -2.5]]) {
    desk.position.set(x, y, z); desk.rotation.y = turn; r.scene.updateMatrixWorld(true);
    near(drawing.spot, desk.localToWorld(local.clone()).toArray()); centred(aims(r));
  }
});

test('the desk in Förrådet has the paper with it', () => {
  const { desk, drawing } = room(); drawing.lieOn(desk); desk.visible = false;
  let seen = true; for (let o = drawing.paper; o; o = o.parent) seen &&= o.visible;
  assert.equal(seen, false);
});

test('a desk moved while someone draws: the view goes along', () => {
  const r = room(), { desk, drawing, camera } = r; drawing.lieOn(desk); drawing.begin(); drawing.update(1);
  desk.position.x += 1; drawing.update(0.1);
  near(camera.position, [D.x + 1, top + 0.002 + D.eye, D.z]); assert.ok(drawing.pixelAt(450, 300, el));
});
