// #2823: the web halves of test_hand_motions.py's pictures: the same look codes, poses and eye (result.json `views`).
// Unreal (x, y, z) cm = web (x, z, y) m x 100; Unreal yaw Y looks along web (cos Y, sin Y) in (x, z).
//   python3 -m http.server 8823 &   (repository root)
//   tools/browsertest.sh node docs/verification/2823/web-shots.cjs http://127.0.0.1:8823 RESULT_JSON OUT
const fs = require('node:fs'), path = require('node:path'), kit = require('../../../tools/testkit.cjs');
const [base, resultFile, out] = process.argv.slice(2);
const { views } = JSON.parse(fs.readFileSync(resultFile, 'utf8'));
const { fixtures: { looks } } = JSON.parse(fs.readFileSync(path.join(__dirname, '../../../tools/unreal-engine/hand-contract.json'), 'utf8'));
const DARK = looks.find((l) => l.name.startsWith('dark-red')).code, BARE = looks.find((l) => l.name.startsWith('light-short')).code;
fs.mkdirSync(out, { recursive: true });
(async () => {
  const browser = await kit.launch(), log = {};
  try {
    for (const [name, view] of Object.entries(views)) {
      const ctx = await browser.newContext({ viewport: { width: 960, height: 600 }, deviceScaleFactor: 1 });
      await ctx.addInitScript(() => { localStorage.setItem('lunden.name', 'Handtest'); sessionStorage.setItem('lunden.nameSkipped', '1'); });
      const p = await ctx.newPage();
      p.on('pageerror', (e) => console.log(name, 'pageerror', e.message));
      await p.goto(`${base}/?test=lazy&shot&cloud=&mp=0&time=13&month=6&weather=clear&freeze`, { waitUntil: 'domcontentloaded' });
      await p.waitForFunction(() => window.__app?.cat, null, { timeout: 300000 });
      await kit.skipNameDialog(p);
      await p.evaluate(() => __app.showOverlay(true));
      if (await p.locator('#start-go').isVisible()) await p.locator('#start-go').click(); else await p.locator('#start-touch').click();
      log[name] = await p.evaluate(async ({ name, view, code }) => {
        const a = __app, T = await import('three'), [ex, ez, ey] = view.unreal.map((v) => v / 100), rad = Math.PI / 180;
        a.renderer.setAnimationLoop(null); a.showOverlay(false);
        a.avatarCustomizer.setLook((await import(new URL('src/config.js', document.baseURI))).decodeAvatarLook(code, 'hand'));
        const pose = () => {
          a.camera.position.set(ex, ey, ez);
          a.camera.rotation.set(view.pitch * rad, Math.atan2(-Math.cos(view.yaw * rad), -Math.sin(view.yaw * rad)), 0, 'YXZ');
          a.camera.fov = 2 * Math.atan(Math.tan(view.fov * Math.PI / 360) / (16 / 9)) * 180 / Math.PI;
          a.camera.updateProjectionMatrix(); a.camera.updateMatrixWorld(true);
        };
        a.player.pos.set(ex, ey - 1.6, ez);
        for (let i = 0; i < 10; i++) a.step(0.05);
        const c = a.cat, info = {};
        let item = null, pet = null, bike = null;
        const near = (q) => Math.hypot(q[0] - ex, q[2] - ez);
        const tap = () => a.taps.filter((t) => !t.spec.shower).sort((s, t) => near(s.spec.pos) - near(t.spec.pos))[0];
        if (name.startsWith('look')) { a.remote.take(); item = a.remote; }
        if (name === 'pet' || name === 'hug') {
          const breed = a.BREEDS.find((b) => /huskatt/i.test(b.name)), coat = breed.coats.find((k) => /svartvit/i.test(k.name)) ?? breed.coats[0];
          if (c.visible) c.hide();
          c.setCat(breed, coat); c.stopPetting(); c.leaving = null; c.setOpacity(1); c.wakeNow(); c.rest = null; c.on = null;
          c.object.visible = true; c.ignored = 0; c.t = 1;
          c.object.position.set(3.4, 0, 9.6); c.rugY = 0;
          c.object.rotation.y = Math.atan2(ex - 3.4, ez - 9.6);
          info.cat = `${breed.name} ${coat.name}`;
          if (name === 'pet') { pose(); c.pet(a.player.pos); for (let i = 0; i < 8; i++) { a.step(0.05); pose(); } } else { a.miele.take(); for (let i = 0; i < 6; i++) { pose(); a.step(0.05); } item = a.heldItem(); }
        }
        if (name === 'wash') { const t = tap(); if (!t.isOpen) t.toggle(); a.handWash.reset(); info.ok = a.handWash.wash(t); for (let i = 0; i < 17; i++) { pose(); a.step(0.05); } }
        if (name === 'reach') { const t = tap(); info.at = t.spec.pos; }
        if (name === 'bike') { const b = a.world.bicycles[0]; info.mounted = a.player.mountBicycle(b); a.step(0.05); bike = a.player.riding?.bike;
          const q = a.camera.position; info.ownEyeCm = [q.x, q.z, q.y].map((v) => +(v * 100).toFixed(1)); info.bikeCm = [bike.matrix.elements[12], bike.matrix.elements[14], bike.matrix.elements[13]].map((v) => +(v * 100).toFixed(1)); }
        pose();
        a.hand.setWet(view.wet ?? a.hand.wet);
        if (name === 'reach') { a.hand.reach(new T.Vector3(view.point[0] / 100, view.point[2] / 100, view.point[1] / 100)); a.hand.reachT = view.reachT; }
        // the fingers' easing settled on the pose, without moving the frozen hand along
        const palm = new T.Vector3();
        for (let i = 0; i < 40; i++) { const t = a.hand.reachT, rub = a.hand.rubT; if (name === 'pet') pet = c.petHand(palm); a.hand.update(name === 'reach' || name === 'wash' ? 1e-6 : 0.05, item, pet, bike); a.hand.reachT = t; a.hand.rubT = rub; }
        a.testMode?.setFull(true);
        for (let i = 0; i < 3; i++) { await new Promise((r) => requestAnimationFrame(() => r())); pose(); a.testMode?.draw(); }
        const cam = (m, k = 1) => [-m.position.z, k * m.position.x, m.position.y].map((v) => +(v * 100).toFixed(2)); // Unreal's camera frame, cm
        return { ...info, right: cam(a.hand.right.hand), left: a.hand.left.hand.visible ? cam(a.hand.left.hand, -1) : null, held: item?.name ?? null, visible: a.hand.visible, ring: a.hand.rings.k, look: code };
      }, { name, view, code: name.includes('bare') ? BARE : DARK });
      await p.addStyleTag({ content: 'body *:not(canvas) { visibility: hidden !important } canvas { visibility: visible !important }' });
      await p.screenshot({ path: path.join(out, `web-${name}.png`), timeout: 300000 });
      console.log(name, JSON.stringify(log[name]));
      await ctx.close();
    }
  } finally { fs.writeFileSync(path.join(out, 'web-shots.json'), JSON.stringify(log, null, 1)); await browser.close(); }
})().catch((e) => { console.error(e); process.exitCode = 1; });
