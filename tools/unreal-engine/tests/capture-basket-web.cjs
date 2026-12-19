// #3007: the web's free throw and dribble at Tilly's hoop (docs/verification/3007/web-*.png), for the Unreal comparison.
//   PLAYWRIGHT_MODULE=… CHROME_PATH=… node tools/unreal-engine/tests/capture-basket-web.cjs OUTDIR
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const fs = require('node:fs');
const http = require('node:http');
const path = require('node:path');

const [outDir] = process.argv.slice(2);
const root = path.resolve(__dirname, '../../..');
const types = { '.html': 'text/html', '.js': 'text/javascript', '.mjs': 'text/javascript', '.css': 'text/css', '.json': 'application/json',
  '.png': 'image/png', '.jpg': 'image/jpeg', '.glb': 'model/gltf-binary', '.webp': 'image/webp', '.svg': 'image/svg+xml', '.mp3': 'audio/mpeg',
  '.ktx2': 'application/octet-stream', '.wasm': 'application/wasm', '.webmanifest': 'application/manifest+json' };
const server = http.createServer((req, res) => {
  let url = decodeURIComponent(req.url.split('?')[0]);
  if (url.endsWith('/')) url += 'index.html';
  const file = path.join(root, url);
  fs.readFile(file, (err, body) => {
    if (err) { res.writeHead(404); res.end(); return; }
    res.writeHead(200, { 'Content-Type': types[path.extname(file)] || 'application/octet-stream' });
    res.end(body);
  });
});

(async () => {
  await new Promise((r) => server.listen(0, r));
  const site = `http://localhost:${server.address().port}`;
  const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH || undefined,
    args: ['--no-sandbox', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
  try {
    const page = await browser.newPage({ viewport: { width: 1280, height: 720 } });
    page.on('pageerror', (e) => console.error('page error', e.message));
    // 0.8 m behind the free throw line (6.7, -9.9), looking east at the hoop
    await page.goto(`${site}/?at=5.9,-9.9,-90,6&time=13&month=6&freeze&test`, { waitUntil: 'commit' });
    await page.waitForFunction(() => window.__app?.warm && ['done', 'drawn', 'skipped'].includes(window.__app.warm.state), null, { timeout: 600000, polling: 1000 });
    // (the start screen stays over the game in a page nobody clicked: the game's own frame, read from its canvas right after
    // drawing it, full quality, as capture-fish-drop-web.cjs; the badge is HTML and not in it)
    const shot = async (name) => {
      const png = await page.evaluate(() => { window.__app.testMode.draw(); return window.__app.renderer.domElement.toDataURL('image/png'); });
      fs.writeFileSync(path.join(outDir, name), Buffer.from(png.split(',')[1], 'base64'));
    };
    await page.evaluate(() => window.__app.testMode.setFull(true));
    // the free throw: E on the line (Hoop.freeThrowTarget.toggle, shootFreeThrow); a picture as the badge shows
    const result = await page.evaluate(async () => {
      const a = window.__app, b = a.ball;
      let got = null;
      const was = b.onBasket;
      b.onBasket = (p, k) => { got = { p, k }; was?.(p, k); };
      a.hoop.freeThrowTarget.toggle();
      const t0 = performance.now();
      while (!got && performance.now() - t0 < 20000) await new Promise((r) => setTimeout(r, 50));
      return got;
    });
    console.log('free throw', JSON.stringify(result));
    await shot('web-freethrow.png');
    // the dribble: in the hand again, a right click bounces it in front; a picture low on its way
    await page.evaluate(async () => {
      const b = window.__app.ball;
      while (b.flying) await new Promise((r) => setTimeout(r, 50));
      b.take();
      window.__app.camera.rotation.x = -0.8;
    });
    await page.waitForTimeout(500);
    const low = await page.evaluate(async () => {
      const b = window.__app.ball;
      b.cool = 0; b.useAlt();
      const t0 = performance.now();
      while (b.model.position.y > 0.6 && performance.now() - t0 < 3000) await new Promise((r) => requestAnimationFrame(r));
      return b.model.position.y;
    });
    await shot('web-dribble.png');
    console.log('dribble low at', low);
  } finally {
    await browser.close();
    server.close();
  }
})().catch((e) => { console.error(e); process.exit(1); });
