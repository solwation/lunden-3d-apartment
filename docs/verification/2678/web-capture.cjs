// #2678 web reference captures: two web players on a local room (cloudflare/dev.mjs) share the BIO film. Windows Chrome.
const path = require('path');
const { chromium } = require(process.env.PLAYWRIGHT_MODULE);
const OUT = process.env.OUT, SITE = process.env.SITE, CLOUD = process.env.CLOUD;
const R = { x: -1500, z: -1500 }, door = { x: (-29.9 + -27.8) / 2, z: 23.8 - 0.95 };
const info = {};
const shot = (page, name) => page.screenshot({ path: path.join(OUT, name + '.png'), timeout: 120000 });
async function player(browser, name) {
  const context = await browser.newContext({ viewport: { width: 1280, height: 720 } });
  const page = await context.newPage();
  page.on('dialog', d => d.dismiss());
  await page.goto(`${SITE}?shot&at=${door.x},${door.z},180,0&time=13&freeze&cloud=${encodeURIComponent(CLOUD)}`, { waitUntil: 'load', timeout: 120000 });
  await page.waitForFunction(() => window.__app?.player, null, { timeout: 120000 });
  await page.waitForTimeout(5000);
  const skip = page.getByRole('button', { name: 'Hoppa över' });
  const name0 = page.locator('#player-name, input[placeholder="valfritt namn"]').first();
  if (await name0.isVisible().catch(() => false)) { await name0.fill(name).catch(() => {}); await page.getByRole('button', { name: 'OK' }).click().catch(() => {}); }
  if (await skip.isVisible().catch(() => false)) await skip.click().catch(() => {});
  for (let tries = 0; ; tries++) {
    await page.bringToFront();
    if (await skip.isVisible().catch(() => false)) await skip.click().catch(() => {});
    await page.evaluate(() => window.__app.use({ kind: 'playhouse' }));
    const ok = await page.waitForFunction(() => window.__app.player.inPlayroom, null, { timeout: 20000 }).then(() => true, () => false);
    if (ok) break;
    await shot(page, 'debug-' + name + tries);
    if (tries >= 2) throw new Error(name + ' did not enter the playroom');
  }
  await page.waitForTimeout(2500);
  console.log('ready', name, new Date().toISOString());
  return page;
}
const at = async (page, lx, lz, yawDeg, pitchDeg = 3) => {
  await page.evaluate(([x, z, yaw, pitch]) => { const a = window.__app; a.player.spawn(x, z, yaw * Math.PI / 180); a.camera.rotation.x = pitch * Math.PI / 180; },
    [R.x + lx, R.z + lz, yawDeg, pitchDeg]);
  await page.waitForTimeout(1500);
};
const status = (page) => page.locator('#cinema-player [role="status"]').textContent().catch(() => null);
(async () => {
  const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH,
    args: ['--autoplay-policy=no-user-gesture-required', '--use-angle=d3d11', '--enable-gpu', '--ignore-gpu-blocklist'] });
  const a = await player(browser, 'Klara'), b = await player(browser, 'Webb');
  // A takes control and chooses a film by its id, then pauses it
  await at(a, -7.6, -1.6, 90);
  await a.evaluate(() => window.__app.cinema.show());
  await a.waitForTimeout(4000);
  await a.fill('#cinema-url', 'IAVdGTQxxR4');
  await a.click('#cinema-player form button[type="submit"]');
  await a.waitForTimeout(12000);
  await a.evaluate(() => window.__app.cinema.show());
  await a.waitForTimeout(3000);
  info.aStatus = await status(a);
  await shot(a, 'web-shared-dialog-control');
  console.log('a shot', info.aStatus);
  await a.click('#cinema-player [data-cinema="pause"]').catch(() => {});
  await a.waitForTimeout(2000);
  // B sees A's film and who controls
  await at(b, -4.5, -1.6, 90);
  await b.waitForTimeout(8000);
  await shot(b, 'web-shared-peer-paused');
  await at(b, -7.6, -1.6, 90);
  await b.evaluate(() => window.__app.cinema.show());
  await b.waitForTimeout(3000);
  info.bStatus = await status(b);
  info.state = await b.evaluate(() => window.__app.cinema.state);
  await shot(b, 'web-shared-dialog-other');
  console.log(JSON.stringify(info));
  await browser.close();
})().catch(e => { console.error(e); process.exit(1); });
