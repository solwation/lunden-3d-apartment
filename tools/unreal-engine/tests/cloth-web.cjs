// #2901: the web half of the dishcloth comparison. Reads test_cloth.py's result.json (the worktop point of the Unreal run,
// in Unreal cm), puts the same crumbs (amount 0.5) on the web's worktop and renders test_cloth.py's view (eye 60 cm west,
// 50 cm south and 60 cm over the crumbs) before ("crumbs-before") and after the web's own Cloth.wipe there ("crumbs-after").
//   tools/browsertest.sh node tools/unreal-engine/tests/cloth-web.cjs http://localhost:PORT OUT RESULT.json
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
    const worktop = web(result.worktop);
    await p.evaluate(({ worktop }) => { const mess = __app.life.mess; mess.clear(); mess.add('crumb', worktop[0], worktop[1], worktop[2], { surf: 'worktop', amt: 0.5 }); }, { worktop });
    for (const setup of ['crumbs-before', 'crumbs-after']) {
      const r = await p.evaluate(({ setup, worktop }) => {
        const A = __app, { camera, player, renderer, scene, step, frame } = A, mess = A.life.mess;
        const V = camera.position.constructor;
        if (setup === 'crumbs-after') A.cloth.wipe(new V(...worktop));
        const target = new V(...worktop);
        const eye = target.clone().add(new V(-0.6, 0.6, 0.5));
        player.spawn(eye.x, eye.z, eye.y > 2 ? 1 : 0); step(0); step(0);
        const fov = camera.fov;
        const look = () => { camera.position.copy(eye); camera.lookAt(target); camera.fov = 2 * Math.atan(Math.tan(Math.PI / 6) * 600 / 960) * 180 / Math.PI; camera.updateProjectionMatrix(); };
        look(); frame(1 / 60); frame(1 / 60); look();
        renderer.render(scene, camera);
        const png = renderer.domElement.toDataURL('image/png').split(',')[1];
        camera.fov = fov; camera.updateProjectionMatrix();
        return { png, eye: eye.toArray(), target: target.toArray(), spots: mess.spots.length, wipes: A.cloth.wipes };
      }, { setup, worktop });
      fs.writeFileSync(`${out}/web-${setup}.png`, Buffer.from(r.png, 'base64'));
      delete r.png;
      summary[setup] = r;
    }
    fs.writeFileSync(`${out}/web-summary.json`, JSON.stringify(summary, null, 2) + '\n');
    console.log('CLOTH_WEB_OK');
  } finally { await browser.close(); }
})().catch((e) => { console.error(e); process.exit(1); });
