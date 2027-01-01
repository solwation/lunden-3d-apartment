// #3554: Lunden's duck behaviour on Realism Foundry 3D's mallards: bills that meet, waterline, every behaviour without jumps.
// node --test tools/duckfiguretest.mjs   (three 0.170 in node_modules, or THREE_DIR)
import test from 'node:test';
import assert from 'node:assert/strict';
import { register } from 'node:module';
import { pathToFileURL } from 'node:url';
if (process.env.THREE_DIR) register('data:text/javascript,' + encodeURIComponent(`const url=${JSON.stringify(pathToFileURL(process.env.THREE_DIR + '/build/three.module.js').href)};export const resolve=(s,c,n)=>s==='three'?{url,shortCircuit:true}:n(s,c);`));
const { Box3, Vector3 } = await import('three');
const { duck } = await import('../src/foundry-duck.js');
const { DuckFigure, figureTarget } = await import('../src/duckfigure.js');
const { DuckActivity } = await import('../src/duckmotion.js');
const { DUCKS, DUCK_MODEL, DUCK_MOTION } = await import('../src/config.js');

const birds = ['drake', 'hen'].map(bird => duck({ bird, detail: 'light', size: DUCK_MODEL.size }));
const still = { x: 0, z: 0, yaw: 0, swimming: false, moving: false, kissing: false, sleeping: false, eating: 0, female: false };
function points(d) {
  d.root.updateMatrixWorld(true); const mesh = d.root.getObjectByProperty('isMesh', true), p = mesh.geometry.attributes.position, out = []; mesh.skeleton.update();
  for (let i = 0; i < p.count; i++) out.push(mesh.applyBoneTransform(i, new Vector3().fromBufferAttribute(p, i)));
  return out;
}
/** Every point of bird `d` after `seconds` of a behaviour, over its own place (b.y). */
function shown(d, b, activity = null, seconds = 1) {
  const f = new DuckFigure(1);
  for (let t = 0; t < seconds; t += 1 / 60) { if (activity) activity.t = Math.min(activity.dur, t); f.update(1 / 60, b, activity); }
  d.setPose(f.pose);
  return points(d).map(v => v.setY(v.y + f.lift));
}
const top = (list, axis) => list.reduce((a, b) => (b[axis] > a[axis] ? b : a));

test('the mates\' bills meet where DUCK_MODEL.bill says, on land and in the water', () => {
  for (const swimming of [false, true]) {
    const [m, f] = birds.map(d => top(shown(d, { ...still, kissing: true, swimming }), 'z'));
    assert.ok(Math.abs(m.z + f.z - 2 * DUCK_MODEL.bill.z) < .004, `together ${m.z + f.z}`);
    assert.ok(Math.abs(m.y - f.y) < DUCK_MODEL.bill.halfY, `side by side ${m.y} ${f.y}`);
    for (const v of [m, f]) assert.ok(Math.abs(v.y - DUCK_MODEL.bill.y) < .012, `height ${v.y}`);
  }
});

test('a still bird stands on the ground or lies half in the water, at a real mallard\'s size', () => {
  for (const d of birds) {
    const land = new Box3().setFromPoints(shown(d, still)), size = land.getSize(new Vector3());
    assert.ok(Math.abs(land.min.y) < .008, `feet at ${land.min.y}`);
    assert.ok(size.z > .5 && size.z < .68, `length ${size.z}`);
    const water = shown(d, { ...still, swimming: true }), body = water.filter(v => v.y > DUCKS.habitat.sink).length;
    assert.ok(Math.min(...water.map(v => v.y)) < DUCKS.habitat.sink - .03 && body > water.length * .5, 'the breast is in the water and most of the bird over it');
  }
});

test('feeding under water reaches under it, sleeping tucks the bill, and a take-off goes up and down', () => {
  const [d] = birds, sink = DUCKS.habitat.sink, at = (kind, side, seconds, b) => { const a = new DuckActivity(1); a.start(kind); Object.assign(a, { dur: 4, side }); return shown(d, b, a, seconds); };
  const swim = { ...still, swimming: true };
  for (const side of [1, -1]) { at('dabble', side, 2, swim); const head = d.joints.Jaw.getWorldPosition(new Vector3()).y + sink; assert.ok(head < sink - .03, `head under the surface (${side}: ${head.toFixed(3)})`); }
  assert.ok(top(at('dabble', -1, 2, swim), 'y').y > sink + .2, 'tail up');
  const asleep = shown(d, { ...still, sleeping: true }, null, 5);
  assert.ok(top(asleep, 'z').z < DUCK_MODEL.bill.z - .08 && top(asleep, 'y').y < .32, 'bill on the back, body down');
  const heights = [0, .25, .5, .75, 1].map(u => figureTarget(swim, { kind: 'takeoff', t: u * 2, dur: 2 }).lift);
  assert.ok(heights[0] === 0 && Math.abs(heights[2] - DUCK_MOTION.takeoff.lift) < 1e-9 && heights[4] < 1e-6, heights.join());
});

test('whatever a bird changes to, no part of it jumps', () => {
  const [d] = birds, f = new DuckFigure(3), a = new DuckActivity(3), b = { ...still };
  let last = null, worst = 0, where = '';
  const run = (seconds, change = {}) => {
    Object.assign(b, change);
    for (let t = 0; t < seconds; t += 1 / 60) {
      if (a.kind) { a.t += 1 / 60; if (a.t >= a.dur) a.stop(); }
      if (b.moving) b.z += (b.swimming ? DUCKS.swimSpeed : DUCKS.speed) / 60;
      if (b.eating) b.eating = Math.max(0, b.eating - 1 / 60);
      d.setPose(f.update(1 / 60, b, a)); d.root.updateMatrixWorld(true);
      // feet, head and body; the wings beat far faster than this
      const now = ['Hips', 'Head', 'FootLeft', 'FootRight'].map(n => d.joints[n].getWorldPosition(new Vector3()).setY(d.joints[n].getWorldPosition(new Vector3()).y + f.lift));
      if (last) now.forEach((v, i) => { const far = v.distanceTo(last[i]); if (far > worst) { worst = far; where = [['Hips', 'Head', 'FootLeft', 'FootRight'][i], a.kind, +a.t.toFixed(2), b.moving, b.swimming].join(' '); } });
      last = now;
    }
  };
  run(1); run(1, { moving: true }); run(1, { moving: false }); run(1, { swimming: true }); run(1, { moving: true }); run(1, { moving: false });
  for (const kind of ['dabble', 'preen', 'shake', 'takeoff']) { a.start(kind); run(a.dur + .5); }
  run(1, { swimming: false }); run(DUCKS.eat + .5, { eating: DUCKS.eat }); run(3, { sleeping: true }); run(1.5, { sleeping: false }); run(1, { kissing: true }); run(1, { kissing: false });
  assert.ok(worst < .07, `a peck is the fastest: largest step ${worst.toFixed(3)} m in a frame: ${where}`);
  assert.ok(Object.values(f.pose).every(Number.isFinite));
});
