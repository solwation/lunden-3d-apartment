// #3484: Konfigurera. PLAYWRIGHT_MODULE=… [CLOUD=http://localhost:8145] node tools/configure3484browser.cjs http://localhost:8137 OUT [sofa|desk|shared|all|phone]
// sofa: the view, cancel, save, seats and collision on both sides, reload, no room, move with the shape, Förrådet.
// desk: Olof's desk, straight and in a corner. shared: a second visitor and a conflict through a real Worker (CLOUD, a local
// `cloudflare/dev.mjs`). all: every piece that can be configured. phone: in landscape.
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const path = require('path'), fs = require('fs'), three = path.join(__dirname, '../node_modules/three/');
const [game = 'http://localhost:8137', out = '/tmp/configure3484', only] = process.argv.slice(2), { CLOUD } = process.env;
let failed = 0;
const check = (ok, msg, extra) => { console.log(`${ok ? 'PASS' : 'FAIL'} ${msg}${extra === undefined ? '' : ` — ${JSON.stringify(extra)}`}`); if (!ok) failed++; };
async function open(browser, size, query = '', extra = {}, cloud = '') {
  const ctx = await browser.newContext({ viewport: size, ...extra }), page = await ctx.newPage();
  page.on('pageerror', (e) => check(false, 'no page error', e.message.slice(0, 200)));
  if (fs.existsSync(three)) await ctx.route('https://cdn.jsdelivr.net/npm/three@*/**', (r) => r.fulfill({ path: three + new URL(r.request().url()).pathname.split(/three@[^/]+\//)[1] }));
  page.start = async () => {
    await page.goto(`${game}/?test=lazy&freeze&month=6&day=15&time=12&mess=0&weather=clear&at=4.1,8.7,180,-18,0&cloud=${encodeURIComponent(cloud)}${query}`, { waitUntil: 'commit' });
    await page.waitForFunction(() => window.__app?.rearrange?.pieces && window.__app.configureView, null, { timeout: 90000 });
    await page.addStyleTag({ content: '[role=dialog]:not(#configure-view), #corner-qr { display: none !important; }' });
    await page.evaluate((shared) => {
      const a = __app, R = window.R = a.rearrange; a.renderer.setAnimationLoop(null); a.touch.enabled = true; a.showOverlay(false);
      if (!shared) R.url = null; R.unlocked = true; clearInterval(R.timer);
      window.piece = (t) => R.pieces.find((p) => p.item.type === t); window.S = piece('sofa'); window.V = a.configureView;
      window.steps = (n = 3) => { for (let i = 0; i < n; i++) a.step(1 / 30); };
      window.look = (p = S) => ({ shape: p.object.userData.variant?.choice, cloth: (p.object.userData.materialSurfaces ?? []).map((s) => s.choice).join(), foot: JSON.stringify(p.object.userData.footprint), spots: p.object.userData.interact?.spots?.map((s) => +s.pos.x.toFixed(2)).join(), segs: a.world.levels[0].segments.length, meshes: p.object.children.filter((c) => c.visible).length });
      window.press = (field, value) => { document.querySelector(`#configure-view [data-field=${field}] [data-value="${value}"]`).click(); V.draw(); };
      window.dye = (id) => { document.querySelector(`#configure-view [data-material="${id}"]`).click(); V.draw(); };
      window.typed = (field, cm) => { const i = document.querySelector(`#configure-view [data-field=${field}] input[type=number]`); i.value = cm; i.dispatchEvent(new Event('change')); V.draw(); };
      window.show = (p = S) => { if (!R.enabled) R.enable(true); a.showConfigure(true, p); V.draw(); return V.open; };
      window.click = (name) => document.querySelector(`.configure-${name}`).click();
      // share of the view's picture that is not backdrop
      window.filled = () => { const c = V.canvas, d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data; let n = 0; for (let i = 0; i < d.length; i += 4) if (Math.abs(d[i] - d[0]) + Math.abs(d[i + 1] - d[1]) + Math.abs(d[i + 2] - d[2]) > 12) n++; return n / (c.width * c.height); };
      steps();
    }, !!cloud);
  };
  await page.start(); return page;
}
const saved = (p) => p.waitForFunction(() => !V.open && !R.saving, null, { timeout: 15000 });
const scene = async (p, file) => { await p.evaluate(() => { __app.testMode.setFull?.(true); steps(); __app.testMode.draw(); }); await p.screenshot({ path: `${out}/${file}.png` }); };

async function sofa(browser) {
  const p = await open(browser, { width: 1280, height: 720 });
  const before = await p.evaluate(() => { R.enable(true); steps(); return look(); });
  const aimed = await p.evaluate(() => ({ at: R.target?.piece?.id === S.id, hud: document.getElementById('rearrange-configure').innerText }));
  check(aimed.at && aimed.hud.includes('Konfigurera soffan'), 'aimed at the sofa, the button names it', aimed);
  await p.keyboard.press('k'); await p.evaluate(() => V.draw());
  check(await p.evaluate(() => V.open && filled() > 0.1), 'K opens the view with the sofa in it', await p.evaluate(() => +filled().toFixed(2)));
  const pic = () => p.evaluate(() => V.canvas.toDataURL().length + V.canvas.toDataURL().slice(-3000)); const still = await pic();
  await p.locator('#configure-view canvas').focus(); await p.keyboard.press('ArrowLeft'); await p.evaluate(() => V.draw()); check(await pic() !== still, 'the arrow keys turn it');
  const tried = await p.evaluate(() => { press('chaise', 'left'); press('legs', 'black'); dye('upholstery-bluegrey'); return { ...look(), choices: R.config.choices }; });
  check(tried.shape === 'chaise=left;legs=black' && tried.cloth.startsWith('upholstery-bluegrey') && tried.foot !== before.foot, 'the chaise changes side on the sofa itself', tried.choices);
  await p.screenshot({ path: `${out}/vyn-dator.png` });
  await p.keyboard.press('Escape');
  const undone = await p.evaluate(() => ({ open: V.open, on: R.enabled, state: R.state.materials ?? {}, look: look() }));
  check(!undone.open && undone.on && JSON.stringify(undone.look) === JSON.stringify(before) && !undone.state[Object.keys(undone.state)[0]], 'Escape leaves the sofa as it was', undone.look);
  await scene(p, 'fore');
  await p.evaluate(() => { show(); press('chaise', 'left'); press('legs', 'black'); dye('upholstery-bluegrey'); click('done'); }); await saved(p);
  const now = await p.evaluate(() => ({ ...look(), rev: R.state.revision, saved: R.state.materials[S.id], msg: R.message }));
  check(now.shape === 'chaise=left;legs=black' && now.rev === 1 && now.saved.variant.choice === now.shape && now.saved.textile.choice === 'upholstery-bluegrey', 'Klar saves shape and fabric in one write', now.msg);
  await scene(p, 'efter');
  const mirror = (f) => JSON.parse(f).map((r) => [-r.x1, -r.x0, r.z0, r.z1].map((v) => +v.toFixed(3)).join()).sort().join('|'), flat = (f) => JSON.parse(f).map((r) => [r.x0, r.x1, r.z0, r.z1].map((v) => +v.toFixed(3)).join()).sort().join('|');
  check(mirror(before.foot) === flat(now.foot) && now.segs === before.segs, 'what you walk into is the mirror of before');
  // Sit and lie on every seat, on both sides, and get up on free floor.
  const seats = () => p.evaluate(() => {
    const a = __app, W = a.world, bad = [], spots = S.object.userData.interact.spots, target = W.furnitureTargets.find((t) => t.spots === spots) ?? S.object.userData.interact; let lie = 0;
    R.enable(false);
    for (const s of spots) {
      a.rest.begin(target, s, a.player.pos.clone()); for (let i = 0; i < 60; i++) a.rest.update(1 / 30);
      const eye = a.camera.position, below = new eye.constructor(0, -1, 0); if (s.legsUp) lie++;
      a.scene.updateMatrixWorld(true); const ray = new a.raycasterClass(eye, below, 0, 1.2), hit = ray.intersectObject(S.object, true).find((h) => h.object.visible && h.object.userData.surface === undefined);
      if (!hit || eye.y - hit.point.y < 0.4 || eye.y - hit.point.y > 0.9) bad.push([s.pos.x, hit && eye.y - hit.point.y]);
      a.standUp(); if (!a.player.isFree(a.player.pos.x, a.player.pos.z)) bad.push(['up', s.pos.x]);
    }
    return { n: spots.length, lie, bad };
  });
  await p.evaluate(() => { __app.raycasterClass = __app.focus().raycaster.constructor; });
  const left = await seats(); check(left.n === 4 && left.lie === 1 && !left.bad.length, 'every seat has the sofa under it and floor to rise to, chaise to the left', left);
  await p.start(); await p.evaluate(() => { __app.raycasterClass = __app.focus().raycaster.constructor; });
  check((await p.evaluate(() => look())).shape === now.shape, 'the same after a reload');
  await p.evaluate(() => { show(); click('reset'); click('done'); }); await saved(p);
  const again = await p.evaluate(() => look()); check(again.foot === before.foot && again.cloth === before.cloth && again.meshes === before.meshes, 'Återställ original gives back the first sofa', again.shape);
  const right = await seats(); check(right.n === 4 && right.lie === 1 && !right.bad.length, 'and its seats, chaise to the right', right);
  // Too wide for its place: said, not saved there, but can be moved with the new shape.
  const wide = await p.evaluate(() => { steps(); show(); typed('width', 340); const r = { shape: look().shape, said: V.status.textContent, done: V.doneButton.disabled, move: !V.moveButton.hidden }; click('done'); return { ...r, open: V.open }; });
  check(wide.shape === 'width=3.4' && wide.done && wide.move && wide.open, 'too wide for the wall: said, and Klar is off', wide.said);
  const narrow = await p.evaluate(() => { typed('width', 200); press('seats', 4); return { said: V.status.textContent, off: V.doneButton.disabled }; }); check(narrow.off, 'four seats in a narrow sofa: said', narrow.said);
  const held = await p.evaluate(() => { press('seats', 'auto'); typed('width', 340); click('move'); const h = R.selected?.piece === S && !V.open, foot = look().shape; R.cancel(); return { h, foot, back: look().shape, rev: R.state.revision }; });
  check(held.h && held.foot === 'width=3.4' && held.back === 'original', 'Flytta puts it in the hand with its new width; cancelled, all is as before', held);
  const placed = await p.evaluate(async () => { show(); typed('width', 340); click('move'); const rev = R.state.revision, pose = R.selected.original.clone(); pose.elements[12] -= 0.5; pose.elements[14] -= 2; R.candidate = pose; R.valid = true; const ok = await R.confirm(); return { ok, msg: R.message, writes: R.state.revision - rev, shape: look().shape, z: +(R.state.pieces[S.id]?.pos[2] ?? 0).toFixed(2) }; });
  check(placed.ok && placed.writes === 1 && placed.shape === 'width=3.4', 'put down, place and shape are saved together', placed);
  const away = await p.evaluate(async () => { const ok = await R.store(S), can = R.configurable(S); R.take(S); const pose = S.home.clone(); R.candidate = pose; R.valid = true; const back = await R.confirm(); return { ok, can, back, shape: look().shape }; });
  check(away.ok && !away.can && away.back && away.shape === 'width=3.4', 'the shape survives Förrådet', away);
}
async function shared(browser) {
  if (!CLOUD) { check(false, 'CLOUD is set'); return; }
  const a = await open(browser, { width: 480, height: 300 }, '', {}, CLOUD), b = await open(browser, { width: 480, height: 300 }, '', {}, CLOUD), ready = (p) => p.evaluate(async () => { await R.ready; await R.sync(); return look().shape; });
  await ready(a); await ready(b);
  await a.evaluate(() => { show(); click('reset'); press('chaise', 'left'); dye('upholstery-olive'); click('done'); }); await saved(a);
  const said = await a.evaluate(() => R.message); check(/delas med alla/.test(said), 'the Worker takes the shape', said);
  const there = await b.evaluate(async () => { await R.sync(); return look(); }); check(there.shape === 'chaise=left' && there.cloth.startsWith('upholstery-olive'), 'the other visitor sees it', there.shape);
  await b.evaluate(() => { show(); press('legs', 'black'); });
  await a.evaluate(() => { show(); press('chaise', 'none'); click('done'); }); await saved(a);
  await b.evaluate(() => { click('done'); }); await saved(b);
  const late = await b.evaluate(() => ({ shape: look().shape, msg: R.message })); check(late.shape === 'chaise=none', 'the later of two saves at once is refused and shows the first', late);
  await b.evaluate(() => { show(); dye('upholstery-sand'); }); await a.evaluate(() => { show(); press('legs', 'walnut'); click('done'); }); await saved(a); await b.evaluate(() => { click('done'); }); await saved(b);
  const both = await b.evaluate(async () => { await R.sync(); return look(); }); check(both.shape === 'chaise=none;legs=walnut' && both.cloth.startsWith('upholstery-sand'), 'shape and fabric changed by two at once are both kept', [both.shape, both.cloth.split(',')[0]]);
}
// #1569, #1596: Olof's desk is straight or a triangle for a corner.
async function desk(browser) {
  const p = await open(browser, { width: 1280, height: 720 }, '&at=1.1,9.4,-90,-18,1');
  const before = await p.evaluate(() => { window.D = piece('tillydesk'); show(D); return look(D); });
  check(before.shape === 'original' && JSON.parse(before.foot).length === 2, 'the desk starts straight', before.shape);
  const tried = await p.evaluate(() => { press('form', 'corner'); return { shape: look(D).shape, rects: JSON.parse(look(D).foot).length, said: V.status.textContent, off: V.doneButton.disabled }; });
  check(tried.shape === 'corner' && tried.rects === 4 && !tried.off, 'Hörn is tried on the desk itself', tried); await p.screenshot({ path: `${out}/vyn-skrivbord.png` });
  await p.evaluate(() => click('done')); await saved(p);
  check(await p.evaluate(() => R.state.materials[D.id].variant.choice === 'corner'), 'and saved');
  await p.start(); const again = await p.evaluate(() => { window.D = piece('tillydesk'); return look(D).shape; }); check(again === 'corner', 'the same after a reload');
  // The computer's screen is on the monitor of the shape that is shown, and the wash stays by the two straight sides (#1603).
  const on = await p.evaluate(async () => {
    const C = (await import('/src/config.js')).TILLY_DESK, X = C.corner, [, a, b] = X.topShape, w = X.led.glow[0] / 2, z = X.led.washZ, app = D.object.userData.interact.mesh.position, M = X.monitors[0].at;
    return { off: Math.hypot(app.x - M[0], app.y - M[1]), out: ((w - a[0]) * (b[1] - a[1]) - (z - a[1]) * (b[0] - a[0])) / Math.hypot(b[0] - a[0], b[1] - a[1]) };
  });
  check(on.off < 1e-6 && on.out <= 0.03, 'its screen and light follow the shape', on);
  await p.evaluate(() => { show(D); click('reset'); click('done'); }); await saved(p);
  const back = await p.evaluate(() => look(D)); check(back.shape === 'original' && back.foot === before.foot, 'Återställ original gives the straight desk', back.shape);
}
async function all(browser) {
  const p = await open(browser, { width: 900, height: 600 }), ids = await p.evaluate(() => { R.enable(true); return R.pieces.filter((q) => R.configurable(q)).map((q) => q.id); });
  const bad = [], types = new Set();
  for (const id of ids) {
    const r = await p.evaluate((id) => {
      const q = R.pieces.find((x) => x.id === id), before = JSON.stringify(look(q)), o = { type: q.item.type };
      if (!show(q)) { o.why = `did not open: ${R.message}`; return o; }
      o.filled = +filled().toFixed(3); if (o.filled < 0.02) o.why = 'empty picture';
      const parts = q.object.userData.materialSurfaces ?? []; o.parts = parts.length;
      for (const s of parts) { V.surface = s.id; V.syncMaterials(); const list = [...document.querySelectorAll('#configure-view [data-material]')]; list.at(-1).click(); V.draw(); if (!list.length || q.object.userData.materialSurfaces.find((x) => x.id === s.id).choice !== list.at(-1).dataset.material) o.why = `no change on ${s.id}`; }
      for (const f of V.form?.fields ?? []) if (f.choices) for (const c of f.choices) { const e = document.querySelector(`#configure-view [data-field=${f.key}]`); if (!e.hidden) press(f.key, c.value); }
      __app.showConfigure(false); if (JSON.stringify(look(q)) !== before) o.why = 'not put back'; return o;
    }, id);
    types.add(r.type); if (r.why) bad.push([id, r]);
  }
  check(ids.length > 20 && !bad.length, `every configurable piece opens, changes and is put back (${ids.length}: ${[...types].join(', ')})`, bad);
  const bunk = await p.evaluate(async () => { const q = piece('bunk'); show(q); press('form', 'loft'); press('computer', 'laptop'); const list = [...document.querySelectorAll('#configure-view .configure-row:not([hidden])')].length; return { shape: q.object.userData.variant.choice, said: V.status.textContent, off: V.doneButton.disabled, list }; });
  check(bunk.shape === 'loft-laptop-0', 'the bunk becomes a loft bed with a computer', bunk); await p.screenshot({ path: `${out}/vyn-loftsang.png` });
  await p.evaluate(() => { __app.showConfigure(false); show(piece('rug')); }); await p.screenshot({ path: `${out}/vyn-matta.png` });
  const menu = await p.evaluate(() => { __app.showConfigure(false); steps(); __app.showTerminal(true); const b = document.getElementById('terminal-configure'), text = b.hidden ? '' : b.innerText; b.click(); return { text, open: V.open }; });
  check(menu.open && /Konfigurera/.test(menu.text), 'the menu leads to the same view', menu);
}
async function phone(browser) {
  const p = await open(browser, { width: 844, height: 390 }, '&touch', { hasTouch: true, isMobile: true, deviceScaleFactor: 2 });
  await p.evaluate(() => { R.enable(true); steps(); }); const button = await p.evaluate(() => { const r = document.getElementById('rearrange-configure').getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom].map(Math.round); });
  check(button[0] >= 0 && button[2] <= 844 && button[3] <= 390 && button[2] > button[0] && button[3] - button[1] >= 40, 'the way in is on the screen', button);
  await p.locator('#rearrange-configure').tap(); await p.evaluate(() => V.draw());
  await p.locator('[data-field=chaise] [data-value=left]').tap(); await p.evaluate(() => V.draw());
  check(await p.evaluate(() => look().shape === 'chaise=left' && filled() > 0.1), 'a tap changes side'); await p.screenshot({ path: `${out}/vyn-telefon.png` });
  const fit = await p.evaluate(() => { const box = document.querySelector('.configure-fields'), all = [...document.querySelectorAll('#configure-view :is(button, input, select)')].filter((b) => b.offsetWidth).map((b) => { b.scrollIntoView({ block: 'nearest' }); const r = b.getBoundingClientRect(); return [b.textContent || b.type, r.left >= 0 && r.right <= innerWidth && r.top >= 0 && r.bottom <= innerHeight, Math.round(Math.min(r.width, r.height))]; }); return { bad: all.filter(([, ok, size]) => !ok || size < 36), sideways: box.scrollWidth > box.clientWidth, n: all.length }; });
  check(!fit.bad.length && !fit.sideways && fit.n > 20, 'every control can be reached and pressed', fit);
}
(async () => {
  fs.mkdirSync(out, { recursive: true });
  const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH || undefined, args: ['--no-sandbox', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
  try { for (const [name, run] of Object.entries({ sofa, desk, shared, all, phone })) if (only ? only === name : name !== 'shared' || CLOUD) await run(browser); } finally { await browser.close(); }
  console.log(failed ? `FAILED ${failed}` : 'OK configure3484browser'); process.exit(failed ? 1 : 0);
})().catch((e) => { console.log(String(e.stack).slice(0, 700)); process.exit(1); });
