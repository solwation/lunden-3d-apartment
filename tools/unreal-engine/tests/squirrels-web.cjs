// #2663: the web halves of the squirrel pictures. The real app's squirrel takes the pose Unreal played at the scene's
// moment (the export's key at `dayClock`, interpolated as BP_LundenSquirrel does: haunch place, yaw, roll and clip) and is
// posed by the app's own Squirrels.pose, photographed from the eye tests/test_squirrels.py used in Unreal. (Re-baking the
// day inside the app does not reproduce the export's day: the app's site differs, so the squirrel ended up elsewhere.)
//   python3 tools/devserve.py 8182 . ; tools/browsertest.sh node tools/unreal-engine/tests/squirrels-web.cjs http://localhost:8182 RESULT.json OUT MEASUREMENTS.json
const fs = require('node:fs'), path = require('node:path'), kit = require('../../testkit.cjs');
const [base = 'http://localhost:8182', resultFile, out = 'docs/verification/2663', measurementsFile] = process.argv.slice(2);
const spec = JSON.parse(fs.readFileSync(measurementsFile, 'utf8')).site.squirrels;
const wrap = (a) => ((a % 360) + 540) % 360 - 180;
/** The exported pose at the compressed day's clock, as BP_LundenSquirrel interpolates it (test_squirrels.py baked). */
function played(name, clock) {
  const d = spec.animals.find((a) => a.name === name).day, T = d.times;
  let key = 0; while (key + 1 < T.length && T[key + 1] <= clock) key++;
  const after = Math.min(key + 1, T.length - 1), k = after === key ? 0 : Math.min(1, Math.max(0, (clock - T[key]) / (T[after] - T[key])));
  return { cm: d.cm[key].map((v, c) => v + (d.cm[after][c] - v) * k), yaw: d.yaw[key] + wrap(d.yaw[after] - d.yaw[key]) * k,
    roll: d.roll[key] + (d.roll[after] - d.roll[key]) * k, clip: spec.clipNames[d.clip[key]] ?? 'nest', rate: d.rate[key] };
}
const unreal = JSON.parse(fs.readFileSync(resultFile, 'utf8'));
const scenes = unreal.scenes.filter((s) => s.camera);
fs.mkdirSync(out, { recursive: true });
const result = { scenes: {}, errors: [] }, save = () => fs.writeFileSync(path.join(out, 'web-pairs.json'), JSON.stringify(result, null, 1));
(async () => {
  const browser = await kit.launch();
  try {
    for (const scene of scenes) {
      const ctx = await browser.newContext({ viewport: { width: 960, height: 600 }, deviceScaleFactor: 1 });
      await ctx.addInitScript(() => { localStorage.setItem('lunden.name', 'Ekorrtest'); sessionStorage.setItem('lunden.nameSkipped', '1'); });
      const p = await ctx.newPage();
      p.on('pageerror', (e) => { result.errors.push(e.message); save(); });
      await p.goto(`${base}/?test=lazy&shot&cloud=&mp=0&time=${scene.hour}&month=7&weather=clear&freeze&wind=0`, { waitUntil: 'domcontentloaded' });
      await p.waitForFunction(() => window.__app?.squirrels?.animals?.every((a) => a.isRigged), null, { timeout: 600000, polling: 500 });
      await kit.skipNameDialog(p);
      await p.evaluate(() => __app.showOverlay(true));
      if (await p.locator('#start-go').isVisible()) await p.locator('#start-go').click(); else await p.locator('#start-touch').click();
      scene.played = played(scene.squirrel, scene.dayClock);
      const row = await p.evaluate(async (scene) => {
        const a = __app, S = a.squirrels, X = await import('/tools/unreal-engine/export-squirrels.js');
        a.renderer.setAnimationLoop(null); a.showOverlay(false);
        const C = await import('/tools/unreal-engine/coordinates.mjs'), P = scene.played;
        S.sync.brains.length = 0;
        const q = S.animals.find((x) => x.spec.name === scene.squirrel), b = q.brain;
        b.update = () => {}; b.coarse = () => {};
        // Unreal's haunch, yaw and roll back to the brain: roll = -(pitch + rise * 1.05) with rise 0; the brain's point is
        // HAUNCH * scale ahead of the haunch along the body (Squirrels.pose).
        const yaw = (90 - P.yaw) * Math.PI / 180,  // (the inverse of webRotationYToUnrealYaw)
          pitch = -P.roll * Math.PI / 180, back = 0.065 * q.spec.scale;
        const [hx, hy, hz] = C.unrealToWeb(P.cm), cp = Math.cos(pitch), sp = Math.sin(pitch);
        Object.assign(b, { x: hx + Math.sin(yaw) * cp * back, y: hy + sp * back, z: hz + Math.cos(yaw) * cp * back, yaw, pitch, rise: 0,
          run: P.clip === 'run' ? P.rate / (q.spec.speed ?? 1) : 0, flick: 0, swayK: 0, hasNut: false,
          state: P.clip === 'climb' ? (pitch < 0 ? 'up' : 'down') : P.clip === 'eat' ? 'eat' : P.clip === 'run' ? 'roam' : 'perch' });
        q.flickT = 9; q.flickAt = 99;
        // eye as Unreal's (cm, X east, Y south, Z up) -> web metres
        const [ex, ey, ez] = scene.camera.eyeCm, cam = a.camera;
        a.player.spawn(ex / 100, ey / 100, 0);
        for (let i = 0; i < 3; i++) a.step(0.05);
        cam.position.set(ex / 100, ez / 100, ey / 100);
        const tx = b.x, tz = b.z, ty = q.group.position.y + 0.08;
        cam.fov = 2 * Math.atan(Math.tan((scene.camera.horizontalFov * Math.PI) / 360) / cam.aspect) * 180 / Math.PI; cam.updateProjectionMatrix();
        cam.rotation.set(Math.atan2(ty - cam.position.y, Math.hypot(tx - cam.position.x, tz - cam.position.z)), Math.atan2(-(tx - cam.position.x), -(tz - cam.position.z)), 0, 'YXZ');
        cam.updateMatrixWorld(true);
        S.pose(q, Math.hypot(cam.position.x - b.x, cam.position.z - b.z), 0.05);
        const t = a.testMode; t?.setFull(true); for (let i = 0; i < 3; i++) { await new Promise((r) => requestAnimationFrame(() => r())); t?.draw(); }
        return { squirrel: q.spec.name, state: b.state, x: b.x, y: b.y, z: b.z, pitch: b.pitch, yaw: b.yaw, visible: q.group.visible,
          group: q.group.position.toArray(), played: P, fov: cam.fov,
          image: (a.renderer.render(a.scene, cam), a.renderer.domElement.toDataURL('image/png').split(',')[1]) };
      }, scene);
      fs.writeFileSync(path.join(out, `${scene.scene}-web.png`), Buffer.from(row.image, 'base64')); // (the canvas only: no HUD)
      delete row.image;
      result.scenes[scene.scene] = row; save();
      console.log(scene.scene, JSON.stringify(row));
      await ctx.close();
    }
  } finally { save(); await browser.close(); }
})().catch((e) => { result.error = e.stack; save(); console.error(e); process.exitCode = 1; });
