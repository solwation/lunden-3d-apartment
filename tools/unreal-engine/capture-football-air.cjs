// #2683: web reference pictures of the campus football in the air for the Unreal comparison (test_football_air.py takes
// the same views): the real app's two local balls are put in the states of tools/unreal-engine/football-contract.json,
// played on by the web's own advanceFootball: two balls just after they met, the lofted shot under the bar at the goal
// line, the shot over the bar at the line, and a ball just headed. The cameras are the Unreal test's.
//   PLAYWRIGHT_MODULE=... node tools/unreal-engine/capture-football-air.cjs http://localhost:8771 docs/verification/2683
const fs = require('node:fs');
const path = require('node:path');
const kit = require('../testkit.cjs');

const [base, out] = process.argv.slice(2);
fs.mkdirSync(out, { recursive: true });
const VIEW = { width: 1000, height: 650 };
const CONTRACT = JSON.parse(fs.readFileSync(path.join(__dirname, 'football-contract.json'), 'utf8'));

(async () => {
  const browser = await kit.launch();
  try {
    const { page } = await kit.open(browser, `${base}/?at=-262,-23,0,0&time=14&month=6&freeze&weather=clear`,
      { lazy: true, viewport: VIEW, timeout: 600000, init: () => { localStorage.setItem('lunden.name', 'Fotboll'); sessionStorage.setItem('lunden.nameSkipped', '1'); } });
    await kit.skipNameDialog(page);
    const states = {};
    // name, fixture, stop (until the web state meets it), camera [u, v] m, yaw (Unreal degrees), pitch (degrees)
    const views = [
      ['two-balls', 'two-balls', 'after:0.4', [-2.5, 0], 0, -8],
      ['under-bar-goal', 'lofted-under-bar', 'line', [6.5, 9.5], 140, 4],
      ['over-bar', 'lofted-over-bar', 'line', [6.5, 9.5], 140, 4],
      ['header', 'header', 'after:0.2', [-5, 3], -20, 5],
    ];
    for (const [name, fixtureName, stop, at, yaw, pitch] of views) {
      const fixture = CONTRACT.physics.find((f) => f.name === fixtureName);
      states[name] = await page.evaluate(async ({ fixture, stop, at, yaw, pitch }) => {
        const { FOOTBALL: C } = await import('/src/config.js');
        const P = await import('/src/footballphysics.js');
        const a = __app, fb = a.football;
        a.renderer.setAnimationLoop(null);
        a.showOverlay?.(false);
        const s = P.initialFootball(C, 'capture', 0);
        fixture.start.forEach((b, i) => Object.assign(s.balls[i], { p: b.p.map((v) => v / 100), vel: b.vel.map((v) => v / 100), h: b.h / 100, vy: b.vy / 100 }));
        let actors = () => null;
        if (fixture.player) {
          const [x, z] = P.footballWorld(C, fixture.player.at[0] / 100, fixture.player.at[1] / 100), d = fixture.player.dir;
          const p = { id: 'p', p: [x, 2.9, z], r: C.yaw + Math.atan2(-d[0], -d[1]), at: 0 };
          actors = () => p; actors.all = () => [p];
        }
        const line = C.length / 2 + C.ballR;
        for (let t = 10; t <= 4000; t += 10) {
          P.advanceFootball(C, s, t, actors);
          if (stop === 'line' ? s.balls[0].p[1] >= line - .02 || s.balls[0].reset : t >= +stop.split(':')[1] * 1000) break;
        }
        const now = Date.now();
        fb.pred = P.cloneFootball({ ...s, at: now }); fb.auth = P.cloneFootball(fb.pred);
        fb.update(false);
        const [cx, cz] = P.footballWorld(C, at[0], at[1]), ground = a.world.football.ground(cx, cz);
        const yawR = yaw * Math.PI / 180, pitchR = pitch * Math.PI / 180;
        const [dx, dz] = P.footballWorld(C, at[0] + Math.cos(yawR), at[1] + Math.sin(yawR));
        a.camera.position.set(cx, ground + 1.62, cz);
        a.camera.lookAt(dx, ground + 1.62 + Math.tan(pitchR), dz);
        a.camera.updateMatrixWorld();
        a.renderer.render(a.scene, a.camera);
        return s.balls.map((b) => ({ p: b.p.map((v) => +(v * 100).toFixed(1)), h: +((b.h ?? 0) * 100).toFixed(1), reset: !!b.reset, headerAt: b.headerAt ?? 0 }))
          .concat([{ score: [...s.score] }]);
      }, { fixture, stop, at, yaw, pitch });
      await kit.shot(page, path.join(out, `web-${name}.png`), { viewport: VIEW });
    }
    fs.writeFileSync(path.join(out, 'web-football-states.json'), JSON.stringify(states, null, 1) + '\n');
    console.log('capture-football-air:', JSON.stringify(states));
  } finally {
    await browser.close();
  }
})().catch((e) => { console.error(e); process.exit(1); });
