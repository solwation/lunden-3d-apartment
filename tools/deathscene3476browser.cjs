// #3476: dying. PLAYWRIGHT_MODULE=… node tools/deathscene3476browser.cjs http://localhost:8137 OUT
// The real game, frame by frame: shot dead outdoors, indoors and in the air, a fall from high up; the turn round the body, the black, the start.
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const path = require('path'), fs = require('fs'), three = path.join(__dirname, '../node_modules/three/');
const [game = 'http://localhost:8137', out = '/tmp/deathscene3476'] = process.argv.slice(2);
let failed = 0;
const check = (ok, msg, extra) => { console.log(`${ok ? 'PASS' : 'FAIL'} ${msg}${extra === undefined ? '' : ` — ${JSON.stringify(extra)}`}`); if (!ok) failed++; };
(async () => {
  fs.mkdirSync(out, { recursive: true });
  const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH || undefined, args: ['--no-sandbox', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
  const page = await (await browser.newContext({ viewport: { width: 960, height: 540 } })).newPage();
  page.on('pageerror', (e) => check(false, 'no page error', e.message.slice(0, 200)));
  if (fs.existsSync(three)) await page.route('https://cdn.jsdelivr.net/npm/three@*/**', (r) => r.fulfill({ path: three + new URL(r.request().url()).pathname.split(/three@[^/]+\//)[1] }));
  await page.goto(`${game}/?test=lazy&shot&freeze&touch&month=6&day=15&time=14&weather=clear&mess=0&jetpack&at=8,-14,0,0,0`, { waitUntil: 'commit' });
  await page.waitForFunction(() => window.__app?.testMode && window.__app.death && window.__combat, null, { timeout: 90000 });
  await page.evaluate(() => { const A = __app; A.touch.enabled = true; A.showOverlay(false); document.getElementById('hud').hidden = true; A.testMode.setFull?.(true); A.step(0); __ghosts.selfGhost(); });
  await page.addStyleTag({ content: '[role=dialog], #corner-qr, #overlay { display: none !important; }' });
  const shot = async (name) => { await page.evaluate(() => { for (let i = 0; i < 3; i++) __app.testMode.draw(); }); await page.screenshot({ path: `${out}/${name}.png` }); };
  await shot('fore'); await page.waitForTimeout(2500); // (the figure loads)
  const die = (kind, at) => page.evaluate(([kind, at]) => {
    const A = __app, P = A.player; P.spawn(at[0], at[1], at[3] ?? 0); if (at[2] !== null) P.pos.y = at[2]; P.eyeY = P.pos.y + 1.65; A.step(1 / 30);
    if (kind === 'air') { P.pos.y += 7; P.flying = true; }
    window.before = P.pos.clone();
    if (kind === 'fall') A.fall.hurt(9, true); else __combat.hurt({ w: 'nerf', l: 0, dead: true }, { root: { position: P.pos.clone().add(new P.pos.constructor(0, 0, -6)) } });
    return { lead: A.fall.lead, active: A.fall.active, weapon: A.click(0) };
  }, [kind, at]);
  const to = (t) => page.evaluate((t) => { const A = __app; let worst = 1e9, n = 0; while (A.death.scene && A.death.scene.t < t && n++ < 900) { A.player.keys.add('KeyW'); A.step(1 / 30); worst = Math.min(worst, Math.hypot(A.camera.position.x - A.death.scene?.cx, A.camera.position.z - A.death.scene?.cz) || 1e9); }
    const c = A.camera.position; return { moved: Math.hypot(A.player.pos.x - before.x, A.player.pos.z - before.z), y: A.player.pos.y, cam: c.toArray().map((v) => +v.toFixed(2)), near: +worst.toFixed(2), wall: !A.player.bikeClear(c.clone().setY(A.player.pos.y), 0.05), cr: __ghosts.state().cr, h: __ghosts.mine?.h }; }, t);
  const end = () => page.evaluate(() => { const A = __app; let n = 0; while ((A.fall.t >= 0) && n++ < 900) A.step(1 / 30); const p = A.player.pos.clone(); A.player.keys.clear(); A.player.keys.add('KeyW'); for (let i = 0; i < 20; i++) A.step(1 / 30); A.player.keys.clear();
    return { s: n / 30, far: Math.hypot(p.x - before.x, p.z - before.z), walks: Math.hypot(A.player.pos.x - p.x, A.player.pos.z - p.z), clear: document.getElementById('fall').hidden, knock: !!__ghosts.selfGhost().knock, scene: !!A.death.scene, worn: A.jetpack.worn }; });
  for (const [name, kind, at] of [['ute', 'hit', [8, -14, null, 0]], ['inne', 'hit', JSON.parse(process.env.INNE || '[3.2,3.5,null,0]')], ['luft', 'air', [8, -14, null, 0]], ['fall', 'fall', [8, -14, null, 1]]]) {
    const start = await die(kind, at); check(start.active && start.lead > 5 && start.weapon === 'none', `${name}: the scene begins, nothing to use`, start);
    const pics = name === 'fall' ? [] : [0.12, 1.4, 2.9, 4.2, 5.4]; let bad = null;
    for (const t of [...pics, 6]) { const s = await to(t); if (s.moved > 0.01 || s.wall && name !== 'inne' || t > 1 && (s.cr === null || s.h)) bad ??= { t, ...s }; if (pics.includes(t)) await shot(`${name}-${pics.indexOf(t) + 1}`); }
    check(!bad, `${name}: still on the spot, camera on free ground, unarmed`, bad ?? undefined);
    const last = await end(); check(last.clear && !last.knock && !last.scene && last.walks > 0.3 && last.far > 1 && last.worn === (kind !== 'fall'), `${name}: awake at the start and walking`, last);
  }
  // what another player sees: the lives back at the maximum and `cr`, then the state from the start
  await page.goto(`${game}/tools/ghostknock.html`); await page.waitForFunction(() => window.__ready, null, { timeout: 60000 });
  const other = await page.evaluate(() => {
    const { A, B, run, T } = __ghosts, push = (o) => B.push({ p: [0, 0, 0], r: Math.PI / 2, h: '', l: 3, look: [0, 0], ...o }, T()), up = () => { const q = B.avatar.object.quaternion; return 1 - 2 * (q.x * q.x + q.z * q.z); };
    A.push({ p: [-3, 0, 0], r: -Math.PI / 2, h: '', l: 3, look: [0, 0] }, T()); push({ l: 1 }); run(1.2); push({ l: 3 }); run(0.2); push({ l: 3, cr: 0 }); run(1.5); const lies = up();
    for (let i = 0; i < 25; i++) { push({ l: 3, cr: 0 }); run(0.2); } const still = up(), dead = !!B.knock?.dead;
    push({ p: [20, 0, 5], l: 3 }); run(0.6); return { lies: +lies.toFixed(2), still: +still.toFixed(2), dead, after: !!B.knock, up: +up().toFixed(2), x: Math.round(B.root.position.x), at: B.avatar.object.position.length() };
  });
  check(other.lies < 0.2 && other.still < 0.2 && other.dead && !other.after && other.up > 0.98 && other.x === 20 && other.at < 0.01, 'another player: lies there until it is gone, and stands at the start', other);
  await browser.close(); console.log(failed ? `${failed} failed` : 'all passed'); process.exit(failed ? 1 : 0);
})().catch((e) => { console.error(e.message); process.exit(2); });
