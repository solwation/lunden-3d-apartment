// #3552: what the cats do, on Realism Foundry 3D's model: paws on the floor, noses that meet, belly on the wall, no jumps.
// node --test tools/catfiguretest.mjs   (three 0.170 in node_modules, or THREE_DIR)
import test from 'node:test';
import assert from 'node:assert/strict';
import { register } from 'node:module';
import { pathToFileURL } from 'node:url';
if (process.env.THREE_DIR) register('data:text/javascript,' + encodeURIComponent(`const url=${JSON.stringify(pathToFileURL(process.env.THREE_DIR + '/build/three.module.js').href)};export const resolve=(s,c,n)=>s==='three'?{url,shortCircuit:true}:n(s,c);`));
const THREE = await import('three');
const { BREEDS, createCatPuppet } = await import('../src/cat.js');
const { modelOptions, figurePose, figureStats } = await import('../src/catfigure.js');
const { catNoseShape, poseCatNuzzle } = await import('../src/catnuzzlepose.js');
const { catSteps } = await import('../src/foundry-cat.js');
const { CAT_MODEL, CAT_TAIL_UP, OUTDOOR_CATS } = await import('../src/config.js');

const house = BREEDS.find((b) => b.name === 'huskatt');
async function made(breed = house, coat = breed.coats[0], kitten = false, detail = 'distant') {
  const p = createCatPuppet(breed, coat, kitten); await p.figure.want(detail); p.pose(0); return p;
}
const v = new THREE.Vector3();
function box(p) {
  p.object.updateMatrixWorld(true);
  const b = new THREE.Box3();
  for (const m of p.figure.current.meshes) { m.skeleton.update(); const q = m.geometry.attributes.position; for (let i = 0; i < q.count; i += 3) b.expandByPoint(m.applyBoneTransform(i, v.fromBufferAttribute(q, i)).applyMatrix4(m.matrixWorld)); }
  return b;
}
const settle = (p, set, n = 90) => { for (let i = 0; i < n; i++) { p.atEase(); set(p, i); p.pose(1 / 30); } };

test('every breed and coat is one of the model\'s own', () => {
  const seen = new Set();
  for (const b of BREEDS) for (const c of b.coats) for (const kitten of [false, true]) {
    const o = modelOptions(b, c, kitten); catSteps(o).next(); // (throws for a word the model does not know)
    assert.notEqual(o.coat, 'usual', `${b.name} ${c.name}`); seen.add(`${o.breed}/${o.coat}`);
  }
  assert.ok(seen.size >= BREEDS.length);
});

test('it sits, stands, washes, eats, sleeps and bats with its body on the floor', async () => {
  for (const [b, kitten] of [[house, false], [house, true], [BREEDS.find((x) => x.name === 'maine coon'), false]]) {
    const p = await made(b, b.coats[0], kitten), size = p.figure.size, sits = box(p);
    assert.ok(Math.abs(sits.min.y) < .012, `sits at ${sits.min.y}`);
    settle(p, (c) => { c.wantStand = 1; });
    const stands = box(p); assert.ok(Math.abs(stands.min.y) < .012); assert.ok(stands.max.z > sits.max.z + .02 * size, 'longer on all four');
    settle(p, (c) => { c.wantStand = 1; c.act.eat = 1; });
    p.figure.point('nose', v); assert.ok(v.y < .075 * size && v.y > 0, `the nose at ${v.y} while eating`); assert.ok(box(p).min.y > -.015);
    settle(p, (c) => { c.act.groom = 1; }); assert.ok(box(p).min.y > -.012);
    settle(p, (c) => { c.act.swat = 1; }); assert.ok(box(p).min.y > -.012);
    settle(p, (c) => { c.shut = c.asleep = true; });
    const sleeps = box(p); assert.ok(sleeps.max.y < .27 * size, `curled up ${sleeps.max.y}`); assert.ok(sleeps.min.y > -.012); assert.equal(p.figure.pose.eyes < .01, true);
  }
});

test('walking: the legs go round with the metres, and it stops without a jump', async () => {
  const p = await made(), stride = p.figure.stride(); let last = null, most = 0;
  settle(p, (c) => { c.wantStand = 1; });
  for (let i = 0; i < 120; i++) {
    p.atEase(); p.wantStand = 1; if (i < 60) p.stride(.45 / 60); p.pose(1 / 60); p.object.updateMatrixWorld(true);
    const at = p.figure.current.joints.Head.getWorldPosition(new THREE.Vector3()); if (last) most = Math.max(most, last.distanceTo(at)); last = at;
  }
  assert.ok(stride > .2 && stride < .5); assert.ok(most < .012, `the head moved ${most} m in one frame`);
  assert.ok(Math.abs(p.gaitPhase / (2 * Math.PI) - (.45 / stride) % 1) < .02); assert.ok(p.gaitAmp === 0);
});

