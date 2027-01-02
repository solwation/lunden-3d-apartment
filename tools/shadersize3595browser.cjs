// #3595: a fragment shader that is too long holds up Direct3D for half a minute. This loads the real game, waits until every program of the site is
// prepared, puts the suit on and fails when a program is longer than `LIMIT`, when there are more programs than `COUNT`, or when the first
// pictures had to compile a shadow program of their own. No graphics card needed: lengths, not times.
//   python3 tools/devserve.py 8821 . & tools/browsertest.sh node tools/shadersize3595browser.cjs http://localhost:8821
// The figure's full shader was 180 000 characters and took Direct3D 24 s; the longest one now (a ground with every lamp, 2027-01-02) is 100 200 and takes 2-3 s.
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const LIMIT = +(process.env.LIMIT ?? 110000), COUNT = +(process.env.COUNT ?? 420), base = process.argv[2] ?? 'http://localhost:8821';
(async () => {
  const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH, args: ['--no-sandbox', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
  try {
    const page = await browser.newPage({ viewport: { width: 480, height: 300 } });
    await page.addInitScript(() => {
      const G = WebGL2RenderingContext.prototype, source = G.shaderSource, got = window.__sources = [];
      G.shaderSource = function (shader, text) { if (this.getShaderParameter(shader, this.SHADER_TYPE) === this.FRAGMENT_SHADER) got.push({ n: text.length, name: text.match(/#define SHADER_NAME (\S+)/)?.[1] ?? text.match(/#define SHADER_TYPE (\S+)/)?.[1] ?? '?', state: window.__app?.warm?.state ?? 'start', depth: /#define SHADER_TYPE MeshDepthMaterial/.test(text) }); return source.call(this, shader, text); };
    });
    await page.goto(`${base}/?warm&shot&time=13&month=6&day=20&weather=clear&cloud=`, { waitUntil: 'commit' });
    const until = (f) => page.waitForFunction(f, null, { timeout: 600000, polling: 1000 });
    await until(() => window.__app?.warm?.done);
    // (the rest at once, without the pauses that leave room for play: only the texts matter here)
    await page.evaluate(() => { const w = __app.warm; while (w.late.length) { w.lateWaiting = false; w.lateSlice(true); } });
    await page.evaluate(() => { __app.suit.putOn(); }); await page.waitForTimeout(8000);
    const all = await page.evaluate(() => __sources), long = [...all].sort((a, b) => b.n - a.n), late = all.filter((s) => s.depth && /^draw/.test(s.state));
    console.log(`${all.length} programs; the longest: ${long.slice(0, 5).map((s) => `${s.name} ${s.n}`).join(', ')}; shadow programs ${all.filter((s) => s.depth).length}, in the first pictures ${late.length}`);
    const wrong = [long[0].n > LIMIT && `${long[0].name} is ${long[0].n} characters, more than ${LIMIT}`, all.length > COUNT && `${all.length} programs, more than ${COUNT}`, late.length && `${late.length} shadow programs were not prepared`].filter(Boolean);
    if (wrong.length) { console.error('FAIL ' + wrong.join('; ')); process.exitCode = 1; } else console.log('ok');
  } finally { await browser.close(); }
})().catch((e) => { console.error(e); process.exit(1); });
