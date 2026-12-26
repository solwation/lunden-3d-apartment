// #3055: the web half of the task-card and badge comparison with test_tasks.py / test_fish_quest.py: the window's cards
// (#task-note: ☑ / ☐, struck goals, the green done card, 💡 tips, the 🎣 quest card) and the badges (#badges) when a task,
// the whole day and the hidden fishing quest are completed. Offline (&cloud= empty), so nothing reaches a Worker.
//   Windows node with Chrome (the emoji need a Windows font): CHROME_PATH=… PLAYWRIGHT_MODULE=… node task-cards-web.cjs OUT_DIR
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const fs = require('node:fs');
const http = require('node:http');
const path = require('node:path');

const [out] = process.argv.slice(2);
const root = path.resolve(__dirname, '../../..');
const PICK = ['makeBed', 'washDish', 'snackClean']; // (test_tasks.py's fixed set)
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
      localStorage.setItem('lunden.name', 'Spelare A'); localStorage.setItem('lunden.playerId', 'cards-3055-a');
      localStorage.setItem('lunden.stats', JSON.stringify({ medalsSeeded: true })); sessionStorage.setItem('lunden.nameSkipped', '1');
    });
    await p.goto(`${site}/?shot&test=lazy&cloud=&freeze&time=12&month=12`, { waitUntil: 'commit' });
    await p.waitForFunction(() => window.__app?.tasks && window.__app?.fishQuest && window.__app?.medals?.ready, null, { timeout: 600000, polling: 1000 });
    await p.evaluate(() => { document.getElementById('overlay').hidden = true; document.getElementById('hud').hidden = false; });
    const emit = (kind, data) => p.evaluate(([k, d]) => __app.life.emit(k, d), [kind, data]);
    const cards = async (name) => {
      await p.evaluate(() => __app.showTaskNote(true));
      await p.waitForSelector('#task-note:not([hidden])');
      summary[name] = await p.evaluate(() => [...document.querySelectorAll('#task-list .task-card')].map((c) => ({
        title: c.querySelector('.task-title span').textContent, done: c.classList.contains('done'),
        goals: [...c.querySelectorAll('li')].map((li) => ({ text: li.textContent, struck: getComputedStyle(li).textDecorationLine })) })));
      await p.locator('#task-note .paper').screenshot({ path: `${out}/web-cards-${name}.png` });
      await p.evaluate(() => __app.showTaskNote(false));
    };
    const badges = async (name) => {
      summary[`badges-${name}`] = await p.evaluate(() => [...document.querySelectorAll('#badges div')].map((b) => b.textContent));
      await p.screenshot({ path: `${out}/web-badge-${name}.png`, clip: { x: 340, y: 0, width: 600, height: 140 } });
    };
    await p.evaluate(() => __app.tasks.update(0));
    await p.evaluate((pick) => {
      const t = __app.tasks; t.selected = [...pick];
      for (const x of t.tasks) x.active = pick.includes(x.id);
      t.persist(); t.renderUI();
    }, PICK);
    await emit('bedRumpled', { id: 'furn_bed:bed:0' });
    await cards('rest');
    await emit('bedMade', { id: 'furn_bed:bed:0' });
    await badges('task');
    await p.waitForTimeout(2800);
    await emit('washed', { what: 'plate' });
    await emit('vacuumed', { amount: 1 });
    await badges('all');
    await cards('done');
    await p.waitForTimeout(2800);
    await p.evaluate(() => { __app.fishing.onRod(); __app.fishing.onCatch({ species: 'mört', cm: 20 }); });
    await p.evaluate(() => __app.fishing.onTakenCooked({ species: 'mört', cm: 20 }, 'pan'));
    await badges('quest');
    await cards('quest');
    await ctx.close();
  } finally {
    await browser.close();
    server.close();
  }
  fs.writeFileSync(`${out}/web-summary.json`, JSON.stringify(summary, null, 1) + '\n');
  console.log('TASK_CARDS_WEB', JSON.stringify(summary));
})().catch((e) => { console.error(e); process.exit(1); });
