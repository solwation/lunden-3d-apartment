// #3226: the web halves of test_bicycle_motion.py's steering pictures: a courtyard bike placed where Unreal's Hus L bike stood, its
// handlebar steered steerMax to the right (bikeride.js bikeVertexAt via place(…, { steer })), seen from the saddle and from above behind.
// Unreal (x, y, z) cm = web (x, z, y) m x 100; Unreal yaw Y looks along web (cos Y, sin Y) in (x, z): the web yaw is -Y, and
// Unreal's right-positive steer is the web's left-positive steer negated.
//   python3 -m http.server 8826 &   (repository root)
//   tools/browsertest.sh node docs/verification/3226/web-shots.cjs http://127.0.0.1:8826 RESULT_JSON OUT
const fs = require('node:fs'), path = require('node:path'), kit = require('../../../tools/testkit.cjs');
const [base, resultFile, out] = process.argv.slice(2);
const { steerViews } = JSON.parse(fs.readFileSync(resultFile, 'utf8'));
fs.mkdirSync(out, { recursive: true });
(async () => {
  const browser = await kit.launch(), log = {};
  try {
    for (const name of ['riding', 'above']) {
      const view = steerViews[name], bikeView = steerViews.bike;
      const ctx = await browser.newContext({ viewport: { width: 1280, height: 720 }, deviceScaleFactor: 1 });
      await ctx.addInitScript(() => { localStorage.setItem('lunden.name', 'Cykeltest'); sessionStorage.setItem('lunden.nameSkipped', '1'); });
      const p = await ctx.newPage();
      p.on('pageerror', (e) => console.log(name, 'pageerror', e.message));
      await p.goto(`${base}/?test=lazy&shot&cloud=&mp=0&time=14&month=6&weather=clear&freeze`, { waitUntil: 'domcontentloaded' });
      await p.waitForFunction(() => window.__app?.cat, null, { timeout: 300000 });
      await kit.skipNameDialog(p);
      await p.evaluate(() => __app.showOverlay(true));
      if (await p.locator('#start-go').isVisible()) await p.locator('#start-go').click(); else await p.locator('#start-touch').click();
      log[name] = await p.evaluate(async ({ name, view, bikeView }) => {
        const a = __app, T = await import('three'), [ex, ez, ey] = view.camera.map((v) => v / 100), rad = Math.PI / 180;
        a.renderer.setAnimationLoop(null); a.showOverlay(false);
        const pose = () => {
          a.camera.position.set(ex, ey, ez);
          a.camera.rotation.set(view.pitch * rad, Math.atan2(-Math.cos(view.yaw * rad), -Math.sin(view.yaw * rad)), 0, 'YXZ');
          a.camera.fov = 2 * Math.atan(Math.tan(view.fov * Math.PI / 360) / (16 / 9)) * 180 / Math.PI;
          a.camera.updateProjectionMatrix(); a.camera.updateMatrixWorld(true);
        };
        a.player.pos.set(ex, ey - 1.6, ez);
        for (let i = 0; i < 10; i++) a.step(0.05);
        // (the yard racks' instanced bikes, the Hus L one among them, take no `anim` in streetlife.js place(): a courtyard bike, whose
        // place() turns the fork as the ridden one's, stands in at the Unreal bike's spot)
        const bike = a.world.bicycles.find((b) => b.id.startsWith('courtyard-'));
        const info = { id: bike.id };
        const [bx, bz, by] = bikeView.at.map((v) => v / 100), steer = -bikeView.steerDeg * rad;
        const place = () => bike.place(new T.Vector3(bx, by, bz), -bikeView.heading * rad, bikeView.pitch * rad, { wheel: 0, crank: 0, steer });
        place(); pose();
        for (let i = 0; i < 40; i++) a.hand.update(0.05, null, null, name === 'riding' ? bike : null);
        a.testMode?.setFull(true);
        for (let i = 0; i < 3; i++) { await new Promise((r) => requestAnimationFrame(() => r())); place(); pose(); a.testMode?.draw(); }
        return { ...info, steer, hands: a.hand.visible, animKey: bike.animKey, at: bike.position.toArray() };
      }, { name, view, bikeView });
      await p.addStyleTag({ content: 'body *:not(canvas) { visibility: hidden !important } canvas { visibility: visible !important }' });
      await p.screenshot({ path: path.join(out, `web-steer-${name}.png`), timeout: 300000 });
      console.log(name, JSON.stringify(log[name]));
      await ctx.close();
    }
  } finally { fs.writeFileSync(path.join(out, 'web-shots.json'), JSON.stringify(log, null, 1)); await browser.close(); }
})().catch((e) => { console.error(e); process.exitCode = 1; });
