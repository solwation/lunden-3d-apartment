// #3521: the piece in hand in Möblera om as lines, red where it cannot stand. node --test tools/ghostlines.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import * as T from 'three';
const store = new Map();
globalThis.localStorage = { getItem: (k) => store.get(k) ?? null, setItem: (k, v) => store.set(k, String(v)), removeItem: (k) => store.delete(k) };
globalThis.document = { addEventListener() {}, hidden: false }; globalThis.addEventListener ??= () => {}; globalThis.location ??= { search: '', hostname: 'localhost', pathname: '/' };
const { edgesOf, GhostLines } = await import('../src/ghostlines.js'), { Rearrange } = await import('../src/rearrange.js'), { LEVELS, REARRANGE } = await import('../src/config.js');

const box = (w, h, d, x, y, z) => { const m = new T.Mesh(new T.BoxGeometry(w, h, d), new T.MeshStandardMaterial()); m.geometry.translate(0, h / 2, 0); m.position.set(x, y, z); return m; };
const near = (a, b, off = 0.06) => a.every((n, i) => Math.abs(n - b[i]) <= off);

/** A room: x 0…7, z 0…13, a wall along x = 1 that the picture hits too. */
function room() {
  const scene = new T.Scene(), camera = new T.PerspectiveCamera(65, 1.5, 0.01, 50), root = new T.Group(), floor = LEVELS[0].floor; scene.add(camera, root);
  const sofa = box(2, 0.8, 1, 4, floor, 6), plant = box(0.2, 0.3, 0.2, 3, floor, 9), picture = box(0.5, 0.5, 0.02, 1.01, floor + 1.5, 6), rug = box(2, 0.01, 1, 4, floor, 11);
  const top = new T.Mesh(new T.PlaneGeometry(1, 1).rotateX(-Math.PI / 2)); top.position.set(5, floor + 0.7, 9); top.userData.surface = floor + 0.7; top.visible = false;
  sofa.userData.footprint = [{ x0: -1, x1: 1, z0: -0.5, z1: 0.5 }]; root.add(sofa, plant, picture, rug, top);
  const piece = (id, object, o = {}) => ({ id, object, level: 0, name: id, item: { type: id }, picture: false, ...o });
  const pieces = { sofa: piece('sofa', sofa), plant: piece('laptop', plant), picture: piece('pictures', picture, { picture: true }), rug: piece('rug', rug) };
  const world = { furniture: { object: root, movable: Object.values(pieces), surfaces: [], segments: [[], []], footprints: [[], []] }, size: { x: 7, z: 13 },
    levels: [{ wallSegments: [[1, 0, 1, 13]] }, { wallSegments: [] }], cupSurfaces: [top], lamps: [], refreshFurniture() {} };
  const wall = { on: true }, marks = { invalidate() {}, hit(from, to) { // the wall x = 1, then the floor
    const at = (t) => from.clone().lerp(to, t), tw = (1 - from.x) / (to.x - from.x), tf = (floor - from.y) / (to.y - from.y), ok = (t) => t > 0 && t <= 1;
    if (wall.on && ok(tw) && !(ok(tf) && tf < tw)) return { point: at(tw), normal: new T.Vector3(1, 0, 0) };
    return ok(tf) ? { point: at(tf), normal: new T.Vector3(0, 1, 0) } : null;
  } };
  const R = new Rearrange({ scene, camera, world, player: { level: 0 }, life: {}, carryables: () => [], marks, busy: () => false }, ''); clearInterval(R.timer); R.unlocked = true; R.enable(true);
  let writes = 0; const write = R.write.bind(R); R.write = (...a) => { writes++; return write(...a); };
  const aim = (x, y, z, from = [4, floor + 1.6, 9]) => { camera.position.set(...from); camera.lookAt(x, floor + y, z); scene.updateMatrixWorld(true); R.update(); };
  const color = () => R.lines.color.color.getHex(), at = () => R.ghost.position.toArray();
  return { R, pieces, aim, color, at, floor, wall, camera, writes: () => writes };
}
const settle = (R) => R.lines.work(1e6);

