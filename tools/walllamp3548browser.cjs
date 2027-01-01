// #3548: in Möblera om a wall lamp (and a Nest Mini) goes along the wall and to another one, and takes its light with it.
// PLAYWRIGHT_MODULE=… node tools/walllamp3548browser.cjs http://localhost:8137 OUT
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const path = require('path'), fs = require('fs'), three = path.join(__dirname, '../node_modules/three/');
const [game = 'http://localhost:8137', out = '/tmp/walllamp3548'] = process.argv.slice(2);
let failed = 0;
const check = (ok, msg, extra) => { console.log(`${ok ? 'PASS' : 'FAIL'} ${msg}${extra === undefined ? '' : ` — ${JSON.stringify(extra)}`}`); if (!ok) failed++; };
(async () => {
  fs.mkdirSync(out, { recursive: true });
  const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH || undefined, args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
  const page = await (await browser.newContext({ viewport: { width: 1000, height: 560 } })).newPage();
  page.on('pageerror', (e) => check(false, 'no page error', e.stack.slice(0, 400)));
  if (fs.existsSync(three)) await page.route('https://cdn.jsdelivr.net/npm/three@*/**', (r) => r.fulfill({ path: three + new URL(r.request().url()).pathname.split(/three@[^/]+\//)[1] }));
  await page.goto(`${game}/?test=lazy&shot&freeze&month=6&day=15&time=14&mess=0&weather=clear&at=1.5,1.9,90,0,1`, { waitUntil: 'commit' });
  await page.waitForFunction(() => window.__app?.rearrange?.pieces.length > 50 && window.__app.ready !== false, null, { timeout: 120000 });
  const all = await page.evaluate(() => {
    const R = window.R = __app.rearrange; clearInterval(R.timer); R.url = null; R.unlocked = true; document.getElementById('arm').hidden = true; R.enable(true);
    { const l = R.pieces.find((p) => p.item.type === 'walllamp'); window.F = l.object.getWorldPosition(new __app.camera.position.constructor()).y - l.item.y; } __app.player.spawn(1.5, 1.9, 0); __app.player.pos.y = F; __app.step(1 / 60); __app.step(1 / 60);
    window.look = (from, to) => { __app.camera.position.set(from[0], F + from[1], from[2]); __app.camera.lookAt(to[0], F + to[1], to[2]); __app.scene?.updateMatrixWorld(true); R.update(); };
    const V = __app.camera.position.constructor;
    window.at = (o) => o.getWorldPosition(new V()).toArray().map((n) => Math.round(n * 1000) / 1000);
    window.out = (o) => o.getWorldDirection(new V()).toArray().map(Math.round); // (away from the wall)
    return { lamps: R.pieces.filter((p) => ['walllamp', 'nestmini'].includes(p.item.type)).map((p) => [p.id, !!p.picture]),
      // whatever else starts on a wall but is treated as standing on the floor
      others: R.pieces.filter((p) => !p.picture && !p.pendant && !p.place && !p.object.userData.mount && !p.copyOf && !p.object.userData.footprint?.length && p.item.y > 0.6).map((p) => p.id) };
  });
  check(all.lamps.length === 6 && all.lamps.every((l) => l[1]), 'every wall lamp and Nest Mini is a thing on a wall', all.lamps);
  console.log('hang but are not on a wall in Möblera om:', JSON.stringify(all.others));
  const r = await page.evaluate(async () => {
    const p = R.pieces.find((q) => q.item.type === 'walllamp' && q.item.x < 1 && q.item.y > 1), lamp = __app.lights.floorLamps.find((l) => l.spec.object === p.object), light = lamp.room.lamps[0];
    const state = () => { p.object.updateWorldMatrix(true, true); const o = at(p.object), n = out(p.object), d = light.pos.toArray().map((v, i) => v - o[i]); return { at: o, out: n, before: d[0] * n[0] + d[2] * n[2], axis: light.axis.x * n[0] + light.axis.z * n[2] }; };
    const r = { start: state(), begun: R.begin(p) };
    look([1.5, 1.6, 1.9], [0.2, 1.85, 1.7]); r.along = { valid: R.valid, blocked: R.target.blockedText }; r.put = await R.confirm(); r.moved = state();
    R.begin(p); look([1.2, 1.6, 2.2], [2.61, 1.5, 2.4]); r.across = R.valid; await R.confirm(); r.other = state();
    R.begin(p); look([1.5, 1.6, 2.2], [1.0, 0, 2.3]); r.floor = R.valid; r.floorText = R.target.blockedText; R.cancel(); r.kept = state();
    lamp.set(true); return r;
  });
  const near = (a, b, e = 0.03) => Math.abs(a - b) <= e;
  check(r.begun && r.along.valid && r.put && near(r.moved.at[0], 0.2) && near(r.moved.at[2], 1.7) && r.moved.out[0] === 1, 'it moves along its own wall', r.moved);
  check(r.across && near(r.other.at[0], 2.61) && near(r.other.at[2], 2.4) && r.other.out[0] === -1, 'and over to the wall opposite, turned into the room', r.other);
  check([r.moved, r.other].every((s) => near(s.before, r.start.before, 0.005) && near(s.axis, r.start.axis, 0.005)) && r.start.before > 0, 'its light stays in front of the shade', [r.start.before, r.other.before, r.start.axis, r.other.axis]);
  check(!r.floor && r.floorText === 'Sikta på en vägg' && near(r.kept.at[0], 2.61), 'it is not put on the floor', r.floorText);
  const shot = await page.evaluate(() => { // the two lamps on the two walls, drawn straight to the canvas
    const { renderer, scene, camera } = __app; R.enable(false); camera.position.set(1.0, F + 1.6, 0.9); camera.lookAt(2.3, F + 1.35, 2.4); camera.fov = 70; camera.updateProjectionMatrix(); scene.updateMatrixWorld(true);
    renderer.setRenderTarget(null); renderer.render(scene, camera); return renderer.domElement.toDataURL('image/jpeg', 0.88);
  });
  fs.writeFileSync(path.join(out, 'vagglampa.jpg'), Buffer.from(shot.split(',')[1], 'base64'));
  await browser.close(); console.log(failed ? `${failed} FAILED` : 'OK'); process.exit(failed ? 1 : 0);
})();
