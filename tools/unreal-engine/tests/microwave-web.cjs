// #2640: the web half of the microwave comparison: a plate on the turntable, the door shut, the shortest time running and
// then finished ("End"), seen from test_microwave.py's camera (result.json `view`). Offline (&cloud=).
//   tools/browsertest.sh node tools/unreal-engine/tests/microwave-web.cjs http://localhost:PORT OUT RESULT_JSON
const fs = require('node:fs'), path = require('node:path');
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const [site, out, resultFile] = process.argv.slice(2);
const result = JSON.parse(fs.readFileSync(resultFile, 'utf8'));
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
    await p.waitForFunction(() => !!window.__app?.renderer && !!window.__app?.microwave, null, { polling: 500, timeout: 600000 });
    await p.evaluate(() => window.__app.renderer.setAnimationLoop(null));
    await p.waitForLoadState('load', { timeout: 120000 });
    const shoot = (file, setup) => p.evaluate(([file, setup, eye, pitch]) => {
      const A = __app, I = A.life.items, L = A.life, mw = A.microwave, { camera, player, renderer, scene, step, frame } = A;
      const run = (s) => { for (let t = 0; t < s; t += 1 / 30) step(1 / 30); };
      if (setup === 'running') {
        const plate = I.all().find((it) => it.type === 'plate' && it.place.at === 'slot' && it.place.store === 'plates');
        if (!mw.door.isOpen) mw.door.toggle();
        run(0.8);
        L.view(plate).take(); run(0.1);
        I.move(plate, { at: 'slot', store: 'microwave', slot: 0 }); L.view(plate).refresh?.(); run(0.1);
        mw.door.toggle(); run(0.8);
        mw.preset = 0; mw.draw();
        mw.press(); run(1.2);
      } else {
        run(5.5);
      }
      player.spawn(eye[0], eye[1], -Math.PI / 2); player.pos.y = 0;
      step(0); step(0);
      camera.position.set(eye[0], eye[2], eye[1]); player.eyeY = eye[2]; camera.rotation.x = pitch * Math.PI / 180;
      frame(1 / 60); frame(1 / 60);
      camera.position.set(eye[0], eye[2], eye[1]); camera.rotation.x = pitch * Math.PI / 180;
      renderer.render(scene, camera);
      const plate = I.occupant({ at: 'slot', store: 'microwave', slot: 0 });
      return { png: renderer.domElement.toDataURL('image/png').split(',')[1], running: mw.running, done: mw.done, left: mw.left,
        plate: !!plate, fov: camera.fov };
    }, [file, setup, eye, result.view.pitch]);
    for (const [file, setup] of [['web-microwave-running', 'running'], ['web-microwave-end', 'end']]) {
      const r = await shoot(file, setup);
      fs.writeFileSync(`${out}/${file}.png`, Buffer.from(r.png, 'base64'));
      summary[file] = { running: r.running, done: r.done, left: r.left, plate: r.plate, fov: r.fov };
    }
    fs.writeFileSync(`${out}/web-summary.json`, JSON.stringify(summary, null, 2) + '\n');
    console.log('MICROWAVE_WEB_OK ' + JSON.stringify(summary));
  } finally { await browser.close(); }
})().catch((e) => { console.error(e); process.exit(1); });
