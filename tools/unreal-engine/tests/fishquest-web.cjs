// #2699: the web half of the fishing-quest comparison: the same steps as test_fish_quest.py through main.js's own hooks
// (fishing.onRod / onCatch / onTakenCooked / onEaten -> src/fishquest.js), the badge, the task note's card (#task-note) and the
// same record after a reload. Offline (&cloud= empty), so nothing reaches a Worker. Windows node with Chrome:
//   CHROME_PATH=… node tools/unreal-engine/tests/fishquest-web.cjs OUT_DIR
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const fs = require('node:fs');
const http = require('node:http');
const path = require('node:path');

const [out] = process.argv.slice(2);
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
  fs.mkdirSync(out, { recursive: true });
  await new Promise((r) => server.listen(0, r));
  const site = `http://localhost:${server.address().port}`;
  const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH || undefined,
    args: ['--no-sandbox', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
  const summary = {};
  try {
    const ctx = await browser.newContext({ viewport: { width: 1280, height: 900 } });
    const p = await ctx.newPage();
    p.on('pageerror', (e) => console.error('page error', e.message));
    await p.addInitScript(() => {
      if (sessionStorage.getItem('quest.seeded')) return; // (a reload keeps what the page saved)
      sessionStorage.setItem('quest.seeded', '1');
      localStorage.setItem('lunden.name', 'Spelare A'); localStorage.setItem('lunden.playerId', 'quest-2699-a');
      localStorage.setItem('lunden.stats', JSON.stringify({ medalsSeeded: true })); sessionStorage.setItem('lunden.nameSkipped', '1');
    });
    const open = async () => {
      await p.goto(`${site}/?shot&test=lazy&cloud=&freeze&time=12&month=6`, { waitUntil: 'commit' });
      await p.waitForFunction(() => window.__app?.tasks && window.__app?.fishQuest && window.__app?.medals?.ready, null, { timeout: 600000, polling: 1000 });
    };
    const state = () => p.evaluate(() => ({ steps: [...__app.fishQuest.state.s], done: __app.fishQuest.done,
      badges: [...document.querySelectorAll('[data-text]')].map((b) => b.dataset.text).filter((t) => t.includes('uppdrag')) }));
    const shot = async (name) => {
      await p.evaluate(() => { document.getElementById('overlay').hidden = true; __app.showTaskNote(true); });
      await p.waitForSelector('#task-note:not([hidden])');
      summary[name] = { ...(await state()), list: await p.evaluate(() => document.getElementById('task-list').innerText) };
      await p.locator('#task-note .paper').screenshot({ path: `${out}/web-${name}.png` });
      await p.evaluate(() => __app.showTaskNote(false));
    };
    await open();
    await shot('quest-before');
    await p.evaluate(() => { __app.fishing.onRod(); __app.fishing.onCatch({ species: 'mört', cm: 20 }); });
    summary.caught = await state();
    await p.evaluate(() => __app.fishing.onTakenCooked({ species: 'mört', cm: 20 }, 'pan'));
    summary.cooked = await state();
    await shot('quest-card');
    await p.evaluate(() => __app.fishing.onEaten({ species: 'mört', cm: 20 }, 'cooked'));
    summary.eaten = await state();
    await p.waitForTimeout(500);
    await open(); // a reload: the record is read back from lunden.stats
    await shot('quest-card-after-reload');
    await ctx.close();
  } finally {
    await browser.close();
    server.close();
  }
  fs.writeFileSync(`${out}/web-summary.json`, JSON.stringify(summary, null, 1) + '\n');
  console.log('FISHQUEST_WEB', JSON.stringify(summary));
})().catch((e) => { console.error(e); process.exit(1); });