test('a box has its twelve edges, a rounded one is drawn by its softer bends, and a second time nothing is found again', () => {
  assert.equal(edgesOf(new T.BoxGeometry(1, 2, 3)).length / 6, 12);
  const ball = new T.SphereGeometry(1, 24, 16);
  assert.ok(edgesOf(ball).length > 0); assert.equal(edgesOf(ball), edgesOf(ball));
  const both = edgesOf(new T.BoxGeometry(1, 2, 3, 4, 4, 4)).length / 6; // flat faces show no grid
  assert.equal(both, 48);
  const reference = new T.EdgesGeometry(new T.CylinderGeometry(1, 1, 2, 32), 29).attributes.position.count / 2;
  assert.equal(edgesOf(new T.CylinderGeometry(1, 1, 2, 32)).length / 6, reference);
});

test('instances and the limit', () => {
  const lines = new GhostLines(), g = new T.BoxGeometry(1, 1, 1), many = new T.InstancedMesh(g, null, 3);
  for (let i = 0; i < 3; i++) many.setMatrixAt(i, new T.Matrix4().makeTranslation(i * 2, 0, 0));
  lines.show([{ geometry: g, matrix: new T.Matrix4(), instances: many }]); lines.work(1e6);
  assert.equal(lines.geometry.attributes.position.count / 2, 36);
  lines.geometry.computeBoundingBox(); assert.equal(lines.geometry.boundingBox.max.x, 4.5);
});

test('red lines at the wall, not placeable, then white on the free floor and placed', async () => {
  const { R, pieces, aim, color, at, floor, writes } = room();
  assert.ok(R.begin(pieces.sofa)); settle(R);
  assert.equal(R.lines.geometry.attributes.position.count / 2, 12);
  aim(1, 0.3, 9);
  assert.equal(R.valid, false); assert.ok(R.ghost.visible); assert.equal(color(), REARRANGE.bad); assert.ok(R.lines.children.every((l) => l.visible));
  assert.ok(near(at(), [1, floor, 9]), at().join());
  assert.equal(await R.confirm(), false); assert.equal(await R.act(), false); assert.equal(writes(), 0);
  assert.ok(R.target.blocked && R.target.blockedText);
  aim(4, 0, 6);
  assert.equal(R.valid, true); assert.equal(color(), REARRANGE.good); assert.ok(near(at(), [4, floor, 6]));
  assert.ok(R.ghost.matrixWorld.elements.every((n, i) => Math.abs(n - R.candidate.elements[i]) < 1e-6));
  assert.equal(await R.confirm(), true); assert.equal(writes(), 1);
});

test('no jump between the last white and the first red place, and it turns while red', () => {
  const { R, pieces, aim, at } = room(); R.begin(pieces.sofa);
  let last = null, step = 0, kinds = new Set();
  for (let x = 4; x > 1.05; x -= 0.05) { aim(x, 0, 9.4); if (last) step = Math.max(step, Math.hypot(at()[0] - last[0], at()[2] - last[2])); last = at(); kinds.add(R.valid); }
  assert.equal(kinds.size, 2); assert.ok(step < 0.16, String(step));
  const q = R.ghost.quaternion.clone(); R.rotate(); aim(1.1, 0, 9.4);
  assert.equal(R.valid, false); assert.ok(Math.abs(q.angleTo(R.ghost.quaternion) - Math.PI / 4) < 1e-4);
});

test('nothing under the aim: red, in front, on the floor, within reach', () => {
  const { R, pieces, aim, at, floor, color, camera } = room();
  for (const p of [pieces.sofa, pieces.rug, pieces.plant]) {
    R.begin(p); aim(20, 1.8, 9);
    assert.equal(R.valid, false); assert.equal(color(), REARRANGE.bad); assert.ok(R.ghost.visible);
    const [x, y, z] = at(); assert.ok(near([y, z], [floor, 9])); assert.ok(x > 8 && Math.hypot(x - 4, y - camera.position.y) < REARRANGE.reach + 0.1, String(x)); R.cancel();
  }
});

