// #2641: the web half of the milk comparison: drinking glass 0 on the worktop where test_drinks.py left it, with the milk
// the Unreal test left in it (dirty from a sip), seen from the Unreal test's camera (result.json `view`). Offline (&cloud=).
//   tools/browsertest.sh node tools/unreal-engine/tests/drinks-web.cjs http://localhost:PORT OUT RESULT_JSON
const fs = require('node:fs'), path = require('node:path');
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const [site, out, resultFile] = process.argv.slice(2);
const result = JSON.parse(fs.readFileSync(resultFile, 'utf8'));
const shots = result.web; // [{ file, glass: [x, y, z] Unreal cm, ml }] written by test_drinks.py
const eye = result.view.eye.map((v) => v / 100); // Unreal cm → x east, y south, z up (m)
(async () => {
  fs.mkdirSync(out, { recursive: true });
  const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH, args: ['--no-sandbox', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] }), summary = {};
  try {
    const ctx = await browser.newContext({ viewport: { width: 1280, height: 720 }, deviceScaleFactor: 1 });
    const p = await ctx.newPage();
    await p.route('https://cdn.jsdelivr.net/npm/three@0.170.0/**', r => {
      const f = path.join(process.env.HOME, '.cache/three-0.170.0', r.request().url().split('three@0.170.0/')[1]);
      return fs.existsSync(f) ? r.fulfill({ path: f, contentType: 'text/javascript' }) : r.abort();
    });
    p.on('pageerror', (e) => console.error(e.message));
    await p.goto(`${site}/?shot&cloud=&freeze&time=14&year=2026&month=6&day=21&quality=4&res=full&weather=clear`, { waitUntil: 'commit' });
    await p.waitForFunction(() => !!window.__app?.renderer && !!window.__app?.lifeStores, null, { polling: 500, timeout: 600000 });
    await p.evaluate(() => window.__app.renderer.setAnimationLoop(null));
    await p.waitForLoadState('load', { timeout: 120000 });
    for (const shot of shots) {
      const r = await p.evaluate(([shot, eye, pitch]) => {
        const A = __app, I = A.life.items, { camera, player, renderer, scene, step, frame } = A;
        const V = camera.position.constructor;
        const glass = I.all().find((it) => it.type === 'glass' && (it.place.store === 'glasses' && it.place.slot === 0 || it.tag2641));
        glass.tag2641 = true;
        const view = A.life.views.get(glass.id);
        if (glass.place.at !== 'world') { view.take(); step(1 / 60); view.placeAt(new V(shot.glass[0] / 100, shot.glass[2] / 100, shot.glass[1] / 100), 0); step(1 / 60); }
        I.set(glass, { machine: { drink: shot.ml > 0 ? 'milk' : null }, clean: shot.dirty ? 'dirty' : 'clean' });
        I.setAmount(glass, shot.ml);
        view.refresh?.();
        player.spawn(eye[0], eye[1], -Math.PI / 2); player.pos.y = 0;
        step(0); step(0);
        camera.position.set(eye[0], eye[2], eye[1]); player.eyeY = eye[2]; camera.rotation.x = pitch * Math.PI / 180;
        frame(1 / 60); frame(1 / 60);
        camera.position.set(eye[0], eye[2], eye[1]); camera.rotation.x = pitch * Math.PI / 180;
        renderer.render(scene, camera);
        const at = view.model.getWorldPosition(new V());
        return { png: renderer.domElement.toDataURL('image/png').split(',')[1], ml: glass.amount, clean: glass.clean, at: at.toArray(), fov: camera.fov };
      }, [shot, eye, result.view.pitch]);
      fs.writeFileSync(`${out}/${shot.file}.png`, Buffer.from(r.png, 'base64'));
      summary[shot.file] = { ml: r.ml, clean: r.clean, at: r.at, fov: r.fov };
    }
    fs.writeFileSync(`${out}/web-summary.json`, JSON.stringify(summary, null, 2) + '\n');
    console.log('DRINKS_WEB_OK ' + JSON.stringify(summary));
  } finally { await browser.close(); }
})().catch((e) => { console.error(e); process.exit(1); });
