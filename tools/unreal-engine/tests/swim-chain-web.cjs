// #3335: the web side of the whole-river swim pairs: the real game page with the player put in Höje å at each of
// test_river_swim_chain.py's PLACES and floating there, the eye looking downstream (the river's current at the place).
//   PLAYWRIGHT_MODULE=… [THREE_DIR=…] tools/browsertest.sh node tools/unreal-engine/tests/swim-chain-web.cjs http://localhost:PORT OUT_DIR
// Writes OUT_DIR/web-swim-<name>.png and OUT_DIR/web-swim-chain.json (swimming, eye over the water, the place and heading).
const fs = require('node:fs/promises');
const path = require('node:path');
const {chromium} = require(process.env.PLAYWRIGHT_MODULE || 'playwright');

// web plan (x, z): the same places as tests/test_river_swim_chain.py
const PLACES = {upstream: [244.0, 54.4], downstream: [-40.0, 147.1], 'far-downstream': [-200.0, 215.9]};

async function main() {
  const [base = 'http://localhost:8846', out = '.'] = process.argv.slice(2);
  await fs.mkdir(out, {recursive: true});
  const browser = await chromium.launch({executablePath: process.env.CHROME_PATH || undefined,
    args: ['--no-sandbox', '--use-angle=swiftshader', '--enable-unsafe-swiftshader']});
  const result = {};
  try {
    for (const [name, [x, z]] of Object.entries(PLACES)) {
      const ctx = await browser.newContext({viewport: {width: 1280, height: 720}, deviceScaleFactor: 1});
      if (process.env.THREE_DIR) {
        const prefix = 'https://cdn.jsdelivr.net/npm/three@0.170.0/';
        await ctx.route(prefix + '**', (route) => route.fulfill({contentType: 'text/javascript',
          path: path.join(process.env.THREE_DIR, route.request().url().slice(prefix.length))}));
      }
      const page = await ctx.newPage();
      page.on('pageerror', (err) => console.error(err.message));
      const u = new URL(base);
      u.search = new URLSearchParams({shot: '', at: [x, z, 0, 0].join(','), quality: '4', res: 'full', cloud: '',
        time: '14', year: '2026', month: '6', day: '15', weather: 'clear', freeze: ''});
      await page.goto(u.href, {waitUntil: 'commit'});
      await page.waitForFunction(() => !!window.__app?.renderer && !!window.__app?.player, null, {polling: 500, timeout: 600000});
      const skip = page.locator('#player-skip');
      if (await skip.isVisible().catch(() => false)) await skip.click();
      await page.evaluate(() => { document.getElementById('hud').hidden = false; document.getElementById('corner-qr').hidden = true; });
      result[name] = await page.evaluate(async ({x, z}) => {
        const {player, step, camera} = window.__app;
        const {riverAt, waterYAt} = await import('/src/riverbridge.js');
        const {swimBedY} = await import('/src/farwalk.js');
        const {currentDir} = await import('/src/swim.js');
        const frames = async (n) => { for (let i = 0; i < n; i++) { step(1 / 60); if (i % 20 === 19) await new Promise((r) => setTimeout(r, 0)); } };
        window.__app.touch.enabled = true;
        const r = riverAt(x, z), d = currentDir(r);
        player.pos.set(r.x, swimBedY(r.x, r.z), r.z);
        player.swimCheck();
        for (let i = 0; i < 240 && !player.swim; i++) await frames(1);
        // the eye downstream: forward = (-sin yaw, -cos yaw) (docs/development/local-development.md)
        await frames(60);
        camera.rotation.set(-4 * Math.PI / 180, Math.atan2(-d.x, -d.z), 0, 'YXZ');
        await frames(2);
        const p = player.pos;
        return {swim: !!player.swim, at: [p.x, p.z], eyeOverWater: camera.position.y - waterYAt(p.x, p.z), downstream: [d.x, d.z],
          yawDeg: camera.rotation.y * 180 / Math.PI};
      }, {x, z});
      await page.waitForTimeout(400);
      await page.screenshot({path: path.join(out, `web-swim-${name}.png`), timeout: 240000});
      console.log(name, JSON.stringify(result[name]));
      await ctx.close();
    }
  } finally {
    await browser.close();
  }
  await fs.writeFile(path.join(out, 'web-swim-chain.json'), JSON.stringify(result, null, 1) + '\n');
}
main().catch((e) => { console.error(e); process.exit(1); });
