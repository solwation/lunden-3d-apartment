// #2716: the web half of the introduction and help comparison: the start screen a new visitor sees (#overlay), and
// "Inställningar & kontroller" with "Visa instruktioner" open (#settings-dialog #instructions), as test_help.py shows the
// Windows start menu and Kontroller page. Offline (&cloud= empty). Windows node with Chrome:
//   CHROME_PATH=… node tools/unreal-engine/tests/help-web.cjs OUT_DIR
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
    const ctx = await browser.newContext({ viewport: { width: 1280, height: 720 } });
    const p = await ctx.newPage();
    p.on('pageerror', (e) => console.error('page error', e.message));
    await p.goto(`${site}/?cloud=&freeze&time=12&month=6`, { waitUntil: 'commit' });
    await p.waitForFunction(() => window.__app?.warm && ['done', 'drawn', 'skipped'].includes(window.__app.warm.state), null, { timeout: 600000, polling: 1000 });
    await p.waitForTimeout(1500);
    summary.start = await p.evaluate(() => ({ kicker: document.getElementById('menu-kicker').textContent, title: document.getElementById('menu-title').textContent,
      desc: document.getElementById('menu-desc').textContent, highlights: [...document.querySelectorAll('.welcome-highlights span')].map((s) => s.textContent) }));
    await p.screenshot({ path: `${out}/web-intro-start.png` });
    // (DOM clicks: the first click on the page also starts the game on the web, as a player's would)
    await p.evaluate(() => document.getElementById('menu-settings').click());
    await p.evaluate(() => document.getElementById('toggle-instructions').click());
    await p.waitForSelector('#instructions:not([hidden])');
    await p.evaluate(() => document.getElementById('toggle-instructions').scrollIntoView({ block: 'start' }));
    summary.rows = await p.evaluate(() => [...document.querySelectorAll('#instructions .keys:not(.touch-help) > span')].map((s) => s.innerText));
    await p.setViewportSize({ width: 1280, height: 1600 }); // (the whole list: the dialog scrolls it in a short window)
    await p.evaluate(() => { for (let e = document.getElementById('instructions'); e && e !== document.body; e = e.parentElement) Object.assign(e.style, { maxHeight: 'none', height: 'auto', overflow: 'visible' }); });
    await p.waitForTimeout(500);
    await p.locator('#instructions').screenshot({ path: `${out}/web-help-instructions.png` });
    await ctx.close();
  } finally {
    await browser.close();
    server.close();
  }
  fs.writeFileSync(`${out}/web-summary.json`, JSON.stringify(summary, null, 1) + '\n');
  console.log('HELP_WEB', JSON.stringify(summary));
})().catch((e) => { console.error(e); process.exit(1); });
