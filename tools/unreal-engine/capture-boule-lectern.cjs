// #2680: web reference pictures of the courtyard boule lectern for the Unreal comparison (test_boule_lectern.py takes
// the same three states): round 2 at 3-0 with the jack and one boule out, then "Ny omgång" (the court is cleared, the
// score and the round stay), then "Nytt parti" (0-0, round 1). The real app, viewed from where a player reads the board.
//   PLAYWRIGHT_MODULE=... node tools/unreal-engine/capture-boule-lectern.cjs http://localhost:8771 docs/verification/2680
const fs = require('node:fs');
const path = require('node:path');
const kit = require('../testkit.cjs');

const [base, out] = process.argv.slice(2);
fs.mkdirSync(out, { recursive: true });
const VIEW = { width: 1000, height: 650 };

(async () => {
  const browser = await kit.launch();
  try {
    const { page } = await kit.open(browser, `${base}/?at=-33.5,21.2,90,-20&time=14&month=6&freeze&weather=clear`,
      { lazy: true, viewport: VIEW, timeout: 600000, init: () => { localStorage.setItem('lunden.name', 'Boule'); sessionStorage.setItem('lunden.nameSkipped', '1'); } });
    await kit.skipNameDialog(page);
    const states = {};
    const view = async (name) => {
      states[name] = await page.evaluate(() => {
        const a = __app, b = a.world.boule, r = b.rules, D = { x: -32.85, z: 21.2 };
        a.showOverlay?.(false);
        a.camera.position.set(D.x - 0.65, 1.62, D.z); a.camera.lookAt(D.x, 1.0, D.z); a.camera.updateMatrixWorld();
        b.update(0, a.camera.position);
        return { phase: r.phase, mene: r.mene, scores: [...r.scores], left: [...r.left], active: b.physics.objects.filter((o) => o.active).length };
      });
      await kit.shot(page, path.join(out, `web-${name}.png`), { viewport: VIEW });
    };
    await page.evaluate(async () => {
      const a = __app, b = a.world.boule, r = b.rules, cam = a.camera;
      a.renderer.setAnimationLoop(null);
      r.scores = [3, 0]; r.mene = 2; b.dirty = true;
      const play = (x, z) => {
        cam.position.set(b.circle.x, 1.62, b.circle.z); cam.lookAt(x, 0, z); cam.updateMatrixWorld();
        const said = b.throw(cam, { x, z });
        for (let i = 0; i < 3000 && (b.busy || b.settling); i++) b.update(1 / 60, cam.position);
        return said;
      };
      for (let tries = 0; tries < 4 && r.phase === 'jack'; tries++) play(b.circle.x, b.circle.z + 6);
      play(b.circle.x, b.circle.z + 5.5);
    });
    await view('lectern-balls-out');
    await page.evaluate(() => __app.world.boule.newMene());
    await view('lectern-new-round');
    await page.evaluate(() => __app.world.boule.newGame());
    await view('lectern-new-game');
    fs.writeFileSync(path.join(out, 'web-lectern-states.json'), JSON.stringify(states, null, 1) + '\n');
    console.log('capture-boule-lectern:', JSON.stringify(states));
  } finally {
    await browser.close();
  }
})().catch((e) => { console.error(e); process.exit(1); });
