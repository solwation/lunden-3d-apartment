// #2651: the web half of the washing-up comparison: the plates' and the glass cabinet open, plate 0 and glass 1 dirty
// (as test_dishes.py soils them), then plate 0 washed by the web's own `wash` commit. Offline (&cloud= empty).
//   tools/browsertest.sh node tools/unreal-engine/tests/dishes-web.cjs http://localhost:PORT OUT
const fs = require('node:fs'), path = require('node:path');
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const [site, out] = process.argv.slice(2);
// the Unreal test's cameras (shelf + (-75, -35, 13) cm and glass + (-70, -25, 18) cm), in the web's ?at= (x, z, yaw, pitch, feet y)
const VIEWS = { plates: [4.644, 2.814, 245, -6, 1.6], glasses: [4.601, 1.893, 250, -6, 1.65] };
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
    await p.goto(`${site}/?shot&cloud=&freeze&time=13&month=12&quality=4&res=full&weather=clear`, { waitUntil: 'commit' });
    await p.waitForFunction(() => !!window.__app?.renderer && !!window.__app?.lifeStores, null, { polling: 500, timeout: 600000 });
    await p.evaluate(() => window.__app.renderer.setAnimationLoop(null));
    await p.waitForLoadState('load', { timeout: 120000 });
    const shoot = async (file, view, wash) => {
      const r = await p.evaluate(([view, wash]) => {
        const A = __app, I = A.life.items, { camera, player, renderer, scene, step, frame } = A;
        for (const l of A.world.lids) if ((l.stock === 'platesLife' || l.stock === 'glasses') && !l.isOpen) { l.toggle(); for (let i = 0; i < 30; i++) l.update(0.1); }
        const at = (store, slot) => I.all().find((it) => it.place.at === 'slot' && it.place.store === store && it.place.slot === slot);
        const plate = at('plates', 0), glass = at('glasses', 1);
        I.set(glass, { clean: 'dirty' });
        I.set(plate, { clean: wash ? 'clean' : 'dirty' });
        for (const it of [plate, glass]) A.life.views.get(it.id)?.refresh?.();
        player.spawn(view[0], view[1], view[2] * Math.PI / 180); player.pos.y = 0;
        step(0); step(0);
        camera.position.y = player.eyeY = view[4]; camera.rotation.x = view[3] * Math.PI / 180;
        frame(1 / 60); frame(1 / 60);
        camera.position.y = view[4]; camera.rotation.x = view[3] * Math.PI / 180;
        renderer.render(scene, camera);
        return { png: renderer.domElement.toDataURL('image/png').split(',')[1], plate: plate.clean, glass: glass.clean };
      }, [view, wash]);
      fs.writeFileSync(`${out}/${file}.png`, Buffer.from(r.png, 'base64'));
      summary[file] = { plate: r.plate, glass: r.glass };
    };
    await shoot('web-plates-dirty', VIEWS.plates, false);
    await shoot('web-glasses-dirty', VIEWS.glasses, false);
    await shoot('web-plates-washed', VIEWS.plates, true);
    fs.writeFileSync(`${out}/web-summary.json`, JSON.stringify(summary, null, 2) + '\n');
    console.log('DISHES_WEB_OK ' + JSON.stringify(summary));
  } finally { await browser.close(); }
})().catch((e) => { console.error(e); process.exit(1); });
