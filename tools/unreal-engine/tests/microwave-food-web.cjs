// #2341: the web half of the microwave food pictures: a plate on the open microwave's turntable with a grilled sausage and a
// fried egg on it, seen from test_microwave_food.py's picture eye (result.json `view`, Unreal cm -> web m: x, z up -> y,
// y -> z), 960 x 600 at the same vertical FOV. "warm": after one 1:00 programme (src/microwave.js heatOne), the door
// opened again. Offline (&cloud=).
//   tools/browsertest.sh node tools/unreal-engine/tests/microwave-food-web.cjs http://localhost:PORT OUT RESULT_JSON
const fs = require('node:fs'), path = require('node:path');
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const [site, out, resultFile] = process.argv.slice(2);
const view = JSON.parse(fs.readFileSync(resultFile, 'utf8')).view;
(async () => {
  fs.mkdirSync(out, { recursive: true });
  const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH, args: ['--no-sandbox', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
  const summary = {};
  try {
    const ctx = await browser.newContext({ viewport: { width: 960, height: 600 }, deviceScaleFactor: 1 });
    const p = await ctx.newPage();
    await p.route('https://cdn.jsdelivr.net/npm/three@0.170.0/**', r => {
      const f = path.join(process.env.HOME, '.cache/three-0.170.0', r.request().url().split('three@0.170.0/')[1]);
      return fs.existsSync(f) ? r.fulfill({ path: f, contentType: 'text/javascript' }) : r.abort();
    });
    p.on('pageerror', (e) => console.error(e.message));
    await p.goto(`${site}/?shot&cloud=&freeze&time=14&year=2026&month=6&day=21&quality=4&res=full&weather=clear`, { waitUntil: 'commit' });
    await p.waitForFunction(() => !!window.__app?.renderer && !!window.__app?.microwave, null, { polling: 500, timeout: 600000 });
    await p.evaluate(() => window.__app.renderer.setAnimationLoop(null));
    await p.waitForLoadState('load', { timeout: 120000 });
    for (const name of ['on-plate', 'warm']) {
      const r = await p.evaluate(({ name, view }) => {
        const A = __app, I = A.life.items, L = A.life, mw = A.microwave, { camera, player, renderer, scene, step, frame } = A;
        const run = (s) => { for (let t = 0; t < s; t += 1 / 30) step(1 / 30); };
        if (name === 'on-plate') {
          const plate = I.all().find((it) => it.type === 'plate' && it.place.at === 'slot' && it.place.store === 'plates');
          if (!mw.door.isOpen) mw.door.toggle();
          run(0.8);
          L.view(plate).take(); run(0.1);
          I.move(plate, { at: 'slot', store: 'microwave', slot: 0 }); run(0.1);
          for (const [type, cook] of [['sausage', 12], ['friedEgg', 8]]) {
            const it = I.create(type, { at: 'hand' }, { machine: { cook, cooked: true } }, { force: true });
            I.move(it, { at: 'on', parent: plate.id, slot: I.freeSpot(plate, it) }, { force: true });
          }
          run(0.3);
        } else {
          mw.door.toggle(); run(0.8);
          mw.press(); run(mw.seconds / 6 + 0.5);
          mw.door.toggle(); run(0.8);
        }
        const plate = I.occupant({ at: 'slot', store: 'microwave', slot: 0 });
        const m = (v) => [v[0] / 100, v[2] / 100, v[1] / 100];
        const V = camera.position.constructor, eye = new V(...m(view.eye)), target = new V(...m(view.target));
        player.spawn(eye.x - 0.5, eye.z, 0); step(0); step(0);
        const fov = camera.fov;
        const look = () => { camera.position.copy(eye); camera.lookAt(target); camera.fov = 2 * Math.atan(Math.tan(view.fov / 2 * Math.PI / 180) * 600 / 960) * 180 / Math.PI; camera.updateProjectionMatrix(); };
        look(); frame(1 / 60); frame(1 / 60); look();
        renderer.render(scene, camera);
        const png = renderer.domElement.toDataURL('image/png').split(',')[1];
        camera.fov = fov; camera.updateProjectionMatrix();
        const on = plate ? I.children(plate).map((k) => ({ type: k.type, name: I.name(k), heat: k.machine.heat ?? 0, cook: k.machine.cook })) : [];
        return { png, on };
      }, { name, view });
      fs.writeFileSync(`${out}/web-${name}.png`, Buffer.from(r.png, 'base64'));
      summary[name] = r.on;
    }
    fs.writeFileSync(`${out}/web-summary.json`, JSON.stringify(summary, null, 2) + '\n');
    console.log('MICROWAVE_FOOD_WEB_OK ' + JSON.stringify(summary));
  } finally { await browser.close(); }
})().catch((e) => { console.error(e); process.exit(1); });
