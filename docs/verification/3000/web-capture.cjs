// #3000: the web's billiard views for the Unreal comparison (the same table-local views as tests/test_billiards.py):
// the rack's numerals and stripes, the held cue looking over the table, and a charging stroke with the power meter.
//   PLAYWRIGHT_MODULE=… CHROME_PATH=… node docs/verification/3000/web-capture.cjs http://localhost:PORT OUT_DIR
const path = require('node:path');
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const [base, out] = process.argv.slice(2);
const BALLS = { feet: [0.2, -0.85], look: [0.45, 0, 0.75] };
const HELD = { feet: [-0.6, -1.0], look: [0.6, 0.3, 1.2] };
const CHARGE = { feet: [-0.672 - 1.2, 0], look: [-0.672, 0, 0.75] }; // the head spot (-length x 0.28) seen from 1.2 m behind
(async () => {
  const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH, args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
  try {
    const page = await browser.newPage({ viewport: { width: 1280, height: 720 } });
    await page.goto(`${base}/?shot&time=13&freeze&weather=clear&quality=3`);
    await page.waitForFunction(() => window.__app?.renderer && window.__app.billiardCues?.length, null, { timeout: 600000 });
    await page.evaluate(async () => {
      const { PLAYROOM: R } = await import('/src/config.js');
      const C = R.billiards, cos = Math.cos(C.yaw), sin = Math.sin(C.yaw);
      window.__tw = (tx, tz) => [R.x + C.x + cos * tx + sin * tz, R.z + C.z - sin * tx + cos * tz];
      window.__app.use({ kind: 'playhouse' });
    });
    await page.waitForTimeout(4000);
    const skip = page.getByText('Hoppa över');  // (the player-name question on a fresh profile)
    if (await skip.isVisible().catch(() => false)) await skip.click();
    await page.waitForTimeout(500);
    const view = (v) => page.evaluate(({ feet, look }) => {
      const app = window.__app, [fx, fz] = window.__tw(...feet), [lx, lz] = window.__tw(look[0], look[1]);
      const dx = lx - fx, dz = lz - fz, yaw = Math.atan2(-dx, -dz);
      app.player.spawn(fx, fz, yaw);
      app.camera.rotation.order = 'YXZ';
      app.camera.rotation.y = yaw;
      app.camera.rotation.x = Math.atan2(look[2] - app.player.eyeY, Math.hypot(dx, dz));
    }, v);
    const settle = async (ms = 2500) => { await page.waitForTimeout(ms); };
    await view(BALLS); await settle();
    await page.screenshot({ path: path.join(out, 'web-balls.png') });
    await page.evaluate(() => window.__app.billiardCues[0].take());
    await view(HELD); await settle();
    await page.screenshot({ path: path.join(out, 'web-held-cue.png') });
    await view(CHARGE); await settle(1500);
    const charging = await page.evaluate(() => window.__app.billiardCues[0].billiards.shoot(window.__app.camera));
    await view(CHARGE); await page.evaluate(() => { document.getElementById('hud').hidden = false; }); // (?shot keeps the HUD back)
    await page.waitForTimeout(600);
    await page.screenshot({ path: path.join(out, 'web-charging.png') });
    const meter = await page.evaluate(() => { const el = document.getElementById('cue-power'); return { hidden: el.hidden, text: el.textContent }; });
    console.log(JSON.stringify({ charging, meter }));
  } finally { await browser.close(); }
})().catch((e) => { console.error(e); process.exit(1); });
