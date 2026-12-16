// #2908 (after #2653): the web's hand washing, drying and the kitchen towel on the oven door from the same eye as test_handwash.py's Unreal pictures (its result.json `poses`:
// the camera in Unreal cm and degrees). Unreal (x, y, z) cm = web (x, z, y) m x 100; Unreal yaw Y looks along web (cos Y, sin Y)
// in (x, z), i.e. the web's camera yaw atan2(-cos Y, -sin Y); the pitch is the same angle.
//   python3 -m http.server 8873 &   (repository root)
//   tools/browsertest.sh node docs/verification/2908/web-shots.cjs <result.json> <out dir>
const fs = require('fs');
const path = require('path');
const kit = require('../../../tools/testkit.cjs');

const [resultFile, outDir] = process.argv.slice(2);
const { poses } = JSON.parse(fs.readFileSync(resultFile, 'utf8'));
fs.mkdirSync(outDir, { recursive: true });

(async () => {
  const browser = await kit.launch();
  try {
    const { page } = await kit.open(browser, 'http://localhost:8873/?shot&time=13&snow=0&rain=0');
    await kit.skipNameDialog(page);
    for (const [name, pose] of Object.entries(poses)) {
      const kind = name.endsWith('wash') ? 'wash' : name.endsWith('kitchen-towel') ? 'look' : 'dry';
      const info = await page.evaluate(({ pose, kind }) => {
        const app = window.__app, [x, z, y] = pose.cm.map((v) => v / 100), rad = Math.PI / 180;
        const yaw = Math.atan2(-Math.cos(pose.yaw * rad), -Math.sin(pose.yaw * rad));
        app.player.spawn(x, z, yaw);
        app.camera.rotation.set(pose.pitch * rad, yaw, 0, 'YXZ');
        const near = (p) => Math.hypot(p[0] - x, p[2] - z);
        if (kind === 'look') { app.handWash.reset(); return { look: true }; }
        if (kind === 'wash') {
          const tap = app.taps.filter((t) => !t.spec.shower).sort((a, b) => near(a.spec.pos) - near(b.spec.pos))[0];
          if (!tap.isOpen) tap.toggle();
          app.handWash.reset();
          return { tap: tap.name, ok: app.handWash.wash(tap) };
        }
        const towels = app.world.furnitureTargets.filter((t) => t.kind === 'towel');
        const where = (t) => { const v = t.object.getWorldPosition(new t.object.position.constructor()); return [v.x, v.y, v.z]; };
        const t = towels.sort((a, b) => near(where(a)) - near(where(b)))[0];
        app.handWash.reset(); app.handWash.wet = 60;
        return { towel: t.name, ok: app.handWash.dry(t) };
      }, { pose, kind });
      console.log(name, JSON.stringify(info));
      await page.waitForTimeout(kind === 'wash' ? 900 : kind === 'look' ? 300 : 600);
      const file = path.join(outDir, name.replace('unreal', 'web') + '.png');
      await kit.shot(page, file, { frames: 4, viewport: { width: 960, height: 600 } });
      console.log('saved', file);
    }
  } finally { await browser.close(); }
})();
