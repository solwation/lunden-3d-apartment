// #2897: the web half of the letterbox comparison: the hatch shut, the hatch folded down with the binoculars inside, and the
// view west over the campus at the binoculars' middle step (fov BINOCULARS.baseFov / 4, without the DOM mask). The eye
// stands 1.1 m in front of the hatch, 1.6 m above the ground, as test_mailbox.py's pictures do.
//   tools/browsertest.sh node tools/unreal-engine/tests/mailbox-web.cjs http://localhost:PORT OUT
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
    await p.waitForFunction(() => !!window.__app?.renderer && window.__app.world?.lids?.some((l) => l.name === 'brevlådans lucka'), null, { polling: 500, timeout: 600000 });
    await p.evaluate(() => window.__app.renderer.setAnimationLoop(null));
    await p.waitForLoadState('load', { timeout: 120000 });
    for (const setup of ['shut', 'open', 'zoom']) {
      const r = await p.evaluate((setup) => {
        const A = __app, { camera, player, renderer, scene, step, frame } = A, lid = A.world.lids.find((l) => l.name === 'brevlådans lucka');
        const run = (s) => { for (let t = 0; t < s; t += 1 / 30) step(1 / 30); };
        const V = camera.position.constructor, hinge = lid.object.getWorldPosition(new V());
        if ((setup !== 'shut') !== lid.isOpen) { lid.toggle(); run(1.0); }
        const target = hinge.clone().setY(hinge.y + 0.23), eye = [hinge.x - 1.1, hinge.y - 1.2 + 1.6, hinge.z];
        const fov = camera.fov;
        player.spawn(eye[0], eye[2], 0); step(0); step(0);
        const look = () => { camera.position.set(...eye); camera.lookAt(setup === 'zoom' ? new V(hinge.x - 30, hinge.y + 2, hinge.z) : target); if (setup === 'zoom') { camera.fov = 72 / 4; camera.updateProjectionMatrix(); } };
        look(); frame(1 / 60); frame(1 / 60); look();
        renderer.render(scene, camera);
        const png = renderer.domElement.toDataURL('image/png').split(',')[1];
        camera.fov = fov; camera.updateProjectionMatrix();
        return { png, eye, hinge: hinge.toArray(), open: lid.isOpen, t: lid.t };
      }, setup);
      fs.writeFileSync(`${out}/web-mailbox-${setup}.png`, Buffer.from(r.png, 'base64'));
      delete r.png;
      summary[setup] = r;
    }
    fs.writeFileSync(`${out}/web-summary.json`, JSON.stringify(summary, null, 2) + '\n');
    console.log('MAILBOX_WEB_OK');
  } finally { await browser.close(); }
})().catch((e) => { console.error(e); process.exit(1); });
