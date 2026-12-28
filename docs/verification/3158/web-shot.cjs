// #3158: the web half of the task note picture: test_tasks.py's day (makeBed, washDish, snackClean; the next day's makeBed done,
// +3) on the paper inside the open cup cabinet (src/tasks.js build3DCard), lit by the room at noon.
//   python3 -m http.server PORT &   (repository root)
//   tools/browsertest.sh node docs/verification/3158/web-shot.cjs http://127.0.0.1:PORT OUT [DIST_M]
const fs = require('node:fs'), path = require('node:path'), kit = require('../../../tools/testkit.cjs');
const [base, out, dist = '0.42'] = process.argv.slice(2);
const PICK = ['makeBed', 'washDish', 'snackClean'];
fs.mkdirSync(out, { recursive: true });
(async () => {
  const browser = await kit.launch();
  try {
    const ctx = await browser.newContext({ viewport: { width: 1280, height: 720 }, deviceScaleFactor: 1 });
    await ctx.addInitScript(() => {
      localStorage.setItem('lunden.name', 'Spelare A'); localStorage.setItem('lunden.playerId', 'tasks-3158-a');
      localStorage.setItem('lunden.stats', JSON.stringify({ medalsSeeded: true })); sessionStorage.setItem('lunden.nameSkipped', '1');
    });
    const p = await ctx.newPage();
    p.on('pageerror', (e) => console.log('pageerror', e.message));
    await p.goto(`${base}/?test=lazy&shot&cloud=&mp=0&time=12&month=12&weather=clear&freeze`, { waitUntil: 'domcontentloaded' });
    await p.waitForFunction(() => window.__app?.tasks && window.__app?.cups, null, { timeout: 300000 });
    await kit.skipNameDialog(p);
    await p.evaluate(() => __app.showOverlay(true));
    if (await p.locator('#start-go').isVisible()) await p.locator('#start-go').click(); else await p.locator('#start-touch').click();
    const info = await p.evaluate(async ({ PICK, dist }) => {
      const a = __app, t = a.tasks, T = await import('three');
      const pick = () => { t.selected = [...PICK]; for (const x of t.tasks) x.active = PICK.includes(x.id); t.persist(); };
      const emit = (k, d) => a.life.emit(k, d);
      t.update(0); pick();
      emit('bedRumpled', { id: 'furn_bed:bed:0' }); emit('bedMade', { id: 'furn_bed:bed:0' });
      const real = t.now; t.now = () => new Date(real().getTime() + 86400000); t.update(0); pick();
      emit('bedRumpled', { id: 'furn_bed:bed:0' }); emit('bedMade', { id: 'furn_bed:bed:0' });
      t.drawCard();
      a.renderer.setAnimationLoop(null); a.showOverlay(false);
      if (!a.cups.cabinet.isOpen) a.cups.cabinet.toggle();
      for (let i = 0; i < 60; i++) a.step(0.05);
      const mesh = t.card.object; mesh.updateMatrixWorld(true);
      const at = mesh.getWorldPosition(new T.Vector3()), n = new T.Vector3(0, 0, 1).transformDirection(mesh.matrixWorld);
      const eye = at.clone().addScaledVector(n, +dist);
      a.player.pos.set(eye.x, eye.y - 1.6, eye.z);
      for (let i = 0; i < 5; i++) a.step(0.05);
      a.camera.position.copy(eye); a.camera.up.set(0, 1, 0); a.camera.lookAt(at);
      a.camera.fov = 2 * Math.atan(Math.tan(90 * Math.PI / 360) / (16 / 9)) * 180 / Math.PI; // Unreal's 90 deg horizontal
      a.camera.updateProjectionMatrix(); a.camera.updateMatrixWorld(true);
      a.testMode?.setFull(true);
      for (let i = 0; i < 3; i++) { await new Promise((r) => requestAnimationFrame(() => r())); a.camera.position.copy(eye); a.camera.lookAt(at); a.testMode?.draw(); }
      return { at: at.toArray(), normal: n.toArray(), eye: eye.toArray(),
        tasks: t.activeTasks().map((x) => ({ id: x.id, done: x.isDone, points: x.points })), open: a.cups.cabinet.isOpen };
    }, { PICK, dist: Number(dist) });
    await p.addStyleTag({ content: 'body *:not(canvas) { visibility: hidden !important } canvas { visibility: visible !important }' });
    await p.screenshot({ path: path.join(out, 'web-note.png'), timeout: 300000 });
    fs.writeFileSync(path.join(out, 'web-shot.json'), JSON.stringify(info, null, 1));
    console.log(JSON.stringify(info));
  } finally { await browser.close(); }
})().catch((e) => { console.error(e); process.exitCode = 1; });
