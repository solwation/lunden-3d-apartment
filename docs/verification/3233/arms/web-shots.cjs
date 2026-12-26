// #3233: the web halves of test_spider_suit.py's arm pictures: the suit on, the same eye (result.json `poses`) and the
// arms in the same state (hand.js suitArms fed directly, as spidersuit.js feedHand does).
// Unreal (x, y, z) cm = web (x, z, y) m x 100; Unreal yaw Y looks along web (cos Y, sin Y) in (x, z).
//   python3 -m http.server 8233 &   (repository root)
//   tools/browsertest.sh node docs/verification/3233/arms/web-shots.cjs http://127.0.0.1:8233 RESULT_JSON OUT
const fs = require('node:fs'), path = require('node:path'), kit = require('../../../../tools/testkit.cjs');
const [base, resultFile, out] = process.argv.slice(2);
const { poses } = JSON.parse(fs.readFileSync(resultFile, 'utf8'));
const VIEWS = { 'suit-web-hand': 'unreal-suit-web-hand', 'suit-climb-hands': 'unreal-suit-climb-hands', 'swing': 'unreal-swing' };
fs.mkdirSync(out, { recursive: true });
(async () => {
  const browser = await kit.launch(), log = {};
  try {
    for (const [name, key] of Object.entries(VIEWS)) {
      const view = poses[key];
      if (!view) { console.log(name, 'no Unreal pose'); continue; }
      const ctx = await browser.newContext({ viewport: { width: 960, height: 600 }, deviceScaleFactor: 1 });
      await ctx.addInitScript(() => { localStorage.setItem('lunden.name', 'Handtest'); sessionStorage.setItem('lunden.nameSkipped', '1'); });
      const p = await ctx.newPage();
      p.on('pageerror', (e) => console.log(name, 'pageerror', e.message));
      await p.goto(`${base}/?test=lazy&shot&cloud=&mp=0&time=14&month=6&weather=clear&freeze`, { waitUntil: 'domcontentloaded' });
      await p.waitForFunction(() => window.__app?.suit, null, { timeout: 300000 });
      await kit.skipNameDialog(p);
      await p.evaluate(() => __app.showOverlay(true));
      if (await p.locator('#start-go').isVisible()) await p.locator('#start-go').click(); else await p.locator('#start-touch').click();
      log[name] = await p.evaluate(async ({ name, view }) => {
        const a = __app, T = await import('three'), [ex, ez, ey] = view.eye.map((v) => v / 100), rad = Math.PI / 180;
        a.renderer.setAnimationLoop(null); a.showOverlay(false);
        const pose = () => {
          a.camera.position.set(ex, ey, ez);
          a.camera.rotation.set(view.pitch * rad, Math.atan2(-Math.cos(view.yaw * rad), -Math.sin(view.yaw * rad)), 0, 'YXZ');
          a.camera.updateMatrixWorld(true);
        };
        a.player.pos.set(ex, ey - 1.6, ez);
        for (let i = 0; i < 6; i++) a.step(0.05);
        a.suit.putOn();
        a.suit.update = () => {}; // (the arms are fed here, not from the player's own state)
        const h = a.hand, st = h.suit;
        st.on = true; st.climb = name === 'suit-climb-hands'; st.up = st.climb ? 0.8 : 0; st.side = 0;
        st.swing = name === 'swing' ? new T.Vector3(view.anchor[0] / 100, view.anchor[2] / 100, view.anchor[1] / 100) : null;
        if (name === 'suit-web-hand') h.webShot();
        pose();
        for (let i = 0; i < (st.climb ? 9 : 5); i++) { pose(); h.update(0.05, null, null, null); }
        a.testMode?.setFull(true);
        for (let i = 0; i < 3; i++) { await new Promise((r) => requestAnimationFrame(() => r())); pose(); a.testMode?.draw(); }
        const cam = (m, k = 1) => [-m.position.z, k * m.position.x, m.position.y].map((v) => +(v * 100).toFixed(2));
        return { right: cam(h.right.hand), left: h.left.hand.visible ? cam(h.left.hand, -1) : null, webT: h.webT, mix: h.sMix, phase: h.cPhase };
      }, { name, view });
      await p.addStyleTag({ content: 'body *:not(canvas) { visibility: hidden !important } canvas { visibility: visible !important }' });
      await p.screenshot({ path: path.join(out, `web-${name}.png`), timeout: 300000 });
      console.log(name, JSON.stringify(log[name]));
      await ctx.close();
    }
  } finally { fs.writeFileSync(path.join(out, 'web-shots.json'), JSON.stringify(log, null, 1)); await browser.close(); }
})().catch((e) => { console.error(e); process.exitCode = 1; });
