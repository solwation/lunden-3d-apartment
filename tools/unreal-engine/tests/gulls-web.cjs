// #2945: the web halves of the gull pictures. The real app's Birds is set to the scene's moment (its clock at the sky's seconds of the
// day, as gull-day.mjs reads it) and drawn by the app's own shader and GullRoost, photographed from the eye tests/test_gulls.py used.
//   python3 tools/devserve.py 8182 . ; tools/browsertest.sh node tools/unreal-engine/tests/gulls-web.cjs http://localhost:8182 RESULT.json OUT
const fs = require('node:fs'), path = require('node:path'), kit = require('../../testkit.cjs');
const [base = 'http://localhost:8182', resultFile, out = 'docs/verification/2945'] = process.argv.slice(2);
const unreal = JSON.parse(fs.readFileSync(resultFile, 'utf8'));
const result = { scenes: {}, errors: [] }, save = () => fs.writeFileSync(path.join(out, 'gulls-web.json'), JSON.stringify(result, null, 1));
fs.mkdirSync(out, { recursive: true });
(async () => {
  const browser = await kit.launch();
  try {
    for (const scene of unreal.scenes.filter((s) => s.camera)) {
      const ctx = await browser.newContext({ viewport: { width: 960, height: 600 }, deviceScaleFactor: 1 });
      await ctx.addInitScript(() => { localStorage.setItem('lunden.name', 'Fageltest'); sessionStorage.setItem('lunden.nameSkipped', '1'); });
      const p = await ctx.newPage();
      p.on('pageerror', (e) => { result.errors.push(e.message); save(); });
      await p.goto(`${base}/?test=lazy&shot&cloud=&mp=0&time=${(scene.t / 3600).toFixed(4)}&month=7&weather=clear&freeze&wind=0&nocorvids`, { waitUntil: 'domcontentloaded' });
      await p.waitForFunction(() => window.__app?.birds && window.__app.renderer, null, { timeout: 600000, polling: 500 });
      await kit.skipNameDialog(p);
      await p.evaluate(() => __app.showOverlay(true));
      if (await p.locator('#start-go').isVisible()) await p.locator('#start-go').click(); else await p.locator('#start-touch').click();
      const row = await p.evaluate(async ({ scene }) => {
        const a = __app, B = a.birds, C = await import('/tools/unreal-engine/coordinates.mjs');
        a.renderer.setAnimationLoop(null); a.showOverlay(false);
        const [ex, ey, ez] = scene.camera.eyeCm, cam = a.camera;
        a.player.spawn(ex / 100, ey / 100, 0);
        for (let i = 0; i < 3; i++) a.step(0.05);
        cam.position.set(ex / 100, ez / 100, ey / 100);
        B.fade = 1;
        if (B.threats) B.threats = (o) => { o.length = 0; return o; };
        B.time = scene.t - 1 / 30; B.update(1 / 30, 0, false); // (the first shown frame reads the perches)
        B.time = scene.t - 1 / 30; B.update(1 / 30, 0, false);
        const [tx, ty, tz] = C.unrealToWeb(scene.camera.targetCm);
        cam.fov = 2 * Math.atan(Math.tan((scene.camera.horizontalFov * Math.PI) / 360) / cam.aspect) * 180 / Math.PI; cam.updateProjectionMatrix();
        cam.lookAt(tx, ty, tz); cam.updateMatrixWorld(true);
        B.time = scene.t - 1 / 30; B.update(1 / 30, 0, false);
        const t = a.testMode; t?.setFull(true); for (let i = 0; i < 3; i++) { await new Promise((r) => requestAnimationFrame(() => r())); t?.draw(); }
        const gull = scene.gull ?? null, at = gull === null ? null : B.gullPoint(gull, new cam.position.constructor()).toArray();
        return { time: B.time, gull, gullCm: at && C.webToUnreal(at), standing: gull === null ? null : B.poses[gull].standing, fov: cam.fov,
          image: (a.renderer.render(a.scene, cam), a.renderer.domElement.toDataURL('image/png').split(',')[1]) };
      }, { scene });
      fs.writeFileSync(path.join(out, `gulls-${scene.scene}-web.png`), Buffer.from(row.image, 'base64'));
      delete row.image;
      result.scenes[scene.scene] = row; save();
      console.log(scene.scene, JSON.stringify(row));
      await ctx.close();
    }
  } finally { save(); await browser.close(); }
})().catch((e) => { result.error = e.stack; save(); console.error(e); process.exitCode = 1; });
