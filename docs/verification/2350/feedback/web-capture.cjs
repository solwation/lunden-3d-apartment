// #2350: the web's verdict badge after the same scored end (boule-contract.json `end`), from the throwing circle.
const fs = require('node:fs');
const path = require('node:path');
const [repo, base, out] = process.argv.slice(2);
const kit = require(path.join(repo, 'tools/testkit.cjs'));
const CONTRACT = JSON.parse(fs.readFileSync(path.join(repo, 'tools/unreal-engine/boule-contract.json'), 'utf8'));
(async () => {
  const browser = await kit.launch();
  try {
    const { page } = await kit.open(browser, `${base}/?at=-34.8,20.4,180,-20&time=14&month=6&freeze&weather=clear`,
      { lazy: true, viewport: { width: 1014, height: 550 }, timeout: 600000, init: () => { localStorage.setItem('lunden.name', 'Boule'); sessionStorage.setItem('lunden.nameSkipped', '1'); } });
    await kit.skipNameDialog(page);
    const said = await page.evaluate((throws) => {
      const a = __app, b = a.world.boule;
      a.showOverlay?.(false); a.renderer.setAnimationLoop(null);
      a.camera.position.set(b.circle.x, 1.62, b.circle.z - 0.3); a.camera.lookAt(b.circle.x, 0.03, b.circle.z + 5.2); a.camera.updateMatrixWorld();
      let n = 0, text = '';
      b.random = () => 0; // no scatter (Box-Muller radius 0)
      const show = b.onEvent; b.onEvent = (t) => { text = t; show(t); };
      for (const row of throws) {
        const aim = { x: row.aim[0] / 100, z: row.aim[1] / 100 };
        b.throw(a.camera, aim);
        for (let i = 0; i < 2000 && (b.busy || !n++); i++) b.update(1 / 60, a.camera.position);
      }
      b.update(0, a.camera.position);
      a.renderer.render(a.scene, a.camera);
      const css = document.createElement('style'); css.textContent = '#badges div{animation:none!important}'; document.head.append(css); document.getElementById('badges').replaceChildren(); show(text); for (const c of document.getElementById('badges').children) clearTimeout(c.timer);
      return { text, phase: b.rules.phase, scores: [...b.rules.scores], at: throws[0].aim };
    }, CONTRACT.end);
    await page.screenshot({ path: path.join(out, 'web-verdict-badge.png'), timeout: 600000 });
    console.log(JSON.stringify(said));
  } finally { await browser.close(); }
})().catch((e) => { console.error(e); process.exit(1); });
