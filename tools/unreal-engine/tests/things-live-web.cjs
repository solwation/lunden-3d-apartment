// #2773: the browser leg of the three-client shared things test: the real game page in a real browser (tools/browsertest.sh),
// in the same private local room as the launcher and the Windows game (PlayerBridgeTests.WindowsGameAndBrowserShareTheRemoteLive).
// Never the production Worker: the page gets `&cloud=http://127.0.0.1:WORKER_PORT`.
//   tools/browsertest.sh node tools/unreal-engine/tests/things-live-web.cjs WORKER_PORT OUT_DIR
// Serves this checkout on a free loopback port. Commands come as OUT_DIR/web-cmd.json {n, cmd, …} (tools/browsertest.sh's
// systemd scope gives the command no stdin), one at a time: {"cmd":"info"}, {"cmd":"take"}, {"cmd":"put","at":[x,y,z],"yaw":r},
// {"cmd":"shot","name":"..."}, {"cmd":"reconnect"}, {"cmd":"quit"}. stdout, one JSON per line: {"ready":…}, {"ok":cmd, …info}, {"error":…}.
// What the page does is the web's own: the remote's take() / placeAt() (src/holdable.js, as tools/thingsharetest.cjs) told to the
// room by src/thingshare.js, and what the room says is applied by the same code.
const kit = require('../../testkit.cjs');
const http = require('node:http');
const fs = require('node:fs');
const path = require('node:path');

const [workerPort, out = '/tmp/things-live'] = process.argv.slice(2);
fs.mkdirSync(out, { recursive: true });
const root = path.resolve(__dirname, '../../..');
const say = (o) => process.stdout.write(JSON.stringify(o) + '\n');
const TYPES = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.mjs': 'text/javascript', '.json': 'application/json', '.css': 'text/css',
  '.png': 'image/png', '.jpg': 'image/jpeg', '.webp': 'image/webp', '.svg': 'image/svg+xml', '.glb': 'model/gltf-binary', '.mp3': 'audio/mpeg',
  '.ogg': 'audio/ogg', '.woff2': 'font/woff2', '.ktx2': 'image/ktx2', '.wasm': 'application/wasm', '.txt': 'text/plain' };
const server = http.createServer((req, res) => {
  const p = decodeURIComponent(new URL(req.url, 'http://127.0.0.1').pathname);
  const file = path.join(root, p.endsWith('/') ? p + 'index.html' : p);
  if (!file.startsWith(root)) { res.writeHead(403); res.end(); return; }
  fs.readFile(file, (err, body) => {
    if (err) { res.writeHead(404); res.end(); return; }
    res.writeHead(200, { 'Content-Type': TYPES[path.extname(file)] ?? 'application/octet-stream', 'Cache-Control': 'no-store' });
    res.end(body);
  });
});

const setup = () => {
  const a = __app; a.renderer.setAnimationLoop(null); a.showOverlay(false);
  const V = a.camera.position.constructor;
  window.T = { a, S: __thingShare, V,
    async pump(ms, dt = 0.05) { const end = performance.now() + ms; while (performance.now() < end) { a.step(dt); __ghosts.update(dt); await new Promise((r) => setTimeout(r, 40)); } },
    stand(x, z, yaw = 0) { a.player.spawn(x, z, yaw); a.step(0.05); },
    look(x, y, z) { const c = a.camera.position, dx = x - c.x, dz = z - c.z; a.camera.rotation.set(Math.atan2(y - c.y, Math.hypot(dx, dz)), Math.atan2(-dx, -dz), 0, 'YXZ'); a.camera.updateMatrixWorld(true); },
    it(id) { return __thingShare.items.get(id).item; },
    info(id = 'e0') {
      const e = __thingShare.items.get(id), it = e.item, p = it.model.getWorldPosition(new V()), r = __thingShare.ledger.get(id);
      const notHome = [...__thingShare.items.keys()].filter((k) => __thingShare.ledger.get(k)?.m && __thingShare.ledger.get(k).m !== 'home').sort();
      return { me: __ghosts.me, connected: __ghosts.connected, live: __thingShare.live, local: __thingShare.mode(it), room: r?.m ?? 'home', by: r?.by ?? null,
        mine: r?.by === __ghosts.me, other: __thingShare.ledger.heldByOther(id), visible: it.model.visible, inHand: a.heldItem() === it,
        p: [p.x, p.y, p.z].map((v) => Math.round(v * 1000) / 1000), nonHome: notHome.length, notHome, others: [...__ghosts.others.keys()] };
    } };
};

