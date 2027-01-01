// #2655: the web halves of the indoor cat pairs. For each scene in indoor-cats-scenes.json the real app's door is opened, the
// visitor stands on the scene's side of it (the same point test_indoor_cats.py puts the Unreal player), and the app's own cat
// stands in the doorway on that side (eyeFromDoorCm: where the web's placement sees the spot from) and the app's own cat
// is set on the spot the web's placement gave that door and side (export-indoor-cats.js, measurements interaction.indoorCats),
// with the scene's breed and coat and its rest state, then photographed from the visitor's eye towards it.
//   python3 -m http.server 8655 ; tools/browsertest.sh node tools/unreal-engine/tests/indoor-cats-web.cjs http://127.0.0.1:8655 MEASUREMENTS OUT
const fs = require('node:fs'), path = require('node:path'), kit = require('../../testkit.cjs');
const [base = 'http://127.0.0.1:8655', measurements = 'unreal/Lunden/Import/measurements.json', out = 'docs/verification/2655'] = process.argv.slice(2);
const table = JSON.parse(fs.readFileSync(path.join(__dirname, 'indoor-cats-scenes.json'), 'utf8')), scenes = table.scenes, eyeCm = table.eyeFromDoorCm;
const spec = JSON.parse(fs.readFileSync(measurements, 'utf8')).interaction.indoorCats;
fs.mkdirSync(out, { recursive: true });
const result = { scenes: {}, errors: [] }, save = () => fs.writeFileSync(path.join(out, 'web-pairs.json'), JSON.stringify(result, null, 1));
(async () => {
  const browser = await kit.launch();
  try {
    for (const scene of scenes) {
      const index = spec.doors.findIndex((d) => d.id === scene.door), door = spec.doors[index];
      const set = (index * 2 + scene.side) * spec.sets + scene.set, spot = spec.setSpots[spec.setStart[set] + scene.spot];
      const cm = spec.spots.cm[spot], sign = scene.side === 0 ? 1 : -1;
      const job = { scene, webIndex: door.webIndex, spot: [cm[0] / 100, cm[2] / 100, cm[1] / 100], yaw: -spec.spots.yaw[spot] * Math.PI / 180,
        on: spec.spots.on[spot], sleep: spec.spots.sleep[spot], cat: spec.cats[scene.figure === 'miele' ? spec.mieleIndex : scene.figure],
        stand: [(door.centreCm[0] + door.normal[0] * eyeCm * sign) / 100, door.centreCm[2] / 100, (door.centreCm[1] + door.normal[1] * eyeCm * sign) / 100] };
      const ctx = await browser.newContext({ viewport: { width: 1280, height: 720 }, deviceScaleFactor: 1 });
      await ctx.addInitScript(() => { localStorage.setItem('lunden.name', 'Kattest'); sessionStorage.setItem('lunden.nameSkipped', '1'); });
      const p = await ctx.newPage();
      p.on('pageerror', (e) => { result.errors.push(e.message); save(); });
      await p.goto(`${base}/?test=lazy&shot&cloud=&mp=0&time=${scene.hour}&month=${scene.month}&weather=clear&freeze`, { waitUntil: 'domcontentloaded' });
      await p.waitForFunction(() => window.__app?.cat, null, { timeout: 300000 });
      await kit.skipNameDialog(p);
      await p.evaluate(() => __app.showOverlay(true));
      if (await p.locator('#start-go').isVisible()) await p.locator('#start-go').click(); else await p.locator('#start-touch').click();
      const row = await p.evaluate(async (job) => {
        const a = __app, { BREEDS } = await import('/src/cat.js');
        a.renderer.setAnimationLoop(null); a.showOverlay(false);
        const door = a.world.doors[job.webIndex], c = a.cat;
        if (c.visible) c.hide();
        a.player.pos.set(job.stand[0], job.stand[1], job.stand[2]);
        if (!door.isOpen) door.toggle();
        for (let i = 0; i < 60; i++) a.step(0.05);
        const breed = BREEDS.find((b) => b.name === job.cat.breed), coat = breed.coats.find((k) => k.name === job.cat.coat);
        c.setCat(breed, coat, !!job.scene.kitten); // (#2937: a kitten of it; Miele is her own breed row)
        c.playWait = 99; // (no kitten game in the picture)
        c.stopPetting(); c.leaving = null; c.setOpacity(1); c.wakeNow();
        c.object.position.set(job.spot[0], job.spot[1], job.spot[2]);
        c.object.rotation.y = job.yaw;
        c.rest = job.sleep ? { kind: ['', 'sun', 'warm', 'bed'][job.sleep], wake: null } : null;
        c.on = job.on ? ['', 'sit', 'lie', 'table'][job.on] : null;
        c.rugY = c.on ? null : 0;
        c.object.visible = true; c.door = door; c.closedSince = false; c.ignored = 0; c.t = 1;
        c.ensureBody(); await c.figure.want('full', { first: true, whole: true }); // (#3552: its body, all at once)
        for (let i = 0; i < 20; i++) a.step(0.05);
        // the eye exactly in the doorway (the visitor's collision may have nudged it off the line the spot is seen along)
        a.camera.position.set(job.stand[0], a.camera.position.y, job.stand[2]);
        const cam = a.camera.position, o = c.object.position, dx = o.x - cam.x, dz = o.z - cam.z, ty = o.y + 0.12;
        a.camera.rotation.set(Math.atan2(ty - cam.y, Math.hypot(dx, dz)), Math.atan2(-dx, -dz), 0, 'YXZ');
        a.camera.updateMatrixWorld(true);
        const t = a.testMode; t?.setFull(true); for (let i = 0; i < 3; i++) { await new Promise((r) => requestAnimationFrame(() => r())); t?.draw(); }
        return { door: door.name, open: door.isOpen, cat: `${breed.name} ${coat.name}${c.kitten ? ' kattunge' : ''}`, at: [o.x, o.y, o.z], yaw: c.object.rotation.y,
          rest: c.rest?.kind ?? null, on: c.on, eye: [cam.x, cam.y, cam.z], visible: c.object.visible, hour: a.day?.hour };
      }, job);
      await p.screenshot({ path: path.join(out, `${scene.file}-web.png`), timeout: 300000 });
      result.scenes[scene.file] = row; save();
      console.log(scene.file, JSON.stringify(row));
      await ctx.close();
    }
  } finally { save(); await browser.close(); }
})().catch((e) => { result.error = e.stack; save(); console.error(e); process.exitCode = 1; });
