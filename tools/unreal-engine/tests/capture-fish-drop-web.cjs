// #2698: the web's view of a catch the Windows game laid in the room (docs/verification/2698/web-unreal-catch-on-bank.png).
// Run while SharedFishTests' live test holds the game's fish in the room (LUNDEN_FISH_PORT, LUNDEN_FISH_HOLD_MS):
//   PLAYWRIGHT_MODULE=… node tools/unreal-engine/tests/capture-fish-drop-web.cjs WORKER_PORT FISH_ID OUT.png
// The page joins the same local Worker (&cloud=) on the bank under the road bridge and waits until its SharedFish shows the
// game's catch (a foreign CaughtFish with that drop id), then draws one full-quality frame and saves it.
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const fs = require('node:fs');
const http = require('node:http');
const path = require('node:path');

const [workerPort, fishId, out] = process.argv.slice(2);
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
    // standing on the bank south-west of the catch, looking at it (yaw 0 = north; pitch down)
    await page.goto(`${site}/?at=25.3,108.3,135,-30,-5.49&time=12&month=6&freeze&test&cloud=http://localhost:${workerPort}`, { waitUntil: 'commit' });
    await page.waitForFunction(() => window.__app?.warm && ['done', 'drawn', 'skipped'].includes(window.__app.warm.state), null, { timeout: 600000, polling: 1000 });
    // (a still, headless page counts as idle and stays off the room: keep it in, as a player standing and looking would be)
    // (the start screen's page does not run the game loop's room updates: join and let SharedFish update by hand)
    await page.evaluate(() => {
      const g = window.__app.ghosts; g.active = () => true; g.keepConnected = () => true;
      setInterval(() => { if (!g.ws) g.connect(); if (g.connected) window.__app.sharedFish.update(); }, 500);
    });
    const status = () => page.evaluate(() => ({ on: window.__app.ghosts.on, connected: window.__app.ghosts.connected, ws: window.__app.ghosts.ws?.readyState ?? null,
      ready: window.__app.sharedFish?.ready, rows: [...(window.__app.sharedFish?.rows?.keys() ?? [])],
      fish: window.__app.fishing.fish.map((f) => f.dropId), cam: window.__app.camera.position.toArray() }));
    const tick = setInterval(() => status().then((s) => console.log(JSON.stringify(s))).catch(() => {}), 10000);
    const seen = await page.waitForFunction((id) => {
      const f = window.__app.fishing.fish.find((x) => x.dropId === id);
      return f && f.dropState?.foreign && f.model.visible ? { p: f.model.position.toArray(), species: f.species, cm: f.cm } : null;
    }, fishId, { timeout: 120000, polling: 500 });
    clearInterval(tick);
    console.log(JSON.stringify({ fish: await seen.jsonValue() }));
    // (the start screen stays over the game in a page nobody clicked: the game's own frame, read from its canvas right after
    // drawing it, full quality)
    await page.evaluate(() => { window.__app.testMode.setFull(true); window.__app.testMode.draw(); });
    await page.waitForTimeout(1500);
    const png = await page.evaluate(() => { window.__app.testMode.draw(); return window.__app.renderer.domElement.toDataURL('image/png'); });
    fs.writeFileSync(out, Buffer.from(png.split(',')[1], 'base64'));
    console.log('saved ' + out);
  } finally {
    await browser.close();
    server.close();
  }
})().catch((e) => { console.error(e); process.exit(1); });
