// #3521: the piece in hand in Möblera om as a line drawing, red where it does not fit and white where it does.
// PLAYWRIGHT_MODULE=… node tools/ghostlines3521browser.cjs http://localhost:8137 OUT [pictures|draws|numbers]   (BEFORE=1: only pictures, of a version without the lines)
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const path = require('path'), fs = require('fs'), three = path.join(__dirname, '../node_modules/three/');
const [game = 'http://localhost:8137', out = '/tmp/ghostlines3521', only] = process.argv.slice(2), before = !!process.env.BEFORE;
let failed = 0;
const check = (ok, msg, extra) => { console.log(`${ok ? 'PASS' : 'FAIL'} ${msg}${extra === undefined ? '' : ` — ${JSON.stringify(extra)}`}`); if (!ok) failed++; };
async function open(browser, size, query = '', extra = {}) {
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
    window.piece = (type, level = 0) => R.pieces.find((q) => (type === 'pendant' ? q.pendant : q.item.type === type) && q.level === level && !q.stored && q.object.visible);
    /** The player at x, z looking at `to`. */
    window.stand = (x, z, to, level = 0) => {
      a.player.spawn(x, z, 0); a.player.pos.y = level ? window.FLOORS[level] : a.player.pos.y; steps(2); const e = a.camera.position;
      a.camera.rotation.set(Math.atan2(to[1] - e.y, Math.hypot(to[0] - e.x, to[2] - e.z)), Math.atan2(-(to[0] - e.x), -(to[2] - e.z)), 0, 'YXZ'); steps(1);
    };
    window.state = () => ({ valid: R.valid, shown: R.ghost.visible, color: R.lines?.color.color.getHexString(), at: R.ghost.position.toArray().map((n) => +n.toFixed(2)), text: document.getElementById('action').textContent, y: +a.player.pos.y.toFixed(2) });
    steps();
  });
  return page;
}
const picture = async (p, file) => { await p.evaluate(() => { __app.testMode.setFull?.(true); __app.testMode.draw(); }); await p.screenshot({ path: `${out}/${file}.png` }); };
/** file, piece, storey, [player x, z], [aim], can it stand there */
const VIEWS = [
  ['soffa-mot-vagg', 'sofa', 0, [3.4, 9.6], [0.1, 0.35, 9.4], false],
  ['soffa-fritt-golv', 'sofa', 0, [3.0, 8.2], [3.0, 0, 10.6], true],
  ['tavla-pa-vagg', 'painting', 0, 2.2, 'home', true],
  ['tavla-mot-golv', 'painting', 0, 2.2, 'below', false],
  ['hogtalare-pa-bord', 'symfonisk', 0, [3.0, 9.0], 'table', true],
  ['hogtalare-i-vagg', 'symfonisk', 0, [3.4, 9.6], [0.1, 0.9, 9.4], false],
  ['byra-i-vagg', 'malm', 1, [2.2, 2.9], [0.1, 3.6, 2.9], false],
  ['ingen-yta', 'armchair', 0, [3.4, 9.6], [2.0, 2.2, 13.5], false],
];
async function pictures(browser) {
  for (const [name, size, query, extra] of [['dator', { width: 1280, height: 720 }, '', {}], ['telefon', { width: 844, height: 390 }, '&touch', { hasTouch: true, isMobile: true, deviceScaleFactor: 2 }]]) {
    const p = await open(browser, size, query, extra);
    for (const [file, type, level, at, to, valid] of VIEWS) {
      const s = await p.evaluate(([type, level, at, to]) => { R.enable(true); const q = window.piece(type, level); R.begin(q); if (to === 'table') { const t = R.supports(window.piece('coffeetable'))[0]; to = [(t.min.x * 3 + t.max.x) / 4, t.max.y, (t.min.z + t.max.z) / 2]; at = [to[0], to[2] - 1.7]; } if (to === 'home' || to === 'below') { // in front of where it hangs, a little to the side of it, or at the floor there
          const e = q.home.elements, up = to === 'home', far = at; to = [e[12] + e[10] * 0.3 + (up ? 0 : e[8]), up ? e[13] : 0, e[14] - e[8] * 0.3 + (up ? 0 : e[10])]; at = [e[12] + e[8] * far, e[14] + e[10] * far];
        } stand(...at, to, level); R.lines?.work(1e6); steps(2); return { piece: q?.id, ...state() }; }, [type, level, at, to]);
      if (!before) check(s.valid === valid && s.shown && s.color === (valid ? 'ffffff' : 'ff2a1a') && s.text.startsWith(valid ? 'Placera ' : 'Sikta på '), `${name}: ${file}`, s); else console.log(file, JSON.stringify(s));
      await picture(p, `${name}-${file}`);
      await p.evaluate(() => R.cancel());
    }
    await p.context().close();
  }
}
/** What a heavy piece costs: draw calls in the same view with it standing there, in hand with the lines, and in hand without them. */
async function draws(browser) {
  const p = await open(browser, { width: 1280, height: 720 });
  for (const [type, level] of [['sofa', 0], ['bunk', 1], ['malm', 1]]) console.log('draw calls', JSON.stringify(await p.evaluate(([type, level]) => {
    const info = __app.renderer.info, q = piece(type, level), c = new q.object.position.constructor().setFromMatrixPosition(q.object.matrixWorld); __app.testMode.setFull?.(true); R.enable(true);
    const count = () => { info.autoReset = false; info.reset(); __app.testMode.draw(); const n = [info.render.calls, info.render.triangles, info.render.lines, info.programs.length]; info.autoReset = true; return n; };
    stand(...({ sofa: [3.4, 9], bunk: [c.x + 1.8, c.z], malm: [c.x + 1.8, c.z] })[type], [c.x, c.y + 0.4, c.z], level); const standing = count();
    R.begin(q); const ms = []; while (R.lines.job) { const t = performance.now(); R.lines.work(); ms.push(+(performance.now() - t).toFixed(1)); }
    R.ghost.visible = true; const inHand = count(); R.lines.visible = false; const without = count(); R.lines.visible = true; R.cancel();
    return { type, standing, inHand, without, framesToLines: ms.length + 1, longestStep: Math.max(0, ...ms) };
  }, [type, level])));
}
async function numbers(browser) {
  const p = await open(browser, { width: 1280, height: 720 });
  const rows = await p.evaluate(() => R.pieces.filter((q) => q.object.visible && !q.stored).map((q) => {
    R.enable(true); const t = performance.now(); if (!R.begin(q)) return null; const begin = performance.now() - t;
    R.lines.work(1e6); let t2 = performance.now(); R.lines.show(R.parts.map((x) => ({ ...x, geometry: x.geometry.clone() }))); R.lines.work(1e6); const lines = performance.now() - t2; t2 = performance.now(); R.lines.show(R.parts); const again = performance.now() - t2;
    const row = { type: q.item.type, level: q.level, meshes: R.ghost.children.filter((c) => c.isMesh).length, segments: R.lines.geometry.attributes.position?.count / 2, triangles: Math.round(R.parts.reduce((n, x) => n + (x.geometry.index?.count ?? x.geometry.attributes.position.count) / 3, 0)), begin: +begin.toFixed(1), lines: +lines.toFixed(1), again: +again.toFixed(1) };
    R.cancel(); return row;
  }).filter(Boolean).sort((a, b) => b.segments - a.segments));
  fs.writeFileSync(`${out}/numbers.json`, JSON.stringify(rows, null, 1));
  for (const r of rows.filter((r, i) => i < 25 || r.segments < 50 || ['sofa', 'bunk', 'bed'].includes(r.type))) console.log(JSON.stringify(r));
}
(async () => {
  fs.mkdirSync(out, { recursive: true });
  const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH || undefined, args: ['--no-sandbox', ...(process.env.GPU ? ['--use-angle=gl', '--ignore-gpu-blocklist'] : ['--use-angle=swiftshader', '--enable-unsafe-swiftshader'])] });
  try { for (const [name, run] of Object.entries({ pictures, draws, numbers })) if ((!only || only === name) && !(before && name !== 'pictures')) await run(browser); } finally { await browser.close(); }
  console.log(failed ? `FAILED ${failed}` : 'OK ghostlines3521browser'); process.exit(failed ? 1 : 0);
})().catch((e) => { console.log(String(e.stack).slice(0, 900)); process.exit(1); });
