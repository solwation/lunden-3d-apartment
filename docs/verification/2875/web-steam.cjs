// #2875: the web's steam over a fresh cup and the dust puff, seen as test_coffee's served-coffee view (from x = 4.30).
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const base = process.argv[2], out = process.argv[3];
(async () => {
  const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH, args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
  const page = await browser.newPage({ viewport: { width: 1280, height: 720 } });
  await page.goto(`${base}/?shot&at=4.3,1.68,-90,-30&quality=4&res=full&time=21&lights&freeze`, { waitUntil: 'load' });
  await page.waitForFunction(() => window.__app?.cups, null, { timeout: 240000 });
  await page.addStyleTag({ content: '#player-dialog, #qr, #corner-qr, [class*=qr] { display: none !important }' });
  await page.waitForTimeout(4000);
  const aim = (target, back) => page.evaluate(([t, back]) => {
    const A = window.__app, THREE = A.camera.position.constructor;
    const x = t[0] - back, z = t[2];
    A.player.spawn(x, z, Math.atan2(-(t[0] - x), -(t[2] - z)));
    const dy = t[1] - A.player.eyeY;
    A.camera.rotation.x = Math.atan2(dy, back);
  }, [target, back]);
  const cupAt = await page.evaluate(() => {
    const cup = window.__app.cups.cups[0];
    cup.placeAt(cup.counter.clone(), 0);
    cup.contents.set('coffee', 1); cup.show?.();
    return cup.model.getWorldPosition(new cup.model.position.constructor()).toArray();
  });
  await aim(cupAt, 0.9);
  await page.waitForTimeout(2500);
  await page.screenshot({ path: `${out}/web-steam.png` });
  console.log('steam', cupAt, await page.evaluate(() => window.__app.cups.cups[0].steamLevel));
  const basket = await page.evaluate(() => {
    const m = window.__app.world.lids.find((l) => l.kind === 'coffee');
    return m.groundsMesh.getWorldPosition(new m.groundsMesh.position.constructor()).toArray();
  });
  await aim(basket, 0.7);
  await page.waitForTimeout(1500);
  await page.evaluate(() => window.__app.world.lids.find((l) => l.kind === 'coffee').addScoop());
  await page.waitForTimeout(120);
  await page.screenshot({ path: `${out}/web-dust-puff.png` });
  console.log('puff', basket, await page.evaluate(() => window.__app.world.lids.find((l) => l.kind === 'coffee').puffT));
  await browser.close();
})().catch((e) => { console.error(e); process.exit(1); });
