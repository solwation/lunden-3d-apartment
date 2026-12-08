// #2665: the web halves of the river habitat pictures: the real app in July at 13:00, its RiverFlora filled round the eye and its
// drift moved on a few seconds, photographed from the eyes tests/test_river_habitat.py used in Unreal (same place, look and field
// of view), and the bank view again in January.
//   python3 tools/devserve.py 8182 . ; tools/browsertest.sh node tools/unreal-engine/tests/river-habitat-web.cjs http://localhost:8182 RESULT.json OUT MEASUREMENTS.json
const fs = require('node:fs'), path = require('node:path'), kit = require('../../testkit.cjs');
const [base = 'http://localhost:8182', resultFile, out = 'docs/verification/2665', measurementsFile] = process.argv.slice(2);
const spec = JSON.parse(fs.readFileSync(measurementsFile, 'utf8')).site.riverHabitat;
const unreal = JSON.parse(fs.readFileSync(resultFile, 'utf8'));
fs.mkdirSync(out, { recursive: true });
const result = { views: {}, errors: [] }, save = () => fs.writeFileSync(path.join(out, 'web-pairs.json'), JSON.stringify(result, null, 1));
const shots = unreal.views.filter((v) => v.camera).flatMap((v) => (v.view === 'bank' ? [[v, 7], [v, 1]] : [[v, 7]]));
(async () => {
  const browser = await kit.launch();
  try {
    for (const [view, month] of shots) {
      const look = spec.views.find((s) => s.kind === view.view).lookCm, name = month === 7 ? view.view : `${view.view}-january`;
      const ctx = await browser.newContext({ viewport: { width: 960, height: 600 }, deviceScaleFactor: 1 });
      await ctx.addInitScript(() => { localStorage.setItem('lunden.name', 'Åtest'); sessionStorage.setItem('lunden.nameSkipped', '1'); });
      const p = await ctx.newPage();
      p.on('pageerror', (e) => { result.errors.push(e.message); save(); });
      await p.goto(`${base}/?test=lazy&shot&cloud=&mp=0&time=13&month=${month}&weather=clear&freeze&wind=0`, { waitUntil: 'domcontentloaded' });
      await p.waitForFunction(() => window.__app?.riverFlora && window.__app?.riverDrift, null, { timeout: 600000, polling: 500 });
      await kit.skipNameDialog(p);
      await p.evaluate(() => __app.showOverlay(true));
      if (await p.locator('#start-go').isVisible()) await p.locator('#start-go').click(); else await p.locator('#start-touch').click();
      const row = await p.evaluate(async ({ view, look, month }) => {
        const a = __app, cam = a.camera;
        a.renderer.setAnimationLoop(null); a.showOverlay(false);
        const [ex, ey, ez] = view.camera.eyeCm;
        a.player.spawn(ex / 100, ey / 100, 0);
        for (let i = 0; i < 3; i++) a.step(0.05);
        cam.position.set(ex / 100, ez / 100, ey / 100);
        const tx = look[0] / 100, ty = look[2] / 100, tz = look[1] / 100;
        cam.fov = 2 * Math.atan(Math.tan((view.camera.horizontalFov * Math.PI) / 360) / cam.aspect) * 180 / Math.PI; cam.updateProjectionMatrix();
        cam.rotation.set(Math.atan2(ty - cam.position.y, Math.hypot(tx - cam.position.x, tz - cam.position.z)), Math.atan2(-(tx - cam.position.x), -(tz - cam.position.z)), 0, 'YXZ');
        cam.updateMatrixWorld(true);
        a.riverFlora.update(0, cam.position, false, false, month);
        a.riverDrift.surface.update(5, cam.position, false);
        const t = a.testMode; t?.setFull(true); for (let i = 0; i < 3; i++) { await new Promise((r) => requestAnimationFrame(() => r())); t?.draw(); }
        a.riverFlora.update(0, cam.position, false, false, month);
        a.riverDrift.surface.update(0, cam.position, false);
        return { flora: a.riverFlora.state(), drift: a.riverDrift.surface.mesh.visible,
          image: (a.renderer.render(a.scene, cam), a.renderer.domElement.toDataURL('image/png').split(',')[1]) };
      }, { view, look, month });
      fs.writeFileSync(path.join(out, `web-${name}.png`), Buffer.from(row.image, 'base64')); // (the canvas only: no HUD)
      delete row.image;
      result.views[name] = row; save();
      console.log(name, JSON.stringify(row.flora.drawn), row.drift);
      await ctx.close();
    }
  } finally { save(); await browser.close(); }
})().catch((e) => { result.error = e.stack; save(); console.error(e); process.exitCode = 1; });
