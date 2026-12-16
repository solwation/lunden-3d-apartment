// #2894: the web's pour mid-way (k = 0.5 of src/watering.js waterPlant's animate) as test_watering.py's pour-mid picture:
// the player stands at test_watering.py's LUNDEN_2894_VIEW `player` pose (Unreal cm, pitch and yaw in degrees) holding the
// can, and the picture is taken from its `eye` towards `at` with a 70° horizontal view at 960 x 600.
// Unreal (x, y, z) cm = web (x, z, y) m x 100; Unreal yaw 0 looks along web +x, 90 along web +z.
//   python3 -m http.server 8872 &   (repository root)
//   tools/browsertest.sh node docs/verification/2894/web-shots.cjs <out dir> <plant id> px py pz pitch yaw ex ey ez ax ay az
const path = require('path');
const kit = require('../../../tools/testkit.cjs');

const [outDir, plantId, ...nums] = process.argv.slice(2);
const [px, py, pz, pitch, yaw, ex, ey, ez, ax, ay, az] = nums.map(Number);

(async () => {
  const browser = await kit.launch();
  try {
    const { page } = await kit.open(browser, 'http://localhost:8872/?shot&time=13&snow=0&rain=0');
    await kit.skipNameDialog(page);
    const info = await page.evaluate((a) => {
      const app = window.__app, L = app.life, W = app.watering, cam = app.camera, r = app.renderer, render = r.render.bind(r);
      const web = (x, y, z) => [x / 100, z / 100, y / 100], d2r = Math.PI / 180;
      const plant = W.plants.find((p) => p.id === a.plantId);
      const can = L.create('wateringCan', { at: 'world', pos: web(a.px, a.py, 0), yaw: 0 });
      L.items.get(can).amount = 1000;
      L.view(can).take();
      const pose = () => {
        cam.position.set(...web(a.px, a.py, a.pz));
        const c = Math.cos(a.pitch * d2r);
        cam.lookAt(cam.position.x + c * Math.cos(a.yaw * d2r), cam.position.y + Math.sin(a.pitch * d2r), cam.position.z + c * Math.sin(a.yaw * d2r));
        cam.updateMatrixWorld(true);
      };
      const shot = new cam.constructor(2 * Math.atan(Math.tan(35 * d2r) * 600 / 960) / d2r, 960 / 600, 0.01, 500);
      shot.position.set(...web(a.ex, a.ey, a.ez)); shot.lookAt(...web(a.ax, a.ay, a.az)); shot.updateMatrixWorld(true);
      pose();
      const started = L.run(plant.target);
      const job = L.runner.job;
      L.runner.update = () => {}; // (frozen mid-pour)
      r.render = (scene, c) => {
        if (c !== cam || !job) return render(scene, c);
        pose(); job.def.animate(job.ctx, 0.5, job);
        return render(scene, shot);
      };
      return { started: !!started, job: job?.def.id ?? null, stream: W.stream.visible };
    }, { plantId, px, py, pz, pitch, yaw, ex, ey, ez, ax, ay, az });
    console.log(JSON.stringify(info));
    const file = path.join(outDir, 'web-pour-mid.png');
    await kit.shot(page, file, { frames: 4, viewport: { width: 960, height: 600 } });
    console.log('saved', file);
  } finally { await browser.close(); }
})();
