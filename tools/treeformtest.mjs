// #2131, #3585: node --test tools/treeformtest.mjs  (the site's trees: src/treeform.js, src/treegrow.js, src/sitetrees.js): deterministic species
// and stands, the species mix, how high and wide the grown trees become, what the months dress them in, the packing per distance, and the
// older trunk geometry that the weeping trees still use. Function-level checks only; no browser.
import test from 'node:test';
import assert from 'node:assert/strict';
import * as T from 'three';

const ctx = (canvas) => new Proxy({ canvas }, { get: (t, k) => k in t ? t[k] : k === 'getImageData' ? (x, y, w, h) => ({ data: new Uint8ClampedArray(w * h * 4) })
  : k === 'createLinearGradient' || k === 'createRadialGradient' ? () => ({ addColorStop() {} }) : () => {}, set: (t, k, v) => { t[k] = v; return true; } });
globalThis.document ??= { createElement: () => { const c = { width: 1, height: 1 }; c.getContext = () => ctx(c); return c; } };

const { TREE_FORM: TF, SITE_TREES: ST } = await import('../src/config.js');
const F = await import('../src/treeform.js');
const { trunkGeometry } = await import('../src/foliage.js');
const { SiteTrees, dressOf, leafColour, limbChains, treeLimbs } = await import('../src/sitetrees.js');
const { growTree, buffersOf } = await import('../src/treegrow.js');
const { lodCamera } = await import('../src/lod.js');

const grid = (kind, n = 400) => Array.from({ length: n }, (_, i) => ({ x: -200 + (i % 20) * 17.3, z: 40 + Math.floor(i / 20) * 13.1, y: -2, s: 1.4, kind }));
const SPECIES = Object.keys(ST.forms);

test('species and stands are deterministic and come from the position alone', () => {
  for (const kind of ['tree', 'big', 'birch', 'young']) for (const t of grid(kind, 40)) assert.deepEqual(F.treeStand(t), F.treeStand({ ...t }));
  assert.equal(F.treeStand({ ...grid('tree')[0] }, true).species, 'cherry'); assert.notEqual(F.treeStand({ ...grid('big')[0] }, true).species, 'cherry');
  assert.deepEqual(F.trunkLayout('bark'), F.trunkLayout('bark'));
});

test('the species mix: every site kind draws its species, ordinary and big trees a mix close to TREE_FORM.mix', () => {
  for (const kind of ['tree', 'big']) {
    const count = {}; for (const t of grid(kind)) { const s = F.treeSpecies(kind, t.x, t.z); count[s] = (count[s] ?? 0) + 1; }
    for (const [name, share] of Object.entries(TF.mix[kind])) assert.ok(Math.abs(count[name] / 400 - share) < 0.09, `${kind} ${name}: ${count[name]}`);
  }
  assert.ok(grid('birch', 30).every((t) => F.treeSpecies('birch', t.x, t.z) === 'birch'));
  assert.ok(grid('young', 30).every((t) => F.treeSpecies('young', t.x, t.z) === 'youngMaple'));
});

test('every tree is as high and wide as its kind and species, each a little its own, and leans no more than its species may', () => {
  for (const kind of ['tree', 'big', 'birch', 'young']) {
    const heights = new Set();
    for (const t of grid(kind, 200)) {
      const st = F.treeStand(t), [h, r] = ST.size[kind][st.species], tree = new SiteTrees({ grow: () => new Promise(() => {}) }).add({ ...st });
      assert.ok(Math.abs(st.height / (h * t.s) - 1) <= ST.jitter && Math.abs(st.r / (r * t.s) - 1) <= ST.jitter && st.lean <= ST.lean[st.species] + 1e-9);
      assert.ok(Math.abs(tree.r / st.r - 1) < 0.45, `${kind} ${st.species}: crown ${tree.r.toFixed(2)} of ${st.r.toFixed(2)} m`);
      const sx = Math.hypot(...tree.matrix.elements.slice(0, 3)), sy = Math.hypot(...tree.matrix.elements.slice(4, 7));
      assert.ok(sx / sy >= ST.squeeze[0] - 1e-9 && sx / sy <= ST.squeeze[1] + 1e-9, 'not drawn out of shape');
      heights.add(st.height.toFixed(4));
    }
    assert.ok(heights.size > 190);
  }
  const narrow = new SiteTrees({ grow: () => new Promise(() => {}) }).add({ ...F.treeStand(grid('tree')[0]), room: 1.2 });
  assert.ok(narrow.edge <= 1.2 + 1e-9, 'a crown keeps clear of the house beside it (#1083)');
});

