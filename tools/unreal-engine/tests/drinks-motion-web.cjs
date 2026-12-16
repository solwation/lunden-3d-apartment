// #2915: the web half of the pour and the sip, posed as src/milk.js tick and src/dishes.js pourIn / drink animate draw
// them at the moment test_drinks.py took its Unreal pictures (result.json midPour / midSip: the eye, the view, the
// glass, its milk and the sip's k). The carton is taken and tipped (Milk.tilt eased up, as at that point of the pour),
// the glass on the worktop holds what had run in; for the sip the glass is taken and lifted / tipped by sin(pi k).
// Offline (&cloud=), the game's own field of view.
//   tools/browsertest.sh node tools/unreal-engine/tests/drinks-motion-web.cjs http://localhost:PORT OUT RESULT_JSON
const fs = require('node:fs'), path = require('node:path');
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const [site, out, resultFile] = process.argv.slice(2);
const result = JSON.parse(fs.readFileSync(resultFile, 'utf8'));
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
    await p.waitForFunction(() => !!window.__app?.renderer && !!window.__app?.lifeStores && !!window.__app?.milk, null, { polling: 500, timeout: 600000 });
    await p.evaluate(() => window.__app.renderer.setAnimationLoop(null));
    await p.waitForLoadState('load', { timeout: 120000 });
    for (const [file, shot, kind] of [['web-mid-pour', result.midPour, 'pour'], ['web-mid-sip', result.midSip, 'sip']]) {
      const r = await p.evaluate(([shot, kind]) => {
        const A = __app, I = A.life.items, { camera, player, renderer, scene, step, frame, milk } = A;
        const V = camera.position.constructor;
        const m = (v) => new V(v[0] / 100, v[2] / 100, v[1] / 100); // Unreal cm (x east, y south, z up) -> web m
        const glass = I.all().find((it) => it.type === 'glass' && (it.place.store === 'glasses' && it.place.slot === 0 || it.tag2915));
        glass.tag2915 = true;
        const view = A.life.views.get(glass.id);
        const eye = m(shot.eye);
        player.spawn(eye.x, eye.z, -Math.PI / 2 - shot.yaw * Math.PI / 180); player.pos.y = 0;
        step(0); step(0);
        const aim = () => {
          camera.position.copy(eye); player.eyeY = eye.y;
          camera.rotation.order = 'YXZ';
          camera.rotation.set(shot.pitch * Math.PI / 180, -Math.PI / 2 - shot.yaw * Math.PI / 180, 0);
          camera.updateMatrixWorld(true);
        };
        if (kind === 'pour') {
          if (glass.place.at !== 'world' || glass.place.at === 'hand') { view.take(); step(1 / 60); }
          view.placeAt(m(shot.glassAt), 0); step(1 / 60);
          I.set(glass, { machine: { drink: 'milk' }, clean: 'clean' });
          I.setAmount(glass, shot.glass);
          view.refresh?.();
          if (A.fridge && !A.fridge.isOpen) A.fridge.toggle?.();
          milk.take(); step(1 / 60);
          aim(); frame(1 / 60);
          milk.tiltT = 1; milk.tilt = Math.min(1, shot.tilt / (1.5 * 180 / Math.PI)); // eased as far as Unreal's was
          milk.tick(0);
        } else {
          if (A.heldItem?.() === milk) milk.goHome?.();
          if (glass.place.at !== 'hand') { view.take(); step(1 / 60); }
          I.set(glass, { machine: { drink: 'milk' } });
          I.setAmount(glass, shot.ml);
          view.refresh?.();
          aim(); frame(1 / 60);
          const a = Math.sin(Math.PI * shot.k), base = view.model.position.clone();
          view.model.position.set(base.x - 0.12 * a, base.y + 0.13 * a, base.z + 0.16 * a); // dishes.js drink animate
          view.model.rotation.x = view.heldPose.rot.x + 1.1 * a;
        }
        aim();
        renderer.render(scene, camera);
        return { png: renderer.domElement.toDataURL('image/png').split(',')[1], ml: glass.amount, fov: camera.fov,
                 tilt: kind === 'pour' ? milk.tilt : null, held: A.heldItem?.()?.name ?? null };
      }, [shot, kind]);
      fs.writeFileSync(`${out}/${file}.png`, Buffer.from(r.png, 'base64'));
      delete r.png;
      summary[file] = r;
    }
    fs.writeFileSync(`${out}/web-summary.json`, JSON.stringify(summary, null, 2) + '\n');
    console.log('DRINKS_MOTION_WEB_OK ' + JSON.stringify(summary));
  } finally { await browser.close(); }
})().catch((e) => { console.error(e); process.exit(1); });
