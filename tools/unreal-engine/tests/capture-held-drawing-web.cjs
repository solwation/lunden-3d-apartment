// #2858: the web side of the held drawing pair: the game in Sovrum 3 south of the desk (Unreal's test_drawings STAND,
// looking north), a crayon house (test_drawings.py HOUSE) taken into the hand with HeldDrawing.take, 1280 × 720.
//   python3 -m http.server 8858 &   (from the repository root)
//   PLAYWRIGHT_MODULE=… tools/browsertest.sh node tools/unreal-engine/tests/capture-held-drawing-web.cjs http://localhost:8858 OUT.png
const os = require('os'), fs = require('fs'), path = require('path');
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const [base, out] = process.argv.slice(2);
const HOUSE = [[[180, 520], [180, 300]], [[180, 300], [460, 300]], [[460, 300], [460, 520]], [[140, 520], [720, 520]],
  [[150, 310], [320, 170]], [[320, 170], [490, 310]], [[290, 520], [290, 420]], [[290, 420], [350, 420]],
  [[350, 420], [350, 520]], [[640, 110], [700, 110]], [[670, 80], [670, 140]], [[628, 70], [712, 150]], [[628, 150], [712, 70]]];
(async () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'helddrawing-'));
  const ctx = await chromium.launchPersistentContext(dir, { headless: true, executablePath: process.env.CHROME_PATH,
    viewport: { width: 1280, height: 720 }, args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--no-sandbox'] });
  const errors = [];
  try {
    const page = await ctx.newPage();
    page.on('pageerror', (e) => errors.push(e.message));
    await page.goto(`${base}/?shot&time=13&month=6&weather=clear&mp=0&cloud=&at=1.5,2.0,0,0,3.25`, { waitUntil: 'domcontentloaded' });
    await page.waitForFunction(() => window.__app?.heldDrawing, null, { timeout: 420000 });
    const skip = page.getByRole('button', { name: 'Hoppa över' });
    if (await skip.isVisible().catch(() => false)) await skip.click();
    await page.waitForFunction(() => (window.__app?.renderer?.info.render.triangles ?? 0) > 50000, null, { timeout: 420000 });
    await page.evaluate((strokes) => {
      const c = document.createElement('canvas'); c.width = 840; c.height = 594;
      const g = c.getContext('2d'); g.strokeStyle = '#1f5fbf'; g.lineWidth = 9; g.lineCap = 'round';
      for (const [[ax, ay], [bx, by]] of strokes) { g.beginPath(); g.moveTo(ax, ay); g.lineTo(bx, by); g.stroke(); }
      window.__app.heldDrawing.take(c.toDataURL('image/png'), null, { silent: true });
    }, HOUSE);
    await page.waitForTimeout(3000);
    // The web's own texture keeps the size of its first, empty canvas (three.js allocates WebGL2 storage once), so the
    // held sheet renders black there; a fresh upload shows the picture HeldDrawing paints (paintPoster(img, 1)).
    if (process.env.HELD_FRESH_UPLOAD) await page.evaluate(() => { const t = window.__app.heldDrawing.tex; t.dispose(); t.needsUpdate = true; });
    await page.waitForTimeout(3000);
    await page.screenshot({ path: out });
    console.log('capture-held-drawing-web:', out);
  } finally { await ctx.close(); }
  if (errors.length) console.error('page errors:', errors.slice(0, 3).join(' | '));
})().catch((e) => { console.error(e); process.exit(1); });
