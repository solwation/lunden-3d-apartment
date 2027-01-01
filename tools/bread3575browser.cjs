// #3575: the whole bread bag carried along. PLAYWRIGHT_MODULE=… node tools/bread3575browser.cjs http://localhost:8137 OUT
const fs = require('node:fs'), path = require('node:path'), kit = require('./testkit.cjs');
const [base = 'http://localhost:8137', out = '/tmp/bread3575'] = process.argv.slice(2), three = path.join(__dirname, '../node_modules/three/');
let failed = 0; const check = (ok, name, data) => { failed += !ok; console.log(`${ok ? 'PASS' : 'FAIL'} ${name}${data === undefined ? '' : ` — ${JSON.stringify(data)}`}`); };
(async () => {
  fs.mkdirSync(out, { recursive: true });
  const browser = await kit.launch();
  try {
    const ctx = await browser.newContext({ viewport: { width: 1000, height: 640 }, hasTouch: true }), p = await ctx.newPage(), errors = [];
    if (fs.existsSync(three)) await ctx.route('https://cdn.jsdelivr.net/npm/three@*/**', (r) => r.fulfill({ path: three + new URL(r.request().url()).pathname.split(/three@[^/]+\//)[1] }));
    p.on('pageerror', (e) => errors.push(e.message));
    const open = async () => {
      await p.goto(`${base}/?shot&cloud=&month=6&day=15&time=13&freeze&weather=clear&test=lazy`, { waitUntil: 'commit' });
      await p.waitForFunction(() => window.__app?.ducks && __app.life && __app.testMode, null, { timeout: 180000 }); await kit.skipNameDialog(p);
      await p.evaluate(() => __app.showOverlay(true)); await p.locator(await p.locator('#start-go').isVisible() ? '#start-go' : '#start-touch').click();
      await p.evaluate(() => { __app.touch.enabled = false; document.body.classList.remove('touch'); __app.activeMode = 'mouse'; document.getElementById('game-canvas').requestPointerLock(); });
      await p.waitForFunction(() => !!document.pointerLockElement, null, { timeout: 10000 });
      await p.evaluate(() => { const A = __app; A.renderer.setAnimationLoop(null); window.I = A.life.items; window.frames = (n) => { for (let i = 0; i < n; i++) A.step(1 / 60); }; window.bag = () => I.ofType('breadBag')[0];
        window.look = () => ({ held: A.heldItem()?.item?.type ?? null, left: bag().amount, pkg: bag().pkg, at: bag().place.at, box: [...document.querySelectorAll('#inventory button')].map((b) => b.children[2].textContent).filter(Boolean), says: [...document.querySelectorAll('#inventory button')].map((b) => b.getAttribute('aria-label')).filter((t) => /bröd/i.test(t)) }); });
    };
    const key = async (k, n = 40) => { await p.keyboard.press(k); await p.evaluate((m) => frames(m), n); return p.evaluate(() => look()); };
    await open();
    // in the kitchen, looking at the ceiling: nothing in the crosshair
    await p.evaluate(() => { __app.activeMode = 'mouse'; __app.player.spawn(4.35, 2.75, -Math.PI / 2); __app.camera.rotation.x = 1.3; I.move(bag(), { at: 'hand' }, { force: true }); frames(5); });
    const start = await p.evaluate(() => look()); check(start.held === 'breadBag' && start.left === 12 && start.box.includes('12'), 'the bag is carried in the hand and shows its slices', start);
    const opened = await key('KeyE'); check(opened.pkg === 'open' && opened.held === 'breadBag', 'the first press takes the clip off', opened);
    const one = await key('KeyE'); check(one.held === 'breadSlice' && one.left === 11 && one.at === 'pocket' && one.box.includes('11') && one.says.some((t) => t.includes('11 kvar')), 'the next takes one slice, and the bag goes to the inventory', one);
    await p.evaluate(() => { for (let i = 0; i < 2; i++) __app.testMode.draw(); }); await p.screenshot({ path: `${out}/platser.png`, timeout: 200000 });
    await p.evaluate(() => { I.remove(__app.heldItem().item); frames(3); });
    const two = await key('KeyE'); check(two.held === 'breadSlice' && two.left === 10 && two.at === 'pocket', 'with an empty hand E takes the next straight from the inventory', two);
    await p.evaluate(() => { I.remove(__app.heldItem().item); frames(3); });
    // a reload
    const before = await p.evaluate(() => { __app.life.flush?.(); return look(); });
    await p.evaluate(() => window.dispatchEvent(new Event('pagehide')));
    await p.reload({ waitUntil: 'commit' }); await p.waitForFunction(() => window.__app?.ducks && __app.life && __app.testMode, null, { timeout: 180000 }); await kit.skipNameDialog(p);
    const after = await p.evaluate(() => { const b = __app.life.items.ofType('breadBag'); return b.map((q) => [q.amount, q.place.at]); });
    console.log('reload', JSON.stringify([before, after]));
    check(after.length === 1 && after[0][0] === 10 && after[0][1] === 'pocket', 'the bag and its slices are still carried after a reload', after);
    await open();
    await p.evaluate(() => {  bag().amount = 3; I.set(bag(), { pkg: 'open' }); frames(3); });
    // ducks: from the hand, then from the inventory, until it is empty
    await p.evaluate(() => { const A = __app, d = A.ducks, b = d.animals[0].brain, g = d.habitat.goal('walk', .2, .8);
      window.aim = () => { b.x = g.x; b.z = g.z; b.y = d.habitat.surface(g.x, g.z).y; b.cooldown = 0; b.eating = 0; b.goal = null; A.player.spawn(b.x, b.z - 1.45, 0); A.step(0); const v = d.animals[0].pick.position.clone().sub(A.camera.position); A.camera.rotation.set(Math.atan2(v.y, Math.hypot(v.x, v.z)), Math.atan2(-v.x, -v.z), 0, 'YXZ'); A.step(0); A.step(0); const f = A.focus().focused; return [f?.kind, !!f?.blocked, f?.blockedText]; }; });
    const feed = async () => { const f = await p.evaluate(() => aim()); await p.keyboard.press('KeyE'); return { f, ...(await p.evaluate(() => (frames(1), { ...look(), feeds: __app.ducks.feeds }))) }; };
    await p.evaluate(() => { const at = [...document.querySelectorAll('#inventory button')].findIndex((q) => /brödpåsen/.test(q.getAttribute('aria-label'))); __inventory.selectSlot(at); });
    const a = await feed(); check(a.left === 2 && a.feeds === 1 && a.held === 'breadBag', 'a duck eats a slice out of the bag in the hand', a);
    await p.evaluate(() => { __app.testMode.setFull?.(true); for (let i = 0; i < 2; i++) __app.testMode.draw(); }); await p.screenshot({ path: `${out}/anka.png`, timeout: 200000 });
    await p.evaluate(() => { __inventory.selectSlot(3); }); const b = await feed(); check(b.at === 'pocket' && b.left === 1 && b.feeds === 2 && b.held === null, 'and out of the bag in the inventory', b);
    const c = await feed(), d = await feed(); check(c.left === 0 && c.pkg === 'empty' && d.feeds === 3 && d.f[1] && d.f[2] === 'Brödpåsen är tom', 'an empty bag feeds nobody', d);
    check(d.says.some((t) => t.includes('tom')), 'and says that it is empty', d.says);
    // on a phone the button does the same
    await p.evaluate(() => { bag().amount = 2; I.set(bag(), { pkg: 'closed' }); __app.activeMode = 'touch'; __app.touch.enabled = true; document.body.classList.add('touch'); document.exitPointerLock(); }); await p.waitForFunction(() => !document.pointerLockElement); await p.waitForTimeout(300);
    await p.evaluate(() => { __app.showOverlay(false); __app.player.spawn(4.35, 2.75, -Math.PI / 2); __app.camera.rotation.x = 1.3; frames(5); });
    const label = await p.locator('#action').innerText(); await p.evaluate(() => { for (let i = 0; i < 2; i++) __app.testMode.draw(); }); await p.screenshot({ path: `${out}/telefon.png`, timeout: 200000 }); await p.locator('#action').tap(); await p.evaluate(() => frames(40));
    const t = await p.evaluate(() => look()); check(/brödskiva/.test(label) && t.held === 'breadSlice' && t.left === 1, 'the touch button takes a slice from the inventory', [label, t]);
    check(!errors.length, 'no page errors', errors);
  } finally { await browser.close(); }
  console.log(failed ? `FAILED ${failed}` : 'OK bread3575browser'); process.exit(failed ? 1 : 0);
})();
