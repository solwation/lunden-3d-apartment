// #2860: the web's view of the long pile the Unreal test saved (tools/unreal-engine/tests/test_furniture_fabric.py step 6).
// Reads the Unreal fabric.json (cameras in Unreal centimetres), applies the same textile and Lugg choices through the web's
// own Rearrange.apply (which also lifts what stands on the rug) and photographs each view from the same eye and direction.
//   tools/browsertest.sh node tools/fabric2860pile.cjs http://localhost:8860 <fabric.json> <out dir>
const fs = require('fs');
const path = require('path');
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');

const [BASE = 'http://localhost:8860', RESULT, OUT = '/tmp/fabric2860pile'] = process.argv.slice(2);
const result = JSON.parse(fs.readFileSync(RESULT, 'utf8'));
fs.mkdirSync(OUT, { recursive: true });
// Each Unreal picture's surfaces: { rug: [textile, pile] } at that point of the test.
const LIVING = 'f-rug-0-3.9-10.6-0-0', BATH = 'f-rug-0-1.4-7.13-0-0', ZIGZAG = 'f-rug-1-4.34-2.44-0-0';
const start = { [LIVING]: ['rug-stripe', 'original'], [BATH]: ['rug-check', 'original'], [ZIGZAG]: ['rug-lightgrey', 'original'] };
const views = {
  'living-saved': { ...start, [LIVING]: ['rug-stripe', 'original'] },
  'living-longpile-preview': { ...start, [LIVING]: ['rug-stripe', 'pile-long'] },
  'living-tall-saved': { ...start, [LIVING]: ['rug-longpile-bluegrey', 'original'] },
  'zigzag-longpile-shared': { ...start, [LIVING]: ['rug-longpile-bluegrey', 'original'], [ZIGZAG]: ['rug-lightgrey', 'pile-long'] },
};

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
  // Only the 3D view: dialogs and HUD would cover the rugs.
  await page.addStyleTag({ content: '* { visibility: hidden !important; } canvas.lunden-view { visibility: visible !important; }' });
  await page.evaluate(() => window.__app.renderer.domElement.classList.add('lunden-view'));
  const shown = {};
  for (const [name, choices] of Object.entries(views)) {
    const camera = result.cameras[name + '.png'];
    if (!camera) throw Error('No Unreal camera for ' + name);
    shown[name] = await page.evaluate(({ choices, camera }) => {
      const app = window.__app, R = app.rearrange, revision = R.state.revision + 1;
      const materials = Object.fromEntries(Object.entries(choices).map(([id, [textile, pile]]) =>
        [id, { textile: { choice: textile, revision }, pile: { choice: pile, revision } }]));
      R.apply({ revision, pieces: {}, materials, materialVersion: 1 });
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
      // what stands higher than in the first (all short pile) view: the web's reconcileRugSupport
      const heights = Object.fromEntries(R.pieces.map(p => [p.id, p.object.matrixWorld.elements[13]]));
      window.__pileBase ??= heights;
      const rose = Object.fromEntries(Object.entries(heights).filter(([id, y]) => Math.abs(y - window.__pileBase[id]) > 1e-3)
        .map(([id, y]) => [id, Math.round((y - window.__pileBase[id]) * 1e5) / 1e3]));
      return { rose, ...Object.fromEntries(R.pieces.filter(p => p.item?.type === 'rug')
        .map(p => [p.id, p.object.userData.materialSurfaces.map(s => s.choice)])) };
    }, { choices, camera });
    for (const [id, choice] of Object.entries(choices))
      if (shown[name][id].join() !== choice.join()) throw Error(`${name}: ${id} shows ${shown[name][id]}, not ${choice}`);
    await page.screenshot({ path: path.join(OUT, `web-${name}.png`), timeout: 120000 });
    await page.evaluate(() => window.__app.testMode.setFull(false));
    console.log('saved', name, JSON.stringify(shown[name]));
  }
  fs.writeFileSync(path.join(OUT, 'web-pile.json'), JSON.stringify(shown, null, 2) + '\n');
  await browser.close();
})().catch((e) => { console.error(e); process.exit(1); });
