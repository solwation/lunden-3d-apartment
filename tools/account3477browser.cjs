// #3477: one account per name, in real pages against the local Worker.
//   node cloudflare/dev.mjs 8145 tok      python3 tools/devserve.py 8137 .
//   PLAYWRIGHT_MODULE=… tools/browsertest.sh node tools/account3477browser.cjs http://localhost:8137 http://localhost:8145 tok [shots dir]
// Checks: a second browser with the same name (other capitals) starts with the look, the place and the points of the first; a
// visitor who types the name gets them too; the first one, still playing, is not moved or changed, nor by its own F5.
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const [game = 'http://localhost:8137', worker = 'http://localhost:8145', token = 'tok', shots] = process.argv.slice(2);
const LOOK = '112340100', LOOK2 = '212340100', WAIT = { timeout: 100000 };
const three = require('path').join(__dirname, '../node_modules/three/'), LOCAL = require('fs').existsSync(three); // without the CDN
const NAME = `Lisa${Date.now() % 1e6}`, low = NAME.toLowerCase(); // a new account each run: /admin/all leaves the boards' storage
let failed = 0;
const check = (ok, msg, extra) => { console.log(`${ok ? 'PASS' : 'FAIL'} ${msg}${extra === undefined ? '' : ` — ${JSON.stringify(extra)}`}`); if (!ok) failed++; };
const near = (a, b) => Math.hypot(a.x - b.x, a.z - b.z) < 0.6;
(async () => {
  await fetch(`${worker}/admin/all`, { method: 'DELETE', headers: { Authorization: `Bearer ${token}` } });
  const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH || undefined, args: ['--no-sandbox', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
  const t0 = Date.now(), say = (m) => console.log(`${((Date.now() - t0) / 1000).toFixed(0)} s ${m}`);
  const ready = (page) => page.waitForFunction(() => window.__app?.leaderboard && window.__app.renderer, null, WAIT);
  const open = async (keys, size = { width: 480, height: 320 }) => {
    const ctx = await browser.newContext({ viewport: size, ignoreHTTPSErrors: true }), page = await ctx.newPage();
    if (LOCAL) await ctx.route('https://cdn.jsdelivr.net/npm/three@*/**', (r) => r.fulfill({ path: three + new URL(r.request().url()).pathname.split(/three@[^/]+\//)[1] }));
    page.on('pageerror', (e) => { console.log(`  [pageerror] ${e.message}`); failed++; });
    await page.addInitScript((k) => { if (!localStorage.getItem('t')) { localStorage.setItem('t', '1'); for (const [a, b] of Object.entries(k)) localStorage.setItem(a, b); } }, keys);
    await page.goto(`${game}/?test=lazy&freeze&cloud=${worker}`, { waitUntil: 'commit' });
    await ready(page); say('page ready');
    return page;
  };
  const state = (page) => page.evaluate(async () => { const { player } = window.__app, s = await import('/src/stats.js');
    return { x: player.pos.x, z: player.pos.z, look: localStorage.getItem('lunden.avatar'), total: s.totalScore(), own: s.ownScore(), resume: !document.getElementById('resume').hidden }; });
  try {
    const a = await open({ 'lunden.name': NAME, 'lunden.avatar': LOOK });
    await a.evaluate(() => { document.getElementById('start-mouse').click(); });
    const spot = await a.evaluate(async () => {
      const { player, leaderboard, bump } = window.__app, { account } = await import('/src/account.js');
      player.spawn(player.pos.x + 1.2, player.pos.z, 1); player.update(1 / 60);
      for (let i = 0; i < 8; i++) bump('doors');
      await leaderboard.send();
      account.sentAt = 0; account.sentPlace = null;
      return { x: player.pos.x, z: player.pos.z };
    });
    let cloud = null;
    for (let i = 0; i < 40 && !cloud?.place; i++) { await new Promise((r) => setTimeout(r, 500)); cloud = await (await fetch(`${worker}/account`, { method: 'POST', body: JSON.stringify({ id: 'only-reading', name: low }) })).json(); }
    check(cloud.place && near(cloud.place, spot) && cloud.look?.code === LOOK && cloud.score > 0, 'the first browser has written look, place and points', cloud);
    const first = await state(a);
    const [b, c] = await Promise.all([open({ 'lunden.name': NAME.toUpperCase() }), open({ 'lunden.avatar': LOOK2 })]);
    const sb = await state(b);
    check(sb.look === LOOK && near(sb, spot) && sb.resume, 'the second browser starts with the look and the place', sb);
    check(sb.total === first.own && sb.own === 0, 'and shows the points without counting them as its own', [sb.total, first.own]);
    // the visitor without a name types it in the dialog
    const named = await c.evaluate(async (name) => { const { account } = await import('/src/account.js'), lb = window.__app.leaderboard;
      document.getElementById('player-name').value = name; document.getElementById('player-ok').click();
      for (let i = 0; i < 60 && !account.synced; i++) await new Promise((r) => setTimeout(r, 100)); return lb.name; }, low);
    const sc = await state(c);
    check(named === low && sc.look === LOOK && near(sc, spot) && sc.total === first.own, 'a name typed at the start brings the account', sc);
    // the second one goes elsewhere in another look; the first is not touched, not even by its own reload
    await fetch(`${worker}/account`, { method: 'POST', body: JSON.stringify({ id: 'third-browser', name: NAME, look: LOOK2, place: { x: spot.x - 1.2, z: spot.z, feetY: 0, yaw: 0, pitch: 0 } }) });
    await a.evaluate(async () => { const { account } = await import('/src/account.js'); await account.post({}); });
    const still = await state(a);
    check(still.look === LOOK && near(still, spot), 'the one already playing keeps its look and place', still);
    a.on('dialog', (d) => d.accept().catch(() => {}));
    await a.reload({ waitUntil: 'commit' }); await ready(a);
    const again = await state(a);
    check(again.look === LOOK && near(again, spot), 'also after its own reload', again);
    const rows = await (await fetch(`${worker}/scores`)).json();
    check(rows.length === 1 && rows[0].score === first.own, 'one row for the name in the top list', rows);
  } finally { await browser.close(); }
  console.log(failed ? `FAILED ${failed}` : 'OK account3477browser'); process.exit(failed ? 1 : 0);
})().catch((e) => { console.error(e); process.exit(1); });
