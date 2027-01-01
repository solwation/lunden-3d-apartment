// #3563: Olof's own head on the shared person's neck: seen from behind, the side and the front, near, in an even light and in the game's.
//   PLAYWRIGHT_MODULE=… tools/browsertest.sh node tools/olofneck3563browser.cjs http://localhost:8137 OUT.jpg [phone] [game]   (game: as another player in the living room)
const { launch } = require('./testkit.cjs');
const fs = require('node:fs'), path = require('node:path'), three = path.join(__dirname, '../node_modules/three/');
const [origin, out, ...flags] = process.argv.slice(2), phone = flags.includes('phone'), inGame = flags.includes('game');
async function sheet() {
  // the sharpest change down the neck: how much one row's mean differs from the one three below, of 255
  const seam = (d, w) => { const rows = []; for (let y = 0; y < d.length / 4 / w; y++) { const sum = [0, 0, 0]; for (let x = 0; x < w; x++) for (let c = 0; c < 3; c++) sum[c] += d[4 * (y * w + x) + c] / w; rows.push(sum); } return Math.max(...rows.slice(3).map((r, i) => Math.max(...r.map((v, c) => Math.abs(v - rows[i][c]))))); }, edge = []; let lost = 0;
  const { T, Avatar, renderer: R, scene, camera } = H, { PEOPLE } = await import('/src/avatarhuman.js'), { avatarLook, defaultFaceLook } = await import('/src/config.js'), C = await import('/src/olof.js');
  H.setLooks([]); PEOPLE.on = true;
  const base = C.seasonalOlofLook ? C.seasonalOlofLook(6) : { ...avatarLook('x'), ...defaultFaceLook(), olofPortrait: true };
  const w = 330, h = 330, canvas = document.createElement('canvas'), turns = [Math.PI, Math.PI * .8, Math.PI / 2, -Math.PI * .7, .45, 0], looks = [{ ...base, olofPortrait: true }, { ...base, olofPortrait: true, cut: 1, height: 160 }]; canvas.width = w * turns.length; canvas.height = h * looks.length;
  const g = canvas.getContext('2d'), at = new T.Vector3(); R.setPixelRatio(1); R.setSize(w, h);
  for (const [row, look] of looks.entries()) {
    const a = new Avatar(look, undefined, { closeUp: !/lowmem/.test(location.search) }); a.noIdle = true; scene.add(a.object); for (let i = 0; i < 20; i++) a.update(1 / 30, { motionFrame: [0, 0, 0] });
    await a.ensurePortrait(); a.human?.sync();
    for (const [i, turn] of turns.entries()) {
      a.object.rotation.y = turn; a.object.updateMatrixWorld(true); a.bones.head.getWorldPosition(at); at.y += .01; if (row && i === 2) a.bones.head.rotation.set(.35, .5, 0), a.human?.sync();
      Object.assign(camera, { left: -.17, right: .17, top: .17, bottom: -.17 }); camera.updateProjectionMatrix(); camera.position.set(at.x, at.y + .15, at.z + 3); camera.lookAt(at);
      R.render(scene, camera); g.drawImage(R.domElement, i * w, row * h);
      if (turn === Math.PI && !row) edge.push(seam(g.getImageData(i * w + w / 2 - 8, row * h + 139, 16, 48).data, 16));
    }
    if (row) { // another Olof leaves: this one keeps its head, as the two share it on the graphics card
      const shot = () => { a.object.rotation.y = 0; a.object.updateMatrixWorld(true); R.render(scene, camera); const c = document.createElement('canvas'); c.width = w; c.height = h; const q = c.getContext('2d'); q.drawImage(R.domElement, 0, 0); return q.getImageData(0, 0, w, h).data; };
      const before = shot(), b = new Avatar(looks[0], undefined, { closeUp: !/lowmem/.test(location.search) }); scene.add(b.object); b.object.position.x = 5; b.update(1 / 30, { motionFrame: [0, 0, 0] }); await b.ensurePortrait(); b.human.sync(); b.object.position.x = .0; R.render(scene, camera); b.object.removeFromParent(); b.dispose();
      const after = shot(); for (let i = 0; i < after.length; i += 4) if (Math.abs(after[i] - before[i]) > 20) lost++;
    }
    a.object.removeFromParent(); a.dispose();
  }
  return { lost, image: canvas.toDataURL('image/jpeg', .92).split(',')[1], seam: edge[0] };
}
async function game() {
  const a = __app, { player, camera, ghosts, renderer, scene, world } = a, { seasonalOlofLook } = await import('/src/olof.js'); renderer.setAnimationLoop(null); ghosts.reset = () => {}; a.testMode?.setFull(true);
  const spots = []; for (let x = .5; x < world.size.x; x += .25) for (let z = .5; z < world.size.z; z += .25) if (world.roomAt(0, x, z) === 'Vardagsrum') spots.push([x, z]);
  const x = spots.reduce((s, p) => s + p[0], 0) / spots.length, z = spots.reduce((s, p) => s + p[1], 0) / spots.length, y = player.groundAt(x, z, 0); player.pos.set(x, y, z); ghosts.on = true; ghosts.capped = true;
  const g = ghosts.add('p3563', 'Olof'), settle = async (n) => { for (let i = 0; i < n; i++) { a.step(1 / 60); ghosts.update(1 / 60); if (!(i % 10)) await new Promise((r) => setTimeout(r)); } };
  g.setAvatarLook({ ...seasonalOlofLook(6), olofPortrait: true }); g.snaps.length = 0; const t0 = performance.now() - 3000; for (const dt of [0, 100, 200]) g.push({ p: [x, y, z - 1.1], r: .5, look: [0, 0] }, t0 + dt);
  await settle(30); await g.avatar.ensurePortrait(); await settle(20); camera.position.set(x, y + 1.72, z); camera.rotation.set(-.12, 0, 0, 'YXZ'); camera.fov = 30; camera.updateProjectionMatrix(); camera.updateMatrixWorld(); g.root.visible = true; if (g.tag) g.tag.visible = false; renderer.render(scene, camera); renderer.render(scene, camera);
  return { image: renderer.domElement.toDataURL('image/jpeg', .92).split(',')[1], person: !!g.avatar.human?.person };
}
(async () => {
  const browser = await launch(), errors = [];
  try {
    const page = await browser.newPage({ viewport: { width: 1280, height: 720 } }); page.on('pageerror', (e) => errors.push(e.message)); page.on('console', (m) => /shader|WebGLProgram|kunde inte/i.test(m.text()) && errors.push(m.text().slice(0, 600)));
    if (inGame) {
      await page.addInitScript(() => sessionStorage.setItem('lunden.nameSkipped', '1')); await page.route('https://cdn.jsdelivr.net/npm/three@*/**', (r) => r.fulfill({ path: three + new URL(r.request().url()).pathname.split(/three@[^/]+\//)[1] }));
      await page.goto(`${origin}/index.html?shot&test&time=13&month=6&day=15&freeze&weather=clear&quality=1${phone ? '&lowmem&phone' : ''}`, { waitUntil: 'domcontentloaded' });
      await page.waitForFunction(() => window.__app?.player && window.__app.ghosts && document.getElementById('overlay')?.hidden !== false, null, { timeout: 240000, polling: 500 }); await page.waitForTimeout(2000);
    } else { await page.goto(origin + '/tools/verify-avatar-head.html' + (phone ? '?lowmem' : '')); await page.waitForFunction(() => window.__ready, null, { timeout: 90000 }); }
    const { image, seam, person, lost } = await page.evaluate(inGame ? game : sheet); fs.writeFileSync(out, Buffer.from(image, 'base64'));
    if (inGame && !person) errors.push('no person'); if (!inGame) { console.log('sharpest change down the back of the neck', seam.toFixed(1), 'of 255'); if (seam > 9) errors.push('the two necks show an edge'); console.log('points changed when another Olof left', lost); if (lost > 50) errors.push('the head went with the other Olof'); }
  } finally { await browser.close(); }
  console.log(errors.length ? 'FAIL ' + errors.join('\n') : 'OK'); process.exitCode = errors.length ? 1 : 0;
})();
