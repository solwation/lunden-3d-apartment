// #3048: the web's New Year flute at the Unreal capture's poses (result.json `poses`): held, mid-sip, mid-toast, and
// the table in the countdown. args: base outDir resultJson
const fs = require('fs');
const { chromium } = require(process.env.PLAYWRIGHT_MODULE);
const [base, outDir, resultFile] = process.argv.slice(2);
const poses = JSON.parse(fs.readFileSync(resultFile, 'utf8')).poses;
(async () => {
  const browser = await chromium.launch({ executablePath: 'C:/Program Files/Google/Chrome/Application/chrome.exe', args: ['--use-angle=d3d11'] });
  const page = await browser.newPage({ viewport: { width: 1280, height: 720 } });
  page.on('pageerror', (e) => console.error('pageerror', e.message));
  await page.goto(`${base}/?shot&quality=4&res=full&time=${23 + 59 / 60 + 55 / 3600}&year=2026&month=12&day=31&weather=clear&freeze&cloud`, { waitUntil: 'commit' });
  await page.waitForFunction(() => !!window.__app?.renderer && !!window.__app?.newYear, null, { polling: 500, timeout: 600000 });
  await page.waitForLoadState('load', { timeout: 120000 });
  await page.evaluate(() => document.getElementById('player-skip')?.click());
  await page.waitForTimeout(45000); // (the furniture and the room's details load while the page runs its frames)
  await page.addStyleTag({ content: '* { visibility: hidden !important } canvas { visibility: visible !important }' });
  await page.evaluate(() => {
    const a = window.__app;
    a.renderer.setAnimationLoop(null);
    const d = a.day; d.year = 2026; d.month = 12; d.date = 31; d.hour = 23 + 59 / 60 + 55 / 3600;
    a.newYear.update();
  });
  const shot = async (name) => {
    await page.evaluate(() => { const a = window.__app; a.renderer.render(a.scene, a.camera); });
    await page.waitForTimeout(500);
    await page.evaluate(() => { const a = window.__app; a.renderer.render(a.scene, a.camera); });
    await page.screenshot({ path: `${outDir}/${name}.png`, timeout: 180000, animations: 'disabled' });
  };
  const out = {};
  for (const [name, p] of Object.entries(poses)) {
    if (name === 'unreal-flute-put' || name === 'unreal-flute-after-four') continue;
    out[name] = await page.evaluate(([name, p]) => {
      const a = window.__app, c = a.camera, rad = Math.PI / 180, f = a.newYear.flutes[0], d = a.day;
      const place = () => { a.player.spawn(p.eye[0] / 100, p.eye[1] / 100, (-p.yaw - 90) * rad); c.position.y = p.eye[2] / 100;
        c.rotation.order = 'YXZ'; c.rotation.x = p.pitch * rad; c.rotation.y = (-p.yaw - 90) * rad; c.updateMatrixWorld(true); };
      const civil = () => { d.year = 2026; d.month = 12; d.date = 31; d.hour = 23 + 59 / 60 + 55 / 3600; };
      place();
      for (let i = 0; i < 20; i++) { civil(); a.step(1 / 30); }
      place(); civil(); a.frame(1 / 60); place();
      if (!f.held) f.take();
      a.newYear.update();
      f.contents.set('champagne', p.fill[0]); f.liquid.show(f.contents);
      f.sipT = p.sipT; f.toastT = p.toastT; f.tick(0);
      return { held: f.held, fill: f.fill, sipT: f.sipT, toastT: f.toastT, decor: a.newYear.flutes.map((q) => q.decor) };
    }, [name, p]);
    await shot(name.replace('unreal-', 'web-'));
  }
  fs.writeFileSync(`${outDir}/web-state.json`, JSON.stringify(out, null, 1));
  await browser.close();
})();
