// #2898: the web half of the rubbish comparison: the bins under the sink with both doors open and two packages in
// Förpackningar (eye 0.7 m in front of the blue bin, 0.75 m above its base, as test_waste.py's "bin-filled"), and the
// portik's drop-off (eye 2.6 m in front of the middle container, 1.5 m up, as test_waste.py's "dropoff").
//   tools/browsertest.sh node tools/unreal-engine/tests/waste-web.cjs http://localhost:PORT OUT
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
    await p.waitForFunction(() => !!window.__app?.renderer && window.__app.world?.lids?.some((l) => l.bins) && !!window.__app.dropoff, null, { polling: 500, timeout: 600000 });
    await p.evaluate(() => window.__app.renderer.setAnimationLoop(null));
    await p.waitForLoadState('load', { timeout: 120000 });
    for (const setup of ['bin-filled', 'dropoff']) {
      const r = await p.evaluate((setup) => {
        const A = __app, { camera, player, renderer, scene, step, frame } = A;
        const run = (s) => { for (let t = 0; t < s; t += 1 / 30) step(1 / 30); };
        const V = camera.position.constructor, up = new V(0, 1, 0);
        let eye, target;
        if (setup === 'bin-filled') {
          const sink = A.world.lids.find((l) => l.bins), life = A.life;
          for (const door of [sink, sink.leftDoor]) if (door && !door.isOpen) door.toggle();
          run(1.2);
          const I = life?.items, bin = I?.all().find((it) => it.type === 'binPack');
          if (bin) { I.setAmount(bin, 4); I.set(bin, { parts: [{ type: 'package', amount: 2 }] }); life.sync?.(); }
          const b = sink.bins[0], front = new V(0, 0, 1).applyAxisAngle(up, b.yaw);
          target = b.pos.clone();
          eye = b.pos.clone().addScaledVector(front, 0.7).add(new V(0, 0.75, 0));
        } else {
          const g = A.dropoff.object, front = new V(0, 0, 1).applyQuaternion(g.getWorldQuaternion(new camera.quaternion.constructor()));
          target = g.position.clone().add(new V(0, 0.6, 0));
          eye = g.position.clone().addScaledVector(front, 2.6).add(new V(0, 1.5, 0));
        }
        player.spawn(eye.x, eye.z, 0); step(0); step(0);
        const fov = camera.fov;
        const look = () => { camera.position.copy(eye); camera.lookAt(target); camera.fov = 2 * Math.atan(Math.tan(Math.PI / 6) * 600 / 960) * 180 / Math.PI; camera.updateProjectionMatrix(); };
        look(); frame(1 / 60); frame(1 / 60); look();
        renderer.render(scene, camera);
        const png = renderer.domElement.toDataURL('image/png').split(',')[1];
        camera.fov = fov; camera.updateProjectionMatrix();
        return { png, eye: eye.toArray(), target: target.toArray() };
      }, setup);
      fs.writeFileSync(`${out}/web-${setup}.png`, Buffer.from(r.png, 'base64'));
      delete r.png;
      summary[setup] = r;
    }
    fs.writeFileSync(`${out}/web-summary.json`, JSON.stringify(summary, null, 2) + '\n');
    console.log('WASTE_WEB_OK');
  } finally { await browser.close(); }
})().catch((e) => { console.error(e); process.exit(1); });
