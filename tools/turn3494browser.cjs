// #3494: free turning in Möblera om. PLAYWRIGHT_MODULE=… node tools/turn3494browser.cjs http://localhost:8137 OUT [mouse|held]
// Optional third argument: mouse or held (default both). GPU=1 uses the computer's own graphics instead of SwiftShader.
// The wheel (mouse, trackpad, pages), R, a pendant's Shift + wheel, a placed and saved odd angle, and the held button by mouse and touch.
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const path = require('path'), fs = require('fs'), three = path.join(__dirname, '../node_modules/three/');
const [game = 'http://localhost:8137', out = '/tmp/turn3494', only] = process.argv.slice(2);
let failed = 0;
const check = (ok, msg, extra) => { console.log(`${ok ? 'PASS' : 'FAIL'} ${msg}${extra === undefined ? '' : ` — ${JSON.stringify(extra)}`}`); if (!ok) failed++; };
async function open(browser, size, query = '', extra = {}) {
  const ctx = await browser.newContext({ viewport: size, ...extra }), page = await ctx.newPage();  page.setDefaultTimeout(60000);
  page.on('pageerror', (e) => check(false, 'no page error', e.message.slice(0, 200)));
  if (fs.existsSync(three)) await ctx.route('https://cdn.jsdelivr.net/npm/three@*/**', (r) => r.fulfill({ path: three + new URL(r.request().url()).pathname.split(/three@[^/]+\//)[1] }));
  await page.goto(`${game}/?test=lazy&freeze&month=6&day=15&time=12&mess=0&weather=clear&at=4.1,8.7,180,-18,0&cloud=${query}`, { waitUntil: 'commit' });
  await page.waitForFunction(() => window.__app?.rearrange?.pieces && window.__app.configureView, null, { timeout: 300000 });
  await page.addStyleTag({ content: '[role=dialog]:not(#configure-view), #corner-qr { display: none !important; }' });
  await page.evaluate(() => {
    const a = __app, R = window.R = a.rearrange; a.renderer.setAnimationLoop(null); a.touch.enabled = true; a.showOverlay(false);
    R.url = null; R.unlocked = true; clearInterval(R.timer);
    window.steps = (n = 3) => { for (let i = 0; i < n; i++) a.step(1 / 30); };
    window.deg = () => +(R.turn * 180 / Math.PI).toFixed(3);
    window.roll = (deltaY, o = {}) => { const from = R.turn || 0, e = new WheelEvent('wheel', { deltaY, bubbles: true, cancelable: true, ...o }); document.body.dispatchEvent(e); return [+(((R.turn || 0) - from) * 180 / Math.PI).toFixed(3), e.defaultPrevented]; };
    window.lift = (type) => { R.enable(true); const p = R.pieces.find((q) => (type === 'pendant' ? q.pendant : q.item.type === type)); R.begin(p); steps(); return p; };
    steps();
  });
  return page;
}
const scene = async (p, file) => { await p.evaluate(() => { __app.testMode.setFull?.(true); steps(); __app.testMode.draw(); }); await p.screenshot({ path: `${out}/${file}.png` }); };
async function mouse(browser) {
  const p = await open(browser, { width: 1280, height: 720 });
  await p.exposeFunction('shoot', (file) => p.screenshot({ path: `${out}/${file}.png` }).then(() => 1));
  const idle = await p.evaluate(() => { R.enable(true); steps(); return roll(-100); });
  check(idle[0] === 0 && !idle[1], 'with nothing picked the wheel is left alone', idle);
  const turns = await p.evaluate(() => { lift('sofa'); return { up: roll(-100), down: roll(100), pad: roll(-3), lines: roll(-3, { deltaMode: 1 }), burst: roll(-9000), text: R.message, sum: deg() }; });
  check(turns.up[0] === 2 && turns.down[0] === -2 && turns.pad[0] === 0.06 && turns.lines[0] === 1.98 && turns.burst[0] === 15 && turns.up[1], 'the wheel turns the sofa freely, a trackpad in hundredths', turns);
  const key = await p.evaluate(() => deg()); await p.keyboard.press('r');
  check(Math.abs(await p.evaluate(() => deg()) - key - 45) < 0.01, 'R still turns 45°');
  await p.evaluate(() => { R.turn = 0; for (let i = 0; i < 10; i++) roll(-85); steps(); });
  const odd = await p.evaluate(async () => {
    const s = R.selected, q0 = s.piece.object.getWorldQuaternion(s.piece.object.quaternion.clone()), id = s.piece.id, valid = [];
    // the first free place in view that takes the piece at this angle
    for (let yaw = 0; yaw < 6.28 && !R.valid; yaw += 0.2) for (let pitch = -0.3; pitch > -1.2 && !R.valid; pitch -= 0.15) { __app.camera.rotation.set(pitch, yaw, 0, 'YXZ'); R.update(); valid.push(R.valid); }
    if (!R.valid) return { tried: valid.length, why: R.message };
    __app.testMode.setFull?.(true); __app.testMode.draw(); await window.shoot('soffan-forhandsvisning');
    await R.confirm(); R.update(); __app.testMode.draw(); await window.shoot('soffan-17-grader'); const o = R.pieces.find((x) => x.id === id).object; o.updateWorldMatrix(true, false);
    return { angle: +(q0.angleTo(o.getWorldQuaternion(q0.clone())) * 180 / Math.PI).toFixed(2), rev: R.state.revision, saved: !!R.state.pieces[id] };
  });
  check(Math.abs(odd.angle - 17) < 0.05 && odd.saved && odd.rev === 1, 'the sofa is placed and saved at 17°', odd);
  const lamp = await p.evaluate(() => { const q = lift('pendant'); const l0 = R.lift, h = roll(-100), up = R.lift - l0, t = roll(-100, { shiftKey: true }), side = roll(0, { deltaX: -100, shiftKey: true }); R.cancel(); return { name: q.name, h, up, t, side }; });
  check(lamp.h[0] === 0 && lamp.up > 0 && lamp.t[0] === 2 && lamp.side[0] === 2, 'a pendant: the wheel is its height, Shift + wheel turns it', lamp);
}
/** ↻ held (by `down` … `up`), then tapped. */
async function button(p, name, down, up, tap) {
  await p.evaluate(() => { lift('sofa'); }); await down();
  const held = await p.evaluate(async () => { const t = performance.now(); for (let n = 0; n < 12 || performance.now() - t < 1400; n++) { steps(1); await new Promise((r) => setTimeout(r, 16)); } window.spinning = !!R.held; return deg(); });
  await up(); const after = await p.evaluate(async () => { steps(); await new Promise((r) => setTimeout(r, 100)); steps(); return deg(); });
  check(held > 5 && Math.abs(after - held) < 4, `${name}: holding the button turns steadily and stops, with no 45° step after`, [held, after]);
  await tap(); check(Math.abs(await p.evaluate(() => deg()) - after - 45) < 0.01, `${name}: a tap turns 45°`);
}
const middle = (p) => p.evaluate(() => { const r = document.getElementById('rearrange-rotate').getBoundingClientRect(); return { x: r.x + r.width / 2, y: r.y + r.height / 2 }; });
async function held(browser) {
  const p = await open(browser, { width: 1280, height: 720 });
  await p.evaluate(() => { lift('sofa'); }); const m = await middle(p); await p.mouse.move(m.x, m.y);
  await button(p, 'mouse', () => p.mouse.down(), () => p.mouse.up(), () => p.mouse.click(m.x, m.y));
  const t = await open(browser, { width: 844, height: 390 }, '&touch', { hasTouch: true, isMobile: true, deviceScaleFactor: 2 });
  await t.evaluate(() => { lift('sofa'); }); const at = await middle(t), cdp = await t.context().newCDPSession(t);
  const send = (type, touchPoints) => cdp.send('Input.dispatchTouchEvent', { type, touchPoints });
  await button(t, 'touch', () => send('touchStart', [at]), () => send('touchEnd', []), () => t.touchscreen.tap(at.x, at.y));
  await scene(t, 'telefon');
}
(async () => {
  fs.mkdirSync(out, { recursive: true });
  const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH || undefined, args: ['--no-sandbox', ...(process.env.GPU ? ['--use-angle=gl', '--ignore-gpu-blocklist'] : ['--use-angle=swiftshader', '--enable-unsafe-swiftshader'])] });
  try { for (const [name, run] of Object.entries({ mouse, held })) if (!only || only === name) await run(browser); } finally { await browser.close(); }
  console.log(failed ? `FAILED ${failed}` : 'OK turn3494browser'); process.exit(failed ? 1 : 0);
})().catch((e) => { console.log(String(e.stack).slice(0, 700)); process.exit(1); });
