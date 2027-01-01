// #3549: curtains and blinds on a phone. node tools/curtaindrag3549browser.cjs http://localhost:8137 OUT
// A finger on the cloth draws it and it follows the finger, a finger beside it looks around, the arrows still work, and the
// whole shadow map is not drawn again and again while the cloth moves, only when it has stopped.
const { chromium, devices } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const path = require('path'), fs = require('fs'), three = path.join(__dirname, '../node_modules/three/');
const [game = 'http://localhost:8137', out = '/tmp/curtains3549'] = process.argv.slice(2);
let failed = 0;
const check = (ok, msg, extra) => { console.log(`${ok ? 'PASS' : 'FAIL'} ${msg}${extra === undefined ? '' : ` — ${JSON.stringify(extra)}`}`); if (!ok) failed++; };
(async () => {
  fs.mkdirSync(out, { recursive: true });
  const browser = await chromium.launch({ args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
  const ctx = await browser.newContext({ ...devices['Pixel 7 landscape'], userAgent: `${devices['Pixel 7 landscape'].userAgent} HeadlessChrome`, /* no start warm-up */ deviceScaleFactor: 1, serviceWorkers: 'block' }), p = await ctx.newPage();
  p.on('pageerror', (e) => check(false, 'no page error', e.stack.slice(0, 400)));
  if (fs.existsSync(three)) await ctx.route('https://cdn.jsdelivr.net/npm/three@*/**', (r) => r.fulfill({ path: three + new URL(r.request().url()).pathname.split(/three@[^/]+\//)[1] }));
  await p.goto(`${game}/?shot&freeze&month=6&day=15&time=14&mess=0&weather=clear&curtains=0&at=1.7,2.5,0,-5,3.29`, { waitUntil: 'commit' });
  await p.waitForFunction(() => window.__app?.world?.blinds && window.__app.touch && document.getElementById('overlay').hidden, null, { timeout: 300000 });
  const frames = (n) => p.evaluate((n) => new Promise((done) => { const f = () => n-- > 0 ? requestAnimationFrame(f) : done(); f(); }), n); // the game's own loop
  await p.evaluate(() => document.getElementById('player-skip')?.click()); await frames(5);
  check(await p.evaluate(() => __app.camera.position.y > 4), 'standing in the room');
  const cdp = await ctx.newCDPSession(p);
  const touch = (type, x, y) => cdp.send('Input.dispatchTouchEvent', { type, touchPoints: type === 'touchEnd' ? [] : [{ x, y }] });
  const state = () => p.evaluate(() => ({ t: +window.C.t.toFixed(3), yaw: +__app.camera.rotation.y.toFixed(4), edges: window.C.panels.map((q) => [+q.a.toFixed(3), +q.b.toFixed(3)]), shadows: window.shadows, drawn: window.drawn }));
  // where a point of the rail's plane is on the screen
  const on = (x, y) => p.evaluate(([x, y]) => { const v = __app.camera.position.clone().set(x, y, window.C.z).project(__app.camera), r = __app.renderer.domElement.getBoundingClientRect(); return [r.left + (v.x + 1) / 2 * r.width, r.top + (1 - v.y) / 2 * r.height]; }, [x, y]);
  const open = (find) => p.evaluate((find) => {
    const B = __app.world.blinds; window.C = find === 'lace' ? B.curtains.find((c) => c.spec.lace) : B.list.find((b) => b.level === 1 && b.room === B.curtains.find((c) => c.spec.lace).room);
    window.shadows = 0; if (window.drawn === undefined) { window.drawn = 0; const n = () => { window.drawn++; requestAnimationFrame(n); }; n(); } if (!window.watched) { window.watched = true; const S = __app.renderer.shadowMap; let v = S.needsUpdate; Object.defineProperty(S, 'needsUpdate', { get: () => v, set: (n) => { if (n && !v && /updateShadows/.test(new Error().stack)) window.shadows++; v = n; } }); }
    if (!window.C) return false; document.getElementById('overlay').hidden = true; window.use(window.C); return !document.getElementById('blind-panel').hidden;
  }, find);
  await p.evaluate(() => { window.use = (c) => __app.showBlind(c); __app.touch.enabled = true; document.body.classList.add('touch'); });
  check(await open('lace'), 'the strip opens');
  await frames(45); // (the redraws after the start are over)
  const calm = await state(); await frames(24); const still = await state(), usual = (still.shadows - calm.shadows) / (still.drawn - calm.drawn); // redraws a picture with a still curtain
  const first = await state(), y = 5.2, [x0, y0] = await on(first.edges[0][1] - 0.05, y), [x1, y1] = await on(first.edges[0][1] + 0.25, y);
  await touch('touchStart', x0, y0); const path3 = [];
  for (let i = 1; i <= 6; i++) { await touch('touchMove', x0 + (x1 - x0) * i / 6, y0 + (y1 - y0) * i / 6); await frames(2); path3.push(await state()); }
  const end = path3.at(-1);
  check(path3.every((s, i) => s.t > (path3[i - 1] ?? first).t), 'the curtain goes with the finger all the way', path3.map((s) => s.t));
  check(Math.abs(end.edges[0][1] - first.edges[0][1] - 0.3) < 0.03, 'as far as the finger went', end.edges[0][1] - first.edges[0][1]);
  check(end.yaw === first.yaw, 'the view stays still');
  check(end.shadows - first.shadows <= usual * (end.drawn - first.drawn) + 1, 'the shadows are not redrawn for the cloth while it moves (only at their usual pace)', [end.shadows - first.shadows, usual * (end.drawn - first.drawn)]);
  await p.evaluate(() => { document.querySelectorAll('dialog[open]').forEach((d) => d.close()); }); await p.screenshot({ path: `${out}/dra-gardin.png`, timeout: 300000 });
  await touch('touchEnd'); await frames(12);
  const rest = await state(); check(rest.t === end.t && rest.shadows > end.shadows, 'let go, it stays and its shadow is drawn', [rest.t, rest.shadows - end.shadows]);
  // beside it
  const [fx, fy] = await on(3.1, y); await touch('touchStart', fx, fy); for (let i = 1; i <= 4; i++) await touch('touchMove', fx - 15 * i, fy); await frames(6); await touch('touchEnd');
  const looked = await state(); check(looked.t === rest.t && looked.yaw !== rest.yaw, 'a finger beside it looks around', [looked.yaw, rest.yaw]);
  // the arrows, held long
  const box = await p.locator('#blind-panel [data-act=up]').boundingBox();
  await p.evaluate(() => { window.menus = 0; addEventListener('contextmenu', (e) => { if (!e.defaultPrevented) window.menus++; }); });
  await touch('touchStart', box.x + box.width / 2, box.y + box.height / 2); await p.waitForTimeout(1500);
  const at = await p.evaluate(() => C.t); await frames(4); const held = [at, ...await p.evaluate(() => [C.t, __app.world.blinds.dir, window.menus])]; await touch('touchEnd');
  check((held[1] > held[0] || held[1] === 1) && held[2] === 1 && !held[3], 'an arrow held long keeps drawing, no menu comes up', held);
  const hint = await p.evaluate(() => { const s = document.querySelector('#blind-panel small'), r = s.getBoundingClientRect(); return [s.textContent, r.width > 0 && r.left >= 0 && r.right <= innerWidth]; }); check(hint[1] && hint[0].includes('fingret'), 'the strip says so', hint);
  // a pleated blind goes up with the finger
  if (await open('blind')) {
    const a = await p.evaluate(() => { const b = window.C; b.set(0.75); return [(b.x0 + b.x1) / 2, b.top.position.y]; });
    const to = async (q) => p.evaluate(([x, y]) => { const v = __app.camera.position.clone().set(x, y, window.C.z).project(__app.camera), r = __app.renderer.domElement.getBoundingClientRect(); return [r.left + (v.x + 1) / 2 * r.width, r.top + (1 - v.y) / 2 * r.height]; }, q);
    await p.evaluate(() => { __app.player.yaw = 0; });
    const [bx, by] = await to(a), [cx, cy] = await to([a[0], a[1] + 0.2]);
    await touch('touchStart', bx, by); for (let i = 1; i <= 4; i++) { await touch('touchMove', bx + (cx - bx) * i / 4, by + (cy - by) * i / 4); await frames(2); } await touch('touchEnd');
    const up = await p.evaluate((y) => window.C.top.position.y - y, a[1]); check(Math.abs(up - 0.2) < 0.03, 'a blind follows the finger upwards', up);
  } else check(false, 'the blind opens');
  await browser.close(); console.log(failed ? `${failed} FAILED` : 'ALL PASS'); process.exit(failed ? 1 : 0);
})();
