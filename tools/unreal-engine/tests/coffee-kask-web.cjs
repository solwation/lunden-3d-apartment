// #2341: the web half of the kaffekask pictures: the two cups where test_coffee_kask.py puts them on the worktop, the
// first with coffee and a splash of whisky (Contents.color), seen from that test's picture eye (Unreal cm -> web m:
// x, z up -> y, y -> z), 960 x 600, the vertical FOV of a 40 degree horizontal one. "run-over": a full cup and
// main.js spill()'s whisky splash 7 cm towards the eye.
//   tools/browsertest.sh node tools/unreal-engine/tests/coffee-kask-web.cjs http://localhost:PORT OUT RESULT.json
const fs = require('node:fs'), path = require('node:path');
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const [site, out, resultFile] = process.argv.slice(2);
const views = JSON.parse(fs.readFileSync(resultFile, 'utf8')).views;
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
    await p.goto(`${site}/?shot&cloud=&freeze&time=14&year=2026&month=6&day=21&quality=4&res=full&weather=clear`, { waitUntil: 'commit' });
    await p.waitForFunction(() => !!window.__app?.renderer && !!window.__app.cups, null, { polling: 500, timeout: 600000 });
    await p.evaluate(() => window.__app.renderer.setAnimationLoop(null));
    await p.waitForLoadState('load', { timeout: 120000 });
    const summary = {};
    for (const [name, fill, spill] of [['kask', 0.72, false], ['cup-run-over', 1.0, true]]) {
      const r = await p.evaluate(({ view, fill, spill }) => {
        const A = __app, { camera, player, renderer, scene, step, frame, cups, marks } = A;
        const m = (v) => [v[0] / 100, v[2] / 100, v[1] / 100];
        const V = camera.position.constructor;
        const [a, b] = cups.cups;
        a.placeAt(new V(...m(view.cups[0])), 0); b.placeAt(new V(...m(view.cups[1])), 0);
        a.setDesign('letter-K'); b.setDesign('letter-W'); // (the export's coffee-cup-1 and -2; the web draws them at random)
        a.contents.clear(); a.contents.a = { coffee: fill - 0.12, whisky: 0.12 }; a.show();
        b.contents.clear(); b.show();
        const eye = new V(...m(view.eye)), target = new V(...m(view.target));
        player.spawn(eye.x - 0.5, eye.z, 0); step(0); step(0);
        if (spill) { // main.js spill(o) with Cup.overflow's { at, color: D.whisky.color }
          const at = a.model.getWorldPosition(new V());
          const side = new V(eye.x - at.x, 0, eye.z - at.z).normalize().multiplyScalar(0.07);
          const from = at.clone().add(side), h = marks.hit(from.clone().setY(at.y + 0.12), from.clone().setY(at.y - 0.4));
          if (h?.object) marks.add('splash', h, { color: 0xb8651c, force: true, size: 0.08 });
        }
        const fov = camera.fov;
        const look = () => { camera.position.copy(eye); camera.lookAt(target); camera.fov = 2 * Math.atan(Math.tan(view.fov / 2 * Math.PI / 180) * 600 / 960) * 180 / Math.PI; camera.updateProjectionMatrix(); };
        look(); frame(1 / 60); frame(1 / 60); look();
        renderer.render(scene, camera);
        const png = renderer.domElement.toDataURL('image/png').split(',')[1];
        camera.fov = fov; camera.updateProjectionMatrix();
        return { png, eye: eye.toArray(), kask: a.kask, fill: a.fill, colour: a.coffee.material.color.getHexString() };
      }, { view: views[name], fill, spill });
      fs.writeFileSync(`${out}/web-${name}.png`, Buffer.from(r.png, 'base64'));
      delete r.png; summary[name] = r;
    }
    fs.writeFileSync(`${out}/web-summary.json`, JSON.stringify(summary, null, 2) + '\n');
    console.log('COFFEE_KASK_WEB_OK');
  } finally { await browser.close(); }
})().catch((e) => { console.error(e); process.exit(1); });
