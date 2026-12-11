// #2684: web reference pictures of the shared campus football for the Unreal comparison (test_football_shared.py takes the
// same views): the room snapshots of tools/unreal-engine/wire/football-shared.json in the real app's football, the other
// player's kick 0.15 s on (played by the web's own advanceFootball) and the room's state after the goal. The camera is the
// Unreal test's, beside the far goal.
//   PLAYWRIGHT_MODULE=... node tools/unreal-engine/capture-football-shared.cjs http://localhost:8771 docs/verification/2684
const fs = require('node:fs');
const path = require('node:path');
const kit = require('../testkit.cjs');

const [base, out] = process.argv.slice(2);
fs.mkdirSync(out, { recursive: true });
const VIEW = { width: 1000, height: 650 };
const WIRE = JSON.parse(fs.readFileSync(path.join(__dirname, 'wire/football-shared.json'), 'utf8'));
const snapshots = WIRE.messages.filter((m) => m.t === 'ft');

(async () => {
  const browser = await kit.launch();
  try {
    const { page } = await kit.open(browser, `${base}/?at=-262,-23,0,0&time=14&month=6&freeze&weather=clear`,
      { lazy: true, viewport: VIEW, timeout: 600000, init: () => { localStorage.setItem('lunden.name', 'Fotboll'); sessionStorage.setItem('lunden.nameSkipped', '1'); } });
    await kit.skipNameDialog(page);
    const states = {};
    for (const [name, snapshot, forward] of [['peer-kick', snapshots[1], 150], ['room-goal', snapshots[2], 400]]) {
      states[name] = await page.evaluate(async ({ snapshot, forward }) => {
        const { FOOTBALL: C } = await import('/src/config.js');
        const P = await import('/src/footballphysics.js');
        const a = __app, fb = a.football;
        a.renderer.setAnimationLoop(null);
        a.showOverlay?.(false);
        const s = P.cloneFootball(snapshot.s), start = s.at;
        P.advanceFootball(C, s, start + forward, () => null, { authoritative: false });
        const now = Date.now(), shift = now - s.at;
        for (const b of s.balls) if (b.reset) b.reset += shift;
        s.at = now;
        fb.pred = P.cloneFootball(s); fb.auth = P.cloneFootball(s);
        fb.update(true);
        const [cx, cz] = P.footballWorld(C, 6.5, 10), ground = a.world.football.ground(cx, cz), yaw = 140 * Math.PI / 180;
        const [dx, dz] = P.footballWorld(C, 6.5 + Math.cos(yaw), 10 + Math.sin(yaw));
        a.camera.position.set(cx, ground + 1.62, cz);
        a.camera.lookAt(dx, ground + 1.62 + Math.tan(4 * Math.PI / 180), dz);
        a.camera.updateMatrixWorld();
        a.renderer.render(a.scene, a.camera);
        return { score: s.score, balls: s.balls.map((b) => ({ p: b.p.map((v) => +(v * 100).toFixed(1)), reset: !!b.reset })) };
      }, { snapshot, forward });
      await kit.shot(page, path.join(out, `web-${name}.png`), { viewport: VIEW });
    }
    fs.writeFileSync(path.join(out, 'web-football-shared-states.json'), JSON.stringify(states, null, 1) + '\n');
    console.log('capture-football-shared:', JSON.stringify(states));
  } finally {
    await browser.close();
  }
})().catch((e) => { console.error(e); process.exit(1); });
