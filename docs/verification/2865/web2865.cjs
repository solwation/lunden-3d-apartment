// #2865 web reference: the TV remote's ghost with its edge outline on the grass south of the patio (as #2623's
// web2623.cjs) and at its home on the coffee table (looking at the home's E box from test_place.py's TAKE spot).
// tools/browsertest.sh node docs/verification/2865/web2865.cjs <repo> <url> <out>
const path = require('node:path');
const kit = require(path.resolve(process.argv[2], 'tools/testkit.cjs'));
const [, , repo, base, out] = process.argv;
(async () => {
  const browser = await kit.launch();
  const rows = {};
  try {
    const { page } = await kit.open(browser, base + '/?shot&cloud=&month=6&time=13&freeze&weather=clear', { lazy: true });
    await kit.skipNameDialog(page);
    await page.evaluate(() => { const A = window.__app; A.showOverlay(false); A.touch.enabled = true; });
    const frames = (n) => page.evaluate(async (n) => { for (let i = 0; i < n; i++) await new Promise((r) => requestAnimationFrame(r)); }, n);
    const aimLoop = async () => { for (let k = 0; k < 4; k++) { await frames(3); await page.evaluate(() => window.__aim()); } };
    // 1. the grass, looking 1.2 m ahead at the feet (test_place.py's grass place and yaw)
    for (const d of [0, 15, -15, 30, -30, 45, -45]) {
      await page.evaluate(({ uyaw }) => {
        const A = window.__app, x = 2.8765, z = 19.2224, a = uyaw * Math.PI / 180, dx = Math.cos(a), dz = Math.sin(a);
        if (!A.remote.held) A.remote.take();
        A.player.spawn(x, z, Math.atan2(-dx, -dz));
        window.__aim = () => { const c = A.camera.position, t = { x: c.x + 1.2 * dx, y: A.player.pos.y, z: c.z + 1.2 * dz };
          A.camera.rotation.set(Math.atan2(t.y - c.y, Math.hypot(t.x - c.x, t.z - c.z)), Math.atan2(-(t.x - c.x), -(t.z - c.z)), 0, 'YXZ'); A.camera.updateMatrixWorld(); };
        window.__aim();
      }, { uyaw: 190 + d });
      await aimLoop();
      rows.grass = await page.evaluate(() => ({ place: !!window.__app.placement.target(), ghost: window.__app.placement.ghost.visible }));
      if (rows.grass.ghost) break;
    }
    await kit.shot(page, path.join(out, 'web-grass-ghost.png'), { frames: 3, restore: false });
    // 2. the home: from TAKE (Unreal 398, 985) look at the remote's empty home
    await page.evaluate(() => {
      const A = window.__app;
      A.player.spawn(3.98, 9.85, 0);
      window.__aim = () => { const p = A.remote.backTarget.pickable, t = p.getWorldPosition(p.position.clone()), c = A.camera.position;
        A.camera.rotation.set(Math.atan2(t.y - c.y, Math.hypot(t.x - c.x, t.z - c.z)), Math.atan2(-(t.x - c.x), -(t.z - c.z)), 0, 'YXZ'); A.camera.updateMatrixWorld(); };
      window.__aim();
    });
    await aimLoop();
    rows.home = await page.evaluate(() => { const A = window.__app, f = A.focus().focused, h = A.remote.homeMatrix?.();
      return { focusIsHome: f === A.remote.backTarget, ghost: A.placement.ghost.visible, ghostAt: A.placement.ghost.position.toArray(),
        home: h && [h.elements[12], h.elements[13], h.elements[14]] }; });
    await kit.shot(page, path.join(out, 'web-home-ghost.png'), { frames: 3, restore: false });
  } finally { await browser.close(); }
  console.log(JSON.stringify(rows));
  require('node:fs').writeFileSync(path.join(out, 'web-2865.json'), JSON.stringify(rows, null, 1));
})().catch((e) => { console.error(e); process.exit(1); });
