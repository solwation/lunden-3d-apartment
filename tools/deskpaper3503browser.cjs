// #3503: the drawing paper goes where its desk goes. PLAYWRIGHT_MODULE=… tools/browsertest.sh node tools/deskpaper3503browser.cjs GAME OUT [before]
// The desk in Sovrum 3 is turned along the east wall, drawn on there, kept over a reload, put in Förrådet and taken out again.
// `before`: only the picture of the moved desk (for a page without the change).
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const path = require('path'), fs = require('fs'), three = path.join(__dirname, '../node_modules/three/');
const [game = 'http://localhost:8137', out = '/tmp/deskpaper3503', before] = process.argv.slice(2);
let failed = 0;
const check = (ok, msg, extra) => { console.log(`${ok ? 'PASS' : 'FAIL'} ${msg}${extra === undefined ? '' : ` — ${JSON.stringify(extra)}`}`); if (!ok) failed++; };
async function load(page) {
  await page.goto(`${game}/?test=lazy&freeze&month=6&day=15&time=12&mess=0&weather=clear&at=1.45,2.45,-35,-38,3.25&cloud=`, { waitUntil: 'commit' });
  await page.waitForFunction(() => window.__app?.rearrange?.pieces && window.__app.configureView, null, { timeout: 300000 });
  await page.addStyleTag({ content: '[role=dialog]:not(#draw-panel), #corner-qr { display: none !important; }' });
  await page.evaluate(() => {
    const a = __app, R = window.R = a.rearrange, V = a.camera.position.constructor;
    a.renderer.setAnimationLoop(null); document.documentElement.requestFullscreen = undefined; document.getElementById('start-touch').click(); a.touch.enabled = true; a.showOverlay(false); R.url = null; R.unlocked = true; clearInterval(R.timer);
    window.steps = (n = 3) => { for (let i = 0; i < n; i++) a.step(1 / 30); };
    window.piece = (type) => R.pieces.find((p) => p.item.type === type && p.level === 1);
    window.paper = () => { a.scene.updateMatrixWorld(true); return a.drawing.paper.getWorldPosition(new V()); };
    window.onDesk = () => { const at = piece('alex').object.worldToLocal(paper()); return [at.x, at.y, at.z].map((v) => +v.toFixed(3)); };
    window.seen = (o) => { for (; o; o = o.parent) if (!o.visible) return false; return true; };
    window.put = async (type, x, z, turn) => { // where the piece would be put down by hand
      const p = piece(type); R.enable(true); if (!(p.stored ? R.take(p) : R.begin(p))) return R.message;
      R.candidate = p.home.clone().makeRotationY(turn).setPosition(x, p.home.elements[13], z); R.valid = true; window.ghosts = R.ghost.children.some((m) => m.geometry === a.drawing.paper.geometry);
      const ok = await R.confirm(); R.enable(false); steps(); return ok;
    };
    window.look = (to, x, z) => { a.player.spawn(x, z, 0); a.player.pos.y = 3.25; a.player.eyeY = 4.87; steps(); const c = a.camera, dx = to.x - c.position.x, dz = to.z - c.position.z; c.rotation.set(Math.atan2(to.y - c.position.y, Math.hypot(dx, dz)), Math.atan2(-dx, -dz), 0, 'YXZ'); a.step(1 / 60); return document.getElementById('action').hidden ? '' : document.getElementById('action').textContent; };
    steps();
  });
}
const picture = async (p, file) => { await p.evaluate(() => { __app.testMode.setFull?.(true); steps(); __app.testMode.draw(); }); await p.screenshot({ path: `${out}/${file}.png` }); };
const view = (p) => p.evaluate(() => { const a = __app; a.player.spawn(1.45, 2.45, 0); a.player.pos.y = 3.25; a.player.eyeY = 4.87; steps(); a.camera.rotation.set(-0.66, -0.35, 0, 'YXZ'); });
(async () => {
  fs.mkdirSync(out, { recursive: true });
  const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH || undefined, args: ['--no-sandbox', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
  try {
    const ctx = await browser.newContext({ viewport: { width: 1280, height: 720 } }), p = await ctx.newPage(); p.setDefaultTimeout(120000);
    p.on('pageerror', (e) => check(false, 'no page error', e.message.slice(0, 200)));
    if (fs.existsSync(three)) await ctx.route('https://cdn.jsdelivr.net/npm/three@*/**', (r) => r.fulfill({ path: three + new URL(r.request().url()).pathname.split(/three@[^/]+\//)[1] }));
    await load(p);
    const home = await p.evaluate(() => onDesk()); // in the desk's own frame
    check(Math.abs(home[0]) < 0.01 && Math.abs(home[1] - 0.762) < 0.001, 'the paper lies on the desk from the start', home);
    const first = await p.evaluate(() => look(paper(), 1.93, 1.75));
    check(/rita på pappret/i.test(first), 'it can be aimed at there', first);
    await p.evaluate(() => { const d = __app.drawing; d.color = '#2f6fd6'; for (let k = 0, a = null; k <= 60; k++) { const b = { x: 420 + 190 * Math.cos(k / 4) * (0.5 + k / 120), y: 297 + 130 * Math.sin(k / 4) * (0.5 + k / 120) }; if (a) d.stroke(a, b); a = b; } d.strokes = 0; d.save(); });
    const moved = await p.evaluate(async () => [await put('kidchair', 1.72, 1.25, Math.PI / 2), await put('alex', 2.3, 1.2, -Math.PI / 2), onDesk(), ghosts]);
    await view(p); await picture(p, before ? 'flyttat-skrivbord-fore' : 'flyttat-skrivbord');
    if (before) { console.log('before:', JSON.stringify(moved)); return; }
    check(moved[0] === true && moved[1] === true && String(moved[2]) === String(home) && moved[3], 'the turned desk has the paper along, also in the preview', moved);
    const old = await p.evaluate(() => look(paper().set(1.93, 4.012, 0.855), 1.3, 2.0));
    check(!/pappret/.test(old), 'nothing to draw on where the desk stood', old);
    const aimed = await p.evaluate(() => look(paper(), 1.55, 1.9));
    check(/rita på pappret/i.test(aimed), 'aiming at the paper in its new place', aimed);
    await p.evaluate(() => { document.getElementById('action').click(); steps(40); document.querySelector('#draw-panel .colors button').click(); });
    await p.mouse.move(500, 300); await p.mouse.down(); for (let i = 1; i <= 12; i++) await p.mouse.move(500 + i * 22, 300 + 60 * Math.sin(i / 2)); await p.mouse.up();
    const drawn = await p.evaluate(() => { const c = __app.drawing.canvas, d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data; let red = 0; for (let i = 0; i < d.length; i += 4) if (d[i] > 180 && d[i + 1] < 150) red++; return { active: __app.drawing.active, strokes: __app.drawing.strokes, red }; });
    check(drawn.active && drawn.strokes === 1 && drawn.red > 300, 'a crayon line drawn with the mouse there', drawn);
    await picture(p, 'rita-pa-nya-platsen');
    await p.evaluate(() => { document.querySelector('#draw-panel [data-act=done]').click(); steps(); });
    await load(p);
    const again = await p.evaluate(() => [onDesk(), +piece('alex').object.position.x.toFixed(2), look(paper(), 1.55, 1.9)]);
    check(String(again[0]) === String(home) && again[1] === 2.3 && /rita på pappret/i.test(again[2]), 'the same after a reload', again);
    await view(p); await picture(p, 'efter-omladdning');
    const away = await p.evaluate(async () => { const at = paper(); __app.beginDraw(); steps(40); const on = __app.drawing.active; // someone else puts it away meanwhile
      const d = piece('alex'), s = structuredClone(R.state); s.revision++; s.pieces[d.id] = { ...s.pieces[d.id], revision: s.revision, stored: true }; R.apply(s); steps();
      return { on, active: __app.drawing.active, panel: document.getElementById('draw-panel').hidden, seen: seen(__app.drawing.paper), stored: d.stored, text: look(at, 1.55, 1.9) }; });
    check(away.on && !away.active && away.panel && !away.seen && away.stored && !/pappret/.test(away.text), 'in Förrådet the paper is away too, and drawing ends', away);
    const back = await p.evaluate(async () => [await put('alex', 1.93, 1.9, 0.4), onDesk(), seen(__app.drawing.paper)]);
    check(back[0] === true && String(back[1]) === String(home) && back[2], 'taken out again with the paper on it', back);
    const f = await p.evaluate(() => { __app.toggleFurniture?.(false); steps(); return __app.toggleFurniture ? seen(__app.drawing.paper) : null; });
    check(f !== true, 'F hides it with the furniture', f);
  } finally { await browser.close(); }
  console.log(failed ? `FAILED ${failed}` : 'OK deskpaper3503browser'); process.exitCode = failed ? 1 : 0;
})().catch((e) => { console.log(String(e.stack).slice(0, 700)); process.exit(1); });
