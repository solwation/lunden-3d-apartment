// #2656: a web player and the Windows launcher share a carried cat through a local Worker. Invoked by HeldCatTests
// (LUNDEN_TEST_BROWSER_PEERS=1) under tools/browsertest.sh: node held-cat-web.cjs <worker port> <bridge folder> <out dir>.
// This script plays the Windows game's side of the bridge (game-N.csv frames with the twelfth `cat` row, exactly what
// BPC_LundenNetwork.FormatFrame writes; test_cat_carry.py checks that row in the game) and runs the web's own Ghosts
// client (src/ghosts.js with src/ghostcat.js) in a page. Synthetic players only; the Worker is never production.
const fs = require('node:fs/promises');
const path = require('node:path');
const http = require('node:http');
const { once } = require('node:events');
const assert = require('node:assert/strict');
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const [port, folder, outDir] = process.argv.slice(2);
const workerOrigin = 'http://127.0.0.1:' + port;
const repo = path.resolve(__dirname, '../../..');
const three = process.env.THREE_ROOT || path.join(repo, 'node_modules/three');
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
const TYPES = { '.js': 'text/javascript', '.json': 'application/json', '.glb': 'model/gltf-binary', '.png': 'image/png', '.jpg': 'image/jpeg' };

function fixtureServer() {
  return http.createServer(async (req, res) => {
    const { pathname } = new URL(req.url, 'http://127.0.0.1');
    if (pathname === '/') {
      res.writeHead(200, { 'Content-Type': 'text/html; charset=utf-8' });
      res.end('<script type="importmap">{"imports":{"three":"/three/build/three.module.js","three/addons/":"/three/examples/jsm/"}}</script>');
      return;
    }
    const m = pathname.match(/^\/(src|three|models|textures|data)\/([A-Za-z0-9_./-]+)$/);
    if (m && !m[2].split('/').includes('..')) {
      try {
        const body = await fs.readFile(path.join(m[1] === 'three' ? three : path.join(repo, m[1]), m[2]));
        res.writeHead(200, { 'Content-Type': TYPES[path.extname(m[2])] ?? 'application/octet-stream' });
        res.end(body);
        return;
      } catch (e) { if (e.code !== 'ENOENT') { res.writeHead(500); res.end(); return; } }
    }
    res.writeHead(404);
    res.end();
  });
}

let sequence = 200000;
async function frame(cat, x = 100) {
  // Unreal feet in cm (x east, y south, z up), yaw, pitch, crouch, pose, head yaw, then #2656's cat row
  const lines = [1, 'Klara', '120310101175u1', x, 130, 0, 0, 0, 0, 0, 0, ...(cat === undefined ? [] : [cat])];
  const input = path.join(folder, 'game-' + ++sequence + '.csv'), tmp = input + '.tmp';
  await fs.writeFile(tmp, 'Key,SourceString\n"Packet","' + lines.join('\\n') + '"\n');
  await fs.rename(tmp, input);
}
async function away() {
  const input = path.join(folder, 'game-' + ++sequence + '.csv'), tmp = input + '.tmp';
  await fs.writeFile(tmp, 'Key,SourceString\n"Packet","away"\n');
  await fs.rename(tmp, input);
}
async function rows() {
  try {
    const csv = await fs.readFile(path.join(folder, 'peers.csv'), 'utf8');
    return (csv.match(/"Packet","([^"]*)"/)?.[1] ?? '').split('\\n').map((r) => r.split('\\t'));
  } catch (e) { if (e.code !== 'ENOENT') throw e; return []; }
}
async function until(what, test, step, ms = 20000) {
  const end = Date.now() + ms;
  while (Date.now() < end) {
    await step();
    const got = await test();
    if (got) return got;
    await sleep(150);
  }
  throw new Error('Timed out: ' + what);
}

