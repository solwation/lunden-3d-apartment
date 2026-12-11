// #2677 web reference captures from the published site (the web revision on main), Windows Chrome.
const path = require('path');
const { chromium } = require(process.env.PLAYWRIGHT_MODULE);
const OUT = process.env.OUT, SITE = 'https://solwation.github.io/lunden-3d-apartment/';
const R = { x: -1500, z: -1500 }, door = { x: (-29.9 + -27.8) / 2, z: 23.8 - 0.95 };
const shots = {};
(async () => {
  const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH, args: ['--autoplay-policy=no-user-gesture-required', '--use-angle=d3d11', '--enable-gpu', '--ignore-gpu-blocklist', '--enable-unsafe-webgpu'] });
  const page = await browser.newPage({ viewport: { width: 1280, height: 720 } });
  page.on('dialog', d => d.dismiss());
  const dismiss = async () => { const b = page.getByRole('button', { name: 'Hoppa över' }); if (await b.isVisible().catch(() => false)) { await b.click().catch(() => {}); await page.waitForTimeout(500); } };
  await page.goto(`${SITE}?shot&at=${door.x},${door.z},180,0&time=13&freeze`, { waitUntil: 'load', timeout: 120000 });
  await page.waitForFunction(() => window.__app?.player, null, { timeout: 120000 });
  await page.waitForTimeout(6000);
  const info = await page.evaluate(() => ({ html: document.querySelector('meta[name="build"]')?.content ?? null, title: document.title }));
  shots.page = info;
  await dismiss();
  await page.evaluate(() => window.__app.use({ kind: 'playhouse' }));
  await page.waitForFunction(() => window.__app.player.inPlayroom, null, { timeout: 20000 });
  await page.waitForTimeout(2500);
  const at = async (lx, lz, yawDeg, pitchDeg = 0) => {
    await page.evaluate(([x, z, yaw, pitch]) => { const a = window.__app; a.player.spawn(x, z, yaw * Math.PI / 180); a.camera.rotation.x = pitch * Math.PI / 180; },
      [R.x + lx, R.z + lz, yawDeg, pitchDeg]);
    await page.waitForTimeout(1500);
  };
  const shot = async (name) => { await dismiss(); await page.screenshot({ path: path.join(OUT, name + '.png'), timeout: 120000 }); shots[name] = true; };
  // posters on the east wall, from the rear aisle (Unreal: pt(-370,-160) facing poster 3)
  await at(-3.7, -1.6, -110, 5);
  await page.waitForTimeout(8000);
  await shot('web-bio-posters');
  await at(-6.0, -1.6, 90, 3);
  await shot('web-bio-screen-idle');
  // E on the screen: the dialog with suggestions
  await at(-7.6, -1.6, 90, 3);
  await page.evaluate(() => window.__app.cinema.show());
  await page.waitForTimeout(9000);
  shots.status1 = await page.locator('#cinema-player [role="status"]').textContent().catch(() => null);
  await shot('web-bio-dialog-suggestions');
  await page.fill('#cinema-url', 'rymden dokumentär').catch(() => {});
  await page.click('#cinema-player form button[type="submit"]').catch(() => {});
  await page.waitForTimeout(6000);
  shots.status2 = await page.locator('#cinema-player [role="status"]').textContent().catch(() => null);
  await shot('web-bio-dialog-search');
  const first = page.locator('#cinema-player .cinema-result').first();
  if (await first.count()) { await first.click().catch(() => {}); }
  await page.waitForTimeout(9000);
  await dismiss();
  await at(-4.5, -1.6, 90, 3);
  await page.waitForTimeout(12000);
  await shot('web-bio-screen-film');
  // an unavailable film
  await at(-7.6, -1.6, 90, 3);
  await page.evaluate(() => { const c = window.__app.cinema; if (!c.open) c.show(); });
  await page.waitForTimeout(4000);
  await page.fill('#cinema-url', 'https://youtu.be/AAAAAAAAAAA').catch(() => {});
  await page.click('#cinema-player form button[type="submit"]').catch(() => {});
  await page.waitForTimeout(10000);
  await at(-4.5, -1.6, 90, 3);
  await page.waitForTimeout(3000);
  shots.watch = await page.evaluate(() => document.querySelector('.cinema-world-loading span')?.textContent ?? null);
  await shot('web-bio-unavailable');
  console.log(JSON.stringify(shots));
  await browser.close();
})().catch(e => { console.error(e); process.exit(1); });
