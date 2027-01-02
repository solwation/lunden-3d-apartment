// #3169: exercise real Three layer masks and the startup scheduler without a GPU.
import assert from 'node:assert/strict';
import { pathToFileURL } from 'node:url';
import { WARM } from '../src/config.js';
import { WarmUp } from '../src/warmup.js';
const T = await import(process.env.THREE_DIR ? pathToFileURL(process.env.THREE_DIR + '/build/three.module.js') : 'three');

for (const { sliced, compileActiveOnly = false, rest = false } of [
  { sliced: true, compileActiveOnly: true }, // iPhone and touch iPadOS
  { sliced: true, compileActiveOnly: true, rest: true }, // other phones (#3547)
  { sliced: false, compileActiveOnly: true, rest: true }, // desktop (#3547)
  { sliced: false }, // everything behind the cover
]) {
  const scene = new T.Scene(), camera = new T.PerspectiveCamera();
  const mesh = () => new T.Mesh(new T.BoxGeometry(), new T.MeshBasicMaterial());
  const near = mesh(), far = mesh(), background = mesh(), hidden = mesh();
  near.position.z = -4;
  far.position.z = 4;
  background.layers.set(7);
  const closed = new T.Group();
  closed.visible = false;
  closed.add(hidden);
  for (let i = 0; i < WARM.drawObjects; i++) closed.add(hidden.clone());
  const avatar = new T.Group(), body = mesh();
  body.position.z = 4;
  avatar.visible = false;
  avatar.userData.warmDraw = true;
  avatar.add(body);
  const preload = mesh(), focus = mesh();
  preload.visible = false;
  preload.userData.warmDraw = true;
  scene.add(near, far, background, closed, avatar, preload);
  scene.updateMatrixWorld();
  const frustum = new T.Frustum().setFromProjectionMatrix(camera.projectionMatrix);
  let target = null;
  const draws = [], compiled = [], inputs = [], prepared = new Set();
  const mirror = { isXRRenderTarget: sliced };
  const renderer = {
    info: { programs: [], memory: { textures: 0 } }, shadowMap: {},
    getRenderTarget: () => target, setRenderTarget: value => { target = value; },
    compile(input) { compiled.push(target); inputs.push(input); input.traverse(o => prepared.add(o)); return new Set(); },
    render() {
      const shown = [];
      scene.traverseVisible(o => {
        if (o.isMesh && camera.layers.test(o.layers) && (!o.frustumCulled || frustum.intersectsObject(o))) shown.push(o);
      });
      draws.push({ target, shown });
    },
  };
  const warm = new WarmUp({ renderer, scene, camera, sliced, compileActiveOnly, rest, lazyHidden: true,
    compileExtras: o => o === near ? [focus] : [], mirrorTarget: () => mirror });
  if (compileActiveOnly) {
    // The first step after tick() selects the detail layers, before the compile list is built.
    background.layers.enable(0);
    warm.tick();
    background.layers.disable(0);
  }
  const covered = {}; // #3314: which states keep the view (and loading cover) blocked
  for (let n = 0; n < 100 && !warm.done; n++) { (covered[warm.state + (warm.job?.target ? ' mirror' : '')] ??= warm.blocksView); warm.tick(); await Promise.resolve(); }
  assert.equal(covered.pending, true);
  assert.equal(covered.compiling, true); // the screen's programs compile behind the cover on every device
  assert.equal(covered.draw, true); // #3386: the first draw as well, in slices on every device
  if (!sliced) assert.equal(covered['compiling mirror'], false); // desktops play while the mirror variants compile
  assert.ok(warm.done);
  assert.equal(compiled.includes(mirror), !sliced);
  for (const o of [near, far, preload, body]) assert.ok(prepared.has(o));
  assert.equal(prepared.has(focus), !rest); // #3547: the look of a thing aimed at can wait
  for (const o of [background, hidden]) assert.equal(prepared.has(o), !compileActiveOnly);
  if (rest) { // #3547: what was left out follows behind play, nearest first, each slice after the last one is ready
    const away = warm.late.map((o) => o.getWorldPosition(new T.Vector3()).length());
    assert.deepEqual(away, [...away].sort((a, b) => a - b));
    renderer.compile = (input) => { renderer.info.programs.push({}); input.traverse((o) => prepared.add(o)); return new Set(); };
    assert.equal(warm.lateSlice(), true);
    assert.equal(warm.lateSlice(), false, 'the last slice is still compiling');
    for (let n = 0; n < 200 && warm.late.length; n++) { warm.lateSlice(); await Promise.resolve(); await Promise.resolve(); }
    for (const o of [background, hidden, focus]) assert.ok(prepared.has(o));
  } else assert.equal(warm.late.length, 0);
  { // #3595: a heavy material is compiled beside play, for every target, before anything else that is late; in another scene there is nothing to wait for
    const figure = Object.create(near, { material: { value: new T.MeshBasicMaterial() } }), seen = [];
    let done = false, built = false;
    renderer.properties = { get: () => ({ currentProgram: { isReady: () => built } }) };
    renderer.compile = (input) => { const made = new Set(); input.traverse((o) => { seen.push([o, target]); made.add(o.material); }); return made; };
    assert.equal(warm.ready([mesh()]), null);
    warm.ready([figure]).then(() => { done = true; });
    assert.equal(seen.length, 0);
    warm.lateSlice();
    assert.deepEqual(seen, warm.targets.map((t) => [figure, t]));
    await new Promise((r) => setTimeout(r, 40)); assert.equal(done, false, 'its program is not there yet');
    built = true; await new Promise((r) => setTimeout(r, 40)); assert.equal(done, true);
  }
  // #3314: desktops slice the compile too; no stage hands the whole scene to one renderer.compile.
  assert.ok(warm.slicedCompile && inputs.length > 0 && !inputs.includes(scene));
  assert.deepEqual(draws.map(d => d.target), sliced ? [null] : [null, mirror]);
  for (const d of draws) assert.deepEqual(d.shown.map(o => o.id), sliced ? [near.id, preload.id] : [near.id, body.id, preload.id]);
  assert.equal(preload.visible, false);
  assert.equal(avatar.visible, false);
  assert.equal(body.frustumCulled, true);
  assert.equal(background.layers.mask, 1 << 7);
  assert.equal(target, null);
  assert.equal(renderer.shadowMap.needsUpdate, true);
  // A context failure must not leave the camera, mirror avatar or any other slice hidden.
  const previous = {};
  target = previous;
  renderer.render = () => { throw new Error('render failed'); };
  assert.throws(() => sliced ? warm.drawRange(null, [near, far], 0, 1) : warm.drawView(mirror), /render failed/);
  assert.equal(target, previous);
  assert.equal(far.layers.mask, 1);
  assert.equal(avatar.visible, false);
  assert.equal(body.frustumCulled, true);
}
console.log('Startup respects visibility, camera layers and frustum on phone and desktop');
