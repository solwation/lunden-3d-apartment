// #2921: the web halves of the cat coat close-ups of capture_cat_fur.py. The production puppet (src/cat.js createCatPuppet with
// its src/catfur.js coat shader, no rigged model as in export-courtyard-cat.js) of each breed/coat, the camera and the sun in the
// cat's own frame (x side, y up, z front) as in Unreal; each cat with its fur and with uCatFur at 0 (the plain coat). With
// --shade a 2 x 2 m board 4 m toward the sun (out of view) puts the cat in its shadow (as capture_cat_fur.py --shade).
//   python3 tools/devserve.py 8193 . ; tools/browsertest.sh node tools/unreal-engine/tests/cat-fur-web.cjs http://localhost:8193 OUT [--shade] 'maine coon/brunrandig' ...
const fs = require('node:fs'), path = require('node:path'), kit = require('../../testkit.cjs');
const [base = 'http://localhost:8193', out = 'docs/verification/2921', ...rest] = process.argv.slice(2);
const SHADE = rest.includes('--shade'), cats = rest.filter((a) => a !== '--shade'), TAG = SHADE ? '-shade' : '';
const W = 800, H = 600, HFOV = 40, CAMERA = [1.1, 0.3, 0.75], SUN = [0.45, 0.75, 0.5];
const page = `<!DOCTYPE html><script type="importmap">{"imports":{"three":"/node_modules/three/build/three.module.js","three/addons/":"/node_modules/three/examples/jsm/"}}</script>
<body style="margin:0"><script type="module">
import * as THREE from 'three';
import { BREEDS, createCatPuppet } from '/src/cat.js';
import { furState } from '/src/catfur.js';
window.shoot = (breedName, coatName, fur) => {
  const breed = BREEDS.find((b) => b.name === breedName), coat = breed.coats.find((c) => c.name === coatName);
  const renderer = window.r ??= new THREE.WebGLRenderer({ antialias: true });
  renderer.setSize(${W}, ${H}); renderer.toneMapping = THREE.NeutralToneMapping; renderer.shadowMap.enabled = true;
  document.body.replaceChildren(renderer.domElement);
  const scene = new THREE.Scene(); scene.background = new THREE.Color(0x9cc3e6);
  const puppet = createCatPuppet(breed, coat, false, { loadModel: false });
  puppet.parts.hand?.removeFromParent();
  scene.add(puppet.object); puppet.object.updateMatrixWorld(true);
  const body = puppet.parts.body.getWorldPosition(new THREE.Vector3());
  const sun = new THREE.DirectionalLight(0xffffff, 2.6); sun.position.copy(body).add(new THREE.Vector3(${SUN}).normalize().multiplyScalar(5));
  sun.target.position.copy(body); sun.castShadow = true; scene.add(sun, sun.target, new THREE.HemisphereLight(0xcfe3ff, 0x6b5a45, 0.9));
  const ground = new THREE.Mesh(new THREE.PlaneGeometry(40, 40), new THREE.MeshStandardMaterial({ color: 0x777777 }));
  ground.rotation.x = -Math.PI / 2; ground.receiveShadow = true; scene.add(ground);
  if (${SHADE}) { // (#2921: the shade case) a board across the sun's way, 4 m toward it, out of the view
    const toward = new THREE.Vector3(${SUN}).normalize(), board = new THREE.Mesh(new THREE.BoxGeometry(2, 2, 0.05), new THREE.MeshStandardMaterial());
    board.position.copy(body).addScaledVector(toward, 4); board.lookAt(body); board.castShadow = true; scene.add(board);
    puppet.object.traverse((o) => { if (o.isMesh) o.receiveShadow = true; }); // (the puppet receives the board's shadow here)
    sun.shadow.camera.left = sun.shadow.camera.bottom = -4; sun.shadow.camera.right = sun.shadow.camera.top = 4; }
  puppet.object.traverse((o) => { if (o.isMesh) { o.castShadow = true; const u = furState(o.material); if (u && !fur) u.uCatFur.value.set(0, 0); } });
  const vfov = 2 * Math.atan(Math.tan(${HFOV} * Math.PI / 360) * ${H} / ${W}) * 180 / Math.PI;
  const cam = new THREE.PerspectiveCamera(vfov, ${W} / ${H}, 0.01, 100);
  cam.position.copy(body).add(new THREE.Vector3(${CAMERA})); cam.lookAt(body);
  renderer.render(scene, cam);
  const strengths = []; puppet.object.traverse((o) => { const u = o.isMesh && furState(o.material); if (u) strengths.push(u.uCatFur.value.toArray()); });
  return { body: body.toArray(), strengths: [...new Set(strengths.map(String))] };
};
window.ready = true;
</script>`;
(async () => {
  fs.mkdirSync(out, { recursive: true });
  const browser = await kit.launch(), result = { errors: [] };
  try {
    const p = await browser.newPage({ viewport: { width: W, height: H }, deviceScaleFactor: 1 });
    p.on('pageerror', (e) => result.errors.push(e.message));
    await p.route('**/tools/__cat-fur-2921', (r) => r.fulfill({ contentType: 'text/html', body: page }));
    await p.goto(new URL('/tools/__cat-fur-2921', base).href);
    await p.waitForFunction(() => window.ready, null, { timeout: 60000 });
    for (const spec of cats) {
      const [breed, coat] = spec.split('/'), name = spec.replace(/[^a-zåäöé]+/gi, '-');
      for (const fur of [true, false]) {
        result[`${name}-${fur ? 'fur' : 'plain'}${TAG}`] = await p.evaluate(([b, c, f]) => window.shoot(b, c, f), [breed, coat, fur]);
        await p.screenshot({ path: path.join(out, `${name}-${fur ? 'fur' : 'plain'}${TAG}-web.png`) });
      }
    }
  } finally { fs.writeFileSync(path.join(out, `web${TAG}.json`), JSON.stringify(result, null, 1)); await browser.close(); }
  if (result.errors.length) { console.error(result.errors); process.exitCode = 1; }
})();
