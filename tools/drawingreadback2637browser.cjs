// #2637: a fresh browser (a second, restarted client) reads the drawing that the native Unreal player taped up and moved
// through an isolated local Worker (cloudflare/dev.mjs on loopback), and shows it at the same place.
//   node tools/drawingreadback2637browser.cjs <site base> <worker url> <keep.json from test_drawings.py> <out dir>
const kit = require('./testkit.cjs'), fs = require('node:fs'), path = require('node:path');
const [base = 'http://localhost:8137', worker, keepFile, out = '/tmp/drawing2637'] = process.argv.slice(2);
const keep = JSON.parse(fs.readFileSync(keepFile, 'utf8'));
if (!/^http:\/\/(127\.0\.0\.1|localhost):\d+\/?$/.test(worker || '')) throw new Error('A loopback Worker is required');
(async () => {
  const [px, py, pz] = keep.pos, [nx, , nz] = keep.normal, back = 1.3;
  const x = px + nx * back, z = pz + nz * back, yaw = Math.atan2(nx, nz) * 180 / Math.PI;
  const feet = py > 3.25 ? 3.25 : 0, pitch = Math.atan2(py - (feet + 1.6), back) * 180 / Math.PI;
  const browser = await kit.launch(), result = { id: keep.id, errors: [] };
  try {
    const ctx = await browser.newContext({ viewport: kit.SMALL, deviceScaleFactor: 1 });
    const page = await ctx.newPage();
    page.on('pageerror', (e) => result.errors.push(e.message));
    const at = [x, z, yaw, pitch, feet].map((v) => v.toFixed(3)).join(',');
    await page.goto(`${base}/?shot&cloud=${encodeURIComponent(worker.replace(/\/$/, ''))}&at=${at}&time=13&freeze&weather=clear&test=lazy`, { waitUntil: 'commit' });
    await page.waitForFunction(() => window.__app?.renderer, null, { timeout: 600000, polling: 200 }); await kit.skipNameDialog(page);
    await page.waitForFunction((id) => { const p = __app.posters.byId(id); return p && p.mesh.material.map.image?.width > 300; }, keep.id, { timeout: 120000, polling: 500 });
    for (let i = 0; i < 4; i++) await page.evaluate(() => __app.step(0));
    Object.assign(result, await page.evaluate((id) => {
      const p = __app.posters.byId(id), c = p.mesh.material.map.image, g = c.getContext('2d');
      const d = g.getImageData(0, 0, c.width, c.height).data; let ink = 0;
      for (let i = 0; i < d.length; i += 4) if (d[i + 3] > 200 && Math.abs(d[i] - 0xfb) + Math.abs(d[i + 1] - 0xfa) + Math.abs(d[i + 2] - 0xf5) > 60) ink++;
      return { pos: p.rec.pos, normal: p.rec.normal, updated: p.rec.updated, revision: p.rec.revision ?? null, canvas: [c.width, c.height], inkPixels: ink };
    }, keep.id));
    result.samePlace = result.pos.every((v, i) => Math.abs(v - keep.pos[i]) < 1e-9);
    fs.mkdirSync(out, { recursive: true });
    result.file = path.join(out, 'web-reads-native-drawing.png');
    await kit.shot(page, result.file);
    await ctx.close();
  } finally { await browser.close(); }
  fs.writeFileSync(path.join(out, 'web-readback.json'), JSON.stringify(result, null, 1)); console.log(JSON.stringify(result, null, 1));
  if (result.errors.length || !result.samePlace || result.inkPixels < 500) process.exitCode = 1;
})().catch((e) => { console.error(e); process.exitCode = 1; });
