// #3529: pictures of a TV in Möblera om: on the wall without a foot, on a bench with one, and the preview in both.
// PLAYWRIGHT_MODULE=… node tools/tvform3529browser.cjs http://localhost:8137 OUT
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const path = require('path'), fs = require('fs'), three = path.join(__dirname, '../node_modules/three/');
const [game = 'http://localhost:8137', out = '/tmp/tvform3529'] = process.argv.slice(2);
let failed = 0;
const check = (ok, msg, extra) => { console.log(`${ok ? 'PASS' : 'FAIL'} ${msg}${extra === undefined ? '' : ` — ${JSON.stringify(extra)}`}`); if (!ok) failed++; };
/** file, TV, storey, [player x, z], [aim], fits, hangs, put it down and switch it on. In order: each starts where the last ended. */
const VIEWS = {
  dator: [
    ['vagg-linjer', 'lounge', 0, [3.9, 10.1], [4.2, 1.62, 7.804], true, true, false],
    ['utanfor-vaggen', 'lounge', 0, [4.3, 10.0], [3.5, 1.5, 7.804], false, true, false],
    ['pa-vaggen-utan-fot', 'lounge', 0, [3.4, 9.9], [4.2, 1.62, 7.804], true, true, true],
    ['bank-linjer', 'lounge', 0, [3.4, 9.9], [4.3, 0.745, 8.0], true, false, false],
    ['pa-banken-med-fot', 'lounge', 0, [3.4, 9.9], [4.3, 0.745, 8.0], true, false, true],
    ['sovrum3-pa-skrivbordet', 'bedroom3', 1, [1.9, 2.2], 'desk', true, false, true],
  ],
  telefon: [['vagg-linjer', 'lounge', 0, [3.9, 10.1], [4.2, 1.62, 7.804], true, true, false]],
};
(async () => {
  fs.mkdirSync(out, { recursive: true });
  const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH || undefined, args: ['--no-sandbox', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
  try {
    for (const [name, size, query, extra] of [['dator', { width: 1280, height: 720 }, '', {}], ['telefon', { width: 844, height: 390 }, '&touch', { hasTouch: true, isMobile: true, deviceScaleFactor: 2 }]]) {
      const ctx = await browser.newContext({ viewport: size, ...extra }), page = await ctx.newPage(); page.setDefaultTimeout(120000);
      page.on('pageerror', (e) => check(false, 'no page error', e.message.slice(0, 300)));
      if (fs.existsSync(three)) await ctx.route('https://cdn.jsdelivr.net/npm/three@*/**', (r) => r.fulfill({ path: three + new URL(r.request().url()).pathname.split(/three@[^/]+\//)[1] }));
      await page.goto(`${game}/?test=lazy&freeze&month=6&day=15&time=12&mess=0&weather=clear&at=4.1,8.7,180,-18,0&cloud=${query}`, { waitUntil: 'commit' });
      await page.waitForFunction(() => window.__app?.rearrange?.pieces && window.__app.configureView, null, { timeout: 300000 });
      await page.addStyleTag({ content: '[role=dialog]:not(#configure-view), #corner-qr { display: none !important; }' });
      await page.evaluate(async () => {
        window.FLOORS = (await import(new URL('src/config.js', location.href))).LEVELS.map((l) => l.floor);
        const a = __app, R = window.R = a.rearrange; a.renderer.setAnimationLoop(null); a.touch.enabled = true; a.showOverlay(false);
        R.url = null; R.unlocked = true; clearInterval(R.timer);
        window.steps = (n = 2) => { for (let i = 0; i < n; i++) a.step(1 / 30); };
        window.stand = (x, z, to, level) => {
          a.player.spawn(x, z, 0); a.player.pos.y = level ? FLOORS[level] : a.player.pos.y; steps(level ? 40 : 2); const e = a.camera.position;
          a.camera.rotation.set(Math.atan2(to[1] - e.y, Math.hypot(to[0] - e.x, to[2] - e.z)), Math.atan2(-(to[0] - e.x), -(to[2] - e.z)), 0, 'YXZ'); steps(1);
        };
        steps();
      });
      for (const [file, tv, level, at, to, fits, hung, put] of VIEWS[name]) {
        const s = await page.evaluate(async ([tv, level, at, to, put]) => {
          R.enable(true); document.getElementById('rearrange-status').parentElement.style.visibility = ''; const q = R.pieces.find((p) => p.item.mediaId === tv);
          if (to === 'desk') { const t = R.supports(R.pieces.find((p) => p.item.type === 'alex' && p.level === 1))[0]; to = [(t.min.x + t.max.x) / 2, t.max.y, (t.min.z + t.max.z) / 2]; }
          R.begin(q); if (tv === 'bedroom3') { R.rotate(); R.rotate(); } // (its screen towards the room)
          stand(...at, to, level); R.lines.work(1e6); steps(1);
          const s = { valid: R.valid, hung: q.object.userData.mount.hung, color: R.lines.color.color.getHexString(), at: R.ghost.position.toArray().map((n) => +n.toFixed(3)), text: document.getElementById('action').textContent };
          if (put) { s.saved = await R.confirm(); s.hungAfter = q.object.userData.mount.hung; R.enable(false); document.getElementById('rearrange-status').parentElement.style.visibility = 'hidden'; const t = q.object.userData.interact; if (!t.isOpen) t.toggle(); steps(20); }
          return s;
        }, [tv, level, at, to, put]);
        check(s.valid === fits && s.hung === hung && s.color === (fits ? 'ffffff' : 'ff2a1a') && (!put || (s.saved && s.hungAfter === hung)), `${name}: ${file}`, s);
        await page.evaluate(() => { __app.testMode.setFull?.(true); __app.testMode.draw(); }); await page.screenshot({ path: `${out}/${name}-${file}.png` });
        await page.evaluate(() => R.cancel());
      }
      await ctx.close();
    }
  } finally { await browser.close(); }
  console.log(failed ? `FAILED ${failed}` : 'OK tvform3529browser'); process.exit(failed ? 1 : 0);
})().catch((e) => { console.log(String(e.stack).slice(0, 900)); process.exit(1); });
