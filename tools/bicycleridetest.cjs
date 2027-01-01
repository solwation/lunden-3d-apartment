// #3538: the rider's controls on a parked bicycle in the real game: E and the mouse at a keyboard, the touch buttons and
// stick on a phone, the pause, and the reload. Taking out, wheels, hands and the other bikes are tools/bikemodeltest.cjs;
// ground, walls, doors and headroom are tools/bike1856component.cjs; what is in the hands is tools/bicyclehandtest.cjs.
//   node tools/bicycleridetest.cjs http://localhost:8137
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const base = process.argv[2] || 'http://localhost:8137';
const URL = `${base}/?shot&freeze&time=13&month=6&day=10&weather=clear&quality=0&mess=0&cloud=off`;
(async () => {
  const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH || undefined, args: ['--no-sandbox', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
  let failures = 0; const check = (ok, what, data) => { console.log(`${ok ? 'PASS' : 'FAIL'} ${what}${ok || data === undefined ? '' : ` ${JSON.stringify(data)}`}`); if (!ok) failures++; };
  const errors = [];
  async function open(options) {
    const context = await browser.newContext(options), page = await context.newPage();
    page.on('pageerror', (e) => errors.push(e.message));
    await page.addInitScript(() => sessionStorage.setItem('lunden.nameSkipped', '1'));
    await page.goto(URL);
    await ready(page);
    return page;
  }
  async function ready(page) {
    await page.waitForFunction(() => window.__app?.player && __app.world?.bicycles?.length && __app.renderer.info.render.frame > 2, null, { timeout: 300000 });
    await page.addStyleTag({ content: '#splash,#overlay,#loading,#rotate{display:none!important}' });
  }
  // Stand beside the courtyard bicycle, look at it, and let the game's own focus ray find it.
  const face = (page) => page.evaluate(() => {
    const a = __app, p = a.player, bike = a.world.bicycles.find((b) => b.id.startsWith('courtyard')), home = bike.position;
    for (const d of [1.6, 1.3, 1.9]) for (const side of [-1, 1]) {
      p.spawn(home.x + side * d, home.z, side * Math.PI / 2); p.pos.y = p.groundAt(p.pos.x, p.pos.z, home.y); p.eyeY = p.pos.y + 1.6;
      a.camera.position.set(p.pos.x, p.eyeY, p.pos.z); a.camera.lookAt(bike.pick.position); a.step(0);
      if (p.bikeClear(p.pos) && a.focus().focused === bike.target) { window.bike = bike; return true; }
    }
    return false;
  });
  const riding = (page) => page.evaluate(() => !!__app.player.riding);
  // Turn the rider to a way out that is open for three metres, as steering would.
  const aim = (page) => page.evaluate(() => {
    const p = __app.player, r = p.riding;
    for (let i = 0; i < 16; i++) {
      const yaw = i * Math.PI / 8, to = p.pos.clone(); to.x += Math.cos(yaw) * 3; to.z -= Math.sin(yaw) * 3;
      if (p.bikeHull(p.pos, yaw) && p.bikePath(p.pos, to, yaw)) { r.yaw = yaw; __app.camera.rotation.y = yaw - Math.PI / 2; p.bikePose(); return true; }
    }
    return false;
  });
  const drive = (page) => page.evaluate(() => {
    const p = __app.player, from = p.pos.clone(), speeds = [];
    for (let i = 0; i < 5; i++) { for (let k = 0; k < 6; k++) __app.step(1 / 60); speeds.push(p.riding?.speed ?? 0); }
    return { moved: p.pos.distanceTo(from), speeds };
  });

  // Keyboard and mouse.
  const page = await open({ viewport: { width: 640, height: 400 } });
  await page.evaluate(() => { // the pointer lock, which a headless browser does not give
    const canvas = __app.renderer.domElement;
    Object.defineProperty(document, 'pointerLockElement', { configurable: true, get: () => (window.unlocked ? null : canvas) });
    __app.activeMode = 'mouse'; document.dispatchEvent(new Event('pointerlockchange'));
  });
  check(await face(page), "the courtyard bicycle is the game's focus when looked at");
  await page.keyboard.down('e');
  await page.keyboard.down('e'); // (auto-repeat)
  check(await riding(page), 'E mounts, and the held key does not step off again');
  await page.keyboard.up('e');
  check(await page.evaluate(() => { __app.step(0); return document.getElementById('action').textContent === 'Kliv av cykeln' || document.getElementById('stand-btn').textContent === 'Kliv av'; }), 'the HUD offers to step off');
  check(await aim(page), 'there is an open way out of the rack');
  await page.keyboard.down('w');
  const ride = await drive(page);
  await page.keyboard.up('w');
  check(ride.moved > 0.2 && ride.speeds.every((v, i) => !i || v > ride.speeds[i - 1]), 'W pedals and the bicycle gathers speed', ride);
  check(await page.evaluate(() => {
    window.unlocked = true; document.dispatchEvent(new Event('pointerlockchange'));
    const p = __app.player, before = p.pos.clone(); p.keys.add('KeyW'); for (let i = 0; i < 30; i++) __app.step(1 / 60); p.keys.clear();
    window.unlocked = false; document.dispatchEvent(new Event('pointerlockchange'));
    return p.pos.distanceTo(before) < 1e-6;
  }), 'paused (pointer released) the rider stands still');
  const saved = await page.evaluate(() => {
    window.dispatchEvent(new Event('pagehide'));
    const record = JSON.parse(sessionStorage.getItem('lunden.session')), place = __app.player.bicycleSavePlace();
    return { record: record && { x: record.x, z: record.z, feetY: record.feetY, world: !!record.world }, place: place?.toArray() };
  });
  check(saved.record?.world && saved.place && Math.hypot(saved.record.x - saved.place[0], saved.record.z - saved.place[2]) < 0.05 && Math.abs(saved.record.feetY - saved.place[1]) < 0.05, 'leaving the page while riding saves the standing place and the world', saved);
  await page.reload(); await ready(page);
  const back = await page.evaluate(() => { const p = __app.player, bike = __app.world.bicycles.find((b) => b.id.startsWith('courtyard')); return { riding: !!p.riding, source: bike.atSource, at: p.pos.toArray() }; });
  check(!back.riding && back.source && Math.hypot(back.at[0] - saved.place[0], back.at[2] - saved.place[2]) < 0.05, 'after the reload the player stands there and the bicycle is parked again', back);
  await page.evaluate(() => {
    const canvas = __app.renderer.domElement;
    Object.defineProperty(document, 'pointerLockElement', { configurable: true, get: () => canvas });
    __app.activeMode = 'mouse'; document.dispatchEvent(new Event('pointerlockchange'));
  });
  await face(page);
  await page.evaluate(() => __app.click(0));
  check(await riding(page), 'the left mouse button mounts');
  await page.keyboard.press('e');
  check(await page.evaluate(() => { const p = __app.player; return !p.riding && p.isFree(p.pos.x, p.pos.z) && p.roomToStand(); }), 'E steps off to a free place');
  await page.context().close();

  // Phone: the action button, the stick and the step-off button.
  const phone = await open({ viewport: { width: 844, height: 390 }, hasTouch: true, isMobile: true });
  await phone.evaluate(() => { __app.touch.enabled = true; __app.activeMode = 'touch'; document.body.classList.add('touch'); document.getElementById('hud').hidden = false; });
  check(await face(phone), 'touch: the bicycle is the focus');
  await phone.evaluate(() => __app.step(0));
  await phone.locator('#action').tap();
  check(await riding(phone), 'the action button mounts');
  await aim(phone);
  const travel = await phone.evaluate(() => parseFloat(getComputedStyle(document.documentElement).getPropertyValue('--stick-travel')));
  const cdp = await phone.context().newCDPSession(phone);
  await cdp.send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: [{ x: 150, y: 300 }] });
  await cdp.send('Input.dispatchTouchEvent', { type: 'touchMove', touchPoints: [{ x: 150, y: 300 - 1.2 * travel }] });
  const stick = await drive(phone);
  await cdp.send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] });
  check(stick.moved > 0.2, 'the stick pedals', stick);
  await phone.evaluate(() => { __app.player.riding.speed = 0; __app.step(0); });
  await phone.locator('#action').tap();
  check(!await riding(phone), 'the action button steps off');
  check(errors.length === 0, 'no page errors', errors.slice(0, 3));
  await browser.close(); process.exitCode = failures ? 1 : 0;
})().catch((e) => { console.error(e); process.exit(1); });
