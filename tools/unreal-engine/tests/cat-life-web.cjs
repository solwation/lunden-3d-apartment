// #3192: the web halves of test_cat_life.py: the production puppet (src/cat.js createCatPuppet, the life layer of
// src/catlife.js) of the test's cat sitting and looking about, (1) its ears turned to a sound straight out of the head's
// +x side (hear) after 0.5 s, seen from the front, and (2) its tail lagging a steady turn (90 deg/s for 1.6 s, as the test
// turns the Unreal figure; the web's yaw runs the other way, coordinates.mjs), seen from above, then 2 s after the stop.
// Writes the numbers the test compares (earCur, TailMotion x and bend) next to the images.
//   python3 tools/devserve.py 8193 . ; tools/browsertest.sh node tools/unreal-engine/tests/cat-life-web.cjs http://localhost:8193 OUT [breed/coat]
const fs = require('node:fs'), path = require('node:path'), kit = require('../../testkit.cjs');
const [base = 'http://localhost:8193', out = 'docs/verification/3192', cat = 'siames/siames'] = process.argv.slice(2);
const W = 800, H = 600;
const page = `<!DOCTYPE html><script type="importmap">{"imports":{"three":"/node_modules/three/build/three.module.js","three/addons/":"/node_modules/three/examples/jsm/"}}</script>
<body style="margin:0"><script type="module">
import * as THREE from 'three';
import { BREEDS, createCatPuppet } from '/src/cat.js';
let renderer, scene, puppet, t = 0;
const DT = 0.05;
let standing = false;
function step(turn = 0) { // one 20 fps frame sitting and looking about (sitLook) or on its feet, turning by \`turn\` rad/s
  puppet.object.rotation.y += turn * DT; t += DT;
  if (standing) { puppet.stand = puppet.wantStand = 1; } else puppet.sitLook(t, false);
  puppet.pose(DT); puppet.object.updateMatrixWorld(true);
}
function shot(from, to) {
  const cam = new THREE.PerspectiveCamera(30, ${W} / ${H}, 0.01, 50);
  cam.position.copy(from); cam.lookAt(to); renderer.render(scene, cam);
}
window.setup = async (breedName, coatName) => {
  const breed = BREEDS.find((b) => b.name === breedName), coat = breed.coats.find((c) => c.name === coatName);
  renderer = new THREE.WebGLRenderer({ antialias: true }); renderer.setSize(${W}, ${H}); renderer.toneMapping = THREE.NeutralToneMapping;
  document.body.replaceChildren(renderer.domElement);
  scene = new THREE.Scene(); scene.background = new THREE.Color(0xd9d4cc);
  puppet = createCatPuppet(breed, coat);
  await puppet.figure.want('full', { first: true, whole: true }); // (#3552)
  scene.add(puppet.object, new THREE.HemisphereLight(0xffffff, 0x8a7a66, 2.2));
  const sun = new THREE.DirectionalLight(0xffffff, 1.6); sun.position.set(1, 3, 2); scene.add(sun);
  const floor = new THREE.Mesh(new THREE.PlaneGeometry(6, 6), new THREE.MeshStandardMaterial({ color: 0xb59a76 }));
  floor.rotation.x = -Math.PI / 2; scene.add(floor);
  for (let i = 0; i < 80; i++) step(); // settled, sitting; the ears and tail at rest
  puppet.earAt = null; puppet.hearT = 0; for (let i = 0; i < 20; i++) step();
};
window.ears = (heard) => {
  const head = puppet.head.getWorldPosition(new THREE.Vector3());
  if (heard) {
    const side = new THREE.Vector3(1, 0, 0).transformDirection(puppet.head.matrixWorld);
    const at = head.clone().addScaledVector(side, 1.2);
    puppet.hear(at.x, at.z);
    for (let i = 0; i < 10; i++) step();
  }
  shot(head.clone().add(new THREE.Vector3(0, 0.04, 0.55).applyQuaternion(puppet.object.quaternion)), head);
  return { earCur: [...puppet.earCur] };
};
window.stand = () => { standing = true; for (let i = 0; i < 40; i++) step(); };
window.tail = (secs, turn) => {
  puppet.earAt = null; puppet.hearT = 0;
  for (let i = 0; i < Math.round(secs / DT); i++) step(turn);
  const body = puppet.object.localToWorld(puppet.figure.local(puppet.figure.current.joints.Hips, new THREE.Vector3()));
  shot(body.clone().add(new THREE.Vector3(0, 1.3, 0.001)), body);
  return { x: puppet.tailMotion.x, bend: puppet.tailMotion.bend, yaw: puppet.object.rotation.y };
};
window.ready = true;
</script>`;
(async () => {
  fs.mkdirSync(out, { recursive: true });
  const browser = await kit.launch(), result = { errors: [], cat };
  try {
    const p = await browser.newPage({ viewport: { width: W, height: H }, deviceScaleFactor: 1 });
    p.on('pageerror', (e) => result.errors.push(e.message));
    await p.route('**/tools/__cat-life-3192', (r) => r.fulfill({ contentType: 'text/html', body: page }));
    await p.goto(new URL('/tools/__cat-life-3192', base).href);
    await p.waitForFunction(() => window.ready, null, { timeout: 60000 });
    await p.evaluate((c) => window.setup(...c.split('/')), cat);
    result.earsRest = await p.evaluate(() => window.ears(false));
    await p.screenshot({ path: path.join(out, 'ears-rest-web.png') });
    result.earsTurned = await p.evaluate(() => window.ears(true));
    await p.screenshot({ path: path.join(out, 'ears-turned-web.png') });
    result.tailRest = await p.evaluate(() => window.tail(0.05, 0));
    await p.screenshot({ path: path.join(out, 'tail-sitting-rest-web.png') });
    // Unreal's +90 deg/s is the web's -pi/2 rad/s (webRotationYToUnrealYaw)
    result.tailLag = await p.evaluate(() => window.tail(1.6, -Math.PI / 2));
    await p.screenshot({ path: path.join(out, 'tail-sitting-lag-web.png') });
    result.tailBack = await p.evaluate(() => window.tail(2.0, 0));
    await p.screenshot({ path: path.join(out, 'tail-back-web.png') });
    // on its feet (src/cat.js releasedBehave's wantStand, as the test's Stand clip): the tail's full share
    await p.evaluate(() => window.stand());
    result.standRest = await p.evaluate(() => window.tail(0.05, 0));
    await p.screenshot({ path: path.join(out, 'tail-standing-rest-web.png') });
    result.standLag = await p.evaluate(() => window.tail(1.6, -Math.PI / 2));
    await p.screenshot({ path: path.join(out, 'tail-standing-lag-web.png') });
  } finally { fs.writeFileSync(path.join(out, 'cat-life-web.json'), JSON.stringify(result, null, 1)); await browser.close(); }
  if (result.errors.length) { console.error(result.errors); process.exitCode = 1; }
})();
