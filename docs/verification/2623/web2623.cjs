// #2623 web reference: carry the TV remote to the outdoor places of test_place.py, look 1.2 m ahead at the feet, show the
// ghost, turn with R (placement.turn) as many times as the Unreal test, screenshot, put it down (E), screenshot.
const path = require('node:path');
const kit = require(path.resolve(process.argv[2], 'tools/testkit.cjs'));
const [, , repo, base, out] = process.argv;
// name, Unreal cm (x, y), Unreal yaw of the look, R presses (test_place.py PLACES)
const PLACES = [["patio", 284.23, 1521.07, 70, 1], ['grass', 287.65, 1922.24, 190, 3], ['gravel', -2515, 2445, 10, 2], ['road', 287.5, -1200, 70, 1]];
(async () => {
  const browser = await kit.launch();
  const rows = [];
  try {
    const { page } = await kit.open(browser, base + '/?shot&cloud=&month=6&time=13&freeze&weather=clear', { lazy: true });
    await kit.skipNameDialog(page);
    await page.evaluate(() => { const A = window.__app; A.showOverlay(false); A.touch.enabled = true; });
    const frames = (n) => page.evaluate(async (n) => { for (let i = 0; i < n; i++) await new Promise((r) => requestAnimationFrame(r)); }, n);
    for (const [name, ux, uy, uyaw0, turns] of PLACES) {
      // the look's yaw nearest the planned one (15° steps) that offers a place, as test_place.py does
      let info = null;
      for (const d of [0, 15, -15, 30, -30, 45, -45, 60, -60, 90, -90, 120, -120, 150, -150, 180]) {
        const uyaw = uyaw0 + d;
        await page.evaluate(({ ux, uy, uyaw }) => {
          const A = window.__app, x = ux / 100, z = uy / 100, a = uyaw * Math.PI / 180, dx = Math.cos(a), dz = Math.sin(a);
          if (!A.remote.held) A.remote.take();
          A.player.spawn(x, z, Math.atan2(-dx, -dz));
          window.__aim = () => { const c = A.camera.position, feet = A.player.pos.y, t = { x: c.x + 1.2 * dx, y: feet, z: c.z + 1.2 * dz };
            A.camera.rotation.set(Math.atan2(t.y - c.y, Math.hypot(t.x - c.x, t.z - c.z)), Math.atan2(-(t.x - c.x), -(t.z - c.z)), 0, 'YXZ'); A.camera.updateMatrixWorld(); };
          window.__aim();
        }, { ux, uy, uyaw });
        for (let k = 0; k < 4; k++) { await frames(3); await page.evaluate(() => window.__aim()); }
        const t = await page.evaluate(() => { const p = window.__app.placement.target(); return p ? { point: p.point.toArray(), yaw: p.yaw } : null; });
        if (!t) continue;
        for (let i = 0; i < turns; i++) { await page.evaluate(() => { window.__aim(); window.__app.placement.turn(); }); await frames(2); }
        await page.evaluate(() => window.__aim()); await frames(3); await page.evaluate(() => window.__aim()); await frames(2);
        info = await page.evaluate(({ uyaw, before }) => { const A = window.__app, p = A.placement.target();
          return { uyaw, held: A.remote.held, eye: A.camera.position.toArray(), target: p && p.point.toArray(), yawBefore: before, yaw: p?.yaw,
            ghost: A.placement.ghost.visible, ghostAt: A.placement.ghost.position.toArray(), fov: A.camera.fov }; }, { uyaw, before: t.yaw });
        break;
      }
      if (!info) { console.log(name, 'no place found'); continue; }
      console.log(name, JSON.stringify(info));
      await kit.shot(page, path.join(out, `web-${name}-ghost.png`), { frames: 3, restore: false });
      const placed = await page.evaluate(() => {
        const A = window.__app, t = A.placement.target();
        if (!t) return { placed: false };
        A.use(t);
        A.step(0);
        return { placed: !A.remote.held, at: A.remote.where().toArray(), yaw: A.remote.model.rotation.y };
      });
      console.log(name, 'placed', JSON.stringify(placed));
      await kit.shot(page, path.join(out, `web-${name}-placed.png`), { frames: 3, restore: false });
      rows.push({ name, ...info, placed });
      await page.evaluate(() => { const A = window.__app; if (!A.remote.held) A.remote.take(); A.step(0); });
    }
  } finally { await browser.close(); }
  require('node:fs').writeFileSync(path.join(out, 'web-place.json'), JSON.stringify(rows, null, 1));
})().catch((e) => { console.error(e); process.exit(1); });
