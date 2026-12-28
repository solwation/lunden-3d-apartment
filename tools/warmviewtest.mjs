// #3169: exercise real Three layer masks and the startup scheduler without a GPU.
import assert from 'node:assert/strict';
import { pathToFileURL } from 'node:url';
import { WARM } from '../src/config.js';
import { WarmUp } from '../src/warmup.js';
const T = await import(process.env.THREE_DIR ? pathToFileURL(process.env.THREE_DIR + '/build/three.module.js') : 'three');

for (const sliced of [true, false]) {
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
  scene.add(near, far, background, closed, avatar);
  scene.updateMatrixWorld();
  const frustum = new T.Frustum().setFromProjectionMatrix(camera.projectionMatrix);
  let target = null;
  const draws = [], compiled = [], inputs = [];
  const mirror = { isXRRenderTarget: sliced };
  const renderer = {
    info: { programs: [], memory: { textures: 0 } }, shadowMap: {},
    getRenderTarget: () => target, setRenderTarget: value => { target = value; },
    compile(input) { compiled.push(target); inputs.push(input); return new Set(); },
    render() {
      const shown = [];
      scene.traverseVisible(o => {
        if (o.isMesh && camera.layers.test(o.layers) && (!o.frustumCulled || frustum.intersectsObject(o))) shown.push(o);
      });
      draws.push({ target, shown });
    },
  };
  const warm = new WarmUp({ renderer, scene, camera, sliced, lazyHidden: true, mirrorTarget: () => mirror });
  const covered = {}; // #3314: which states keep the view (and loading cover) blocked
  for (let n = 0; n < 100 && !warm.done; n++) { (covered[warm.state + (warm.job?.target ? ' mirror' : '')] ??= warm.blocksView); warm.tick(); await Promise.resolve(); }
  assert.equal(covered.pending, true);
  assert.equal(covered.compiling, true); // the screen's programs compile behind the cover on every device
  assert.equal(covered.draw, true); // #3386: the first draw as well, in slices on every device
  if (!sliced) assert.equal(covered['compiling mirror'], false); // desktops play while the mirror variants compile
  assert.ok(warm.done);
  assert.equal(compiled.includes(mirror), !sliced);
  // #3314: desktops slice the compile too; no stage hands the whole scene to one renderer.compile.
  assert.ok(warm.slicedCompile && inputs.length > 0 && !inputs.includes(scene));
  assert.deepEqual(draws.map(d => d.target), sliced ? [null] : [null, mirror]);
  for (const d of draws) assert.deepEqual(d.shown.map(o => o.id), sliced ? [near.id] : [near.id, body.id]);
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
