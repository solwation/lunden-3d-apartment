// #3474: riding into a wall. PLAYWRIGHT_MODULE=… node tools/ridecrash3474browser.cjs http://localhost:8137 OUT
// The real game, frame by frame: a bicycle and an e-scooter (plain, tuned) ridden at a façade, straight on, slowly and along it; the fall,
// the pictures of it, one life each, the way up, and the last life.
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const path = require('path'), fs = require('fs'), three = path.join(__dirname, '../node_modules/three/');
const [game = 'http://localhost:8137', out = '/tmp/ridecrash3474'] = process.argv.slice(2);
let failed = 0;
const check = (ok, msg, extra) => { console.log(`${ok ? 'PASS' : 'FAIL'} ${msg}${extra === undefined ? '' : ` — ${JSON.stringify(extra)}`}`); if (!ok) failed++; };
(async () => {
  fs.mkdirSync(out, { recursive: true });
  const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH || undefined, args: ['--no-sandbox', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
  const page = await (await browser.newContext({ viewport: { width: 960, height: 540 } })).newPage();
  page.on('pageerror', (e) => check(false, 'no page error', e.message.slice(0, 200)));
  if (fs.existsSync(three)) await page.route('https://cdn.jsdelivr.net/npm/three@*/**', (r) => r.fulfill({ path: three + new URL(r.request().url()).pathname.split(/three@[^/]+\//)[1] }));
  await page.goto(`${game}/?test=lazy&shot&freeze&touch&month=6&day=15&time=14&weather=clear&mess=0&at=8,-14,0,0,0`, { waitUntil: 'commit' });
  await page.waitForFunction(() => window.__app?.testMode && window.__app.crash && window.__app.world?.bicycles && window.__combat, null, { timeout: 90000 });
  const site = await page.evaluate(() => {
    const A = __app, P = A.player, V = P.pos.constructor, clear = (x, z, y) => P.bikeClear(new V(x, y, z), 0.31);
    A.touch.enabled = true; A.showOverlay(false); document.getElementById('hud').hidden = true; A.testMode.setFull?.(true); A.step(0);
    // a long straight wall with free ground before it, found by looking round the courtyard
    for (let x = -30; x < 45; x += 1.5) for (let z = -40; z < 45; z += 1.5) {
      const y = P.groundAt(x, z, 0.3); if (!(Math.abs(y) < 0.6)) continue;
      for (const yaw of [0, Math.PI / 2, Math.PI, -Math.PI / 2]) {
        const dx = Math.cos(yaw), dz = -Math.sin(yaw); let d = 0; while (d < 9 && clear(x + dx * d, z + dz * d, y)) d += 0.25;
        if (d < 6.5 || d >= 9) continue;
        let flat = true; // the same distance a few metres to each side, and level ground
        for (const s of [-5, -4, -3, -2, -1, 1, 2, 3, 4, 5]) { const sx = x + dz * s, sz = z - dx * s; if (!clear(sx + dx * (d - 0.5), sz + dz * (d - 0.5), y) || clear(sx + dx * (d + 0.25), sz + dz * (d + 0.25), y)) { flat = false; break; } }
        for (let t = 0; flat && t < d; t += 0.5) if (Math.abs(P.groundAt(x + dx * t, z + dz * t, y) - y) > 0.03) flat = false;
        if (flat) return { x, z, y, yaw, d };
      }
    }
    return null;
  });
  check(!!site, 'a wall to ride at', site);
  await page.addStyleTag({ content: '[role=dialog], #corner-qr, #overlay { display: none !important; }' });
  await page.evaluate((s) => {
    window.ride = (kind, speed, turn = 0, seconds = 3, keep = false) => { // sets the rider going at the wall and steps the game
      const A = __app, P = A.player, bike = kind === 'bike' ? A.world.bicycles.find((b) => !b.isScooter) : A.world.bicycles.find((b) => b.isScooter);
      if (kind !== 'bike') bike.tuned = kind === 'tuned';
      for (const b of A.world.bicycles) if (Math.hypot(b.position.x - s.x, b.position.z - s.z) < 20) b.place(new P.pos.constructor(s.x + 60, s.y, s.z), 0, 0); // (what earlier rides left there)
      P.crashFree = 0; P.riding = null; P.fall = null;
      const yaw = s.yaw + turn, back = speed < 3 || turn > 1 ? 2.5 : 1.7, wx = s.x + Math.cos(s.yaw) * (s.d - 0.6), wz = s.z - Math.sin(s.yaw) * (s.d - 0.6);
      P.pos.set(wx - Math.cos(yaw) * back, s.y, wz + Math.sin(yaw) * back); bike.ridden = true; bike.atSource = false;
      P.riding = { bike, speed, groundVy: 0, lastStanding: P.pos.clone(), yaw, pitch: 0 }; P.camera.rotation.set(0, yaw - Math.PI / 2, 0, 'YXZ');
      let hit = null; for (let i = 0; i < seconds * 30; i++) { A.step(1 / 30); if (A.crash.active) { hit = i; break; } }
      const r = { hit: hit !== null, riding: !!P.riding, speed: P.riding?.speed ?? 0 }; if (!keep && P.riding) { P.riding.bike.ridden = false; P.riding = null; } return r;
    };
  }, site);
  const none = await page.evaluate(() => ({ slow: ride('bike', 2.5), graze: ride('scooter', 5.5, 1.35, 0.7), lives: __combat.lives }));
  check(!none.slow.hit && none.slow.riding && !none.graze.hit && none.graze.riding && none.graze.speed < 5 && none.lives === 10, 'rolling in slowly or scraping along the wall is no crash', none);
  for (const [kind, speed, turn] of [['bike', 6, 0], ['scooter', 5.5, 0], ['tuned', 24, 0.7]]) {
    const start = await page.evaluate(([k, v, t]) => { const l = __combat.lives, r = ride(k, v, t); const P = __app.player, c = __app.crash; const feet = P.pos.clone(), body = [0.6, 1.2, 1.75].map((d) => P.bikeClear(new feet.constructor(feet.x + Math.cos(c.lie) * d, feet.y, feet.z - Math.sin(c.lie) * d))); return { ...r, l, feet: feet.toArray(), body, state: __ghosts.mine?.cr }; }, [kind, speed, turn]);
    check(start.hit && !start.riding && start.body.every(Boolean), `${kind}: thrown off, the body on free ground`, start);
    const shot = async (name) => { await page.evaluate(() => { for (let i = 0; i < 3; i++) __app.testMode.draw(); }); await page.screenshot({ path: `${out}/${kind}-${name}.png` }); };
    const times = await page.evaluate(() => { let n = 0; while (__app.crash.active && __app.crash.clock.age < 0.55) { __app.step(1 / 30); n++; } return n / 30; });
    if (kind !== 'tuned') await shot('faller');
    const lying = await page.evaluate(() => { while (__app.crash.active && __app.crash.clock.age < 1.8) __app.step(1 / 30); const g = __ghosts.selfGhost(); return { l: __combat.lives, up: __app.crash.clock.up, cam: Math.hypot(__app.camera.position.x - __app.player.pos.x, __app.camera.position.z - __app.player.pos.z), eye: __app.camera.position.y - __app.player.pos.y }; });
    await shot('ligger');
    check(lying.l === start.l - 1 && lying.cam > 1.5, `${kind}: one life, seen from outside`, { ...lying, slow: +times.toFixed(2) });
    await page.evaluate(() => { while (__app.crash.active && __app.crash.clock.up < 0.65) __app.step(1 / 30); });
    if (kind === 'bike') await shot('reser-sig');
    const end = await page.evaluate(() => { let n = 0; while (__app.crash.active && n < 400) { __app.step(1 / 30); n++; } const P = __app.player, a = P.pos.clone(); P.keys.add('KeyS'); for (let i = 0; i < 20; i++) __app.step(1 / 30); P.keys.clear(); return { active: __app.crash.active, walked: +a.distanceTo(P.pos).toFixed(2), eye: +(__app.camera.position.y - P.pos.y).toFixed(2), l: __combat.lives }; });
    check(!end.active && end.walked > 0.3 && end.eye > 1.4 && end.l === start.l - 1, `${kind}: up again and walking`, end);
  }
  const last = await page.evaluate(async () => { __combat.lives = 1; const r = ride('bike', 6); await new Promise((f) => setTimeout(f, 50)); let n = 0; while (__app.crash.active && n < 600) { __app.step(1 / 30); n++; } const out = { hit: r.hit, l: __combat.lives, text: document.getElementById('fall').textContent.slice(0, 40), dark: !document.getElementById('fall').hidden }; for (let i = 0; i < 400; i++) __app.step(1 / 30); return { ...out, over: document.getElementById('fall').hidden }; });
  check(last.hit && last.l === 10 && last.dark && /vägg/.test(last.text) && last.over, 'the last life: the ordinary blackout', last);
  await browser.close();
  console.log(failed ? `FAILED ${failed}` : 'OK ridecrash3474browser'); process.exit(failed ? 1 : 0);
})().catch((e) => { console.log(String(e.stack).slice(0, 700)); process.exit(1); });
