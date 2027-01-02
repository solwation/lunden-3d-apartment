// #2654: the web halves of the outdoor cat pairs. For each scene in outdoor-cats-scenes.json the real app's outdoor cat is put at
// its schedule for the same second of the same baked day (export-outdoor-cats.js BAKE_DAYS) and photographed from the same
// offset as tools/unreal-engine/tests/test_outdoor_cats.py does in Unreal. The visitor's local reactions (seek, flee, notice)
// are held off, as in the baked day.
//   python3 tools/devserve.py 8182 . ; tools/browsertest.sh node tools/unreal-engine/tests/outdoor-cats-web.cjs http://localhost:8182 OUT
const fs = require('node:fs'), path = require('node:path'), kit = require('../../testkit.cjs');
const [base = 'http://localhost:8182', out = 'docs/verification/2654'] = process.argv.slice(2);
const scenes = JSON.parse(fs.readFileSync(path.join(__dirname, 'outdoor-cats-scenes.json'), 'utf8')).scenes;
fs.mkdirSync(out, { recursive: true });
const result = { scenes: {}, errors: [] }, save = () => fs.writeFileSync(path.join(out, 'web-pairs.json'), JSON.stringify(result, null, 1));
(async () => {
  const browser = await kit.launch();
  try {
    for (const scene of scenes) {
      // a fresh context per scene (no resumed clock); the sky at the scene's own hour, as Unreal's sky gets it
      const ctx = await browser.newContext({ viewport: { width: 1280, height: 720 }, deviceScaleFactor: 1 });
      await ctx.addInitScript(() => { localStorage.setItem('lunden.name', 'Kattest'); sessionStorage.setItem('lunden.nameSkipped', '1'); });
      const p = await ctx.newPage();
      p.on('pageerror', (e) => { result.errors.push(e.message); save(); });
      const month = scene.season === 'summer' ? 7 : 4, hour = (scene.second / 3600).toFixed(4);
      await p.goto(`${base}/?test=lazy&shot&cloud=&mp=0&time=${hour}&month=${month}&weather=clear&freeze`, { waitUntil: 'domcontentloaded' });
      await p.waitForFunction(() => window.__app?.outdoorCats, null, { timeout: 300000 });
      await kit.skipNameDialog(p);
      await p.evaluate(() => __app.showOverlay(true));
      if (await p.locator('#start-go').isVisible()) await p.locator('#start-go').click(); else await p.locator('#start-touch').click();
      const row = await p.evaluate(async (scene) => {
        const a = __app, O = a.outdoorCats, { BAKE_DAYS } = await import('/tools/unreal-engine/export-outdoor-cats.js');
        a.renderer.setAnimationLoop(null); a.showOverlay(false);
        if (a.cat.visible) a.cat.hide();
        const start = BAKE_DAYS[scene.season].start + (scene.variant ?? 0) * 86400; // (the variant's day)
        let clock = start + scene.second - 0.35;
        O.now = () => clock;
        // the baked day's clock: the hour is the time into that day and the month its own (export-outdoor-cats.js bakeDay), and
        // each brain decides afresh with them (its remembered needs and outing came from the page's own start-up clock)
        O.env.hour = () => (clock - start) / 3600; O.env.month = () => BAKE_DAYS[scene.season].month;
        O.cats.forEach((q) => { q.memo = { n: NaN, needs: null }; q.outing = null; q.legInfo = []; q.explorationStop = null; });
        const c = O.cats.find((q) => q.name === scene.cat);
        const hold = () => O.cats.forEach((q) => { q.st = 'route'; q.alpha = 1; q.reactT = 1e9; });
        hold(); O.cats.forEach((q) => O.place(q, O.scheduled(q)));
        const run = (n, dt) => { for (let i = 0; i < n; i++) { clock += dt; hold(); a.step(dt); } };
        run(1, 0.05);
        // (far from the visitor a cat keeps to its loop; near, it is on its outing: stand near first, then at the offset)
        a.player.spawn(c.x + scene.offset[0], c.z + scene.offset[1], 0);
        run(2, 0.05);
        const gy = c.group.position.y;
        a.player.spawn(c.x + scene.offset[0], c.z + scene.offset[1], 0);
        await c.puppet.figure.want('full', { first: true, whole: true }); // (#3552: its body, all at once)
        run(4, 0.05);
        const cam = a.camera.position, dx = c.x - cam.x, dz = c.z - cam.z, ty = c.group.position.y + 0.15;
        a.camera.rotation.set(Math.atan2(ty - cam.y, Math.hypot(dx, dz)), Math.atan2(-dx, -dz), 0, 'YXZ');
        a.camera.updateMatrixWorld(true);
        const t = a.testMode; t?.setFull(true); for (let i = 0; i < 3; i++) { await new Promise((r) => requestAnimationFrame(() => r())); t?.draw(); }
        return { cat: c.name, st: c.st, activity: c.activity, walking: c.walking, x: c.x, z: c.z, h: c.h, groundY: gy, yaw: c.yaw,
          eye: [cam.x, cam.y, cam.z], visible: c.group.visible, full: c.puppet.figure.level, clock, at: (clock - start) };
      }, scene);
      await p.screenshot({ path: path.join(out, `${scene.file}-web.png`), timeout: 300000 });
      result.scenes[scene.file] = { ...row, hud: await p.evaluate(() => __app.day?.hour) }; save();
      console.log(scene.file, JSON.stringify(row));
      await ctx.close();
    }
  } finally { save(); await browser.close(); }
})().catch((e) => { result.error = e.stack; save(); console.error(e); process.exitCode = 1; });