test('the grown trees: their reach and edge are what the config says, in budget per level, and the one-mesh levels keep wood and cards apart', () => {
  const budget = { light: 9000, far: 1250, distant: 360 };
  for (const species of SPECIES) for (const detail of ['light', 'far', 'distant']) {
    const made = growTree({ species, form: ST.forms[species], detail, season: 'summer' }), H = ST.forms[species].height, tris = detail === 'light' ? (made.wood.index.length + made.leaves.index.length) / 3 : made.mesh.index.length / 3;
    assert.ok(tris < budget[detail], `${species} ${detail}: ${tris}`);
    if (detail === 'light') {
      const p = made.leaves.position, r = []; for (let i = 0; i < p.length; i += 3) r.push(Math.hypot(p[i], p[i + 2])); r.sort((x, y) => x - y);
      assert.ok(Math.abs(r[Math.floor(r.length * 0.9)] / H - ST.reach[species]) < 0.03, `${species}: reach ${(r[Math.floor(r.length * 0.9)] / H).toFixed(3)}`);
      assert.ok(Math.abs(r[r.length - 1] / H - ST.edge[species]) < 0.03, `${species}: edge ${(r[r.length - 1] / H).toFixed(3)}`);
    } else {
      const { mesh, leafStart } = made, first = Math.min(...mesh.index.slice(leafStart));
      assert.ok(first % 4 === 0 && Math.max(...mesh.index.slice(0, leafStart)) < first && mesh.uv[0] === -1 && mesh.uv[first * 2] >= 0);
      assert.equal((mesh.index.length - leafStart) % 6, 0);
    }
    assert.ok(buffersOf(made).every((b) => b instanceof ArrayBuffer) && new Set(buffersOf(made)).size === buffersOf(made).length, 'every buffer can be handed over');
  }
});

test('the months: bare in winter, flowers on cherries only, green summers, warm autumns, each tree a little its own', () => {
  assert.deepEqual([1, 3, 4, 7, 10, 12].map((m) => dressOf('oak', m)), ['bare', 'bud', 'spring', 'summer', 'autumn', 'bare']);
  assert.ok(SPECIES.every((s) => (dressOf(s, 5) === 'blossom') === (s === 'cherry')));
  const own = (v) => ({ r1: v, r2: v, r3: v, r4: v }), hsl = {};
  for (const s of SPECIES) {
    const h = (m, v) => leafColour(s, m, own(v)).getHSL({}).h;
    for (const v of [0, 0.5, 1]) { assert.ok(h(7, v) > 0.22 && h(7, v) < 0.42, `${s} is green in July (${h(7, v).toFixed(2)})`); assert.ok(h(10, v) < 0.2 || h(10, v) > 0.94, `${s} is warm in October (${h(10, v).toFixed(2)})`); }
    assert.ok(leafColour(s, 7, own(0)).getHex() !== leafColour(s, 7, own(1)).getHex());
  }
});

test('the packing: near trees at the near level, each tree at a level that covers its distance, off-view trees only near', async () => {
  const site = new SiteTrees({ grow: (job) => Promise.resolve(growTree({ ...job, pictures: {} })) });
  for (const t of grid('tree', 200)) site.add({ ...F.treeStand(t), r1: 0.5, r2: 0.5, r3: 0.5, r4: 0.5 });
  const camera = new T.PerspectiveCamera(70, 1.6, 0.05, 400); camera.position.set(-60, 0, 100); camera.updateMatrixWorld();
  lodCamera.value.copy(camera.position);
  site.view = { camera, dir: camera.getWorldDirection(new T.Vector3()), frustum: new T.Frustum().setFromProjectionMatrix(new T.Matrix4().multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse)) };
  await site.setMonth(7); await site.ready;
  assert.equal(site.month, 7);
  let drawn = 0;
  for (const s of site.species.values()) for (const t of s.trees) {
    const d = Math.hypot(t.x + 60, t.y, t.z - 100), on = Object.entries(s.levels).filter(([, l]) => l.list.includes(t)).map(([n]) => n); drawn += on.length > 0;
    if (on.length) assert.ok(on.includes(d < ST.zones.far[0] ? 'light' : d > ST.zones.far[1] && d < ST.zones.distant[0] ? 'far' : d > ST.zones.distant[1] ? 'distant' : on[0]), `${d.toFixed(1)} m: ${on}`);
    for (const l of Object.values(s.levels)) if (l.only.includes(t)) assert.ok(d < ST.shade[0] + 12);
  }
  assert.ok(drawn > 20 && drawn < 190, `${drawn} in view`);
  for (const s of site.species.values()) for (const l of Object.values(s.levels)) for (const m of l.meshes) { assert.equal(m.count, l.held); m.onBeforeRender(null, null, null); assert.equal(m.count, l.held); site.eye = camera; m.onBeforeRender(null, null, camera); assert.equal(m.count, l.inView); }
  const before = site.species.get('oak').levels.light.meshes.map((m) => m.uuid);
  await site.setMonth(11);
  assert.deepEqual(site.species.get('oak').levels.light.meshes.map((m) => m.uuid), before, 'the meshes stay when the month changes');
  const leaves = site.species.get('oak').levels.light.meshes[1].geometry; assert.ok(Math.abs(leaves.drawRange.count / leaves.index.count - ST.cover[11]) < 0.01, 'half the leaves have fallen in November');
});

