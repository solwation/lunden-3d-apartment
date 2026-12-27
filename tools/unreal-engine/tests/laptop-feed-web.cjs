// #3221: the web's own views of Laptopen's Klipp feed (src/laptop.js) for the Unreal pairs: off, on (2 s in) and
// mid-swipe, from where one stands in Tilly's room, without a room (the laptop is then its own feed, not a computer).
//   tools/browsertest.sh node tools/unreal-engine/tests/laptop-feed-web.cjs http://localhost:PORT OUT
const fs = require('node:fs');
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const [game, out] = process.argv.slice(2);
(async () => {
  fs.mkdirSync(out, { recursive: true });
  const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH, args: ['--no-sandbox', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
  try {
    const page = await browser.newPage({ viewport: { width: 1280, height: 720 } });
    const errors = [];
    page.on('pageerror', (e) => errors.push(e.message));
    await page.addInitScript(() => { localStorage.setItem('lunden.name', 'Klara'); sessionStorage.setItem('lunden.nameSkipped', '1'); });
    await page.goto(`${game}/?shot&test=lazy&time=13&month=6&freeze&cloud=&mp=0`, { waitUntil: 'commit' });
    await page.waitForFunction(() => window.__app?.computerHub && window.__app.world?.furnitureTargets?.length, null, { timeout: 240000 });
    let close = false;
    const pose = () => page.evaluate(async (close) => {
      const a = __app, T = await import('three'), C = await import('/src/config.js');
      a.showOverlay(false); document.getElementById('corner-qr')?.setAttribute('hidden', '');
      const t = a.world.furnitureTargets.find((x) => x.kind === 'laptop' && x.part === 'screen');
      const m = t.screen ?? t.mesh; m.updateWorldMatrix(true, false);
      const centre = m.getWorldPosition(new T.Vector3()), front = new T.Vector3(0, 0, 1).transformDirection(m.matrixWorld);
      front.y = 0; front.normalize();
      // (Unreal's stand(): 110 cm in front of the screen; close_up(): 55 cm in front, 12 cm over its middle)
      const pos = centre.clone().addScaledVector(front, close ? .55 : 1.1);
      a.player.spawn(pos.x, pos.z, 0); a.player.pos.y = C.LEVELS[1].floor; a.player.eyeY = close ? centre.y + .12 : a.player.pos.y + 1.62;
      for (let i = 0; i < 4; i++) a.step(1 / 60);
      a.camera.position.set(pos.x, a.player.eyeY, pos.z); a.camera.lookAt(centre); a.camera.updateMatrixWorld(true);
      a.step(0);
      return true;
    }, close);
    const shot = async (name) => {
      await pose();
      await page.evaluate(() => { __app.testMode.setFull(true); __app.step(0); __app.testMode.draw(); });   // (?shot draws on demand)
      await page.waitForTimeout(300);
      await page.screenshot({ path: `${out}/${name}.png`, clip: { x: 0, y: 0, width: 1280, height: 720 }, timeout: 240000 });
      await page.evaluate(() => __app.testMode.setFull(false));
    };
    await shot('web-feed-off-laptop-home');
    const state = await page.evaluate(() => {
      const t = __app.world.furnitureTargets.find((x) => x.kind === 'laptop' && x.part === 'screen');
      t.toggle();                                                  // the screen's E: on (src/laptop.js screenT.toggle)
      for (let i = 0; i < 120; i++) t.update(1 / 60);              // 2 s into the first clip
      return { on: t.laptop.on, clip: t.laptop.feed.clip.key };
    });
    await shot('web-feed-laptop-home');
    close = true; await shot('web-feed-close-laptop-home'); close = false;
    await page.evaluate(() => {
      const t = __app.world.furnitureTargets.find((x) => x.kind === 'laptop' && x.part === 'screen');
      t.toggle();                                                  // E again: the swipe
      for (let i = 0; i < 12; i++) t.update(1 / 60);
    });
    close = true; await shot('web-feed-swipe-laptop-home');
    fs.writeFileSync(`${out}/web-feed.json`, JSON.stringify({ ...state, errors }, null, 2));
    console.log('web feed', JSON.stringify(state), errors.length, 'errors');
  } finally { await browser.close(); }
})();
