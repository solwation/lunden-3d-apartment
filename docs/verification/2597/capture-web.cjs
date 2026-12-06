// #2597: the web halves of the lift-panel pairs (views.json): the lift frozen in each state, rendered once.
//   PLAYWRIGHT_MODULE=... tools/browsertest.sh node docs/verification/2597/capture-web.cjs http://127.0.0.1:PORT OUTDIR
const fs = require('node:fs/promises');
const path = require('node:path');
const {chromium} = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const spec = require('./views.json');

(async () => {
  const [base, out] = process.argv.slice(2);
  await fs.mkdir(out, {recursive: true});
  const browser = await chromium.launch({executablePath: process.env.CHROME_PATH || undefined,
    args: ['--no-sandbox', '--use-angle=swiftshader', '--enable-unsafe-swiftshader']});
  const ctx = await browser.newContext({viewport: {width: spec.viewport[0], height: spec.viewport[1]}, deviceScaleFactor: 1});
  if (process.env.THREE_DIR) {
    const prefix = 'https://cdn.jsdelivr.net/npm/three@0.170.0/';
    await ctx.route(prefix + '**', (route) => route.fulfill({contentType: 'text/javascript',
      path: path.join(process.env.THREE_DIR, route.request().url().slice(prefix.length))}));
  }
  const page = await ctx.newPage();
  page.on('pageerror', (e) => console.log('pageerror', e.message));
  const v0 = spec.views[0];
  const url = `${base}/index.html?shot&at=${v0.eye[0]},${v0.eye[2]},${v0.yawDeg},${v0.pitchDeg},${v0.eye[1] - 1.62}&quality=4&res=full&cloud=&time=${spec.hour}&year=2026&month=6&day=21&weather=clear&freeze`;
  await page.goto(url, {waitUntil: 'commit', timeout: 600000});
  await page.waitForFunction(() => window.__app?.world?.core, null, {timeout: 600000, polling: 500});
  await page.waitForTimeout(8000);
  for (const view of spec.views) {
    const result = await page.evaluate(async (view) => {
      const A = window.__app, {camera, player, renderer, scene, step, frame, world, power, day} = A;
      const core = world.core, lift = view.house === 'l' ? core.lift : core.parts.find((p) => p.house === `Hus ${view.house.toUpperCase()}`).lift;
      const s = view.state, wait = (ms) => new Promise((r) => setTimeout(r, ms));
      if (!s.powered && power.on) power.bang();
      if (s.powered && !power.on) power.restore();
      day.paused = true;
      Object.assign(lift, {at: s.at, target: s.target, y: s.height, v: s.v, doors: s.at === null ? 0 : lift.doors, open: s.at !== null && !s.powered});
      if (s.lit) { lift.panel.pressed(s.lit[0], s.lit[1]); lift.target = s.target; }
      lift.place();
      await wait(400); // the pressed look (LIFT_PANEL.pressMs) is over
      const freeze = () => Object.assign(lift, {y: s.height, v: s.v, at: s.at, target: s.target});
      player.spawn(view.eye[0], view.eye[2], view.yawDeg * Math.PI / 180);
      player.pos.y = view.eye[1] - 1.62; camera.position.y = player.eyeY = view.eye[1];
      camera.rotation.x = view.pitchDeg * Math.PI / 180;
      for (let i = 0; i < (s.powered ? 2 : 150); i++) { if (s.powered) freeze(); step(s.powered ? 0 : 1 / 60); if (s.powered) freeze(); }
      lift.place(); lift.panel.sync(lift);
      player.spawn(view.eye[0], view.eye[2], view.yawDeg * Math.PI / 180);
      player.pos.y = view.eye[1] - 1.62; camera.position.y = player.eyeY = view.eye[1];
      camera.rotation.x = view.pitchDeg * Math.PI / 180;
      frame(1 / 60);
      renderer.render(scene, camera);
      return {image: renderer.domElement.toDataURL('image/png').split(',')[1],
        state: {y: lift.y, at: lift.at, target: lift.target, v: lift.v, powered: lift.powered, shown: lift.panel.shown, eye: camera.position.toArray()}};
    }, view);
    console.log(view.id, JSON.stringify(result.state));
    await fs.writeFile(path.join(out, `${view.id}-web.png`), Buffer.from(result.image, 'base64'));
  }
  await browser.close();
})().catch((e) => { console.error(e); process.exit(1); });
