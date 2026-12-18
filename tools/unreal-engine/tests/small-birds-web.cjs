// #2945: the web halves of the small-bird pictures. The real app's flock (Birds.life: the SmallFlock or CorvidFlock of that home and
// kind) takes the poses Unreal played at the scene's moment (the export's keys at the loop clock, interpolated as BP_LundenSmallBird
// does; the rotator turned back into the web's yaw, pitch and bank), is held there (no step) and drawn by the app's own Birds
// (birds.js: the gull shader's wing, flap and fold), photographed from the eye tests/test_small_birds.py used in Unreal.
//   python3 tools/devserve.py 8182 . ; tools/browsertest.sh node tools/unreal-engine/tests/small-birds-web.cjs http://localhost:8182 RESULT.json OUT MEASUREMENTS.json
const fs = require('node:fs'), path = require('node:path'), kit = require('../../testkit.cjs');
const [base = 'http://localhost:8182', resultFile, out = 'docs/verification/2945', measurementsFile] = process.argv.slice(2);
const spec = JSON.parse(fs.readFileSync(measurementsFile, 'utf8')).site.smallBirds;
const wrap = (a) => ((a % 360) + 540) % 360 - 180;
/** The exported poses at the loop's clock, as BP_LundenSmallBird interpolates them (test_small_birds.py baked). */
function played(flock, clock) {
  return flock.birds.map((d) => {
    const T = d.times; let key = 0; while (key + 1 < T.length && T[key + 1] <= clock) key++;
    const after = Math.min(key + 1, T.length - 1), k = after === key ? 0 : Math.min(1, Math.max(0, (clock - T[key]) / (T[after] - T[key])));
    return { cm: d.cm[key].map((v, c) => v + (d.cm[after][c] - v) * k), rot: d.rot[key].map((v, c) => v + wrap(d.rot[after][c] - v) * k),
      flap: d.flap[key] + (d.flap[after] - d.flap[key]) * k, fold: d.fold[key] + (d.fold[after] - d.fold[key]) * k };
  });
}
const unreal = JSON.parse(fs.readFileSync(resultFile, 'utf8'));
const scenes = unreal.scenes.filter((s) => s.camera && s.clock !== undefined);
fs.mkdirSync(out, { recursive: true });
const result = { scenes: {}, errors: [] }, save = () => fs.writeFileSync(path.join(out, 'web-pairs.json'), JSON.stringify(result, null, 1));
(async () => {
  const browser = await kit.launch();
  try {
    for (const scene of scenes) {
      const [home, kind] = scene.flock.split(' '), flock = spec.flocks.find((f) => f.name === home && f.kind === kind);
      const ctx = await browser.newContext({ viewport: { width: 960, height: 600 }, deviceScaleFactor: 1 });
      await ctx.addInitScript(() => { localStorage.setItem('lunden.name', 'Fageltest'); sessionStorage.setItem('lunden.nameSkipped', '1'); });
      const p = await ctx.newPage();
      p.on('pageerror', (e) => { result.errors.push(e.message); save(); });
      await p.goto(`${base}/?test=lazy&shot&cloud=&mp=0&time=${scene.hour}&month=7&weather=clear&freeze&wind=0`, { waitUntil: 'domcontentloaded' });
      await p.waitForFunction(() => window.__app?.birds && window.__app.renderer, null, { timeout: 600000, polling: 500 });
      await kit.skipNameDialog(p);
      await p.evaluate(() => __app.showOverlay(true));
      if (await p.locator('#start-go').isVisible()) await p.locator('#start-go').click(); else await p.locator('#start-touch').click();
      const row = await p.evaluate(async ({ scene, poses, home, kind }) => {
        const a = __app, B = a.birds, C = await import('/tools/unreal-engine/coordinates.mjs'), D = await import('/tools/unreal-engine/small-birds-day.mjs');
        const { BIRD_LIFE, CORVIDS } = await import('/src/config.js');
        a.renderer.setAnimationLoop(null); a.showOverlay(false);
        const [ex, ey, ez] = scene.camera.eyeCm, cam = a.camera;
        a.player.spawn(ex / 100, ey / 100, 0);
        for (let i = 0; i < 3; i++) a.step(0.05);
        cam.position.set(ex / 100, ez / 100, ey / 100);
        B.fade = 1; B.cfade = 1;
        if (B.threats) B.threats = (o) => { o.length = 0; return o; };
        for (let i = 0; i < 3; i++) B.update(1 / 30, 0, false); // (the first shown frame reads the perches)
        const list = kind === 'sparrow' ? B.life.flocks : B.life.corvids, f = list.find((q) => q.home.name === home && (kind === 'sparrow' || q.kind === kind));
        const standY = kind === 'sparrow' ? BIRD_LIFE.standY : CORVIDS.species[kind].standY;
        f.step = () => {};
        // Unreal's rotator back to the web's yaw, pitch and bank (small-birds-day.mjs birdRotator, inverted by a small search)
        const err = (r, q) => r.reduce((s, v, j) => s + Math.abs(((v - q[j]) % 360 + 540) % 360 - 180), 0);
        const invert = (rot) => {
          let x = [-rot[1] * Math.PI / 180, 0, 0], e = err(D.birdRotator(...x), rot);
          for (const step of [0.3, 0.1, 0.03, 0.01, 0.003, 0.001]) for (let it = 0; it < 60; it++) {
            let better = false;
            for (let j = 0; j < 3; j++) for (const s of [-step, step]) { const y = x.slice(); y[j] += s; const ey2 = err(D.birdRotator(...y), rot); if (ey2 < e) { x = y; e = ey2; better = true; } }
            if (!better) break;
          }
          return { yaw: x[0], pitch: x[1], bank: x[2], error: e };
        };
        let worst = 0;
        f.birds.forEach((b, i) => {
          const P = poses[i], [x, y, z] = C.unrealToWeb(P.cm), r = invert(P.rot); worst = Math.max(worst, r.error);
          Object.assign(b, { x, y: y - standY, z, yaw: r.yaw, pitch: r.pitch, bank: r.bank, flap: P.flap > 0.5 ? 1 : 0, fold: P.fold });
        });
        const [tx, ty, tz] = C.unrealToWeb(scene.camera.targetCm);
        cam.fov = 2 * Math.atan(Math.tan((scene.camera.horizontalFov * Math.PI) / 360) / cam.aspect) * 180 / Math.PI; cam.updateProjectionMatrix();
        cam.lookAt(tx, ty, tz); cam.updateMatrixWorld(true);
        B.update(1 / 30, 0, false);
        const t = a.testMode; t?.setFull(true); for (let i = 0; i < 3; i++) { await new Promise((r) => requestAnimationFrame(() => r())); t?.draw(); }
        return { flock: `${home} ${kind}`, birds: f.birds.length, worstRotatorError: worst, visible: f.visible, fov: cam.fov,
          image: (a.renderer.render(a.scene, cam), a.renderer.domElement.toDataURL('image/png').split(',')[1]) };
      }, { scene, poses: played(flock, scene.clock), home, kind });
      fs.writeFileSync(path.join(out, `${scene.scene}-web.png`), Buffer.from(row.image, 'base64'));
      delete row.image;
      result.scenes[scene.scene] = row; save();
      console.log(scene.scene, JSON.stringify(row));
      await ctx.close();
    }
  } finally { save(); await browser.close(); }
})().catch((e) => { result.error = e.stack; save(); console.error(e); process.exitCode = 1; });
