// #2892: the web half of the dishwasher comparison: the door down and the lower rack out with two plates in it, and the
// shut machine running (its LED and the red spot on the floor). Each view stands `back` m out from the target along the
// machine's front, as test_dishwasher.py's pictures do (eye 1.6 m above the floor, looking at it).
//   tools/browsertest.sh node tools/unreal-engine/tests/dishwasher-web.cjs http://localhost:PORT OUT
const fs = require('node:fs'), path = require('node:path');
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const [site, out] = process.argv.slice(2);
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
    await p.waitForFunction(() => !!window.__app?.renderer && !!window.__app?.dishProg, null, { polling: 500, timeout: 600000 });
    await p.evaluate(() => window.__app.renderer.setAnimationLoop(null));
    await p.waitForLoadState('load', { timeout: 120000 });
    const shoot = (setup) => p.evaluate((setup) => {
      const A = __app, I = A.life.items, D = A.dishProg, door = D.door, [lower] = door.racks, { camera, player, renderer, scene, step, frame } = A;
      const run = (s) => { for (let t = 0; t < s; t += 1 / 30) step(1 / 30); };
      const V = camera.position.constructor;
      const anchor = (store, k) => A.life.anchors.get(store)(k).getWorldPosition(new V());
      const plates = I.all().filter((it) => it.type === 'plate').sort((a, b) => a.id.localeCompare(b.id)).slice(0, 2);
      door.toggle(); run(1.0); lower.toggle(); run(0.8);
      plates.forEach((it, k) => { I.set(it, { clean: 'dirty' }); I.move(it, { at: 'slot', store: 'dwLower', slot: k }, { ignoreShut: true }); });
      run(0.2);
      let target, back = 1.2;
      const n = lower.normal;
      if (setup === 'rack') target = anchor('dwLower', 0);
      else { for (const o of [lower, door]) { o.isOpen = false; o.t = 0; o.pose(0); } run(0.2); D.start(); run(1.2); target = D.where().setY(D.spot.position.y + 0.45); back = 0.9; }
      const eye = [target.x + n.x * back, 1.6, target.z + n.z * back];
      player.spawn(eye[0], eye[2], 0); step(0); step(0);
      const look = () => { camera.position.set(...eye); camera.lookAt(target); };
      look(); frame(1 / 60); frame(1 / 60); look();
      renderer.render(scene, camera);
      return { png: renderer.domElement.toDataURL('image/png').split(',')[1], eye, target: target.toArray(), programme: D.save(),
        plates: plates.map((it) => ({ id: it.id, clean: it.clean, place: it.place })) };
    }, setup);
    for (const setup of ['rack', 'running']) {
      await p.reload({ waitUntil: 'commit' });
      await p.waitForFunction(() => !!window.__app?.renderer && !!window.__app?.dishProg, null, { polling: 500, timeout: 600000 });
      await p.evaluate(() => window.__app.renderer.setAnimationLoop(null));
      const r = await shoot(setup);
      fs.writeFileSync(`${out}/web-dishwasher-${setup}.png`, Buffer.from(r.png, 'base64'));
      delete r.png;
      summary[setup] = r;
    }
    fs.writeFileSync(`${out}/web-summary.json`, JSON.stringify(summary, null, 2) + '\n');
    console.log('DISHWASHER_WEB_OK');
  } finally { await browser.close(); }
})().catch((e) => { console.error(e); process.exit(1); });
