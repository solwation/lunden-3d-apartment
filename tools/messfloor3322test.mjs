// #3322: floor mess (dust, crumbs at the feet) is drawn on the visible floor, not 1.5 mm over the level's floor height under
// the parquet plate (2 mm), tiles (4 mm) and floor AO overlay (7 mm), and on a shown rug. node --test tools/messfloor3322test.mjs (needs `three` resolvable).
import test from 'node:test';
import assert from 'node:assert/strict';
import * as THREE from 'three';
// (the mess textures are drawn on canvases: a 2d context that ignores every call is enough here)
const stub = new Proxy(function () {}, { get: () => stub, set: () => true, apply: () => stub }), ctx = stub;
globalThis.document ??= { createElement: () => ({ width: 0, height: 0, getContext: () => ctx }) };
const { Mess } = await import('../src/mess.js');
import { LEVELS, LIFE_MESS, FURNITURE } from '../src/config.js';
import { registerRug } from '../src/rugs.js';

const F0 = LEVELS[0].floor, F1 = LEVELS[1].floor, LIFT = LIFE_MESS.floorLift;
const drawnY = (mess, kind, i) => { const m = new THREE.Matrix4(); mess.meshes[kind].getMatrixAt(i, m); return new THREE.Vector3().setFromMatrixPosition(m).y; };
const near = (a, b, what) => assert.ok(Math.abs(a - b) < 1e-6, `${what}: ${a}, want ${b}`);

test('#3322 the lift clears every floor layer (parquet 2 mm, tiles 4 mm, doorway strips 5 mm, AO overlay 7 mm)', () => {
  assert.ok(LIFT >= 0.007 && LIFT < 0.015, `floorLift ${LIFT}`);
});

test('#3322 dust on both levels and crumbs at the feet are drawn above the floor layers; the data keep the floor height', () => {
  const mess = new Mess({ group: new THREE.Group() });
  mess.add('dust', 5, F0, 1, { level: 0, amt: 0.3 });
  mess.add('dust', 2, F1, 3, { level: 1, amt: 0.3 });
  mess.add('crumb', 5, F0, 1.5, { surf: 'floor', level: 0 });
  near(drawnY(mess, 'dust', 0), F0 + LIFT + 0.0015, 'entry level');
  near(drawnY(mess, 'dust', 1), F1 + LIFT + 0.0015, 'upper level');
  near(drawnY(mess, 'crumb', 0), F0 + LIFT + 0.0015, 'crumbs at the feet');
  assert.ok(mess.spots.every((s) => Math.abs(s.y - LEVELS[s.level].floor) < 0.001), 'stored y stays the level floor (save/share/take unchanged)');
  assert.ok(mess.take(5, 1, 0.2, { level: 0, y: F0 }).amount > 0, 'take at the floor height still finds it');
  const saved = mess.save(); mess.load(saved);
  near(drawnY(mess, 'dust', 0), F1 + LIFT + 0.0015, 'a loaded spot is lifted too');
  assert.deepEqual(mess.save(), saved, 'and saves unchanged');
});

test('#3322 a spot keeps its own surface: table crumbs, a stored higher y, a shown rug', () => {
  const mess = new Mess({ group: new THREE.Group() });
  mess.add('crumb', 3, F0 + 0.754, 3, { surf: 'table', level: 0 });
  near(drawnY(mess, 'crumb', 0), F0 + 0.7555, 'a table crumb keeps its own height');
  mess.clear(); mess.add('dust', 5, F0 + 0.02, 1, { level: 0 });
  near(drawnY(mess, 'dust', 0), F0 + 0.0215, 'a spot already stored higher is never lowered');
  const item = FURNITURE.find((it) => it.type === 'rug' && it.level === 0) ?? { type: 'rug', level: 0, x: 1, z: 1, w: 1, d: 1, h: 0.012 };
  const obj = new THREE.Group(); obj.position.set(item.x, F0, item.z); obj.rotation.y = -((item.rot ?? 0) * Math.PI) / 180; obj.updateMatrixWorld(true);
  registerRug(item, obj);
  mess.clear(); mess.add('dust', item.x, F0, item.z, { level: 0 });
  near(drawnY(mess, 'dust', 0), F0 + Math.max(LIFT, item.h + 0.002) + 0.0015, `on the rug (${item.h} m)`);
  obj.visible = false; mess.redraw();
  near(drawnY(mess, 'dust', 0), F0 + LIFT + 0.0015, 'a hidden rug does not lift it');
});
