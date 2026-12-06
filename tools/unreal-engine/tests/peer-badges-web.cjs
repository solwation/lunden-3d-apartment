// #2720: the web's own name tags for the same two synthetic roles as tools/unreal-engine/tests/test_peer_badges.py.
// A local Worker room (cloudflare/dev.mjs), two native WebSocket roles and two normal Ghosts observers: one unarmed
// (like every Windows player before G18) and one armed. Writes PNGs and badges.json to OUT.
//   PLAYWRIGHT_MODULE=… THREE_ROOT=… tools/browsertest.sh node tools/unreal-engine/tests/peer-badges-web.cjs PORT OUT
const fs = require('node:fs/promises');
const path = require('node:path');
const http = require('node:http');
const { spawn } = require('node:child_process');
const { once } = require('node:events');
const assert = require('node:assert/strict');
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const [port, out] = process.argv.slice(2);
const root = path.resolve(__dirname, '../../..');
const three = process.env.THREE_ROOT || path.join(root, 'node_modules/three');
const room = `ws://127.0.0.1:${port}/players`;
const sleep = ms => new Promise(resolve => setTimeout(resolve, ms));

function fixtureServer() {
  return http.createServer(async (req, res) => {
    const { pathname } = new URL(req.url, 'http://127.0.0.1');
    if (pathname === '/') {
      res.writeHead(200, { 'Content-Type': 'text/html; charset=utf-8' });
      res.end('<style>body{margin:0;background:#000}</style><script type="importmap">{"imports":{"three":"/three/build/three.module.js","three/addons/":"/three/examples/jsm/"}}</script>');
      return;
    }
    const file = pathname.match(/^\/(src|three)\/([A-Za-z0-9_./-]+\.js)$/);
    if (file && !file[2].split('/').includes('..')) {
      try {
        const body = await fs.readFile(path.join(file[1] === 'src' ? path.join(root, 'src') : three, file[2]));
        res.writeHead(200, { 'Content-Type': 'text/javascript' });
        res.end(body);
        return;
      } catch (e) { if (e.code !== 'ENOENT') { res.writeHead(500); res.end(); return; } }
    }
    res.writeHead(404); res.end();
  });
}

// A synthetic native role: no Origin header, its own away token, a state once a second.
function role(name, token, state) {
  const ws = new WebSocket(`${room}?n=${encodeURIComponent(name)}&a=${token}`);
  const r = { ws, state, open: once(ws, 'open') };
  r.timer = setInterval(() => { if (ws.readyState === 1) ws.send(JSON.stringify(r.state)); }, 400);
  return r;
}

async function observer(browser, origin, name, weapon) {
  const ctx = await browser.newContext({ viewport: { width: 960, height: 640 } });
  await ctx.route('**/*', route => new URL(route.request().url()).origin === origin ? route.continue() : route.abort());
  const page = await ctx.newPage();
  page.on('pageerror', e => console.error(name + ':', e.message));
  await page.goto(origin);
  await page.evaluate(async ({ room, name, weapon }) => {
    const T = await import('three'), { Ghosts } = await import('/src/ghosts.js');
    const scene = new T.Scene(), camera = new T.PerspectiveCamera(40, innerWidth / innerHeight, .05, 80);
    camera.position.set(0, 1.75, 3.6); camera.lookAt(0, 1.55, 0);
    scene.background = new T.Color(0xbfc6cc);
    scene.add(new T.HemisphereLight(0xffffff, 0x8a7f72, 1.6));
    const sun = new T.DirectionalLight(0xfff2e0, 2.2); sun.position.set(2, 5, 4); scene.add(sun);
    scene.add(new T.GridHelper(12, 24, 0x859097, 0xa4adb1));
    const ghosts = new Ghosts({ scene, camera, url: room.replace(/^ws/, 'http').replace(/\/players$/, ''), name: () => name,
      state: () => ({ p: [0, 0, 4], r: 0 }), score: () => 0, weapon: () => weapon, active: () => true });
    const renderer = new T.WebGLRenderer({ antialias: true });
    renderer.setSize(innerWidth, innerHeight); renderer.toneMapping = T.ACESFilmicToneMapping;
    document.body.append(renderer.domElement);
    setInterval(() => ghosts.update(), 40); // drawn only for a picture: SwiftShader frames are slow
    window.peer = { ghosts, draw: () => { ghosts.update(); renderer.render(scene, camera); }, tags: () => [...ghosts.others.values()].map(g => ({ name: g.name, away: !!g.away, score: g.score,
      lives: g.lives, lifeShown: g.badge.lives, badgeScore: g.badge.score, tag: g.tag.visible, visible: g.root.visible }))
      .sort((a, b) => a.name.localeCompare(b.name)) };
  }, { room, name, weapon });
  return page;
}

