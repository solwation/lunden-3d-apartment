// #2706: the web side of the dive comparison: the real game page at the local swim reach east of the car bridge, the player
// put in the water there and driven through the web's own player / DiveLook / DiveAir by stepping the main loop: a dive held
// to the bed looking upstream, the air meter, the warning and the surfacing. Screenshots include the DOM wash and the meter.
//   PLAYWRIGHT_MODULE=… [THREE_DIR=…] tools/browsertest.sh node tools/unreal-engine/tests/dive-web.cjs http://localhost:PORT OUT_DIR
// Writes OUT_DIR/web-*.png and OUT_DIR/web-dive.json (depths, eye heights, air and warning per shot).
const fs = require('node:fs/promises');
const path = require('node:path');
const {chromium} = require(process.env.PLAYWRIGHT_MODULE || 'playwright');

const AT = {x: 40.5, z: 120.8, yawDeg: -90}; // (the reach's middle third, looking upstream = east)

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
    u.search = new URLSearchParams({shot: '', at: [AT.x, AT.z, AT.yawDeg, 0].join(','), quality: '4', res: 'full', cloud: '',
      time: '14', year: '2026', month: '6', day: '15', weather: 'clear', freeze: ''});
    await page.goto(u.href, {waitUntil: 'commit'});
    await page.waitForFunction(() => !!window.__app?.renderer && !!window.__app?.player, null, {polling: 500, timeout: 600000});
    // the first visit's name dialog (skipped, as a visitor would) and the desktop's phone QR card stay out of the pictures
    const skip = page.locator('#player-skip');
    if (await skip.isVisible().catch(() => false)) await skip.click();
    // as in a started visit: the HUD (with #air) shown, the start screen's QR card hidden
    await page.evaluate(() => { document.getElementById('hud').hidden = false; document.getElementById('corner-qr').hidden = true; });
    const run = (what) => page.evaluate(async ({ what, AT }) => {
      const {player, step, diveAir, camera} = window.__app;
      const { SWIM } = await import('/src/config.js');
      const { waterYAt } = await import('/src/riverbridge.js');
      const frames = async (n) => { for (let i = 0; i < n; i++) { step(1 / 60); if (i % 20 === 19) await new Promise((r) => setTimeout(r, 0)); } };
      window.__app.touch.enabled = true; // (main.js active(): the loop moves the player only with the pointer locked or touch on)
      if (what === 'enter') {
        const { swimBedY } = await import('/src/farwalk.js');
        player.pos.set(AT.x, swimBedY(AT.x, AT.z), AT.z); // (feet on the bed: in the water, player.js swimCheck starts the swim)
        player.swimCheck();
        for (let i = 0; i < 240 && !player.swim; i++) await frames(1);
        await frames(30);
        if (!player.swim) throw Error('the player is not swimming at the reach');
      }
      if (what === 'dive') { player.crouch = true; await frames(150); }
      if (what === 'warning') { diveAir.air = 6; await frames(30); }
      if (what === 'surface') { player.crouch = false; await frames(75); }
      const p = player.pos, water = waterYAt(p.x, p.z);
      return { swim: !!player.swim, depth: player.swim?.depth ?? null, diving: player.diving, eyeOverWater: camera.position.y - water,
        bedDepth: water - p.y, air: diveAir.air, warn: diveAir.warn, shown: !document.getElementById('air').hidden, eye: camera.position.toArray(),
        yawDeg: camera.rotation.y * 180 / Math.PI, maxDepth: Math.max(0, SWIM.eye + (water - p.y) - SWIM.dive.eyeOverBed) };
    }, { what, AT });
    for (const [name, what] of [['web-surface', 'enter'], ['web-under', 'dive'], ['web-air-warning', 'warning'], ['web-surfaced', 'surface']]) {
      result[name] = await run(what);
      await page.waitForTimeout(400); // (the wash's CSS fade)
      await page.screenshot({path: path.join(out, name + '.png'), timeout: 240000});
      const meter = page.locator('#air');
      result[name].meterBox = await meter.boundingBox().catch(() => null);
      if (result[name].shown && result[name].meterBox) await meter.screenshot({path: path.join(out, name + '-meter.png'), timeout: 240000});
      console.log(name, JSON.stringify(result[name]));
    }
  } finally {
    await browser.close();
  }
  await fs.writeFile(path.join(out, 'web-dive.json'), JSON.stringify(result, null, 1) + '\n');
}
main().catch((e) => { console.error(e); process.exit(1); });
