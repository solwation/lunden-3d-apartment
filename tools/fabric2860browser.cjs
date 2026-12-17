// #2860: the web's view of the same upholstery choices the Unreal test saved (tools/unreal-engine/tests/test_furniture_upholstery.py).
// Reads the Unreal upholstery.json (cameras in Unreal centimetres, the surfaces the aim selected) and applies the same
// choices through the web's own Rearrange.apply, then photographs each view from the same eye and direction.
//   tools/browsertest.sh node tools/fabric2860browser.cjs http://localhost:8648 <upholstery.json> <out dir> [view prefix]
const fs = require('fs');
const path = require('path');
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');

const [BASE = 'http://localhost:8648', RESULT, OUT = '/tmp/fabric2860', ONLY = ''] = process.argv.slice(2);
const result = JSON.parse(fs.readFileSync(RESULT, 'utf8'));
fs.mkdirSync(OUT, { recursive: true });
const SOFA = 'f-sofa-0-4.09-11.615-0-0/textile', ARMCHAIR = 'f-armchair-0-0.78-8.38-0-0/textile', DUVET = 'f-bed-1-4.35-2.55-0-0/linen-duvet';
const start = { [SOFA]: 'upholstery-olive', [DUVET]: 'upholstery-check', [ARMCHAIR]: 'upholstery-charcoal' };
const sofa = result.selected.sofa, bed = result.selected.bed;
const views = {
  'sofa-accepted': start,
  'sofa-preview': { ...start, [sofa]: 'upholstery-stripe' },
  'sofa-saved': { ...start, [sofa]: 'upholstery-stripe' },
  'bed-saved': { ...start, [sofa]: 'upholstery-stripe', [bed]: 'upholstery-charcoal' },
};
if (result.selected.curtain) { // the curtains' gardin catalogue (later part of #2860)
  const saved = { ...start, [sofa]: 'upholstery-stripe', [bed]: 'upholstery-charcoal' };
  views['curtain-preview'] = { ...saved, [result.selected.curtain]: 'curtain-stripe' };
  views['curtain-saved'] = { ...saved, [result.selected.curtain]: 'curtain-sage' };
}
if (result.selected.patio) { // the patio's surfaces, bound at run time in Unreal (#2860); replayed as Sand in step 1
  const saved = { ...views['curtain-saved'], [result.selected.patio]: 'upholstery-sand' };
  views['patio-preview'] = { ...saved, [result.selected.patio]: 'upholstery-stripe' };
  views['patio-accepted'] = saved;
}
for (const name of Object.keys(views)) if (!name.startsWith(ONLY)) delete views[name];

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
      const materials = {};
      for (const [key, choice] of Object.entries(choices)) {
        const [id, surface] = key.split('/');
        (materials[id] ??= {})[surface] = { choice, revision };
      }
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
      const out = {};
      for (const key of Object.keys(choices)) {
        const [id, surface] = key.split('/'), piece = [...R.pieces, ...(R.materialPieces ?? [])].find(p => p.id === id);
        out[key] = piece?.object.userData.materialSurfaces?.find(s => s.id === surface)?.choice ?? null;
      }
      return out;
    }, { choices, camera });
    for (const [id, choice] of Object.entries(choices))
      if (shown[name][id] !== choice) throw Error(`${name}: ${id} shows ${shown[name][id]}, not ${choice}`);
    await page.screenshot({ path: path.join(OUT, `web-${name}.png`), timeout: 120000 });
    await page.evaluate(() => window.__app.testMode.setFull(false));
    console.log('saved', name, JSON.stringify(shown[name]));
  }
  fs.writeFileSync(path.join(OUT, 'web-upholstery.json'), JSON.stringify(shown, null, 2) + '\n');
  await browser.close();
})().catch((e) => { console.error(e); process.exit(1); });
