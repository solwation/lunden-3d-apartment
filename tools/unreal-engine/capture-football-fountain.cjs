// #2351: the web reference picture of the campus drinking fountain while sipping, from the Unreal test's view
// (tests/test_football_fountain.py VIEW; the eye height is its result.json eyeAboveFootCm).
//   PLAYWRIGHT_MODULE=... node tools/unreal-engine/capture-football-fountain.cjs http://localhost:8771 docs/verification/2351/fountain [eyeCm]
const fs = require('node:fs');
const path = require('node:path');
const kit = require('../testkit.cjs');

const [base, out, eyeCm = '160'] = process.argv.slice(2);
fs.mkdirSync(out, { recursive: true });
const VIEW = { width: 1000, height: 650 };

(async () => {
  const browser = await kit.launch();
  try {
    const { page } = await kit.open(browser, `${base}/?at=-262,-23,0,0&time=14&month=6&freeze&weather=clear`,
      { lazy: true, viewport: VIEW, timeout: 600000, init: () => { localStorage.setItem('lunden.name', 'Fotboll'); sessionStorage.setItem('lunden.nameSkipped', '1'); } });
    await kit.skipNameDialog(page);
    const picture = await page.evaluate(async (eye) => {
      const { FOOTBALL: C } = await import('/src/config.js');
      const P = await import('/src/footballphysics.js');
      const a = __app, [u, v] = C.fountain.at;
      a.renderer.setAnimationLoop(null);
      a.showOverlay?.(false);
      a.world.football.fountain.stream.visible = true;
      a.world.football.fountain.stream.layers.set(0); // the detail cull ran for the player's spot, not this camera
      const [fx, fz] = P.footballWorld(C, u, v), ground = a.world.football.ground(fx, fz);
      const [cx, cz] = P.footballWorld(C, u - 0.30, v - 0.90), [tx, tz] = P.footballWorld(C, u - 0.09, v);
      a.camera.position.set(cx, ground + eye, cz);
      a.camera.lookAt(tx, ground + 0.88, tz);
      a.camera.updateMatrixWorld();
      a.renderer.render(a.scene, a.camera);
      return a.renderer.domElement.toDataURL('image/png'); // (the canvas at once: the stream as just drawn, no HUD)
    }, Number(eyeCm) / 100);
    fs.writeFileSync(path.join(out, 'web-fountain.png'), Buffer.from(picture.split(',')[1], 'base64'));
  } finally {
    await browser.close();
  }
})().catch((e) => { console.error(e); process.exit(1); });
