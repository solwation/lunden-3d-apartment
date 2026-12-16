// #2912: the web half of the thrown milk carton: the open fridge's milk shelf with the carton thrown away
// (Milk.discard: none on the shelf) and after the fridge was shut and opened again (a full carton on its shelf). Eye
// 0.75 m in front of the carton's place (-z) and 0.25 m above it, looking at 8 cm up, as test_milk_waste.py's pictures.
//   tools/browsertest.sh node tools/unreal-engine/tests/milk-waste-web.cjs http://localhost:PORT OUT
const fs = require('node:fs'), path = require('node:path');
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const [site, out] = process.argv.slice(2);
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
    await p.goto(`${site}/?shot&cloud=&freeze&time=13&year=2026&month=6&day=21&quality=4&res=full&weather=clear`, { waitUntil: 'commit' });
    await p.waitForFunction(() => !!window.__app?.renderer && window.__app.milk && !!window.__app.fridge, null, { polling: 500, timeout: 600000 });
    await p.evaluate(() => window.__app.renderer.setAnimationLoop(null));
    await p.waitForLoadState('load', { timeout: 120000 });
    for (const setup of ['fridge-without-carton', 'fridge-new-carton']) {
      const r = await p.evaluate((setup) => {
        const A = __app, { camera, player, renderer, scene, step, frame } = A;
        const run = (s) => { for (let t = 0; t < s; t += 1 / 30) step(1 / 30); };
        const V = camera.position.constructor, up = new V(0, 1, 0);
        let eye, target;
        const { milk, fridge } = A;
        if (!fridge.isOpen) { fridge.toggle(); run(1.2); }
        if (setup === 'fridge-without-carton') milk.discard();
        else { fridge.toggle(); run(1.2); fridge.toggle(); run(1.2); milk.idle(); run(0.2); }
        const at = fridge.milkAt.clone();
        target = at.clone().add(new V(0, 0.08, 0));
        eye = at.clone().add(new V(0, 0.25, -0.75));
        player.spawn(eye.x, eye.z, 0); step(0); step(0);
        const fov = camera.fov;
        const look = () => { camera.position.copy(eye); camera.lookAt(target); camera.fov = 2 * Math.atan(Math.tan(Math.PI / 6) * 600 / 960) * 180 / Math.PI; camera.updateProjectionMatrix(); };
        look(); frame(1 / 60); frame(1 / 60); look();
        renderer.render(scene, camera);
        const png = renderer.domElement.toDataURL('image/png').split(',')[1];
        camera.fov = fov; camera.updateProjectionMatrix();
        return { png, eye: eye.toArray(), target: target.toArray(), away: A.milk.away, ml: A.milk.ml, open: A.fridge.isOpen };
      }, setup);
      fs.writeFileSync(`${out}/web-${setup}.png`, Buffer.from(r.png, 'base64'));
      delete r.png;
      summary[setup] = r;
    }
    fs.writeFileSync(`${out}/web-summary.json`, JSON.stringify(summary, null, 2) + '\n');
    console.log('MILK_WASTE_WEB_OK');
  } finally { await browser.close(); }
})().catch((e) => { console.error(e); process.exit(1); });
