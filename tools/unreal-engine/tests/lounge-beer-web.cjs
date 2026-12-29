// #3413: the web half of test_lounge_beer.py's pictures: the big beer (src/beer.js) served at seats 1 and 5 of the lounge
// sofa and in the hand, 15 June at 13:00. node lounge-beer-web.cjs BASE_URL OUT_DIR ; PLAYWRIGHT_MODULE and CHROME_PATH as elsewhere.
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const fs = require('node:fs'), path = require('node:path');
const [, , base, out] = process.argv;
(async () => {
  fs.mkdirSync(out, { recursive: true });
  const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH || undefined, args: ['--use-angle=d3d11', '--ignore-gpu-blocklist', '--mute-audio'] });
  const page = await browser.newPage({ viewport: { width: 1000, height: 604 } });
  page.on('pageerror', (e) => console.log('page error', e.message));
  await page.goto(`${base}?shot&warm&cloud=&time=13&month=6&day=15&freeze&weather=clear&quality=3&nobirds&at=3.3,15,180`, { waitUntil: 'commit' });
  await page.waitForFunction(() => window.__app?.warm?.done, null, { timeout: 420000 });
  await page.addStyleTag({ content: 'body > *:not(canvas) { visibility: hidden !important }' });
  for (const [name, seat, yaw, pitch, hold] of [['seat-1', 1, 180, -32], ['seat-5', 5, 90, -32], ['in-hand', 1, 180, 0, true]]) {
    const at = await page.evaluate(({ seat, yaw, pitch, hold }) => {
      const a = window.__app, spots = a.world.furnitureTargets.concat(a.world.restTargets ?? []).filter((t) => t.name === 'loungesoffan' && t.spots).flatMap((t) => t.spots.map((s) => [t, s]));
      const [target, spot] = spots[seat];
      if (a.rest.spot) { a.rest.spot = null; a.rest.t = 0; }
      a.rest.begin(target, spot, { x: 3.3, y: 0, z: 15, yaw: 0 }); a.rest.t = 1; a.camera.position.copy(a.rest.eyeAt(spot));
      a.beer.serve(spot);
      if (hold) a.beer.take?.();
      a.camera.rotation.set(pitch * Math.PI / 180, yaw * Math.PI / 180, 0);
      return { n: spots.length, beer: a.beer.home.pos.toArray(), held: a.beer.held, eye: a.camera.position.toArray() };
    }, { seat, yaw, pitch, hold });
    await page.waitForTimeout(2500);
    await page.screenshot({ path: path.join(out, `${name}-web.png`) }); console.log(name, JSON.stringify(at));
  }
  await browser.close();
})().catch((e) => { console.error(e); process.exit(1); });
