// #2647: the web's view of the same rearrangement the Unreal test made (tools/unreal-engine/tests/test_furniture_rearrange.py).
// Reads the Unreal result.json (cameras and accepted poses in Unreal centimetres), applies the same poses through the
// web's own Rearrange.apply and photographs each view from the same eye and direction (72° vertical field of view).
//   tools/browsertest.sh node tools/rearrange2647browser.cjs http://localhost:8647 <result.json> <out dir>
const fs = require('fs');
const path = require('path');
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');

const [BASE = 'http://localhost:8647', RESULT, OUT = '/tmp/rearrange2647'] = process.argv.slice(2);
const result = JSON.parse(fs.readFileSync(RESULT, 'utf8'));
fs.mkdirSync(OUT, { recursive: true });
// Unreal (x, y, z) cm is web (x, z, y) m; the quaternion's axial vector is reflected (FurniturePose.AppendUnrealRow).
const webPose = (p) => ({ pos: [p[0] / 100, p[2] / 100, p[1] / 100], quat: [-p[3], -p[5], -p[4], p[6]] });

(async () => {
  const browser = await chromium.launch({ headless: true, executablePath: process.env.CHROME_PATH,
    args: ['--no-sandbox', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
  const page = await browser.newPage({ viewport: { width: 1280, height: 720 }, deviceScaleFactor: 1 });
  await page.goto(`${BASE}/?test=lazy&shot&month=6&day=15&freeze&weather=clear&mess=0&time=14&at=3.8,10.0,0,0,0`, { waitUntil: 'domcontentloaded' });
  for (let i = 0; i < 300; i++) {
    await new Promise((r) => setTimeout(r, 200));
    if (await page.evaluate(() => !!window.__app?.rearrange?.pieces && !!window.__app?.renderer)) break;
  }
  await page.evaluate(() => { const R = window.__app.rearrange; clearInterval(R.timer); R.url = null; window.__app.renderer.setAnimationLoop(null); });
  // Only the 3D view: dialogs and HUD would cover the furniture.
  await page.addStyleTag({ content: '* { visibility: hidden !important; } canvas.lunden-view { visibility: visible !important; }' });
  await page.evaluate(() => window.__app.renderer.domElement.classList.add('lunden-view'));
  const views = [
    ['painting-before', {}], ['painting-after', { 'f-painting-0-5.5-11.35-0-0': result.painting.placed }],
    ['painting-after-same', {}], ['bench-before', {}], ['bench-after', result.group.placed], ['bench-after-same', {}],
  ];
  const poses = {};
  for (const [name, moved] of views) {
    const camera = result.images[name + '.png'];
    const pieces = Object.fromEntries(Object.entries(moved).map(([id, p]) => [id, webPose(p)]));
    poses[name] = await page.evaluate(({ pieces, camera }) => {
      const app = window.__app, R = app.rearrange, revision = R.state.revision + 1;
      // Views are taken in order, so each layout keeps the earlier moves (as the Unreal test's layout did).
      R.apply({ revision, pieces: Object.fromEntries(Object.entries(pieces).map(([id, p]) => [id, { ...p, revision }])) });
      const [x, y, z] = camera.eye, [fx, fy, fz] = camera.forward;
      app.player.pos.set(x / 100, 0, y / 100);
      app.step(0);
      app.camera.fov = 72; app.camera.updateProjectionMatrix();
      app.camera.position.set(x / 100, z / 100, y / 100);
      app.camera.lookAt(x / 100 + fx, z / 100 + fz, y / 100 + fy);
      app.camera.updateMatrixWorld(true);
      app.testMode.setFull(true);
      app.detail().last.set(1e9, 0, 0); app.detail().update(app.camera);
      app.testMode.draw();
      const of = (id) => { const p = R.byId.get(id).object, v = p.getWorldPosition(new p.position.constructor());
        return v.toArray().map((n) => Math.round(n * 10000) / 10000); };
      const screen = (id) => { const o = R.byId.get(id).object, v = o.getWorldPosition(new o.position.constructor()).project(app.camera);
        return [Math.round(v.x * 1000) / 1000, Math.round(v.y * 1000) / 1000, v.z < 1]; };
      return { revision: R.state.revision, camera: app.camera.position.toArray(), onScreen: { painting: screen('f-painting-0-5.5-11.35-0-0'), bench: screen('f-byas-0-4.25-8.01-0-0') },
        painting: of('f-painting-0-5.5-11.35-0-0'), bench: of('f-byas-0-4.25-8.01-0-0'), tv: of('f-tv-0-4.25-8-0-0') };
    }, { pieces, camera });
    await page.screenshot({ path: path.join(OUT, `web-${name}.png`), timeout: 120000 });
    await page.evaluate(() => window.__app.testMode.setFull(false));
    console.log('saved', name, JSON.stringify(poses[name]));
  }
  fs.writeFileSync(path.join(OUT, 'web-poses.json'), JSON.stringify(poses, null, 2) + '\n');
  await browser.close();
})().catch((e) => { console.error(e); process.exit(1); });
