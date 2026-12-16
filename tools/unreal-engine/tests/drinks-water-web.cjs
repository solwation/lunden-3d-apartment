// #2914: the web half of the glass of tap water: a life drinking glass full of water (dishes.js fillWater: machine.drink
// 'water', ITEMS.glass.capacity ml) standing where test_drinks_water.py puts it on the worktop, seen from that test's
// picture eye (Unreal cm -> web m: x, z up -> y, y -> z), 960 x 600, vertical FOV of a 55 degree horizontal one.
//   tools/browsertest.sh node tools/unreal-engine/tests/drinks-water-web.cjs http://localhost:PORT OUT RESULT.json
const fs = require('node:fs'), path = require('node:path');
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const [site, out, resultFile] = process.argv.slice(2);
const view = JSON.parse(fs.readFileSync(resultFile, 'utf8')).web;
(async () => {
  fs.mkdirSync(out, { recursive: true });
  const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH, args: ['--no-sandbox', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
  try {
    const ctx = await browser.newContext({ viewport: { width: 960, height: 600 }, deviceScaleFactor: 1 });
    const p = await ctx.newPage();
    await p.route('https://cdn.jsdelivr.net/npm/three@0.170.0/**', r => {
      const f = path.join(process.env.HOME, '.cache/three-0.170.0', r.request().url().split('three@0.170.0/')[1]);
      return fs.existsSync(f) ? r.fulfill({ path: f, contentType: 'text/javascript' }) : r.abort();
    });
    p.on('pageerror', (e) => console.error(e.message));
    await p.goto(`${site}/?shot&cloud=&freeze&time=13&year=2026&month=6&day=21&quality=4&res=full&weather=clear`, { waitUntil: 'commit' });
    await p.waitForFunction(() => !!window.__app?.renderer && !!window.__app.life, null, { polling: 500, timeout: 600000 });
    await p.evaluate(() => window.__app.renderer.setAnimationLoop(null));
    await p.waitForLoadState('load', { timeout: 120000 });
    const r = await p.evaluate((view) => {
      const A = __app, { camera, player, renderer, scene, step, frame, life } = A;
      const m = (v) => [v[0] / 100, v[2] / 100, v[1] / 100];
      const V = camera.position.constructor;
      const glass = life.create('glass', { at: 'world', pos: m(view.glass), yaw: 0 });
      life.items.set(glass, { machine: { drink: 'water' } });
      life.items.setAmount(glass, life.items.def(glass).capacity);
      life.views.get(glass.id)?.refresh();
      const eye = new V(...m(view.eye)), target = new V(...m(view.target));
      player.spawn(eye.x - 0.5, eye.z, 0); step(0); step(0);
      const fov = camera.fov;
      const look = () => { camera.position.copy(eye); camera.lookAt(target); camera.fov = 2 * Math.atan(Math.tan(55 / 2 * Math.PI / 180) * 600 / 960) * 180 / Math.PI; camera.updateProjectionMatrix(); };
      look(); frame(1 / 60); frame(1 / 60); look();
      renderer.render(scene, camera);
      const png = renderer.domElement.toDataURL('image/png').split(',')[1];
      camera.fov = fov; camera.updateProjectionMatrix();
      return { png, eye: eye.toArray(), target: target.toArray(), ml: glass.amount, drink: glass.machine?.drink };
    }, view);
    fs.writeFileSync(`${out}/web-water-glass.png`, Buffer.from(r.png, 'base64'));
    delete r.png;
    fs.writeFileSync(`${out}/web-summary.json`, JSON.stringify(r, null, 2) + '\n');
    console.log('DRINKS_WATER_WEB_OK');
  } finally { await browser.close(); }
})().catch((e) => { console.error(e); process.exit(1); });
