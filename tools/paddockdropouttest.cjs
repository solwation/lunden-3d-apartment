// #2659: a network interruption while two players share the pony paddock (#1644): real Ghosts + Paddock on flat ground.
// Usage: PLAYWRIGHT_MODULE=… node tools/paddockdropouttest.cjs GAME WORKER OUT   (node cloudflare/dev.mjs PORT for WORKER)
// A leads, B follows. B's connection then drops and its reconnects fail (the WebSocket refuses, as with no network):
// B's ponies go on in its own local simulation once the leader's snapshot is 3.5 s old, a pat at B shows and scores
// at B only, and A (the room hands it no followers) carries on alone. When B's network comes back, B reconnects with
// the ghosts' own retry, follows A again and takes A's pony positions and hay. Prints the observations as JSON.
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const fs = require('node:fs');
const game = process.argv[2] || 'http://localhost:8644', worker = process.argv[3] || 'http://localhost:8744', out = process.argv[4] || '/tmp/lunden-paddock2659';
let checks = 0, failures = 0;
const log = [];
const check = (ok, text) => { checks++; if (!ok) failures++; console.log(`${ok ? 'PASS' : 'FAIL'} ${text}`); log.push({ ok, text }); };
(async () => {
  fs.mkdirSync(out, { recursive: true });
  const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH, args: ['--no-sandbox', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
  const pages = [], errors = [];
  const open = async (name) => {
    const ctx = await browser.newContext({ viewport: { width: 640, height: 400 } });
    const page = await ctx.newPage(); pages.push(page);
    page.on('pageerror', (e) => errors.push(`${name}: ${e.message}`));
    page.on('console', (m) => { if (m.type() === 'error' && !/WebSocket|ERR_CONNECTION_REFUSED|network/i.test(m.text())) errors.push(`${name}: ${m.text()}`); });
    await page.route('**/src/bootstrap.js', (r) => r.fulfill({ contentType: 'text/javascript', body: '// fixture, no apartment' }));
    await page.goto(game);
    await page.evaluate(async ({ name, url }) => {
      const T = await import('three'), { Ghosts } = await import('/src/ghosts.js'), { Paddock } = await import('/src/paddock.js'), { centre } = await import('/src/paddockgeo.js');
      document.body.innerHTML = '';
      const scene = new T.Scene();
      const camera = new T.PerspectiveCamera(60, 1.6, 0.1, 500); camera.position.set(centre.x, 1.7, centre.z + 60);
      window.where = [camera.position.x, 0, camera.position.z];
      window.paddock = new Paddock({ scene, camera, ground: () => 0, trees: [] });
      window.pets = 0; paddock.onPet = () => pets++;
      window.RealSocket = WebSocket;
      window.ghosts = new Ghosts({ scene, camera, url, name: () => name, active: () => true, weapon: () => '', score: () => 0, mirrored: () => true, state: () => ({ p: window.where, r: 0, c: false }) });
      paddock.net = { ready: () => ghosts.connected, send: (m) => ghosts.paddock(m) }; ghosts.onPaddock = (m) => paddock.onNet(m);
      window.tick = setInterval(() => { ghosts.update(0.05); paddock.update(0.05, false, 0); }, 50);
      window.view = () => ({ lead: paddock.lead, following: paddock.following(), connected: ghosts.connected, hay: Array.from(paddock.feed.amount),
        ponies: paddock.ponies.map((p) => ({ x: +p.x.toFixed(2), z: +p.z.toFixed(2), state: p.state })) });
      // the network: off = the open socket drops and every new one fails; on = sockets work again
      window.network = (on) => {
        if (on) { window.WebSocket = RealSocket; return; }
        window.WebSocket = class { // a socket that never opens and closes abnormally, as without a network
          constructor() { this.readyState = 0; setTimeout(() => { this.readyState = 3; this.onclose?.({ code: 1006 }); }, 200); }
          send() {} close() {}
        };
        const ws = ghosts.ws; // the open socket drops (1006, as a lost connection; the server sees it close)
        if (ws) { ws.onclose = null; ws.onmessage = null; ws.close(); ghosts.closed(ws, 1006); }
      };
    }, { name, url: worker });
    await page.waitForFunction(() => ghosts.connected);
    return page;
  };
  const v = (p) => p.evaluate(() => view());
  const apart = (a, b) => Math.max(...a.ponies.map((q, i) => Math.hypot(q.x - b.ponies[i].x, q.z - b.ponies[i].z)));
  const story = {};
  try {
    const a = await open('Spelare A');
    await a.waitForFunction(() => paddock.lead, null, { timeout: 10000 });
    const b = await open('Spelare B');
    await b.waitForFunction(() => paddock.following(), null, { timeout: 10000 });
    await b.waitForTimeout(2500);
    let va = await v(a), vb = await v(b);
    story.shared = { a: va, b: vb, gapM: apart(va, vb) };
    check(vb.following && apart(va, vb) < 3, `before: B follows A (largest pony gap ${apart(va, vb).toFixed(2)} m)`);
    // the interruption at B
    const cut = Date.now();
    await b.evaluate(() => network(false));
    await b.waitForFunction(() => !paddock.following(), null, { timeout: 8000 });
    const local = (Date.now() - cut) / 1000;
    const b0 = await v(b);
    await b.waitForTimeout(3000);
    const b1 = await v(b);
    const walked = Math.max(...b1.ponies.map((q, i) => Math.hypot(q.x - b0.ponies[i].x, q.z - b0.ponies[i].z)));
    story.cut = { localAfterS: local, b: b1, movedM: walked, connected: b1.connected };
    check(!b1.connected && !b1.following && b1.ponies.every((q) => Number.isFinite(q.x)), `B offline: its ponies run on its own simulation after ${local.toFixed(1)} s (moved ${walked.toFixed(2)} m in 3 s; states ${b1.ponies.map((q) => q.state)})`);
    va = await v(a);
    check(va.lead, `A keeps leading alone (followers ${await a.evaluate(() => paddock.followers)})`);
    await b.evaluate(() => paddock.pet(0));
    await b.waitForTimeout(300);
    const pa = await a.evaluate(() => [paddock.ponies[0].state, pets]), pb = await b.evaluate(() => [paddock.ponies[0].state, pets]);
    story.offlinePat = { a: pa, b: pb };
    check(pb[0] === 'pet' && pb[1] === 1 && pa[0] !== 'pet' && pa[1] === 0, `a pat while B is offline shows and scores at B only (A: ${pa}, B: ${pb})`);
    await b.waitForTimeout(3000);
    va = await v(a); vb = await v(b);
    story.apartOffline = apart(va, vb);
    console.log(`the two players' ponies apart after a while offline: ${story.apartOffline.toFixed(2)} m`);
    // the network comes back (B glides one snapshot behind A: up to ~2 m while a pony walks)
    const back = Date.now();
    await b.evaluate(() => network(true)); // the ghosts' own retry (src/config.js GHOSTS.retry backoff) reconnects
    await b.waitForFunction(() => ghosts.connected && paddock.following(), null, { timeout: 120000 });
    const rejoin = (Date.now() - back) / 1000;
    await b.waitForTimeout(2500);
    va = await v(a); vb = await v(b);
    story.back = { rejoinS: rejoin, gapM: apart(va, vb), hayA: va.hay, hayB: vb.hay };
    check(vb.following && apart(va, vb) < 3, `back online: B follows A again after ${rejoin.toFixed(1)} s (gap ${apart(va, vb).toFixed(2)} m)`);
    check(va.hay.every((h, i) => Math.abs(h - vb.hay[i]) < 0.02), `the same hay at both again (${va.hay} / ${vb.hay})`);
    check(errors.length === 0, `no page errors: ${JSON.stringify(errors)}`);
    fs.writeFileSync(`${out}/dropout.json`, JSON.stringify({ story, checks: log }, null, 2) + '\n');
    console.log(failures ? `SOME FAILED (${failures})` : `ALL PASS (${checks})`); if (failures) process.exitCode = 1;
  } finally { for (const p of pages) await p.evaluate(() => { clearInterval(tick); ghosts.disconnect(); }).catch(() => {}); await browser.close(); }
})().catch((e) => { console.error(e); process.exitCode = 1; });