async function until(page, accept, what) {
  const end = Date.now() + 20000;
  let last;
  while (Date.now() < end) {
    last = await page.evaluate(() => window.peer.tags());
    if (accept(last)) return last;
    await sleep(100);
  }
  throw new Error(`${what}: ${JSON.stringify(last)}`);
}

const tag = (name, score, life, away = false) => t => t.some(g => g.name === name && g.badgeScore === score && g.lifeShown === life &&
  g.away === away && g.tag && g.visible);

(async () => {
  await fs.mkdir(out, { recursive: true });
  const worker = spawn('node', ['cloudflare/dev.mjs', port], { cwd: root, stdio: ['ignore', 'pipe', 'inherit'],
    env: { ...process.env, LUNDEN_DEV_LOOPBACK: '1' } });
  const server = fixtureServer();
  const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH || undefined, args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
  const report = {};
  let asa, bo;
  try {
    await once(worker.stdout, 'data');
    server.listen(0, '127.0.0.1'); await once(server, 'listening');
    const origin = `http://127.0.0.1:${server.address().port}`;
    // Åsa: armed, score 12. Bo: an older client without a score.
    asa = role('Åsa', 'asatoken00000001', { p: [-0.45, 0, 0], r: 3.14, score: 12, h: 'nerf' });
    bo = role('Bo', 'botoken000000001', { p: [0.45, 0, 0], r: 3.14 });
    await Promise.all([asa.open, bo.open]);
    const plain = await observer(browser, origin, 'Klara', ''), armed = await observer(browser, origin, 'Dator', 'nerf');
    const shots = async (stage, plainOk, armedOk) => {
      report[stage] = { unarmed: await until(plain, plainOk, stage + ' unarmed'), armed: await until(armed, armedOk, stage + ' armed') };
      await sleep(400);
      await plain.evaluate(() => window.peer.draw());
      await plain.screenshot({ path: path.join(out, `${stage}-web.png`) });
      await armed.evaluate(() => window.peer.draw());
      await armed.screenshot({ path: path.join(out, `${stage}-web-armed.png`) });
    };
    // (Each observer also sees the other observer, standing behind its camera.)
    const both = (...checks) => t => t.filter(g => g.name === 'Åsa' || g.name === 'Bo').length === 2 && checks.every(c => c(t));
    await shots('01-welcome', both(tag('Åsa', 12, null), tag('Bo', 0, null)), both(tag('Åsa', 12, 10), tag('Bo', 0, null)));

    asa.state = { ...asa.state, score: 1234 };
    bo.state = { ...bo.state, score: 3 };
    await until(plain, both(tag('Bo', 3, null)), 'Bo score');
    clearInterval(bo.timer); bo.ws.close(4100, 'away');
    await shots('02-score-and-away', both(tag('Åsa', 1234, null), tag('Bo', 3, null, true)),
      both(tag('Åsa', 1234, 10), tag('Bo', 3, null, true)));

    // Both observers drop their socket; Åsa scores meanwhile; the fresh welcome brings the current values.
    for (const page of [plain, armed]) await page.evaluate(() => { const g = window.peer.ghosts; g.disconnect(); g.retryAt = 0; });
    asa.state = { ...asa.state, score: 20 };
    await sleep(1500);
    await shots('03-reconnected', both(tag('Åsa', 20, null), tag('Bo', 3, null, true)), both(tag('Åsa', 20, 10), tag('Bo', 3, null, true)));
    await fs.writeFile(path.join(out, 'badges-web.json'), JSON.stringify(report, null, 2) + '\n');
    console.log('PEER_BADGES_WEB_OK ' + JSON.stringify(report));
  } finally {
    for (const r of [asa, bo]) if (r) { clearInterval(r.timer); try { r.ws.close(); } catch {} }
    await browser.close();
    server.close();
    worker.kill();
  }
})().catch(e => { console.error(e); process.exitCode = 1; });