test('a small thing: white on the table, red and never placed out of reach', () => {
  const { R, pieces, aim, at, floor } = room(); R.begin(pieces.plant);
  aim(5, 0.7, 9); assert.equal(R.valid, true); assert.ok(near(at(), [5, floor + 0.7, 9]));
  aim(1, 1.6, 9); assert.equal(R.valid, false); assert.ok(near(at(), [1, floor, 9]), at().join());
});

test('a picture: white on the wall, red over the floor and in the air, facing who holds it', () => {
  const { R, pieces, aim, at, color, floor, wall } = room(), out = () => new T.Vector3(0, 0, 1).applyQuaternion(R.ghost.quaternion); R.begin(pieces.picture);
  aim(1, 1.5, 9); assert.equal(R.valid, true); assert.equal(color(), REARRANGE.good); const y = at()[1]; assert.ok(Math.abs(y - floor - 1.5) < 0.01);
  aim(2, 0, 9); assert.equal(R.valid, false); assert.equal(color(), REARRANGE.bad); assert.ok(out().x > 0.99, 'still as on the wall it came from');
  aim(1, 0.1, 9); assert.equal(R.valid, false); assert.ok(near(at(), [1, floor + 0.2, 9])); assert.ok(out().x > 0.99);
  wall.on = false; aim(7, 1.6, 9); assert.equal(R.valid, false); assert.ok(out().x < -0.99); assert.ok(at()[0] > 5 && at()[0] < 7.5);
});

test('another storey, and putting it down cleans up', () => {
  const { R, pieces, aim, at } = room(); R.begin(pieces.sofa); settle(R);
  R.player.level = 1; aim(4, LEVELS[1].floor - LEVELS[0].floor, 6, [4, LEVELS[1].floor + 1.6, 9]);
  assert.equal(R.valid, false); assert.ok(near([at()[1]], [LEVELS[1].floor]));
  let gone = 0; R.lines.geometry.addEventListener('dispose', () => gone++);
  R.cancel();
  assert.equal(gone, 1); assert.equal(R.ghost.visible, false); assert.equal(R.ghost.children.length, 0); assert.equal(R.lines.job, null); assert.ok(R.lines.children.every((l) => !l.visible)); assert.ok(pieces.sofa.object.visible);
});

test('#3531: nothing lands behind a wall or a closed door, white or saved', async () => {
  const { R, pieces, aim, color, at, writes } = room(); R.world.levels[0].wallSegments = [[3, 0, 3, 8], [3, 10, 3, 13]];
  for (const p of [pieces.sofa, pieces.rug, pieces.plant]) {
    R.begin(p); aim(1.6, 0, 7, [5, LEVELS[0].floor + 1.6, 7]); // the floor two metres behind the wall
    assert.equal(R.valid, false); assert.equal(color(), REARRANGE.bad); assert.ok(near([at()[0]], [3]), at().join()); assert.equal(await R.confirm(), false); R.cancel();
  }
  const door = { kind: 'swing', glazed: false, object: { position: { y: LEVELS[0].floor } }, segment: () => [3, 8, 3, 10] }, through = () => { aim(1.6, 0, 9, [5, LEVELS[0].floor + 1.6, 9]); return R.valid; };
  R.begin(pieces.rug); assert.equal(through(), true); R.world.doors = [door]; assert.equal(through(), false); door.glazed = true; assert.equal(through(), true);
  assert.equal(writes(), 0);
});

test('#3531: the TV that went through the wall comes back once, and only from there', async () => {
  const { migrateLayout } = await import('../src/layoutmigrations.js'), id = 'f-tv-1-2.61-1.75-0-0', lost = { pos: [4.4, 3.485, 2.7], quat: [0, -Math.SQRT1_2, 0, Math.SQRT1_2], revision: 700 };
  const state = (pos) => ({ revision: 700, pieces: { [id]: { ...lost, pos } }, migrations: { individualPosters: 1, veronaModules: 1, daybedHead: 1, kullen: 1 } });
  const done = migrateLayout(state(lost.pos));
  assert.deepEqual([done.revision, done.pieces[id].pos, done.migrations.lostTv], [701, [2.61, 4.45, 1.75], 1]);
  assert.equal(migrateLayout(done), done); const moved = state([1, 3.25, 2]); assert.equal(migrateLayout(moved), moved);
});
