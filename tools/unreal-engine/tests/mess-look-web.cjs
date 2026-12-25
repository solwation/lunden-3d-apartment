// #2900: the web half of test_mess_look.py's pictures. Reads its result.json (Unreal cm) and puts the same dust tuft and
// bite crumbs in the web's Mess, then renders the same views at the same size (480 x 300, 60-degree horizontal view):
// "dust-floor" (eye 5 cm east and south and 1.2 m over the tuft, laid on the floor finish's top: `lift`) and "bite-crumb-table" (eye 55 cm west, 55 cm south and
// 60 cm over the dining table's middle, with the bites' crumbs that landed on a top).
//   tools/browsertest.sh node tools/unreal-engine/tests/mess-look-web.cjs http://localhost:PORT OUT RESULT.json
const fs = require('node:fs'), path = require('node:path');
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const [site, out, resultPath] = process.argv.slice(2);
const result = JSON.parse(fs.readFileSync(resultPath, 'utf8'));
const web = ([X, Y, Z]) => [X / 100, Z / 100, Y / 100];
const W = 480, H = 300;
(async () => {
  fs.mkdirSync(out, { recursive: true });
  const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH, args: ['--no-sandbox', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] }), summary = {};
  try {
    const ctx = await browser.newContext({ viewport: { width: W, height: H }, deviceScaleFactor: 1 });
    const p = await ctx.newPage();
    await p.route('https://cdn.jsdelivr.net/npm/three@0.170.0/**', r => {
      const f = path.join(process.env.HOME, '.cache/three-0.170.0', r.request().url().split('three@0.170.0/')[1]);
      return fs.existsSync(f) ? r.fulfill({ path: f, contentType: 'text/javascript' }) : r.abort();
    });
    p.on('pageerror', (e) => console.error(e.message));
    await p.goto(`${site}/?shot&cloud=&freeze&time=13&year=2026&month=6&day=21&quality=4&res=full&weather=clear&mess=0`, { waitUntil: 'commit' });
    await p.waitForFunction(() => !!window.__app?.renderer && !!window.__app.life?.mess, null, { polling: 500, timeout: 600000 });
    await p.evaluate(() => window.__app.renderer.setAnimationLoop(null));
    await p.waitForLoadState('load', { timeout: 120000 });
    const surfs = { 2: 'table', 3: 'worktop' };
    const crumbs = result.bites.filter((b) => surfs[b.spot?.s]).map((b) => ({ at: web(b.spot.at), surf: surfs[b.spot.s], a: b.spot.a }));
    const views = {
      'dust-floor': { eye: web(result.dust.eye), target: web(result.dust.at) },
      'bite-crumb-table': { eye: web(result.tableView.eye), target: web(result.tableView.at) },
    };
    for (const [setup, view] of Object.entries(views)) {
      const r = await p.evaluate(({ setup, view, dust, crumbs, W, H }) => {
        const A = __app, { camera, player, renderer, scene, step, frame } = A, mess = A.life.mess;
        const V = camera.position.constructor;
        mess.clear();
        let lift = 0;
        if (setup === 'dust-floor') {
          // (src/mess.js dust() lays it at LEVELS[level].floor; the entry level's floor finish is a few mm higher and
          // would hide it, so the picture lays it on the finish's top under the spot, found with a ray)
          const ray = new mess.ray.constructor(new V(dust.at[0], dust.at[1] + 0.5, dust.at[2]), new V(0, -1, 0), 0, 0.6), tops = [];
          scene.traverse((o) => { if (o.isMesh && !o.isInstancedMesh && o.visible) try { for (const h of ray.intersectObject(o, false)) tops.push(h.point.y); } catch { /* (no geometry) */ } });
          lift = Math.max(0, Math.max(...tops, dust.at[1]) - dust.at[1]);
          mess.add('dust', dust.at[0], dust.at[1] + lift, dust.at[2], { amt: dust.amount, surf: 'floor' });
        }
        else for (const c of crumbs) mess.add('crumb', ...c.at, { surf: c.surf, amt: c.a });
        const eye = new V(...view.eye), target = new V(...view.target);
        player.spawn(eye.x, eye.z, eye.y > 2 ? 1 : 0); step(0); step(0);
        const fov = camera.fov;
        const look = () => { camera.position.copy(eye); camera.lookAt(target); camera.fov = 2 * Math.atan(Math.tan(Math.PI / 6) * H / W) * 180 / Math.PI; camera.updateProjectionMatrix(); };
        look(); frame(1 / 60); frame(1 / 60); look();
        renderer.render(scene, camera);
        const png = renderer.domElement.toDataURL('image/png').split(',')[1];
        camera.fov = fov; camera.updateProjectionMatrix();
        return { png, lift, eye: eye.toArray(), target: target.toArray(), spots: mess.spots.map((s) => [s.kind, s.surf, s.x, s.y, s.z, s.amt]) };
      }, { setup, view, dust: { at: web(result.dust.at), amount: result.dust.amount }, crumbs, W, H });
      fs.writeFileSync(`${out}/web-${setup}.png`, Buffer.from(r.png, 'base64'));
      delete r.png;
      summary[setup] = r;
    }
    fs.writeFileSync(`${out}/web-summary.json`, JSON.stringify(summary, null, 2) + '\n');
    console.log('MESS_LOOK_WEB_OK');
  } finally { await browser.close(); }
})().catch((e) => { console.error(e); process.exit(1); });
