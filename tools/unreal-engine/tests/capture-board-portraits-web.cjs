// #2836: the web side of the leaderboard portrait pair: src/playerportraits.js drawPortraitThumb for the two synthetic
// profiles of BoardsBridgeTests / test_board_portraits.py (Åva 120310101175u1, Bosse without a look), large and at the
// boards' 22 px, on the boards' white card.
//   python3 -m http.server 8836 &   (from the repository root)
//   PLAYWRIGHT_MODULE=… tools/browsertest.sh node tools/unreal-engine/tests/capture-board-portraits-web.cjs http://localhost:8836 OUT.png
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const [base, out] = process.argv.slice(2);
(async () => {
  const browser = await chromium.launch({ headless: true, executablePath: process.env.CHROME_PATH, args: ['--no-sandbox'] });
  try {
    const page = await browser.newPage({ viewport: { width: 560, height: 300 }, deviceScaleFactor: 1 });
    const errors = [];
    page.on('pageerror', (e) => errors.push(e.message));
    await page.goto(`${base}/src/version.js`);
    await page.evaluate(async () => {
      const { drawPortraitThumb } = await import('/src/playerportraits.js');
      document.documentElement.innerHTML = '<body style="margin:0;background:#fff;font:16px Segoe UI,sans-serif;color:#0d171f"></body>';
      const rows = [['1. Åva  ·  26', '120310101175u1'], ['2. Bosse  ·  21', '']];
      const c = document.createElement('canvas'); c.width = 560; c.height = 300; document.body.append(c);
      const ctx = c.getContext('2d');
      ctx.font = '16px Segoe UI, sans-serif'; ctx.fillStyle = '#0d171f'; ctx.textBaseline = 'middle';
      rows.forEach(([label, code], i) => {
        drawPortraitThumb(ctx, code, 20 + i * 150, 20, 128);
        drawPortraitThumb(ctx, code, 330, 40 + i * 30, 22);
        ctx.fillText(label, 360, 51 + i * 30);
      });
      ctx.fillText('Åva', 20, 170); ctx.fillText('Bosse (ingen kod)', 170, 170);
    });
    if (errors.length) throw new Error(errors.join('\n'));
    await page.screenshot({ path: out });
    console.log('capture-board-portraits-web:', out);
  } finally { await browser.close(); }
})().catch((e) => { console.error(e); process.exit(1); });
