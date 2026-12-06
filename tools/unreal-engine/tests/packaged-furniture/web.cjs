// #2649: a separate web client of the same local Worker. Loads the site with &cloud=<worker>, lets the web's own
// Rearrange sync read the shared layout (no state is injected), waits for a revision, reports the wardrobe plant's pose
// and the round bedroom rug's textile and photographs both from the Unreal sessions' eyes (72° vertical field of view).
//   tools/browsertest.sh node web.cjs <site> <worker> <min revision> <out dir> <label>
const fs = require('fs');
const path = require('path');
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');

const [SITE, WORKER, MIN, OUT, LABEL] = process.argv.slice(2);
const PLANT = 'f-zzplant-0-0.37-11.4-0-0', RUG = 'f-rug-1-1.65-2.25-0-0';
// Unreal save places (cm, degrees) of run.sh's plant and rug sessions; the eye is 162 cm above the floor (#2648).
const views = { plant: { at: [223, 995, 0], pitch: -33, yaw: 142.07 }, rug: { at: [235, 320, 325], pitch: -53.6, yaw: 233.62 } };
fs.mkdirSync(OUT, { recursive: true });

(async () => {
  const browser = await chromium.launch({ headless: true, executablePath: process.env.CHROME_PATH,
    args: ['--no-sandbox', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
  const page = await browser.newPage({ viewport: { width: 1280, height: 720 }, deviceScaleFactor: 1 });
  await page.goto(`${SITE}/?test=lazy&shot&month=6&day=15&freeze&weather=clear&mess=0&time=14&at=2.2,9.9,0,0,0&cloud=${encodeURIComponent(WORKER)}`,
    { waitUntil: 'domcontentloaded' });
  let state = null;
  for (let i = 0; i < 600; i++) {
    await new Promise((r) => setTimeout(r, 250));
    state = await page.evaluate(() => { const R = window.__app?.rearrange; return R && window.__app.renderer ? { revision: R.state.revision, url: R.url } : null; });
    if (state && state.revision >= Number(MIN)) break;
  }
  if (!state || state.revision < Number(MIN)) throw Error(`web never reached revision ${MIN}: ${JSON.stringify(state)}`);
  await page.evaluate(() => { const R = window.__app.rearrange; clearInterval(R.timer); window.__app.renderer.setAnimationLoop(null); });
  await page.addStyleTag({ content: '* { visibility: hidden !important; } canvas.lunden-view { visibility: visible !important; }' });
  await page.evaluate(() => window.__app.renderer.domElement.classList.add('lunden-view'));
  const seen = await page.evaluate(({ PLANT, RUG }) => {
    const R = window.__app.rearrange, plant = R.byId.get(PLANT), rug = R.materialPieces.find((p) => p.id === RUG);
    plant.object.updateMatrixWorld(true);
    const e = plant.object.matrixWorld.elements;
    return {
      url: R.url, revision: R.state.revision, plantState: R.state.pieces[PLANT] ?? null, rugState: R.state.materials?.[RUG] ?? null,
      plantWorldCm: [e[12] * 100, e[14] * 100, e[13] * 100], plantYawDeg: Math.atan2(e[8], e[10]) * 180 / Math.PI,
      rugShown: rug.object.userData.materialSurfaces.find((s) => s.id === 'textile').choice,
    };
  }, { PLANT, RUG });
  for (const [name, v] of Object.entries(views)) {
    await page.evaluate(({ v }) => {
      const app = window.__app, r = Math.PI / 180, [x, y, floor] = v.at, eye = floor + 162;
      const f = [Math.cos(v.pitch * r) * Math.cos(v.yaw * r), Math.cos(v.pitch * r) * Math.sin(v.yaw * r), Math.sin(v.pitch * r)];
      app.player.pos.set(x / 100, floor / 100, y / 100); app.step(0);
      app.camera.fov = 72; app.camera.updateProjectionMatrix();
      app.camera.position.set(x / 100, eye / 100, y / 100);
      app.camera.lookAt(x / 100 + f[0], eye / 100 + f[2], y / 100 + f[1]);
      app.camera.updateMatrixWorld(true);
      app.testMode.setFull(true);
      app.detail().last.set(1e9, 0, 0); app.detail().update(app.camera);
      app.testMode.draw();
    }, { v });
    await page.screenshot({ path: path.join(OUT, `web-${LABEL}-${name}.png`), timeout: 120000 });
    await page.evaluate(() => window.__app.testMode.setFull(false));
  }
  fs.writeFileSync(path.join(OUT, `web-${LABEL}.json`), JSON.stringify(seen, null, 2) + '\n');
  console.log(JSON.stringify(seen));
  await browser.close();
})().catch((e) => { console.error(e); process.exit(1); });
