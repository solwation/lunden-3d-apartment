// #2809: the web's view into the kitchen's pantry, plate and glass cupboards, open, from the cameras test_storage.py used in
// Unreal (its result.json `shots`: eye in Unreal cm, pitch and yaw in degrees), for web/Unreal picture pairs.
//   tools/browsertest.sh node tools/unreal-engine/tests/cupboards-web.cjs <site url> <storage result.json> <out dir>
// The cupboard is found by its front's kitchenstuff kind (src/interior.js stock: `o.stock`), opened with its own toggle and
// stepped until open; the camera then stands exactly at the Unreal eye (x, z up, y) / 100 → web (x, y, z).
const fs = require('fs'), path = require('path'), kit = require('../../testkit.cjs');
const [site, resultFile, out] = process.argv.slice(2);
const VIEWS = { 'pantry-open': ['pantry'], 'plates-back': ['plates', 'platesLife'], 'glasses-back': ['glasses'] };

(async () => {
  const shots = JSON.parse(fs.readFileSync(resultFile, 'utf8')).shots;
  fs.mkdirSync(out, { recursive: true });
  const browser = await kit.launch();
  try {
    const { page } = await kit.open(browser, `${site}/?time=13&year=2026&month=12&day=12&weather=clear&freeze&shot&cloud=`,
      { init: () => { localStorage.setItem('lunden.name', 'Test'); sessionStorage.setItem('lunden.nameSkipped', '1'); } });
    await page.evaluate(() => { const a = window.__app; a.renderer.setAnimationLoop(null); a.showOverlay(false); });
    for (const [name, kinds] of Object.entries(VIEWS)) {
      const cam = shots[name];
      if (!cam) throw Error(`no Unreal camera for ${name}`);
      const info = await page.evaluate(async ({ cam, kinds }) => {
        const a = window.__app, lids = a.world.lids.filter((l) => kinds.includes(l.stock));
        const eye = [cam.location[0] / 100, cam.location[2] / 100, cam.location[1] / 100];
        const p = cam.pitch * Math.PI / 180, y = cam.yaw * Math.PI / 180;
        const d = [Math.cos(p) * Math.cos(y), Math.sin(p), Math.cos(p) * Math.sin(y)]; // Unreal (X, Y, Z up) → web (x, z, y)
        const near = (l) => { const w = l.object.getWorldPosition(new a.camera.position.constructor()); return Math.hypot(w.x - eye[0], w.z - eye[2]); };
        const lid = lids.sort((l, m) => near(l) - near(m))[0];
        for (const l of a.world.lids) if (l.isOpen && l !== lid) l.toggle();
        if (lid && !lid.isOpen) lid.toggle();
        for (let i = 0; i < 40; i++) { a.step(0.05); await new Promise((r) => setTimeout(r, 10)); }
        a.player.spawn(eye[0], eye[2], 0); a.step(0.05);
        a.camera.position.set(...eye);
        a.camera.rotation.set(p, Math.atan2(-d[0], -d[2]), 0, 'YXZ');
        a.camera.updateMatrixWorld(true);
        return { lid: lid?.name ?? null, stock: lid?.stock ?? null, open: !!lid?.isOpen, eye, contentsShown: !!lid?.contents?.visible };
      }, { cam, kinds });
      await kit.shot(page, path.join(out, `web-${name}.png`), { viewport: { width: 1280, height: 720 } });
      console.log(JSON.stringify({ view: name, ...info }));
    }
  } finally { await browser.close(); }
})().catch((e) => { console.error(e); process.exitCode = 1; });