test('the X under a raised tail is where the contract says', async () => {
  const cat = await made();
  for (let i = 0; i < 40; i++) { cat.stand = cat.wantStand = cat.tailU = cat.tailUp = 1; cat.pose(.1); }
  const at = cat.parts.butt.position;
  assert.ok(cat.parts.butt.visible && Math.abs(at.y - CAT_TAIL_UP.rump[0]) < .01 && Math.abs(-at.z - CAT_TAIL_UP.rump[1]) < .01, `${at.y} ${at.z}`);
});
test('on a wall the paws and the belly stay outside it, the middle of the body where the cat is', async () => {
  const p = await made(); settle(p, (c) => { c.wantStand = 1; c.act.climb = 1; });
  const b = box(p); assert.ok(b.max.z < .012, `${b.max.z} m into the wall`); assert.ok(b.min.y < -.1 && b.max.y > .1);
});

test('in the arms the chest lies at arm height, whatever its size', async () => {
  for (const kitten of [false, true]) {
    const p = createCatPuppet(house, house.coats[0], kitten, { held: true }); await p.figure.want('distant'); p.pose(0);
    const chest = p.figure.local(p.figure.current.joints.Chest, v.set(0, 0, 0)).y;
    assert.ok(Math.abs(chest - CAT_MODEL.arm * p.figure.size) < 1e-6, `${chest}`);
  }
});

test('a ray finds the cat, and what E offers on it', async () => {
  const cat = createCatPuppet(house, house.coats[0]), offer = { kind: 'cat' };
  Object.assign(cat.figure, { raycast: true, target: offer }); // (as the cat behind the doors, CatSpawner)
  await cat.figure.want('light'); cat.pose(0); cat.object.updateMatrixWorld(true);
  const ray = new THREE.Raycaster(new THREE.Vector3(0, 1.6, .9), new THREE.Vector3(0, .15, 0).sub(new THREE.Vector3(0, 1.6, .9)).normalize());
  const hits = ray.intersectObject(cat.object, true);
  assert.equal(hits[0]?.object.userData.door, offer);
});
test('two noses meet and follow each other', async () => {
  const cats = [];
  for (const b of [house, BREEDS.find((x) => x.name === 'perser')]) { const p = await made(b, b.coats[0]); settle(p, (c) => { c.wantStand = 1; }); cats.push({ puppet: p, group: new THREE.Group() }); }
  cats.forEach((c) => { c.group.add(c.puppet.object); c.nuzzleShape = catNoseShape(c.puppet, c.puppet.figure.current); });
  const N = OUTDOOR_CATS.nuzzle, y = Math.min(...cats.map((c) => c.nuzzleShape.y)), pair = { cats, unit: { x: 1, z: 0 }, point: { x: 0, y, z: 0 }, contact: N.settle + .6 };
  cats.forEach((c, i) => { const side = i ? 1 : -1; c.group.rotation.y = side * -Math.PI / 2; c.group.position.set(side * (c.nuzzleShape.z + c.nuzzleShape.radius), 0, 0); });
  for (const c of cats) { c.puppet.atEase(); poseCatNuzzle(c, pair, N); c.puppet.pose(1 / 60); poseCatNuzzle(c, pair, N); }
  const [a, b] = cats.map((c) => c.puppet.figure.current.nose(new THREE.Vector3()));
  assert.ok(a.distanceTo(b) < .0125 && Math.abs(a.y - y) < 1e-4, `${a.distanceTo(b)} m apart`);
});

test('a still copy is where the cat is, and the bodies are handed on', async () => {
  const p = await made(), q = box(p), still = p.figure.still(), s = new THREE.Box3().setFromObject(still);
  assert.ok(s.min.distanceTo(q.min) < .01 && s.max.distanceTo(q.max) < .01);
  const model = p.figure.current; p.figure.release(); assert.equal(p.figure.current, null);
  const again = createCatPuppet(house, house.coats[0]); await again.figure.want('distant'); assert.equal(again.figure.current, model);
  assert.ok(figureStats().spare <= CAT_MODEL.spare); assert.deepEqual(Object.values(figurePose(again)).filter((x) => !Number.isFinite(x)), []);
});
