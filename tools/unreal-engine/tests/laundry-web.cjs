// #2891: the web half of the laundry comparison: the basket with its three dirty garments, the washer running with one
// garment inside, the washed garment wet in the open drum and a folded garment on a wardrobe's laundry shelf. Each view
// stands `back` m in front of the target, as test_laundry.py's pictures do (eye 1.6 m above the floor, 2.25 m at the hat
// shelf so its top shows, looking at it).
//   tools/browsertest.sh node tools/unreal-engine/tests/laundry-web.cjs http://localhost:PORT OUT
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
    await p.waitForFunction(() => !!window.__app?.renderer && !!window.__app?.laundry, null, { polling: 500, timeout: 600000 });
    await p.evaluate(() => window.__app.renderer.setAnimationLoop(null));
    await p.waitForLoadState('load', { timeout: 120000 });
    const shoot = (setup) => p.evaluate((setup) => {
      const A = __app, I = A.life.items, L = A.life, W = A.laundry, { camera, player, renderer, scene, step, frame } = A;
      const run = (s) => { for (let t = 0; t < s; t += 1 / 30) step(1 / 30); };
      const clothes = () => I.all().filter((it) => it.type === 'laundryClothes').sort((a, b) => a.id.localeCompare(b.id));
      const washer = W.machines.find((m) => m.kind === 'washer'), anchor = (store, k) => A.life.anchors.get(store)(k).getWorldPosition(new (camera.position.constructor)());
      let target, facing = [1, 0], back = 1.1, floor = 0, eyeY = 1.6;
      if (setup === 'basket') { run(4); target = anchor('laundryBasket', 0); facing = [-1, 0]; back = 1.2; }
      if (setup === 'running' || setup === 'washed') {
        const g = clothes()[0];
        if (!washer.door.isOpen) washer.door.toggle();
        run(0.8);
        I.move(g, { at: 'slot', store: washer.store.id, slot: 0 }); run(0.1);
        if (setup === 'running') { washer.door.toggle(); run(0.8); W.washer.start(); run(1.2); target = W.washer.panel.position.clone(); back = 0.9; }
        else { washer.door.toggle(); run(0.8); W.washer.start(); W.washer.left = 0.05; run(0.3); washer.door.toggle(); run(0.8); target = anchor(washer.store.id, 0); back = 1.0; }
      }
      if (setup === 'shelf') {
        const w = W.wardrobes[0], g = clothes()[0];
        for (const d of w.spec.doors) if (!w.isOpen() && d.toggle) { d.toggle(); run(1.2); }
        I.set(g, { clean: 'clean', moisture: 'dry', machine: { folded: true } });
        I.move(g, { at: 'slot', store: w.store.id, slot: 0 }, { ignoreShut: true }); run(0.2);
        target = anchor(w.store.id, 0); floor = 3.25; back = 0.8; eyeY = 2.25; // (above the hat shelf, to see what lies on it)
        const q = w.root.getWorldQuaternion(new (camera.quaternion.constructor)()), f = new (camera.position.constructor)(0, 0, 1).applyQuaternion(q);
        facing = [f.x, f.z];
      }
      const eye = [target.x + facing[0] * back, floor + eyeY, target.z + facing[1] * back];
      player.spawn(eye[0], eye[2], 0); step(0); step(0);
      const look = () => { camera.position.set(...eye); camera.lookAt(target); };
      look(); frame(1 / 60); frame(1 / 60); look();
      renderer.render(scene, camera);
      return { png: renderer.domElement.toDataURL('image/png').split(',')[1], eye, target: target.toArray(),
        washer: W.washer.save(), garments: clothes().map((g) => ({ id: g.id, clean: g.clean, moisture: g.moisture, folded: !!g.machine?.folded, place: g.place })) };
    }, setup);
    for (const setup of ['basket', 'running', 'washed', 'shelf']) {
      await p.reload({ waitUntil: 'commit' });
      await p.waitForFunction(() => !!window.__app?.renderer && !!window.__app?.laundry, null, { polling: 500, timeout: 600000 });
      await p.evaluate(() => window.__app.renderer.setAnimationLoop(null));
      const r = await shoot(setup);
      fs.writeFileSync(`${out}/web-laundry-${setup}.png`, Buffer.from(r.png, 'base64'));
      delete r.png;
      summary[setup] = r;
    }
    fs.writeFileSync(`${out}/web-summary.json`, JSON.stringify(summary, null, 2) + '\n');
    console.log('LAUNDRY_WEB_OK');
  } finally { await browser.close(); }
})().catch((e) => { console.error(e); process.exit(1); });
