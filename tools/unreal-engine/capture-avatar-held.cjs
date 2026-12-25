// #2348: capture the web side of the held things (avatar-held.html).
//   python3 -m http.server 8771 &
//   PLAYWRIGHT_MODULE=... tools/browsertest.sh node tools/unreal-engine/capture-avatar-held.cjs http://localhost:8771 docs/verification/2348/held
const fs = require('fs'), os = require('os'), path = require('path');
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const [base, out, only] = process.argv.slice(2); // only: a comma list of shot names (default all)
const SHOTS = ['cup', 'bag', 'box', 'binoculars', 'flashlight', 'fish', 'sharkfin', 'phone', 'reach-handle', 'reach-low',
  'aim-rifle', 'aim-nerf', 'aim-bow', 'aim-wand', 'aim-saber', 'aim-ball',
  'sleep-sit', 'sleep-legs', 'sleep-lie', 'sleep-side',
  'turn-step', 'lean-curve', 'sit-long', 'jump-up', 'jump-fall', 'stair-rail', 'knock-hit', 'knock-head', 'knock-fall', 'self-stand', 'self-hit-left', 'self-swing', 'self-head-left', 'self-twice-left', 'self-typing'].map((name) => ({ name }))
  .concat(['sway-rest', 'sway-turn'].map((name) => ({ name, code: '012341100177' }))) // #2348: long hair (test_peer_sway.py)
  .concat(['skirt-rest', 'skirt-turn'].map((name) => ({ name, code: '310231011177v6p273' }))) // #2348: the skirt (test_peer_skirt.py)
  .concat(['fly-on', 'fly-off'].map((name) => ({ name, code: '012341101177' }))); // #2348: long hair and a beard (test_peer_flyaway.py)
(async () => {
  fs.mkdirSync(out, { recursive: true });
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'avatar2348-'));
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
      await page.goto(`${base}/tools/unreal-engine/avatar-held.html?key=${s.name}&code=${s.code ?? '012340100177'}`);
      await page.waitForFunction(() => window.__ready, null, { timeout: 60000 });
      await page.evaluate(() => window.__shot());
      const file = path.join(out, `web-held-${s.name}.png`);
      await page.locator('canvas').screenshot({ path: file });
      console.log('capture-avatar-held:', file, JSON.stringify(await page.evaluate(() => window.__sway ?? null)));
    }
  } finally {
    await ctx.close();
    fs.rmSync(dir, { recursive: true, force: true });
  }
  if (errors.length) { console.error('page errors:', errors); process.exit(1); }
})();
