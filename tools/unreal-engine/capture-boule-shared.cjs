// #2681: web reference pictures of the shared courtyard boule for the Unreal comparison (test_boule_shared.py takes the
// same two views): the room messages of tools/unreal-engine/wire/boule-shared.json go through the real app's own
// BouleClient (welcome, then another player's boule with its running throw): the boule in the air 0.25 s into the throw,
// then the court at rest. The camera stands in the throwing circle like the Unreal player.
//   PLAYWRIGHT_MODULE=... node tools/unreal-engine/capture-boule-shared.cjs http://localhost:8771 docs/verification/2681
const fs = require('node:fs');
const path = require('node:path');
const kit = require('../testkit.cjs');

const [base, out] = process.argv.slice(2);
fs.mkdirSync(out, { recursive: true });
const VIEW = { width: 1000, height: 650 };
const WIRE = JSON.parse(fs.readFileSync(path.join(__dirname, 'wire/boule-shared.json'), 'utf8'));

(async () => {
  const browser = await kit.launch();
  try {
    const { page } = await kit.open(browser, `${base}/?at=-34.8,20.4,180,-20&time=14&month=6&freeze&weather=clear`,
      { lazy: true, viewport: VIEW, timeout: 600000, init: () => { localStorage.setItem('lunden.name', 'Boule'); sessionStorage.setItem('lunden.nameSkipped', '1'); } });
    await kit.skipNameDialog(page);
    const states = {};
    const view = async (name, look, at) => {
      states[name] = await page.evaluate(([look, at]) => {
        const a = __app, b = a.world.boule, n = b.net;
        a.showOverlay?.(false);
        if (at != null && n.trace) n.trace.since = performance.now() - at;
        a.camera.position.set(b.circle.x, 1.62, b.circle.z - 0.3); a.camera.lookAt(b.circle.x, 0.03, b.circle.z + look); a.camera.updateMatrixWorld();
        b.update(0, a.camera.position);
        a.renderer.render(a.scene, a.camera);
        const r = b.rules;
        return { q: n.q, phase: r.phase, turn: r.turn, left: [...r.left], scores: [...r.scores], mene: r.mene, trace: !!n.trace,
          ball1: b.sharedFrame?.[1] && { active: b.sharedFrame[1].active, x: +b.sharedFrame[1].x.toFixed(3), y: +b.sharedFrame[1].y.toFixed(3), z: +b.sharedFrame[1].z.toFixed(3) } };
      }, [look, at]);
      await kit.shot(page, path.join(out, `web-${name}.png`), { viewport: VIEW });
    };
    await page.evaluate(([welcome, thrown]) => {
      const a = __app, n = a.world.boule.net;
      a.renderer.setAnimationLoop(null);
      // (no Worker here: the client counts as connected so it keeps the room's replay, as a player in the room does)
      Object.defineProperty(n, 'connected', { get: () => true });
      n.receive({ t: 'bl', ...welcome.boule });
      n.receive(thrown);
    }, WIRE.messages);
    await view('peer-throw-in-air', 5.2, 250);
    await page.evaluate(() => { const n = __app.world.boule.net; if (n.trace) n.trace.since = performance.now() - n.trace.ms - 1; });
    await view('peer-throw-landed', 3.0, null);
    fs.writeFileSync(path.join(out, 'web-shared-states.json'), JSON.stringify(states, null, 1) + '\n');
    console.log('capture-boule-shared:', JSON.stringify(states));
  } finally {
    await browser.close();
  }
})().catch((e) => { console.error(e); process.exit(1); });
