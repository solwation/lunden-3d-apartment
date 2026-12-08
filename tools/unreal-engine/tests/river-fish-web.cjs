// #2664: the web halves of the river fish pictures. The real app's RiverFish is put on the web fish clock of the Unreal
// scene's loop moment (export t0 + the loop clock: riverfishswim.js and riverfishschool.js are pure functions of it, so the
// app draws the same fish at the same places) and photographed from the eye tests/test_river_fish.py used in Unreal.
//   python3 tools/devserve.py 8182 . ; tools/browsertest.sh node tools/unreal-engine/tests/river-fish-web.cjs http://localhost:8182 RESULT.json OUT MEASUREMENTS.json
const fs = require('node:fs'), path = require('node:path'), kit = require('../../testkit.cjs');
const [base = 'http://localhost:8182', resultFile, out = 'docs/verification/2664', measurementsFile] = process.argv.slice(2);
const spec = JSON.parse(fs.readFileSync(measurementsFile, 'utf8')).site.riverFish;
const unreal = JSON.parse(fs.readFileSync(resultFile, 'utf8'));
const views = unreal.views.filter((v) => v.camera);
fs.mkdirSync(out, { recursive: true });
const result = { views: {}, errors: [] }, save = () => fs.writeFileSync(path.join(out, 'web-pairs.json'), JSON.stringify(result, null, 1));
(async () => {
  const browser = await kit.launch();
  try {
    for (const view of views) {
      const look = spec.views[parseInt(view.view, 10) - 1].lookCm; // (the label starts with the view's number)
      const ctx = await browser.newContext({ viewport: { width: 960, height: 600 }, deviceScaleFactor: 1 });
      await ctx.addInitScript(() => { localStorage.setItem('lunden.name', 'Fisktest'); sessionStorage.setItem('lunden.nameSkipped', '1'); });
      const p = await ctx.newPage();
      p.on('pageerror', (e) => { result.errors.push(e.message); save(); });
      await p.goto(`${base}/?test=lazy&shot&cloud=&mp=0&time=${view.hour % 24}&month=7&weather=clear&freeze&wind=0`, { waitUntil: 'domcontentloaded' });
      await p.waitForFunction(() => window.__app?.riverFish && window.__app?.riverFlora, null, { timeout: 600000, polling: 500 });
      await kit.skipNameDialog(p);
      await p.evaluate(() => __app.showOverlay(true));
      if (await p.locator('#start-go').isVisible()) await p.locator('#start-go').click(); else await p.locator('#start-touch').click();
      const row = await p.evaluate(async ({ view, look, t0 }) => {
        const a = __app, F = a.riverFish, { RIVER_FISH } = await import('/src/config.js');
        a.renderer.setAnimationLoop(null); a.showOverlay(false);
        const ms = (RIVER_FISH.epoch + t0 + view.clock) * 1000;
        F.sync.now = () => ms; F.sync.offset = 0; F.net = null;
        const [ex, ey, ez] = view.camera.eyeCm, cam = a.camera;
        a.player.spawn(ex / 100, ey / 100, 0);
        for (let i = 0; i < 3; i++) a.step(0.05);
        cam.position.set(ex / 100, ez / 100, ey / 100);
        const tx = look[0] / 100, ty = look[2] / 100, tz = look[1] / 100;
        cam.fov = 2 * Math.atan(Math.tan((view.camera.horizontalFov * Math.PI) / 360) / cam.aspect) * 180 / Math.PI; cam.updateProjectionMatrix();
        cam.rotation.set(Math.atan2(ty - cam.position.y, Math.hypot(tx - cam.position.x, tz - cam.position.z)), Math.atan2(-(tx - cam.position.x), -(tz - cam.position.z)), 0, 'YXZ');
        cam.updateMatrixWorld(true);
        a.riverFlora?.update(0, cam.position, false, false, 7);
        F.sOff.clear(); F.update(0, false, 1);
        const t = a.testMode; t?.setFull(true); for (let i = 0; i < 3; i++) { await new Promise((r) => requestAnimationFrame(() => r())); t?.draw(); }
        F.sOff.clear(); F.update(0, false, 1);
        const fish = F.state().fish.map((f) => ({ id: f.id, species: f.species, x: f.x, y: f.y, z: f.z, school: f.school }));
        return { t: F.sync.t, drawn: F.fish.count, fish,
          image: (a.renderer.render(a.scene, cam), a.renderer.domElement.toDataURL('image/png').split(',')[1]) };
      }, { view, look, t0: spec.t0 });
      fs.writeFileSync(path.join(out, `web-${view.view}.png`), Buffer.from(row.image, 'base64')); // (the canvas only: no HUD)
      delete row.image;
      result.views[view.view] = row; save();
      console.log(view.view, JSON.stringify({ t: row.t, drawn: row.drawn }));
      await ctx.close();
    }
  } finally { save(); await browser.close(); }
})().catch((e) => { result.error = e.stack; save(); console.error(e); process.exitCode = 1; });
