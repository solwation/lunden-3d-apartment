// #2854: a fresh browser (a restarted second client) reads the desk sheet that the native Unreal player drew and put
// back through an isolated local Worker (cloudflare/dev.mjs on loopback): the web's pullPaper puts it on its own desk,
// and the drawing mode shows it from above.
//   node tools/drawingpaper2854browser.cjs <site base> <worker url> <keep.json from test_drawings.py> <out dir>
const kit = require('./testkit.cjs'), fs = require('node:fs'), path = require('node:path');
const [base = 'http://localhost:8137', worker, keepFile, out = '/tmp/drawing2854'] = process.argv.slice(2);
const keep = JSON.parse(fs.readFileSync(keepFile, 'utf8'));
if (!/^http:\/\/(127\.0\.0\.1|localhost):\d+\/?$/.test(worker || '')) throw new Error('A loopback Worker is required');
if (!keep.paper) throw new Error('The keep file has no desk paper (run test_drawings with #2854)');
(async () => {
  const browser = await kit.launch(), result = { updated: keep.paper.updated, errors: [] };
  try {
    const ctx = await browser.newContext({ viewport: { width: 1280, height: 720 }, deviceScaleFactor: 1 });
    const page = await ctx.newPage();
    page.on('pageerror', (e) => result.errors.push(e.message));
    // Sovrum 3 on the upper floor, south of the desk (src/config.js DRAWING x 1.93, z 0.855; LEVELS[1].floor 3.25)
    await page.goto(`${base}/?shot&cloud=${encodeURIComponent(worker.replace(/\/$/, ''))}&at=1.9,1.9,0,-30,3.25&time=13&freeze&weather=clear&test=lazy`, { waitUntil: 'commit' });
    await page.waitForFunction(() => window.__app?.renderer && window.__app?.drawing, null, { timeout: 600000, polling: 200 }); await kit.skipNameDialog(page);
    await page.evaluate(() => __app.cloud.sync());
    await page.waitForFunction(() => !__app.drawing.blank, null, { timeout: 120000, polling: 500 });
    Object.assign(result, await page.evaluate(({ red, blue }) => {
      const c = __app.drawing.canvas, g = c.getContext('2d');
      const d = g.getImageData(0, 0, c.width, c.height).data; let ink = 0;
      for (let i = 0; i < d.length; i += 4) if (Math.abs(d[i] - 0xfb) + Math.abs(d[i + 1] - 0xfa) + Math.abs(d[i + 2] - 0xf5) > 60) ink++;
      const near = ([x, y], want) => { // any pixel in a 13 x 13 patch close to the crayon colour
        const p = g.getImageData(x - 6, y - 6, 13, 13).data;
        for (let i = 0; i < p.length; i += 4) if (Math.abs(p[i] - want[0]) + Math.abs(p[i + 1] - want[1]) + Math.abs(p[i + 2] - want[2]) < 150) return true;
        return false;
      };
      return { canvas: [c.width, c.height], inkPixels: ink, red: near(red, [0xd8, 0x31, 0x2e]), blue: near(blue, [0x2f, 0x6f, 0xd6]) };
    }, keep.paper));
    result.pulledUpdated = await page.evaluate(() => JSON.parse(localStorage.getItem('lunden.drawing.updated') ?? 'null'));
    // the drawing mode over the sheet, as a player would open it
    await page.evaluate(() => { __app.beginDraw(); __app.drawing.update(1); });
    for (let i = 0; i < 4; i++) await page.evaluate(() => __app.step(0));
    fs.mkdirSync(out, { recursive: true });
    result.file = path.join(out, 'web-reads-native-paper.png');
    await kit.shot(page, result.file);
    await ctx.close();
  } finally { await browser.close(); }
  fs.writeFileSync(path.join(out, 'web-paper-readback.json'), JSON.stringify(result, null, 1)); console.log(JSON.stringify(result, null, 1));
  if (result.errors.length || result.inkPixels < 2000 || !result.red || !result.blue) process.exitCode = 1;
})().catch((e) => { console.error(e); process.exitCode = 1; });
