// #2900: the web half of the crumbs and dust comparison. Reads test_mess.py's result.json (the worktop point and the
// dust spots of the Unreal run, in Unreal cm) and puts the same spots in the web's Mess, then renders the same views:
// "crumbs-worktop" (eye 60 cm west, 60 cm south and 70 cm over the crumbs) and "dust-floor" (eye 5 cm east and south and
// 1.2 m over the last dust spot of the entry level, as test_mess.py) and, when the result has the LED (#2900), "led-dock"
// (eye 35 cm west, 55 cm north and 10 cm over the dock's charging LED, looking at a point 15 cm under it).
//   tools/browsertest.sh node tools/unreal-engine/tests/mess-web.cjs http://localhost:PORT OUT RESULT.json
const fs = require('node:fs'), path = require('node:path');
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const [site, out, resultPath] = process.argv.slice(2);
const result = JSON.parse(fs.readFileSync(resultPath, 'utf8'));
const web = ([X, Y, Z]) => [X / 100, Z / 100, Y / 100];
(async () => {
  fs.mkdirSync(out, { recursive: true });
  const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH, args: ['--no-sandbox', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] }), summary = {};
  try {
    const ctx = await browser.newContext({ viewport: { width: 960, height: 600 }, deviceScaleFactor: 1 });
    const p = await ctx.newPage();
    await p.route('https://cdn.jsdelivr.net/npm/three@0.170.0/**', r => {
      const f = path.join(process.env.HOME, '.cache/three-0.170.0', r.request().url().split('three@0.170.0/')[1]);
      return fs.existsSync(f) ? r.fulfill({ path: f, contentType: 'text/javascript' }) : r.abort();
    });
    p.on('pageerror', (e) => console.error(e.message));
    await p.goto(`${site}/?shot&cloud=&freeze&time=13&year=2026&month=6&day=21&quality=4&res=full&weather=clear&mess=0`, { waitUntil: 'commit' });
    await p.waitForFunction(() => !!window.__app?.renderer && !!window.__app.life?.mess, null, { polling: 500, timeout: 600000 });
    await p.evaluate(() => window.__app.renderer.setAnimationLoop(null));
    await p.waitForLoadState('load', { timeout: 120000 });
    const worktop = web(result.worktop), dust = result.dust.late.map((s) => ({ at: web(s.at), a: s.a }));
    const led = result.led && [web(result.led.map((v, i) => v + [-35, -55, 10][i])), web(result.led.map((v, i) => v + [0, 0, -15][i]))];
    for (const setup of ['crumbs-worktop', 'dust-floor', ...(led ? ['led-dock'] : [])]) {
      const r = await p.evaluate(({ setup, worktop, dust, led }) => {
        const A = __app, { camera, player, renderer, scene, step, frame } = A, mess = A.life.mess;
        const V = camera.position.constructor;
        mess.clear();
        for (const d of dust) mess.add('dust', d.at[0], d.at[1], d.at[2], { amt: d.a });
        mess.add('crumb', worktop[0], worktop[1], worktop[2], { surf: 'worktop', amt: 0.25 });
        mess.add('crumb', worktop[0] + 0.08, worktop[1], worktop[2], { surf: 'worktop', amt: 0.25 });
        const target = setup === 'led-dock' ? new V(...led[1]) : setup === 'crumbs-worktop' ? new V(...worktop) : new V(...dust.filter((d) => d.at[1] < 1).at(-1).at);
        const eye = setup === 'led-dock' ? new V(...led[0]) : setup === 'crumbs-worktop' ? target.clone().add(new V(-0.6, 0.7, 0.6)) : target.clone().add(new V(0.05, 1.2, 0.05));
        player.spawn(eye.x, eye.z, eye.y > 2 ? 1 : 0); step(0); step(0);
        const fov = camera.fov;
        const look = () => { camera.position.copy(eye); camera.lookAt(target); camera.fov = 2 * Math.atan(Math.tan(Math.PI / 6) * 600 / 960) * 180 / Math.PI; camera.updateProjectionMatrix(); };
        look(); frame(1 / 60); frame(1 / 60); look();
        renderer.render(scene, camera);
        const png = renderer.domElement.toDataURL('image/png').split(',')[1];
        camera.fov = fov; camera.updateProjectionMatrix();
        return { png, eye: eye.toArray(), target: target.toArray(), spots: mess.spots.length };
      }, { setup, worktop, dust, led });
      fs.writeFileSync(`${out}/web-${setup}.png`, Buffer.from(r.png, 'base64'));
      delete r.png;
      summary[setup] = r;
    }
    fs.writeFileSync(`${out}/web-summary.json`, JSON.stringify(summary, null, 2) + '\n');
    console.log('MESS_WEB_OK');
  } finally { await browser.close(); }
})().catch((e) => { console.error(e); process.exit(1); });
