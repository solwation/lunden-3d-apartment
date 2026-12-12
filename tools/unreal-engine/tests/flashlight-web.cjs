// #2713: the web side of the flashlight comparison: the real game page, where another player arrives as the room sends a
// holder of the lamp (`{ t: 's', i, p, r, look, hi: 'flashlight', av }` into src/ghosts.js Ghosts.message, five a second)
// and is drawn by the web's own ghost code (ghostprops.js flashlight, carryPose). Same places as
// tools/unreal-engine/tests/test_flashlight_shared.py: the camera where the Unreal camera stood, the other player 2.6 m
// ahead, across the view, looking 15 degrees down; then the same player with the lamp pocketed (no `hi`).
//   PLAYWRIGHT_MODULE=… [THREE_DIR=…] node tools/unreal-engine/tests/flashlight-web.cjs http://localhost:PORT OUT_DIR SPOT_JSON
// SPOT_JSON: { "eye": [x, y, z] Unreal cm, "feet": [x, y, z] Unreal cm, "face": Unreal yaw degrees } (result.json "spot").
// Writes OUT_DIR/web-sees-unreal-{lamp,pocket}.png and OUT_DIR/web-flashlight.json.
const fs = require('node:fs/promises');
const path = require('node:path');
const {chromium} = require(process.env.PLAYWRIGHT_MODULE || 'playwright');

const LOOK = '012340100177'; // (the test's look)

async function main() {
  const [base = 'http://localhost:8846', out = '.', spotJson = '{}'] = process.argv.slice(2);
  const spot = JSON.parse(spotJson);
  await fs.mkdir(out, {recursive: true});
  const web = (v) => [v[0] / 100, v[2] / 100, v[1] / 100]; // Unreal (x, y, z) cm = the web's (x, z, y) m
  const eye = web(spot.eye), feet = web(spot.feet);
  const browser = await chromium.launch({executablePath: process.env.CHROME_PATH || undefined,
    args: ['--no-sandbox', '--use-angle=swiftshader', '--enable-unsafe-swiftshader']});
  const result = {spot};
  try {
    const ctx = await browser.newContext({viewport: {width: 1280, height: 720}, deviceScaleFactor: 1});
    if (process.env.THREE_DIR) {
      const prefix = 'https://cdn.jsdelivr.net/npm/three@0.170.0/';
      await ctx.route(prefix + '**', (route) => route.fulfill({contentType: 'text/javascript',
        path: path.join(process.env.THREE_DIR, route.request().url().slice(prefix.length))}));
    }
    const page = await ctx.newPage();
    page.on('pageerror', (err) => console.error(err.message));
    const u = new URL(base);
    u.search = new URLSearchParams({shot: '', at: `${eye[0].toFixed(2)},${eye[2].toFixed(2)},0,0,${feet[1].toFixed(2)}`, quality: '4', res: 'full', cloud: '',
      time: '23', year: '2026', month: '6', day: '15', weather: 'clear', freeze: ''});
    await page.goto(u.href, {waitUntil: 'commit'});
    await page.waitForFunction(() => !!window.__app?.renderer && !!window.__app?.player && !!window.__app?.ghosts, null, {polling: 500, timeout: 600000});
    const skip = page.locator('#player-skip');
    if (await skip.isVisible().catch(() => false)) await skip.click();
    await page.evaluate(() => { document.getElementById('hud').hidden = false; document.getElementById('corner-qr').hidden = true; });
    const run = (hi) => page.evaluate(async ({ hi, LOOK, feet, face }) => {
      const {step, ghosts, camera} = window.__app;
      ghosts.connect = () => {}; ghosts.on = true; // (the others are drawn only with multiplayer on; no socket: the rows come from here)
      // main.js: r = the camera yaw (three.js rotation.y); an Unreal yaw u faces the web's direction (cos u, sin u) in (x, z)
      const ry = -face * Math.PI / 180 - Math.PI / 2;
      const send = () => ghosts.message(JSON.stringify({ t: 's', i: 'unreal-1', n: 'Lampa', av: LOOK, p: feet, r: ry,
        look: [0, -15 * Math.PI / 180], ...(hi ? { hi } : {}) }));
      for (let t = 0; t < 2.4; t += 0.2) {
        send();
        for (let i = 0; i < 12; i++) { step(1 / 60); ghosts.update(1 / 60); }
        await new Promise((r) => setTimeout(r, 200));
      }
      const g = ghosts.others.get('unreal-1'), at = g?.root.position;
      if (at) {
        const e = camera.position, dx = at.x - e.x, dz = at.z - e.z;
        camera.rotation.order = 'YXZ'; camera.rotation.y = Math.atan2(-dx, -dz); camera.rotation.x = Math.atan2(at.y + 0.9 - e.y, Math.hypot(dx, dz));
      }
      window.__app.frame(1 / 60);
      return { ghost: !!g, hi: g?.hi ?? null, prop: !!g?.itemProp?.visible, feet: at ? [at.x, at.y, at.z] : null, eye: camera.position.toArray() };
    }, { hi, LOOK, feet, face: spot.face });
    for (const [name, hi] of [['lamp', 'flashlight'], ['pocket', '']]) {
      result[name] = await run(hi);
      await page.waitForTimeout(400);
      await page.screenshot({path: path.join(out, `web-sees-unreal-${name}.png`), timeout: 240000});
      console.log(name, JSON.stringify(result[name]));
    }
  } finally {
    await browser.close();
  }
  await fs.writeFile(path.join(out, 'web-flashlight.json'), JSON.stringify(result, null, 1) + '\n');
}
main().catch((e) => { console.error(e); process.exit(1); });
