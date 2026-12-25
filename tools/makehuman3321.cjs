// #3321: pictures and numbers for the MakeHuman evaluation (tools/makehuman3321.html). Data comes from a local cache, not the repo:
// MH_DIR = base.obj, default.mhskel, default_weights.mhw and the caucasian-/universal- *.target files of makehuman a8bc2d54
// (makehuman/data/…); MESHOPT_DIR = the unpacked npm package meshoptimizer@0.22.0.
// MH_DIR=… MESHOPT_DIR=… tools/browsertest.sh node tools/makehuman3321.cjs http://127.0.0.1:8321 docs/verification/3321
const fs = require('fs'), path = require('path'), zlib = require('zlib');
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const [base = 'http://127.0.0.1:8321', out = 'docs/verification/3321'] = process.argv.slice(2);
(async () => {
  fs.mkdirSync(out, { recursive: true }); const errors = [];
  const browser = await chromium.launch({ args: ['--no-sandbox', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
  try {
    const page = await browser.newPage({ viewport: { width: 1600, height: 1200 } });
    page.on('pageerror', (e) => errors.push(e.message)); page.on('console', (m) => { if (m.type() === 'error' || m.type() === 'warning' && /shader|program/i.test(m.text())) errors.push(m.text()); });
    const serve = (dir) => (route) => { const f = path.join(dir, path.basename(new URL(route.request().url()).pathname)); return route.fulfill({ path: f, contentType: f.endsWith('.js') ? 'text/javascript' : 'text/plain' }); };
    await page.route('**/mh/**', serve(process.env.MH_DIR)); await page.route('**/meshopt/**', serve(process.env.MESHOPT_DIR));
    if (process.env.THREE_DIR) await page.route('https://cdn.jsdelivr.net/npm/three@0.170.0/**', (r) => r.fulfill({ path: path.join(process.env.THREE_DIR, new URL(r.request().url()).pathname.split('three@0.170.0/')[1]), contentType: 'text/javascript' }));
    await page.goto(base + '/tools/makehuman3321.html', { waitUntil: 'domcontentloaded' });
    await page.waitForFunction(() => window.ready, null, { polling: 200, timeout: 600000 });
    const only = (process.env.ONLY || 'helfigur,ansikte,poser,avstand,forenkling,matt').split(',');
    for (const name of ['helfigur', 'ansikte', 'poser', 'avstand']) if (only.includes(name)) fs.writeFileSync(path.join(out, name + '.png'), Buffer.from(await page.evaluate((n) => window.shot(n), name), 'base64'));
    const report = { stats: await page.evaluate(() => window.stats) };
    if (only.includes('forenkling')) { const l = await page.evaluate(() => window.lod()); fs.writeFileSync(path.join(out, 'forenkling.png'), Buffer.from(l.png, 'base64')); report.lod = l.levels; }
    if (only.includes('matt')) {
      report.frameMs = await page.evaluate(() => window.bench(3, 6));
      const d = await page.evaluate(() => window.data());
      const size = (bufs) => { const b = Buffer.concat(bufs); return { raw: b.length, gzip: zlib.gzipSync(b, { level: 9 }).length, brotli: zlib.brotliCompressSync(b).length }; };
      const t = Object.values(d.targets).map((x) => size(x.map((s) => Buffer.from(s, 'base64'))));
      const avg = (k) => Math.round(t.reduce((s, x) => s + x[k], 0) / t.length);
      report.today = d.todays; report.trialRuntimeBytes = d.trialBytes;
      report.download = {
        todayGlb: size([fs.readFileSync('models/avatar-rigged.glb')]),
        trialShared: size(d.shared.map((s) => Buffer.from(s, 'base64'))),
        trialTargetsUsed: { count: t.length, raw: avg('raw'), brotliAvg: avg('brotli'), brotliTotal: t.reduce((s, x) => s + x.brotli, 0) },
      };
    }
    report.errors = errors;
    fs.writeFileSync(path.join(out, 'browser.json'), JSON.stringify(report, null, 1));
    console.log(JSON.stringify(report));
    if (errors.length) process.exitCode = 1;
  } finally { await browser.close(); }
})().catch((e) => { console.error(e); process.exitCode = 1; });
