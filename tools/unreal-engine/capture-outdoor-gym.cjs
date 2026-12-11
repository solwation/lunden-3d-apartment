// #2686: web reference pictures of the outdoor gym for the Unreal comparison (test_outdoor_gym.py takes the same views):
// standing at a station's approach point looking at it, and at the station with the effort at the top, as the web's own
// Rest and OutdoorGym place the eye (rest.begin, OutdoorGym.update). The approach points come from the export rows.
//   PLAYWRIGHT_MODULE=... node tools/unreal-engine/capture-outdoor-gym.cjs http://localhost:8771 docs/verification/2686 [measurements.json]
const fs = require('node:fs');
const path = require('node:path');
const kit = require('../testkit.cjs');

const [base, out, file = path.join(__dirname, '../../unreal/Lunden/Import/measurements.json')] = process.argv.slice(2);
fs.mkdirSync(out, { recursive: true });
const VIEW = { width: 1000, height: 650 };
const GYM = JSON.parse(fs.readFileSync(file, 'utf8')).interaction.outdoorGym;

(async () => {
  const browser = await kit.launch();
  try {
    const { page } = await kit.open(browser, `${base}/?at=-143,33,0,0&time=14&month=6&freeze&weather=clear`,
      { lazy: true, viewport: VIEW, timeout: 600000, init: () => { localStorage.setItem('lunden.name', 'Gym'); sessionStorage.setItem('lunden.nameSkipped', '1'); } });
    await kit.skipNameDialog(page);
    const states = {};
    for (const id of ['pullup', 'step', 'press']) {
      const row = GYM.stations.find((s) => s.id === id);
      for (const view of ['aim', 'top']) {
        states[`${id}-${view}`] = await page.evaluate(({ id, row, view }) => {
          const a = __app, gym = a.outdoorGym, rest = a.rest, cam = a.camera;
          a.renderer.setAnimationLoop(null);
          a.showOverlay?.(false);
          const target = gym.targets.find((t) => t.exercise === id), spot = target.spots[0];
          const [ex, ez, ey] = row.entry.map((v) => v / 100); // Unreal cm (x, y=web z, z=web y) to web metres
          if (view === 'aim') {
            if (rest.active) { rest.end(); gym.update(0, rest); }
            const c = target.pickable.getWorldPosition(new (cam.position.constructor)());
            cam.position.set(ex, ey + 1.62, ez);
            cam.lookAt(c);
          } else {
            rest.begin(target, spot, { x: ex, z: ez });
            rest.t = 1;
            gym.update(0, rest);
            gym.effort.level = 1; gym.effort.peaked = true;
            gym.update(1e-9, rest);
            cam.position.copy(rest.eyeAt(spot));
            cam.rotation.set(rest.to.pitch, rest.to.yaw, 0, 'YXZ');
          }
          cam.updateMatrixWorld();
          a.renderer.render(a.scene, cam);
          return { eye: cam.position.toArray().map((v) => +(v * 100).toFixed(1)), status: gym.status };
        }, { id, row, view });
        await kit.shot(page, path.join(out, `web-${id}-${view}.png`), { viewport: VIEW });
      }
    }
    await page.evaluate(() => { const a = __app; if (a.rest.active) { a.rest.end(); a.outdoorGym.update(0, a.rest); } });
    fs.writeFileSync(path.join(out, 'web-gym-states.json'), JSON.stringify(states, null, 1) + '\n');
    console.log('capture-outdoor-gym:', JSON.stringify(states));
  } finally {
    await browser.close();
  }
})().catch((e) => { console.error(e); process.exit(1); });
