// #2348: the handrails the web's avatars hold (src/avatarstairs.js registerRail, filled by the stair builders), written to
// tools/unreal-engine/avatar-rails.json for ABP_LundenAvatar. World metres [x, y up, z]. The page is the real game; only
// the served avatarstairs.js gets one added line that shows its list, so no web source changes.
//   python3 -m http.server 8773 &
//   PLAYWRIGHT_MODULE=... tools/browsertest.sh node tools/unreal-engine/capture-avatar-rails.cjs http://localhost:8773
const fs = require('fs'), path = require('path');
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const base = process.argv[2], out = path.join(__dirname, 'avatar-rails.json');
(async () => {
  const errors = [];
  const browser = await chromium.launch({ headless: true, executablePath: process.env.CHROME_PATH, args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--no-sandbox'] });
  try {
    const page = await browser.newPage({ viewport: { width: 640, height: 400 } });
    page.on('pageerror', (e) => { errors.push(e.message); console.error('page error:', e.message); });
    const source = fs.readFileSync(path.join(__dirname, '../../src/avatarstairs.js'), 'utf8');
    await page.route('**/src/avatarstairs.js*', (route) => route.fulfill({ contentType: 'text/javascript', body: `${source}\nglobalThis.__rails = rails;\n` }));
    await page.goto(`${base}/index.html?shot&figur=lokal`);
    // the stair houses are built well after the flat: wait for more than the flats' own rails, then until it rests
    let count = 0, same = 0;
    const end = Date.now() + 420000;
    while (same < 5) {
      if (Date.now() > end) throw new Error(`capture-avatar-rails: only ${count} rails after 7 min`);
      await page.waitForTimeout(3000);
      const now = await page.evaluate(() => globalThis.__rails?.length ?? 0);
      same = now > 20 && now === count ? same + 1 : 0;
      count = now;
    }
    const rails = await page.evaluate(() => globalThis.__rails.map((r) => r.pts.map((p) => p.map((v) => Math.round(v * 1000) / 1000))));
    rails.sort((a, b) => JSON.stringify(a).localeCompare(JSON.stringify(b)));
    fs.writeFileSync(out, `{"formatVersion": 1, "what": "#2348: the web's registered handrails (src/avatarstairs.js), world metres [x, y, z]. Written by capture-avatar-rails.cjs; never edit by hand.",\n "rails": [\n${rails.map((r) => `  ${JSON.stringify(r)}`).join(',\n')}\n ]}\n`);
    console.log(`capture-avatar-rails: ${rails.length} rails, ${rails.reduce((n, r) => n + r.length - 1, 0)} segments -> ${out}`);
  } finally {
    await browser.close();
  }
})();