(async () => {
  server.listen(0, '127.0.0.1');
  await new Promise((r) => server.once('listening', r));
  const game = `http://127.0.0.1:${server.address().port}`;
  const browser = await kit.launch();
  let page;
  const q = `${game}/?time=13&year=2026&month=12&day=12&weather=clear&freeze&shot&cloud=http://127.0.0.1:${workerPort}&at=4.6,9.2,0,0`; // (0.6 m east of the spot the Windows player takes and looks from, out of its way)
  const open = async () => {
    const r = await kit.open(browser, q, { init: (n) => { localStorage.setItem('lunden.name', n); sessionStorage.setItem('lunden.nameSkipped', '1'); }, arg: 'Åsa' });
    r.page.on('pageerror', (e) => process.stderr.write(`pageerror ${e.message}\n`));
    await r.page.waitForFunction(() => window.__app?.renderer && window.__ghosts?.connected && window.__thingShare?.live, null, { timeout: 900000 });
    await r.page.evaluate(setup);
    await r.page.evaluate(() => T.pump(1500));
    return r;
  };
  try {
    let r = await open();
    page = r.page;
    say({ ready: await page.evaluate(() => T.info()), game });
    const cmdFile = path.join(out, 'web-cmd.json');
    let seen = 0;
    for (;;) {
      let c = null;
      try { c = JSON.parse(fs.readFileSync(cmdFile, 'utf8')); } catch { /* not yet / half written */ }
      if (!c || !(c.n > seen)) { await new Promise((r) => setTimeout(r, 200)); continue; }
      seen = c.n;
      try {
        if (c.cmd === 'quit') break;
        if (c.cmd === 'take') await page.evaluate(() => T.it('e0').take());
        if (c.cmd === 'put') await page.evaluate(({ at, yaw }) => T.it('e0').placeAt(new T.V(...at), yaw), c);
        if (c.cmd === 'reconnect') { await r.ctx.close(); r = await open(); page = r.page; }
        await page.evaluate(() => T.pump(1500));
        if (c.cmd === 'shot') {
          // (stand back where we were afterwards: the Windows player takes and looks from this very spot, and our avatar
          // there would stand in its way)
          const back = await page.evaluate(() => [T.a.camera.position.x, T.a.camera.position.z]);
          await page.evaluate(() => { const p = T.it('e0').model.getWorldPosition(new T.V()); const dx = 3.98 - p.x, dz = 9.2 - p.z, d = Math.hypot(dx, dz) || 1;
            T.stand(p.x + dx / d * 0.75, p.z + dz / d * 0.75); T.look(p.x, p.y + 0.02, p.z); T.a.step(0.05); });
          await kit.shot(page, path.join(out, `${c.name}.png`));
          await page.evaluate(([x, z]) => { T.stand(x, z); T.a.step(0.05); }, back);
        }
        say({ ok: c.cmd, n: c.n, ...(await page.evaluate(() => T.info())) });
      } catch (e) { say({ error: String(e && e.stack || e), cmd: c.cmd, n: c.n }); }
    }
  } catch (e) {
    say({ error: String(e && e.stack || e) });
    process.exitCode = 1;
  } finally {
    await browser.close().catch(() => {});
    server.close();
  }
})();
