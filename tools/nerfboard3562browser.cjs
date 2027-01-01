// #3562: the toy board in Sovrum 2: each toy before its own shadow and name, clear of the others and of the board.
//   PLAYWRIGHT_MODULE=… tools/browsertest.sh node tools/nerfboard3562browser.cjs http://127.0.0.1:8137 OUTDIR [game]   (game: seen in the apartment)
const { launch } = require('./testkit.cjs');
const fs = require('node:fs'), path = require('node:path'), three = path.join(__dirname, '../node_modules/three/');
const [origin, out, inGame] = process.argv.slice(2);
async function board() {
  const { T: THREE, renderer: R, scene } = H, { nerfBoard, Blaster } = await import('/src/toys.js'), { Saber } = await import('/src/saber.js'), { TOYS, SABER, LEVELS } = await import('/src/config.js');
  H.setLooks([]); const N = TOYS.nerf, y = LEVELS[N.level].floor + N.y, camera = new THREE.PerspectiveCamera(40, 4 / 3, .05, 20), fails = [];
  const face = nerfBoard(), toys = [new Saber(scene, camera), ...[0, 1, 2].map((i) => new Blaster(scene, camera, i, { fire() {} }))]; scene.add(face);
  const wall = new THREE.Mesh(new THREE.PlaneGeometry(4, 3), new THREE.MeshStandardMaterial({ color: 0xf1efea })); wall.rotation.y = Math.PI / 2; wall.position.set(N.x, y, N.z); scene.add(wall); scene.updateMatrixWorld(true);
  const boxes = toys.map((t) => new THREE.Box3().setFromObject(t.model)), edge = new THREE.Box3().setFromObject(face), names = ['sabern', 'pistolen', 'trumman', 'långa'];
  boxes.forEach((b, i) => {
    if (b.min.y < edge.min.y || b.max.y > edge.max.y || b.min.z < edge.min.z || b.max.z > edge.max.z) fails.push(names[i] + ' hangs over the edge');
    if (b.min.x < N.x + .02) fails.push(names[i] + ' goes into the board');
    boxes.slice(i + 1).forEach((c, j) => { if (b.intersectsBox(c)) fails.push(`${names[i]} meets ${names[i + 1 + j]}`); });
  });
  const shots = []; R.setPixelRatio(1); R.setSize(1000, 750);
  for (const [dx, dz] of [[1.15, 0], [.9, .75]]) { camera.position.set(N.x + dx, y + .03, N.z + dz); camera.lookAt(N.x, y, N.z); R.render(scene, camera); shots.push(R.domElement.toDataURL('image/jpeg', .92).split(',')[1]); }
  R.info.reset(); face.visible = true; toys.forEach((t) => { t.model.visible = false; }); wall.visible = false; R.render(scene, camera); return { fails, shots, cost: [R.info.render.calls, R.info.render.triangles] };
}
async function room() {
  const { player, camera, renderer, scene, toys, saber } = __app, { TOYS, LEVELS } = await import('/src/config.js'), N = TOYS.nerf, y = LEVELS[N.level].floor, fails = [], btn = document.getElementById('action'), hands = [];
  const stand = (x, z) => { player.spawn(x, z, 0); player.pos.y = y; player.eyeY = y + 1.62; for (let i = 0; i < 3; i++) __app.step(1 / 60); };
  for (const [item, left, up, name] of [[saber, .2, .29, 'sabern'], ...N.places.map(([a, v], i) => [toys.blasters[i], a, v - .03, 'blaster ' + i])]) {
    if (!item) { fails.push('no ' + name); continue; }
    stand(3.75, N.z); const dx = N.x + .06 - camera.position.x, dz = N.z + left - camera.position.z; camera.rotation.y = Math.atan2(-dx, -dz); camera.rotation.x = Math.atan2(y + N.y + up - camera.position.y, Math.hypot(dx, dz)); for (let i = 0; i < 20; i++) __app.step(1 / 60);
    const text = btn.textContent; btn.click(); for (let i = 0; i < 3; i++) __app.step(1 / 60); if (__app.heldItem() !== item) fails.push(`${name}: "${text}" took something else`), __app.heldItem()?.putBack();
    else {
      if (item === saber) { camera.rotation.set(-.1, -Math.PI / 2, 0); for (let i = 0; i < 60; i++) __app.step(1 / 60); for (let i = 0; i < 2; i++) renderer.render(scene, camera); hands.push(renderer.domElement.toDataURL('image/jpeg', .92).split(',')[1]); }
      if (toys.blasters.includes(item)) { // and it fires, looking into the room
        const was = toys.darts.fired; camera.rotation.set(-.1, -Math.PI / 2, 0); for (let i = 0; i < 30; i++) __app.step(1 / 60);
        for (let i = 0; i < 2; i++) renderer.render(scene, camera); hands.push(renderer.domElement.toDataURL('image/jpeg', .92).split(',')[1]); // (#3567: the near level, in the hand)
        const shoot = btn.textContent; btn.click(); for (let i = 0; i < 90; i++) __app.step(1 / 60); if (toys.darts.fired !== was + 1) fails.push(`${name}: the button "${shoot}" does not fire`);
      }
      item.putBack(); for (let i = 0; i < 90; i++) __app.step(1 / 60); if (__app.heldItem()) fails.push(name + ' stays in the hand'); }
  }
  const shots = hands; renderer.setAnimationLoop(null); scene.updateMatrixWorld(true);
  for (const [x, z] of [[4.3, N.z], [4.5, 11]]) { stand(x, z); camera.position.set(x, y + 1.55, z); camera.lookAt(N.x, y + 1.35, N.z); camera.updateMatrixWorld(); renderer.render(scene, camera); renderer.render(scene, camera); shots.push(renderer.domElement.toDataURL('image/jpeg', .92).split(',')[1]); }
  return { fails, shots };
}
(async () => {
  fs.mkdirSync(out, { recursive: true }); const browser = await launch(), errors = [];
  try {
    const page = await browser.newPage({ viewport: { width: 1000, height: 700 } }); page.on('pageerror', (e) => errors.push(e.message)); page.on('console', (m) => /WebGLProgram/.test(m.text()) && errors.push(m.text().slice(0, 500)));
    if (inGame) {
      await page.addInitScript(() => sessionStorage.setItem('lunden.nameSkipped', '1')); await page.route('https://cdn.jsdelivr.net/npm/three@*/**', (r) => r.fulfill({ path: three + new URL(r.request().url()).pathname.split(/three@[^/]+\//)[1] }));
      await page.goto(`${origin}/index.html?shot&test&time=13&month=6&day=15&freeze&weather=clear&quality=1`, { waitUntil: 'domcontentloaded' });
      await page.waitForFunction(() => window.__app?.toys && window.__app.heldItem, null, { timeout: 240000, polling: 500 }); await page.waitForTimeout(1500); await page.evaluate(() => document.getElementById('start-touch')?.click());
    } else { await page.goto(origin + '/tools/verify-avatar-head.html'); await page.waitForFunction(() => window.__ready, null, { timeout: 60000 }); }
    const { fails, shots, cost } = await page.evaluate(inGame ? room : board); errors.push(...fails); if (cost) console.log('the board:', cost[0], 'draw calls,', cost[1], 'triangles');
    shots.forEach((s, i) => fs.writeFileSync(path.join(out, `${inGame ? 'rum' : 'tavla'}-${i + 1}.jpg`), Buffer.from(s, 'base64')));
  } finally { await browser.close(); }
  console.log(errors.length ? 'FAIL\n' + errors.join('\n') : 'OK'); process.exitCode = errors.length ? 1 : 0;
})();
