// #2652: the web's double bed made and rumpled from test_bedcare.py's Unreal camera, through the web's own BedCare
// (unit.apply(false) is what a rest's rest.onBegin does; apply(true) is makeBed's commit). Unreal cm (X, Y, Z) =
// web m (x, z, y) x 100; Unreal's 48° horizontal view at 960 x 600 is a 31.1° vertical view.
//   python3 -m http.server 8872 &   (repository root)
//   tools/browsertest.sh node docs/verification/2652/web-shots.cjs <unreal result.json> <out dir>
const fs = require('fs');
const path = require('path');
const kit = require('../../../tools/testkit.cjs');

const [resultFile, outDir] = process.argv.slice(2);
const { camera } = JSON.parse(fs.readFileSync(resultFile, 'utf8'));
const web = ([X, Y, Z]) => [X / 100, Z / 100, Y / 100];
fs.mkdirSync(outDir, { recursive: true });

(async () => {
  const browser = await kit.launch();
  try {
    const { page } = await kit.open(browser, 'http://localhost:8872/?shot&time=13&snow=0&rain=0');
    await kit.skipNameDialog(page);
    await page.evaluate(([eye, at]) => {
      const app = window.__app, r = app.renderer, render = r.render.bind(r);
      r.render = (scene, cam) => {
        if (cam === app.camera) {
          cam.position.set(...eye); cam.lookAt(...at); cam.fov = 31.1; cam.aspect = 960 / 600; cam.updateProjectionMatrix(); cam.updateMatrixWorld();
        }
        return render(scene, cam);
      };
    }, [web(camera.eye), web(camera.at)]);
    for (const [name, made] of [['web-bed-made', true], ['web-bed-rumpled', false]]) {
      const id = await page.evaluate((made) => {
        const unit = window.__app.bedCare.units.find((u) => u.id.startsWith('f-bed-'));
        unit.apply(made);
        return unit.id;
      }, made);
      const file = path.join(outDir, name + '.png');
      await kit.shot(page, file, { frames: 4, viewport: { width: 960, height: 600 } });
      console.log('saved', file, id);
    }
  } finally { await browser.close(); }
})();