test('the older trunk geometry (weeping trees, understory twigs): triangles on desktop and phone; the far trunk stays the 14-triangle LOD', () => {
  for (const bark of ['bark', 'birch']) {
    assert.ok(F.trunkTriangles(bark) <= TF.budget.trunk[0], `${bark} ${F.trunkTriangles(bark)}`);
    assert.ok(F.trunkTriangles(bark, true) <= TF.budget.trunk[1], `${bark} phone ${F.trunkTriangles(bark, true)}`);
    // more branch orders than before (#679's trunk had the stem, a leader and three limbs, two forked: 46 triangles)
    assert.ok(new Set(F.trunkLayout(bark).map((l) => l.order)).size === 4 && F.trunkLayout(bark).filter((l) => l.order).length > 20);
    assert.equal(new Set(F.trunkLayout(bark, true).map((l) => l.order)).size, 3);
    assert.equal(trunkGeometry(false, bark).attributes.position.count / 3, F.trunkTriangles(bark));
  }
  assert.equal(F.trunkTriangles('bark', false, true), TF.budget.farTrunk[0]);
  assert.equal(F.trunkTriangles('bark', true, true), TF.budget.farTrunk[1], 'phones keep the #1958 far trunk');
  assert.equal(trunkGeometry(true).attributes.position.count / 3, TF.budget.farTrunk[0]);
  assert.ok(F.farTrunkLayout().every((l) => F.trunkLayout('bark').some((n) => n.a.join() === l.a.join() && n.b.join() === l.b.join())), 'far limbs follow the near ones (no jump at the hand-over)');
  assert.equal(trunkGeometry(true), trunkGeometry(true, 'birch'), 'one far trunk for both bark kinds (#1958)');
  // birches droop: their finest twigs end below where they start; bark trees reach up
  const dy = (bark) => F.trunkLayout(bark).filter((l) => l.order === 3).map((l) => l.b[1] - l.a[1]);
  assert.ok(dy('birch').every((v) => v < 0) && dy('bark').every((v) => v > 0));
});

test('the limbs: a trunk from the foot up and main limbs that leave it, in the world', async () => {
  const site = new SiteTrees({ grow: (job) => Promise.resolve(growTree(job)) }), tree = site.add({ ...F.treeStand({ x: 12.5, y: -1, z: 140.2, s: 1.6, kind: 'tree' }) });
  site.start(); await site.bones;
  const { stem, limbs } = treeLimbs(tree, site), on = (p) => Math.min(...stem.pts.map((q) => Math.hypot(p.x - q.x, p.y - q.y, p.z - q.z)));
  assert.ok(Math.hypot(stem.pts[0].x - 12.5, stem.pts[0].z - 140.2) < 1e-6 && Math.abs(stem.pts[0].y + 1 + ST.sink) < 1e-6, 'the trunk starts at the foot');
  assert.ok(stem.pts.at(-1).y > -1 + tree.height * 0.45 && limbs.length >= 4);
  for (const l of limbs) assert.ok(on(l.pts[0]) < 0.12 && l.r[0] > l.r.at(-1) && l.r.every((v) => v > 0), 'a limb leaves the trunk and tapers');
  for (const s of SPECIES) assert.ok(limbChains(growTree({ species: s, form: ST.forms[s], bones: true }).skeleton).limbs.length >= (s === 'youngMaple' ? 2 : 4), s);
});