async function run() {
  await fs.mkdir(outDir, { recursive: true });
  const server = fixtureServer().listen(0, '127.0.0.1');
  await once(server, 'listening');
  const origin = 'http://127.0.0.1:' + server.address().port;
  const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH,
    args: ['--no-sandbox', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--disable-background-timer-throttling'] });
  const report = {};
  try {
    const ctx = await browser.newContext({ viewport: { width: 960, height: 640 } });
    await ctx.route('**/*', (route) => { const o = new URL(route.request().url()).origin; return o === origin || o === workerOrigin ? route.continue() : route.abort(); });
    const page = await ctx.newPage();
    page.on('pageerror', (e) => console.error('page error:', e.message));
    await page.goto(origin);
    await page.evaluate(async ({ url }) => {
      const T = await import('three'), { Ghosts } = await import('/src/ghosts.js');
      const scene = new T.Scene(), camera = new T.PerspectiveCamera(50, innerWidth / innerHeight, 0.05, 80);
      const state = { p: [1, 0, 3.2], r: Math.PI };
      const ghosts = new Ghosts({ scene, camera, url, name: () => 'Åsa', state: () => ({ ...state, p: [...state.p] }), score: () => 0,
        weapon: () => '', active: () => window.peer?.on !== false });
      window.peer = { ghosts, state, T, scene, camera, on: true };
      setInterval(() => ghosts.update(1 / 25), 40);
    }, { url: workerOrigin });
    const klara = () => page.evaluate(() => {
      const g = [...window.peer.ghosts.others.values()].find((o) => o.name === 'Klara');
      return g ? { visible: g.root.visible && !g.away, cat: g.heldCat.key, id: g.id ?? null } : null;
    });
    const myId = () => page.evaluate(() => window.peer.ghosts.me);
    const capture = (file) => page.evaluate(async () => {
      const { T, ghosts, scene, camera } = window.peer;
      const g = [...ghosts.others.values()].find((o) => o.name === 'Klara');
      const feet = g.feet.clone(), facing = g.root.getWorldDirection(new T.Vector3()).setY(0).normalize().negate(); // (the figure looks along its -z)
      camera.position.copy(feet).addScaledVector(facing, 2.3).add(new T.Vector3(0.4, 1.5, 0));
      camera.lookAt(feet.clone().add(new T.Vector3(0, 1.0, 0)));
      scene.background = new T.Color(0xbfc6cc);
      if (!scene.userData.lit) {
        scene.userData.lit = true;
        scene.add(new T.HemisphereLight(0xffffff, 0x8a7f72, 1.6));
        const sun = new T.DirectionalLight(0xfff2e0, 2.2); sun.position.set(feet.x + 2, 5, feet.z + 3); scene.add(sun);
        scene.add(new T.GridHelper(12, 24, 0x859097, 0xa4adb1));
      }
      const renderer = new T.WebGLRenderer({ antialias: true });
      try {
        renderer.setSize(innerWidth, innerHeight, false);
        renderer.toneMapping = T.ACESFilmicToneMapping;
        ghosts.update(1 / 25);
        renderer.render(scene, camera);
        return renderer.domElement.toDataURL('image/png');
      } finally { renderer.dispose(); renderer.forceContextLoss(); }
    }).then((png) => fs.writeFile(path.join(outDir, file), Buffer.from(png.split(',')[1], 'base64')));

    // 1. the Windows player carries a British shorthair, blue ([0, 1]): the web page draws it in Klara's arms
    await until('the web sees Klara carrying', async () => { const k = await klara(); return k?.visible && k.cat === '0:1:false'; }, () => frame('0,1,0'));
    await sleep(600);
    await capture('web-sees-windows-carrying.png');
    report.webSeesCat = await klara();
    // 2. the web player carries one too ([3, 1]): the launcher writes the game a "k" row for that figure
    const me = await myId();
    await page.evaluate(() => { window.peer.state.cat = [3, 1, false]; });
    report.windowsGets = (await until('the launcher row of the web cat', async () => (await rows()).find((r) => r[0] === 'k' && r[1] === me && r[2] === '3'),
      () => frame('0,1,0'))).join(' ');
    // 3. Windows goes away and comes back (a new connection): the web draws its cat again
    await until('Klara away', async () => { const k = await klara(); return !k || !k.visible; }, away);
    await until('Klara back carrying', async () => { const k = await klara(); return k?.visible && k.cat === '0:1:false'; }, () => frame('0,1,0', 104));
    await sleep(600);
    await capture('web-after-windows-reconnect.png');
    report.afterWindowsReconnect = await klara();
    // 4. the web page reconnects: its cat reaches the launcher's rows again under its new id
    await page.evaluate(() => { window.peer.on = false; });
    await until('the web figure gone', async () => !(await rows()).some((r) => r[0] === 'k' && r[1] === me), () => frame('0,1,0', 104));
    await page.evaluate(() => { window.peer.on = true; });
    report.windowsGetsAfterWebReconnect = (await until('the web cat after reconnecting', async () => (await rows()).find((r) => r[0] === 'k' && r[2] === '3' && r[3] === '1'), // (the room resumes the same id)
      () => frame('0,1,0', 104)).catch(async (e) => {
      const g = await page.evaluate(() => ({ ws: !!window.peer.ghosts.ws, me: window.peer.ghosts.me, ready: window.peer.ghosts.ws?.readyState, retry: window.peer.ghosts.retryAt - performance.now() }));
      throw new Error(e.message + ' ' + JSON.stringify(g) + ' rows ' + JSON.stringify(await rows()));
    })).join(' ');
    // 5. Windows puts its cat down: the web drops it from Klara's arms
    await until('Klara without a cat', async () => { const k = await klara(); return k?.visible && k.cat === ''; }, () => frame('', 104));
    await capture('web-windows-put-down.png');
    console.log(JSON.stringify(report));
  } finally {
    await browser.close();
    server.close();
  }
}
run().catch((e) => { console.error(e.stack || e); process.exit(1); });
