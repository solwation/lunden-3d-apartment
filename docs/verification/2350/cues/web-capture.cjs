// #2350: the web's cue rack in the state test_billiards_shared.py shows as `cues-shared`: two cues taken by others,
// one hung in the fourth slot and one standing on the floor beside the rack. usage: node web-capture.cjs <repo> <url> <out>
const path = require('node:path');
const [repo, base, out] = process.argv.slice(2);
const kit = require(path.join(repo, 'tools/testkit.cjs'));
(async () => {
  const browser = await kit.launch();
  try {
    const { page } = await kit.open(browser, `${base}/?time=14&month=6&freeze&weather=clear`,
      { lazy: true, viewport: { width: 1280, height: 720 }, timeout: 600000, init: () => { localStorage.setItem('lunden.name', 'Kö'); sessionStorage.setItem('lunden.nameSkipped', '1'); } });
    await kit.skipNameDialog(page);
    const said = await page.evaluate(async () => {
      const a = __app, { PLAYROOM: R } = await import('./src/config.js'), room = a.world.playroom, rack = room.cueRack;
      a.showOverlay?.(false); a.renderer.setAnimationLoop(null);
      a.player.pos.set(R.x + 1.5, 0, R.z - 2.4);
      room.setInside(true);
      const [c0, c1, c2, c3] = rack.cues;
      for (const c of [c0, c1]) { c.leaveRack(); c.model.visible = false; }
      c3.leaveRack(); rack.settle(c2, 3);
      c3.leaveRack(); c3.holder.position.set(R.x + 2.175, 0, R.z + rack.c.z + 0.52); c3.holder.rotation.set(0, 0, 0); c3.goHome(); rack.group.add(c3.model);
      c3.model.position.copy(c3.holder.position);
      a.camera.position.set(R.x + 1.5, 1.62, R.z - 2.4); a.camera.lookAt(R.x + 2.88, 0.8, R.z - 2.62); a.camera.updateMatrixWorld();
      a.scene.updateMatrixWorld(true);
      a.renderer.render(a.scene, a.camera);
      return { slots: rack.slots.map((c) => c?.cueIndex ?? null) };
    });
    await page.screenshot({ path: path.join(out, 'web-cues-shared.png'), timeout: 600000 });
    console.log(JSON.stringify(said));
  } finally { await browser.close(); }
})().catch((e) => { console.error(e); process.exit(1); });
