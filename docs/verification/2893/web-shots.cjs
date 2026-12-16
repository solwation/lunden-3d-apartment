// #2893: the web's window-board pot, dry and watered through the web's own Watering.load, from test_watering.py's Unreal
// camera: Unreal cm (x, y, z) = web m (x, z, y) x 100; the camera stands (0, ∓110, +60) cm from the pot's centre (from the
// room), i.e. web (0, +0.6, ∓1.1) m, with its 48° horizontal view at 960 x 600.
//   python3 -m http.server 8872 &   (repository root)
//   tools/browsertest.sh node docs/verification/2893/web-shots.cjs <measurements.json> <out dir> [sill id]
const fs = require('fs');
const path = require('path');
const kit = require('../../../tools/testkit.cjs');

const [measurements, outDir, only] = process.argv.slice(2);
const plants = JSON.parse(fs.readFileSync(measurements, 'utf8')).interaction.watering.plants;
const pot = plants.find((p) => (only ? p.id === only : p.id.startsWith('sill:') && p.centreCm[2] < 250));
fs.mkdirSync(outDir, { recursive: true });

(async () => {
  const browser = await kit.launch();
  try {
    const { page } = await kit.open(browser, 'http://localhost:8872/?shot&time=13&snow=0&rain=0');
    await kit.skipNameDialog(page);
    await page.evaluate(() => {
      const app = window.__app, r = app.renderer, render = r.render.bind(r);
      r.render = (scene, cam) => {
        if (window.__pose && cam === app.camera) {
          const [s, e] = window.__pose;
          cam.position.set(...e); cam.lookAt(...s); cam.fov = 31.1; cam.aspect = 960 / 600; cam.updateProjectionMatrix(); cam.updateMatrixWorld();
        }
        return render(scene, cam);
      };
    });
    const [x, y, z] = pot.centreCm.map((v) => v / 100), back = y > 6 ? -1.1 : 1.1;
    await page.evaluate((pose) => { window.__pose = pose; }, [[x, z, y], [x, z + 0.6, y + back]]);
    for (const wet of [false, true]) {
      await page.evaluate((ids) => window.__app.watering.load(ids), wet ? [pot.id] : []);
      const file = path.join(outDir, `web-sill-${wet ? 'wet' : 'dry'}.png`);
      await kit.shot(page, file, { frames: 4, viewport: { width: 960, height: 600 } });
      console.log('saved', file, pot.id);
    }
  } finally { await browser.close(); }
})();
