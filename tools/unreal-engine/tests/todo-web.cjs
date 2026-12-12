// #2717: the web half of the fridge post-it comparison: the web's own src/todo.js draws the notes from a data/todo.json that
// this server answers with a fixture of tools/unreal-engine/todo-contract.json (the same lists test_todo_notes.py gets
// through the launcher's table), and the camera stands in front of the fridge. Offline (&cloud= empty). Windows node with Chrome:
//   CHROME_PATH=… node tools/unreal-engine/tests/todo-web.cjs OUT_DIR
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const fs = require('node:fs');
const http = require('node:http');
const path = require('node:path');

const [out] = process.argv.slice(2);
const contract = JSON.parse(fs.readFileSync(path.resolve(__dirname, '../todo-contract.json'), 'utf8'));
const state = { fixture: null };
const root = path.resolve(__dirname, '../../..');
const types = { '.html': 'text/html', '.js': 'text/javascript', '.mjs': 'text/javascript', '.css': 'text/css', '.json': 'application/json',
  '.png': 'image/png', '.jpg': 'image/jpeg', '.glb': 'model/gltf-binary', '.webp': 'image/webp', '.svg': 'image/svg+xml', '.mp3': 'audio/mpeg',
  '.ktx2': 'application/octet-stream', '.wasm': 'application/wasm', '.webmanifest': 'application/manifest+json' };
const server = http.createServer((req, res) => {
  let url = decodeURIComponent(req.url.split('?')[0]);
  if (url === '/data/todo.json') { // the fixture of this round, or no file (as an unpublished checkout)
    if (!state.fixture) { res.writeHead(404); res.end(); return; }
    res.writeHead(200, { 'Content-Type': 'application/json' });
    res.end(JSON.stringify(contract.fixtures[state.fixture].input));
    return;
  }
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
    for (const fixture of ['long', 'sample', 'cleaning']) {
      state.fixture = fixture;
      const ctx = await browser.newContext({ viewport: { width: 1280, height: 720 } });
      const p = await ctx.newPage();
      p.on('pageerror', (e) => console.error('page error', e.message));
      await p.addInitScript(() => { // a named player, so no name dialog covers the door
        localStorage.setItem('lunden.name', 'Spelare A'); localStorage.setItem('lunden.playerId', 'todo-2717-a');
        sessionStorage.setItem('lunden.nameSkipped', '1');
      });
      // in front of the fridge door, looking south at the notes (src/config.js TODO_NOTES: top 1.66 m, 10 cm from the hinge)
      await p.goto(`${site}/?cloud=&freeze&time=12&month=6&at=3.70,4.30,180,-10&shot`, { waitUntil: 'commit' });
      await p.waitForFunction(() => window.__app?.warm && ['done', 'drawn', 'skipped'].includes(window.__app.warm.state), null, { timeout: 600000, polling: 1000 });
      await p.waitForTimeout(1500);
      await p.waitForTimeout(1500);
      await p.screenshot({ path: `${out}/web-fridge-${fixture}.png`, timeout: 180000 });
      summary[fixture] = contract.fixtures[fixture].output.notes.map((n) => [n.n, n.text]);
      await ctx.close();
    }
  } finally {
    await browser.close();
    server.close();
  }
  fs.writeFileSync(`${out}/web-summary.json`, JSON.stringify(summary, null, 1) + '\n');
  console.log('TODO_WEB', JSON.stringify(Object.fromEntries(Object.entries(summary).map(([k, v]) => [k, v.length]))));
})().catch((e) => { console.error(e); process.exit(1); });
