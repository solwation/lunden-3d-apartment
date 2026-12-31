// #3492: a pot plant as a piece of Möblera om, on stand-in furniture.   node --test tools/plantpieces3492.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import * as T from 'three';
import { Holdable, setHeld } from '../src/holdable.js';
import { PlantPiece, plantPieces } from '../src/plantpieces.js';
import { FurnitureGroups } from '../src/furnituregroups.js';

function room() {
  const scene = new T.Scene(), camera = new T.PerspectiveCamera(); scene.add(camera);
  const table = new T.Group(), top = new T.Mesh(new T.BoxGeometry(1, 0.02, 1)); top.position.y = 0.49; top.userData.surface = 0.5; table.add(top); table.position.set(2, 0, 2); scene.add(table);
  const slot = new T.Group(); table.add(slot); scene.updateMatrixWorld(true);
  const plant = (x, y, z) => {
    const model = new T.Mesh(new T.BoxGeometry(0.1, 0.2, 0.1)); model.geometry.translate(0, 0.1, 0);
    const h = new Holdable(scene, camera, { name: 'blomkrukan', model, home: { pos: new T.Vector3(x, y, z), rot: new T.Euler() }, heldPose: { pos: new T.Vector3(), rot: new T.Euler() }, pick: { pos: new T.Vector3(x, y + 0.1, z), size: [0.1, 0.2, 0.1] } });
    return Object.assign(h, { kind: 'plant', furnitureHome: slot });
  };
  const piece = { id: 'f-table', item: { type: 'table', level: 0 }, object: table, level: 0 }, h = plant(2.2, 0.5, 2.1), sill = Object.assign(plant(5, 0.8, 5), { pot: { sill: 1, k: 0 } });
  const movable = [piece], plants = plantPieces([sill], [h, { kind: 'wine' }], movable); movable.push(...plants);
  const groups = new FurnitureGroups({ furniture: { movable, surfaces: [top] } }, () => [h, sill]);
  scene.updateMatrixWorld(true); for (const p of plants) p.home = p.object.matrixWorld.clone();
  return { scene, piece, table, plants, h, sill, groups, at: (x, y, z) => new T.Matrix4().makeTranslation(x, y, z) };
}
const near = (v, a) => assert.ok(Math.hypot(v.x - a[0], v.y - a[1], v.z - a[2]) < 1e-6, `${v.toArray()} is ${a}`);

test('every plant is a piece with a stable id that the layout server accepts; other things are not', () => {
  const { plants } = room();
  assert.deepEqual(plants.map((p) => p.id), ['f-pot-sill-1-0', 'f-pot-table-0-0']);
  assert.ok(plants.every((p) => p instanceof PlantPiece && /^f-[a-zA-Z0-9.-]{1,100}$/.test(p.id)));
});

test('a plant goes with the furniture its place is on, also while it is in a hand', () => {
  const { groups, piece, plants, h } = room();
  assert.deepEqual(groups.groupFor(piece), [piece, plants[1]]);
  h.take(); assert.deepEqual(groups.groupFor(piece), [piece, plants[1]]); assert.equal(plants[1].inPlace, false);
  h.putBack(); setHeld(null);
});

test('settle moves the place, the plant in it and the box to put it back in; a held plant stays in the hand', () => {
  const { plants: [, p], h, at } = room(), pick = h.backTarget.pickable;
  p.settle(at(1, 0, 3)); near(h.home.pos, [1, 0, 3]); near(h.model.position, [1, 0, 3]); near(pick.getWorldPosition(new T.Vector3()), [1, 0.1, 3]);
  h.take(); p.settle(at(4, 0, 4)); near(h.home.pos, [4, 0, 4]); assert.equal(h.model.parent.isCamera, true);
  h.putBack(); near(h.model.position, [4, 0, 4]); setHeld(null);
});

test('its default place is on its furniture wherever that stands now', () => {
  const { plants: [sill, p], table, piece } = room();
  table.position.set(6, 0, 1); table.updateMatrixWorld(true);
  near(new T.Vector3().setFromMatrixPosition(p.homePose()), [6.2, 0.5, 1.1]); near(new T.Vector3().setFromMatrixPosition(sill.homePose()), [5, 0.8, 5]);
  piece.stored = true; near(new T.Vector3().setFromMatrixPosition(p.homePose()), [2.2, 0.5, 2.1]);
});
