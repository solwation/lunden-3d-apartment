// #2656: the web halves of the cat carry pairs. The real app's cat (the same breed and coat test_cat_carry.py used) is
// petted, carried (src/miele.js MieleHeld) and put down where the Unreal cat was, and photographed from the Unreal shot's
// eye, yaw, pitch and field of view (result.json of test_cat_carry.py).
//   python3 -m http.server 8656 ; tools/browsertest.sh node tools/unreal-engine/tests/cat-carry-web.cjs http://127.0.0.1:8656 RESULT_JSON OUT
const fs = require('node:fs'), path = require('node:path'), kit = require('../../testkit.cjs');
const [base = 'http://127.0.0.1:8656', resultFile, out = 'docs/verification/2656'] = process.argv.slice(2);
const unreal = JSON.parse(fs.readFileSync(resultFile, 'utf8'));
fs.mkdirSync(out, { recursive: true });
const SHOTS = [['01-pet', 'pet'], ['02-carrying', 'carry'], ['03-table-refused', 'carry'], ['04-on-the-sofa', 'sofa'], ['05-put-down', 'floor']];
const result = { cat: unreal.cat, shots: {}, errors: [] }, save = () => fs.writeFileSync(path.join(out, 'web-pairs.json'), JSON.stringify(result, null, 1));
(async () => {
  const browser = await kit.launch();
  try {
    for (const [name, mode] of SHOTS) {
      const shot = unreal.shots[name];
      if (!shot) continue;
      const ctx = await browser.newContext({ viewport: { width: shot.size[0], height: shot.size[1] }, deviceScaleFactor: 1 });
      await ctx.addInitScript(() => { localStorage.setItem('lunden.name', 'Kattest'); sessionStorage.setItem('lunden.nameSkipped', '1'); });
      const p = await ctx.newPage();
      p.on('pageerror', (e) => { result.errors.push(e.message); save(); });
      await p.goto(`${base}/?test=lazy&shot&cloud=&mp=0&time=12&month=7&weather=clear&freeze`, { waitUntil: 'domcontentloaded' });
      await p.waitForFunction(() => window.__app?.cat, null, { timeout: 300000 });
      await kit.skipNameDialog(p);
      await p.evaluate(() => __app.showOverlay(true));
      if (await p.locator('#start-go').isVisible()) await p.locator('#start-go').click(); else await p.locator('#start-touch').click();
      const row = await p.evaluate(async ({ shot, mode, cat }) => {
        const a = __app, c = a.cat, T = await import('three');
        a.renderer.setAnimationLoop(null); a.showOverlay(false);
        const web = (v) => new T.Vector3(v[0] / 100, v[2] / 100, v[1] / 100);
        const eye = web(shot.eyeCm);
        a.player.pos.set(eye.x, eye.y - 1.6, eye.z);
        for (let i = 0; i < 20; i++) a.step(0.05);
        const breed = a.BREEDS[cat.web[0]], coat = breed.coats[cat.web[1]];
        if (c.visible) c.hide();
        c.setCat(breed, coat);
        c.stopPetting(); c.leaving = null; c.setOpacity(1); c.wakeNow(); c.rest = null; c.on = null;
        c.object.visible = true; c.ignored = 0; c.t = 1;
        const at = web(mode === 'carry' ? cat.atCm : shot.catCm);
        c.object.position.copy(at); c.rugY = 0;
        c.object.rotation.y = Math.atan2(eye.x - at.x, eye.z - at.z);
        const pose = () => {
          a.camera.position.copy(eye);
          const yaw = shot.yaw * Math.PI / 180, pitch = shot.pitch * Math.PI / 180;
          a.camera.rotation.set(pitch, Math.atan2(-Math.cos(yaw), -Math.sin(yaw)), 0, 'YXZ');
          a.camera.fov = 2 * Math.atan(Math.tan(shot.fov * Math.PI / 360) / a.camera.aspect) * 180 / Math.PI;
          a.camera.updateProjectionMatrix(); a.camera.updateMatrixWorld(true);
        };
        if (mode === 'pet') { c.pet(a.player.pos); for (let i = 0; i < 16; i++) a.step(0.05); }
        if (mode !== 'pet') { a.miele.take(); for (let i = 0; i < 6; i++) { pose(); a.step(0.05); } }
        if (mode === 'sofa' || mode === 'floor') { a.miele.placeAt(web(shot.catCm)); for (let i = 0; i < 6; i++) a.step(0.05); }
        pose();
        a.step(0.016); pose();
        const t = a.testMode; t?.setFull(true); for (let i = 0; i < 3; i++) { await new Promise((r) => requestAnimationFrame(() => r())); pose(); t?.draw(); }
        const o = c.object.getWorldPosition(new T.Vector3());
        return { mode, cat: `${breed.name} ${coat.name}`, held: c.held, petting: c.petting, at: o.toArray().map((v) => +v.toFixed(3)),
          on: c.on, eye: eye.toArray(), blocked: document.body.innerText.includes('får inte vara på bordet') };
      }, { shot, mode, cat: unreal.cat });
      await p.screenshot({ path: path.join(out, `${name}-web.png`), timeout: 300000 });
      result.shots[name] = row; save();
      console.log(name, JSON.stringify(row));
      await ctx.close();
    }
  } finally { save(); await browser.close(); }
})().catch((e) => { result.error = e.stack; save(); console.error(e); process.exitCode = 1; });
