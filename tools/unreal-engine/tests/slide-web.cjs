// #2708: the web side of the slide comparison: the real game page in the courtyard, the player at the slide's ladder looking
// at its pick box, then the web's own SlideRide (main.js use → slideRide.begin, its update in the frame loop) stopped at the
// same ride times as test_slide_ride.py's pictures: on the deck, in the chute, and after it, looking back at the slide.
//   PLAYWRIGHT_MODULE=… [THREE_DIR=…] tools/browsertest.sh node tools/unreal-engine/tests/slide-web.cjs http://localhost:PORT OUT_DIR
// Writes OUT_DIR/web-*.png and OUT_DIR/web-slide.json (the eye and phase per picture).
const fs = require('node:fs/promises');
const path = require('node:path');
const {chromium} = require(process.env.PLAYWRIGHT_MODULE || 'playwright');

async function main() {
  const [base = 'http://localhost:8846', out = '.'] = process.argv.slice(2);
  await fs.mkdir(out, {recursive: true});
  const browser = await chromium.launch({executablePath: process.env.CHROME_PATH || undefined,
    args: ['--no-sandbox', '--use-angle=swiftshader', '--enable-unsafe-swiftshader']});
  const result = {};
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
    u.search = new URLSearchParams({shot: '', at: '-28.65,28.6,-90,0', quality: '4', res: 'full', cloud: '', time: '14', year: '2026',
      month: '6', day: '15', weather: 'clear', freeze: ''});
    await page.goto(u.href, {waitUntil: 'commit'});
    await page.waitForFunction(() => !!window.__app?.renderer && !!window.__app?.slideRide, null, {polling: 500, timeout: 600000});
    const skip = page.locator('#player-skip');
    if (await skip.isVisible().catch(() => false)) await skip.click();
    await page.evaluate(() => { document.getElementById('hud').hidden = false; document.getElementById('corner-qr').hidden = true; });
    const run = (what) => page.evaluate(async (what) => {
      const {player, step, camera, scene, slideRide, use, frame} = window.__app;
      window.__app.touch.enabled = true; // (main.js active(): the loop runs the ride only while playing)
      const face = (tx, ty, tz) => {
        const e = camera.position, dx = tx - e.x, dz = tz - e.z;
        camera.rotation.order = 'YXZ'; camera.rotation.y = Math.atan2(-dx, -dz); camera.rotation.x = Math.atan2(ty - e.y, Math.hypot(dx, dz));
      };
      const pick = scene.getObjectByName('slide-ladder');
      if (what === 'ladder') { for (let i = 0; i < 20; i++) step(1 / 60); const p = new pick.constructor().position; const w = pick.getWorldPosition(p); face(w.x, w.y, w.z); }
      if (what === 'ride') { use(pick.userData.door); }
      if (what.startsWith('t=')) { const t = Number(what.slice(2)); while (slideRide.active && slideRide.elapsed < t) step(Math.min(1 / 60, t - slideRide.elapsed + 1e-6)); if (t < 1.8) {} }
      if (what === 'after') { while (slideRide.active) step(1 / 60); for (let i = 0; i < 20; i++) step(1 / 60); face(-27.02, 1.6, 28.6); }
      frame(1 / 60);
      const e = camera.position;
      return { active: slideRide.active, phase: slideRide.phase ?? null, elapsed: slideRide.elapsed ?? null, eye: [e.x, e.y, e.z],
        eyeUnreal: [e.x * 100, e.z * 100, e.y * 100], yawDeg: camera.rotation.y * 180 / Math.PI, pitchDeg: camera.rotation.x * 180 / Math.PI,
        prompt: document.getElementById('prompt')?.textContent ?? null };
    }, what);
    for (const [name, what] of [['web-ladder', 'ladder'], [null, 'ride'], ['web-deck', 't=1.8'], ['web-chute', 't=2.2'], ['web-after', 'after']]) {
      const r = await run(what);
      if (!name) continue;
      result[name] = r;
      await page.waitForTimeout(300);
      await page.screenshot({path: path.join(out, name + '.png'), timeout: 240000});
      console.log(name, JSON.stringify(r));
    }
  } finally {
    await browser.close();
  }
  await fs.writeFile(path.join(out, 'web-slide.json'), JSON.stringify(result, null, 1) + '\n');
}
main().catch((e) => { console.error(e); process.exit(1); });
