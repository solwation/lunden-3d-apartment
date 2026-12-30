// #2671: capture web reference PNGs for gaze, expressions, talking, blinking/exertion, rain/jacket and snow/coat/breath.
//   python3 -m http.server 8771 &
//   PLAYWRIGHT_MODULE=... tools/browsertest.sh node tools/unreal-engine/capture-avatar-gaze-weather.cjs http://localhost:8771 docs/verification/2671 [shot,...]
const fs = require('fs'), os = require('os'), path = require('path');
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const [base, out, only] = process.argv.slice(2); // only: a comma list of shot names (default all)
const SHOTS = [
  { name: 'gaze-smile', code: '012340100177' },
  { name: 'talk-surprise', code: '012340100177' },
  { name: 'blink-flush', code: '012340100177' },
  { name: 'rain-jacket', code: '012340100177m3' },
  { name: 'snow-coat-breath', code: '012340100177m6' },
  { name: 'standing', code: '012340100177' },
  { name: 'wave', code: '012340100177' }, // #2672: a greeter's wave 1.0 s in
  { name: 'hug', code: '012340100177' }, // #2672: two players hugging 1.0 s in
  { name: 'idle-cross', code: '012340100177' }, // #2348: the living rest's gestures
  { name: 'idle-pockets', code: '012340100177' },
  { name: 'idle-stretch', code: '012340100177' },
];
(async () => {
  fs.mkdirSync(out, { recursive: true });
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'avatar2671-'));
  const ctx = await chromium.launchPersistentContext(dir, {
    headless: true,
    executablePath: process.env.CHROME_PATH,
    viewport: { width: 600, height: 800 },
    args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--no-sandbox'],
  });
  const errors = [];
  try {
    const page = await ctx.newPage();
    page.on('pageerror', (e) => errors.push(e.message));
    for (const s of SHOTS.filter((x) => !only || only.split(',').includes(x.name))) {
      await page.goto(`${base}/tools/unreal-engine/avatar-gaze-weather.html?mode=${s.name}&code=${encodeURIComponent(s.code)}`);
      await page.waitForFunction(() => window.__ready, null, { timeout: 60000 });
      const bones = await page.evaluate(() => window.__shot());
      if (bones) fs.writeFileSync(path.join(out, `web-${s.name}.json`), JSON.stringify(bones, null, 2) + '\n');
      const file = path.join(out, `web-${s.name}.png`);
      await page.locator('canvas').screenshot({ path: file });
      console.log('capture-avatar-gaze-weather:', file);
    }
  } finally {
    await ctx.close();
    fs.rmSync(dir, { recursive: true, force: true });
  }
  if (errors.length) { console.error('page errors:', errors); process.exit(1); }
})();
