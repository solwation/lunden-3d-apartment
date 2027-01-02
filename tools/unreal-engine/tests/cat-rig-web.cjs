// #3552: the cats' Unreal export without the editor. Builds the chosen cats' skinned models and clips in a browser exactly as the export does
// (export-courtyard-cat.js catRig), writes each as a GLB, reads it back and checks what the importer and the game rely on: one skeleton
// with the life layer's bones and one nose, every clip with its length and a first key like its last, a body that stays above the ground.
// Then it draws every clip from the file it wrote, as a contact sheet per cat.
//   python3 tools/devserve.py 8193 . ; tools/browsertest.sh node tools/unreal-engine/tests/cat-rig-web.cjs http://localhost:8193 OUT [breed/coat[/kitten]] ...
const fs = require('node:fs'), path = require('node:path'), kit = require('../../testkit.cjs');
const [base = 'http://localhost:8193', out = 'docs/verification/3552', ...rest] = process.argv.slice(2);
const cats = rest.length ? rest : ['huskatt/rödrandig', 'maine coon/brunrandig', 'sphynx/naken', 'huskatt/grå/kitten'];
const page = `<!DOCTYPE html><script type="importmap">{"imports":{"three":"/node_modules/three/build/three.module.js","three/addons/":"/node_modules/three/examples/jsm/"}}</script>
<body style="margin:0"><script type="module">
import * as THREE from 'three';
import { GLTFExporter } from 'three/addons/exporters/GLTFExporter.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { catRig } from '/tools/unreal-engine/export-courtyard-cat.js';
import { CAT_CLIPS } from '/tools/unreal-engine/export-outdoor-cats.js';
import { GROWN_CLIPS, KITTEN_CLIPS } from '/tools/unreal-engine/export-indoor-cats.js';
const W = 200, H = 170, COLS = 7;
window.run = async (breed, coat, kitten) => {
  const clips = [...new Map([...CAT_CLIPS, ...(kitten ? KITTEN_CLIPS : GROWN_CLIPS)].map((c) => [c.name, c])).values()], t0 = performance.now();
  const rig = await catRig({ name: breed + ' ' + coat, breed, coat }, { zone: 'test-cat', prefix: 'tc', label: 'Tc', clips, formatVersion: 1, nameMaterial: (m, name) => { m.name = name; }, kitten });
  const made = performance.now() - t0;
  const glb = await new GLTFExporter().parseAsync(rig.root, { binary: true, onlyVisible: true, trs: true, animations: rig.animations });
  const read = await new GLTFLoader().parseAsync(glb.slice(0), ''), fails = [], ok = (what, good) => { if (!good) fails.push(what); };
  const meshes = [], bones = new Map(); read.scene.traverse((o) => { if (o.isMesh) meshes.push(o); if (o.isBone) bones.set(o.name, o); });
  ok('every mesh is skinned and coloured', meshes.length && meshes.every((m) => m.isSkinnedMesh && m.geometry.attributes.color && m.material.transparent === false));
  for (const name of [...rig.life.ears, rig.life.head, ...rig.life.tail]) ok('bone ' + name, bones.has(name));
  ok('one nose bone', [...bones.keys()].filter((n) => n.endsWith('nose')).length === 1);
  ok('six tail bones, root to tip', rig.life.tail.length === 6 && rig.life.tail.every((n, i, all) => !i || bones.get(n).parent.name === all[i - 1]));
  ok('the tail lifts', rig.life.lift.length === 6 && rig.life.lift.every((v) => v > 0 && v < 3));
  ok('every clip', read.animations.length === clips.length);
  const gaits = new Set(clips.filter((c) => c.walk).map((c) => 'Tc_' + c.name));
  for (const clip of read.animations) if (gaits.has(clip.name)) ok(clip.name + ' is a whole number of frames, as Unreal wants it: ' + clip.duration, Math.abs(30 * clip.duration - Math.round(30 * clip.duration)) < 1e-3); // (the blue British shorthair's 1.932 s stopped the import)
  for (const clip of read.animations) for (const t of clip.tracks) { const n = t.getValueSize(), v = t.values; for (let i = 0; i < n; i++) if (Math.abs(Math.abs(v[i]) - Math.abs(v[v.length - n + i])) > 1e-4) { fails.push(clip.name + ' does not go round: ' + t.name); break; } }
  // pictures, and the lowest point of each clip
  const rows = Math.ceil(read.animations.length / COLS), renderer = window.r ??= new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true });
  renderer.setSize(COLS * W, rows * H); renderer.setScissorTest(true); document.body.replaceChildren(renderer.domElement);
  const scene = new THREE.Scene(); scene.background = new THREE.Color(0xb9c4b0); scene.add(read.scene, new THREE.HemisphereLight(0xffffff, 0x8a7a66, 2));
  const sun = new THREE.DirectionalLight(0xffffff, 2); sun.position.set(1, 3, 2); scene.add(sun);
  const floor = new THREE.GridHelper(2, 20, 0x667755, 0x889977); scene.add(floor);
  const mixer = new THREE.AnimationMixer(read.scene), v = new THREE.Vector3(), info = {};
  read.animations.forEach((clip, k) => {
    mixer.stopAllAction(); const action = mixer.clipAction(clip); action.play();
    let low = Infinity, high = -Infinity;
    const seen = [0, .3, .6, .9].map((u) => { mixer.setTime(u * clip.duration); scene.updateMatrixWorld(true);
      for (const m of meshes) { if (!/coat/i.test(m.material.name)) continue; const index = m.geometry.index; for (let i = 0; i < index.count; i += 19) { m.getVertexPosition(index.getX(i), v); v.applyMatrix4(m.matrixWorld); low = Math.min(low, v.y); high = Math.max(high, v.y); } } });
    info[clip.name.replace('Tc_', '')] = { s: +clip.duration.toFixed(2), low: +low.toFixed(3), high: +high.toFixed(3) };
    // the parts that hang on one bone are where they belong: each eye behind its lids
    mixer.setTime(0); scene.updateMatrixWorld(true);
    const eyes = meshes.find((m) => /-eye$/.test(m.material.name)), middle = { Left: [], Right: [] };
    for (const i of new Set(eyes.geometry.index.array)) middle[eyes.geometry.attributes.position.getX(i) > 0 ? 'Left' : 'Right'].push(eyes.getVertexPosition(i, new THREE.Vector3()).applyMatrix4(eyes.matrixWorld));
    for (const side of ['Left', 'Right']) { const at = middle[side].reduce((sum, p) => sum.add(p), new THREE.Vector3()).divideScalar(middle[side].length), lid = bones.get('tc-UpperLid' + side).getWorldPosition(new THREE.Vector3());
      ok(clip.name + ': the ' + side.toLowerCase() + ' eye is ' + (at.distanceTo(lid) * 100).toFixed(1) + ' cm from its lid', at.distanceTo(lid) < .012); }
    if (!/Climb|Held|Hug/.test(clip.name)) ok(clip.name + ' stays on the ground: ' + low.toFixed(3), low > -.02 && low < .03);
    mixer.setTime(.45 * clip.duration); scene.updateMatrixWorld(true);
    const cam = new THREE.PerspectiveCamera(30, W / H, .01, 20), climb = /Climb/.test(clip.name); cam.position.set(1.05, climb ? .25 : .5, .75); cam.lookAt(0, climb ? 0 : .17, 0);
    const x = k % COLS * W, y = (rows - 1 - Math.floor(k / COLS)) * H;
    renderer.setViewport(x, y, W, H); renderer.setScissor(x, y, W, H); renderer.render(scene, cam);
  });
  return { fails, ms: Math.round(made), mb: +(glb.byteLength / 1e6).toFixed(2), triangles: rig.triangles, meshes: meshes.map((m) => m.material.name), bones: bones.size, lift: rig.life.lift, clips: info, size: [COLS * W, rows * H] };
};
window.ready = true;
</script>`;
(async () => {
  fs.mkdirSync(out, { recursive: true });
  const browser = await kit.launch(); let bad = 0;
  try {
    const p = await browser.newPage({ viewport: { width: 1400, height: 900 }, deviceScaleFactor: 1 });
    p.on('pageerror', (e) => { bad++; console.error(e.message); });
    await p.route('**/tools/__cat-rig', (r) => r.fulfill({ contentType: 'text/html', body: page }));
    await p.goto(new URL('/tools/__cat-rig', base).href);
    await p.waitForFunction(() => window.ready, null, { timeout: 90000 });
    for (const spec of cats) {
      const [breed, coat, kitten] = spec.split('/'), row = await p.evaluate(([b, c, k]) => window.run(b, c, k), [breed, coat, !!kitten]);
      bad += row.fails.length;
      console.log(`${row.fails.length ? 'FAIL' : 'PASS'} ${spec} ${JSON.stringify(row)}`);
      await p.locator('canvas').screenshot({ path: path.join(out, `unreal-${spec.replace(/[^a-zåäöé]+/gi, '-')}.png`) });
    }
  } finally { await browser.close(); }
  process.exitCode = bad ? 1 : 0;
})().catch((e) => { console.error(e); process.exit(1); });
