// #2650: the web's soil of the same plants as test_watering.py's Unreal pictures, dry and watered through the web's own
// Watering.load (the shared part's load). Unreal cm (x, y, z) = web m (x, z, y) x 100; the Unreal camera stands
// (+22, -16, +50) cm from the soil, i.e. web (+0.22, +0.50, -0.16) m (under the string shelf's next board (+40, -30, +45)), with its 48° horizontal view at 960 x 600.
//   python3 -m http.server 8872 &   (repository root)
//   tools/browsertest.sh node docs/verification/2650/web-shots.cjs <measurements.json> <out dir>
const fs = require('fs');
const path = require('path');
const kit = require('../../../tools/testkit.cjs');

const [measurements, outDir, only] = process.argv.slice(2); // only: one plant's id (optional)
const plants = JSON.parse(fs.readFileSync(measurements, 'utf8')).interaction.watering.plants;
fs.mkdirSync(outDir, { recursive: true });
const short = (id) => id.split(':')[1];

(async () => {
  const browser = await kit.launch();
  try {
    const { page } = await kit.open(browser, 'http://localhost:8872/?shot&time=13&snow=0&rain=0');
    await kit.skipNameDialog(page);
    // The game moves the camera to the player's eye every frame: pose it just before each render instead.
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
    for (const wet of [false, true]) {
      await page.evaluate((ids) => window.__app.watering.load(ids), wet ? plants.map((p) => p.id) : []);
      for (const p of plants.filter((p) => (only ? p.id === only : p.id.startsWith('thing:') || p === plants[0]))) {
        const [x, y, z] = p.soil[0].centreCm.map((v) => v / 100);
        await page.evaluate((pose) => { window.__pose = pose; }, [[x, z, y], p.id.endsWith(':stringhyllan') ? [x + 0.4, z + 0.45, y - 0.3] : [x + 0.22, z + 0.5, y - 0.16]]);
        const file = path.join(outDir, `web-${wet ? 'wet' : 'dry'}-${plants.indexOf(p)}-${short(p.id)}.png`);
        await kit.shot(page, file, { frames: 4, viewport: { width: 960, height: 600 } });
        console.log('saved', file);
      }
    }
  } finally { await browser.close(); }
})();
