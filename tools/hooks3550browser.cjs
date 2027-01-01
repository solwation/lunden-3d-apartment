// #3550: in Möblera om the hook rails and the towel hooks go along a wall and to another one, level, and never out on the floor.
// PLAYWRIGHT_MODULE=… tools/browsertest.sh node tools/hooks3550browser.cjs http://localhost:8137 OUT
const { launch } = require('./testkit.cjs');
const path = require('path'), fs = require('fs'), three = path.join(__dirname, '../node_modules/three/');
const [game = 'http://localhost:8137', out = '/tmp/hooks3550'] = process.argv.slice(2);
let failed = 0;
const check = (ok, msg, extra) => { console.log(`${ok ? 'PASS' : 'FAIL'} ${msg}${extra === undefined ? '' : ` — ${JSON.stringify(extra)}`}`); if (!ok) failed++; };
(async () => {
  fs.mkdirSync(out, { recursive: true });
  const browser = await launch(), page = await (await browser.newContext({ viewport: { width: 1000, height: 560 } })).newPage();
  page.on('pageerror', (e) => check(false, 'no page error', e.stack.slice(0, 400)));
  await page.route('https://cdn.jsdelivr.net/npm/three@*/**', (r) => r.fulfill({ path: three + new URL(r.request().url()).pathname.split(/three@[^/]+\//)[1] }));
  await page.goto(`${game}/?test=lazy&shot&freeze&month=6&day=15&time=14&mess=0&weather=clear&at=1.5,1.9,90,0,1`, { waitUntil: 'commit' });
  await page.waitForFunction(() => window.__app?.rearrange?.pieces.length > 50 && window.__app.ready !== false, null, { timeout: 200000 });
  const r = await page.evaluate(async () => {
    const R = window.R = __app.rearrange; clearInterval(R.timer); R.url = null; R.unlocked = true; document.getElementById('arm').hidden = true; R.enable(true);
    const V = __app.camera.position.constructor, { LEVELS } = await import('/src/config.js'), round = (v) => Math.round(v * 1000) / 1000, F = LEVELS[1].floor;
    const go = (level, x, z) => { __app.player.spawn(x, z, 0); __app.player.pos.y = LEVELS[level].floor; __app.step(1 / 60); };
    const look = (level, from, to) => { const f = LEVELS[level].floor; __app.camera.position.set(from[0], f + from[1], from[2]); __app.camera.lookAt(to[0], f + to[1], to[2]); __app.scene?.updateMatrixWorld(true); R.update(); };
    const state = (p) => { p.object.updateWorldMatrix(true, true); const o = p.object.getWorldPosition(new V()).toArray().map(round), n = p.object.getWorldDirection(new V()).toArray().map(Math.round); return { at: o, out: n, up: round(new V(0, 1, 0).transformDirection(p.object.matrixWorld).y) }; };
    const hooks = R.pieces.filter((p) => ['hookrail', 'towelhooks'].includes(p.item.type) && !p.copyOf), rail = hooks.find((p) => p.item.set === 'sovrum3'), towel = hooks.find((p) => p.item.type === 'towelhooks' && p.level === 1);
    const r = { all: hooks.map((p) => [p.id, !!p.picture, !!p.object.userData.wallOrigin]), start: state(rail), height: rail.object.userData.wallOrigin };
    go(1, 1.5, 1.9); r.begun = R.begin(rail); R.rotate(); // turning does nothing to a thing that hangs level
    look(1, [1.5, 1.6, 1.9], [0.2, 1.5, 1.9]); r.along = R.valid; r.put = await R.confirm(); r.moved = state(rail);
    R.begin(rail); look(1, [1.2, 1.6, 2.2], [2.61, 1.4, 2.4]); r.across = R.valid; await R.confirm(); r.other = state(rail);
    R.begin(rail); look(1, [1.5, 1.6, 2.2], [1.0, 0, 2.3]); r.floor = R.valid; r.text = R.target.blockedText; look(1, [1.2, 1.6, 2.2], [2.61, .5, 2.4]); r.low = R.valid; R.cancel(); r.kept = state(rail);
    r.saved = R.state.pieces[rail.id]?.pos.map(round); await R.restoreOriginal(rail); r.back = state(rail);
    // a towel moved along its bathroom wall can still be used
    const t = __app.world.furniture.interactives.filter((i) => i.kind === 'towel' && i.object?.parent && (() => { let o = i.object; while (o && o !== towel.object) o = o.parent; return !!o; })());
    const from = state(towel).at; go(1, from[0] + .3, from[2] - .8); R.begin(towel); look(1, [from[0] + .3, 1.6, from[2] - .8], [from[0] - .08, 1.45, from[2]]); r.towelValid = R.valid; await R.confirm(); r.towel = { from, to: state(towel).at, targets: t.length };
    R.enable(false); document.getElementById('start-touch')?.click(); __app.handWash.wet = 60; const tp = t[0]?.object.getWorldPosition(new V()); if (tp) { go(1, tp.x + .3, tp.z - .7); const c = __app.camera; for (let i = 0; i < 3; i++) __app.step(1 / 60); const dx = tp.x - c.position.x, dz = tp.z - c.position.z; for (let i = 0; i < 20; i++) { c.rotation.set(Math.atan2(tp.y - .2 - c.position.y, Math.hypot(dx, dz)), Math.atan2(-dx, -dz), 0, 'YXZ'); __app.step(1 / 60); } const b = document.getElementById('action'); r.towelName = b.textContent; b.click(); __app.step(1 / 60); r.drying = __app.handWash.job?.kind ?? null; }
    R.enable(true); go(1, 1.5, 1.9); await (R.begin(rail), look(1, [1.2, 1.6, 2.2], [2.61, 1.4, 2.4]), R.confirm()); R.enable(false);
    return r;
  });
  const near = (a, b, e = 0.03) => Math.abs(a - b) <= e;
  check(r.all.length === 6 && r.all.every((h) => h[1] && h[2]), 'every hook rail and towel hook is a thing on a wall', r.all.map((h) => h[0]));
  check(r.begun && r.along && r.put && near(r.moved.at[0], 0.2, .05) && near(r.moved.at[2], 1.9) && r.moved.out[0] === 1 && r.moved.up === 1, 'a rail goes to a wall, level', r.moved);
  check(r.across && near(r.other.at[0], 2.61) && near(r.other.at[2], 2.4) && r.other.out[0] === -1, 'and to the wall opposite, turned into the room', r.other);
  check(near(r.moved.at[1] + r.height, r.start.at[1] + 1.5, .05), 'it hangs where one aims', [r.moved.at[1], r.height]);
  check(!r.floor && r.text === 'Sikta på en vägg' && !r.low && near(r.kept.at[0], r.other.at[0]), 'not on the floor, nor so low that the clothes reach it', r.text);
  check(r.saved && r.saved.every((v, i) => near(v, r.other.at[i])) && r.back.at.every((v, i) => near(v, r.start.at[i], .002)), 'its place is saved as before, and it can go back', r.back);
  check(r.towelValid && near(r.towel.to[0], r.towel.from[0] - .08) && near(r.towel.to[2], r.towel.from[2], .01) && r.towel.targets === 2, 'a towel hook goes along its wall', r.towel);
  check(/torka händerna/i.test(r.towelName) && r.drying, 'and one can still dry the hands on it', [r.towelName, r.drying]);
  const shot = await page.evaluate(() => { const { renderer, scene, camera } = __app, F = 3.25; camera.position.set(1.15, F + 1.75, 2.1); camera.lookAt(2.6, F + 1.15, 2.45); camera.fov = 70; camera.updateProjectionMatrix(); scene.updateMatrixWorld(true); renderer.setRenderTarget(null); renderer.render(scene, camera); return renderer.domElement.toDataURL('image/jpeg', 0.88); });
  fs.writeFileSync(path.join(out, 'krokar.jpg'), Buffer.from(shot.split(',')[1], 'base64'));
  await browser.close(); console.log(failed ? `${failed} FAILED` : 'OK'); process.exit(failed ? 1 : 0);
})();
