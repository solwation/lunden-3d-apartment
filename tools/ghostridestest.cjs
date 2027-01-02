// #3591: another player who rides is seen with the vehicle AND the figure: the room's cleaned states (e-scooter, bicycle, jetpack) into a real
// Ghost (tools/ghostrides.html), counting drawn pixels of each.
// PLAYWRIGHT_MODULE=… tools/browsertest.sh node tools/ghostridestest.cjs http://localhost:8791 [OUT]
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const [base = 'http://localhost:8791', out] = process.argv.slice(2);
(async () => {
  const b = await chromium.launch({ executablePath: process.env.CHROME_PATH, args: ['--no-sandbox', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
  let bad = 0; const check = (ok, label, d) => { console.log(ok ? 'PASS' : 'FAIL', label, d === undefined ? '' : JSON.stringify(d)); if (!ok) bad++; };
  try {
    const page = await b.newPage({ viewport: { width: 480, height: 480 } }), errors = [];
    page.on('pageerror', (e) => errors.push(e.message));
    await page.goto(base + '/tools/ghostrides.html');
    await page.waitForFunction(() => window.__ready, null, { timeout: 120000 });
    for (let i = 0; i < 300 && !(await page.evaluate(() => window.__ride('walk').figurePx)); i++) await page.waitForTimeout(100); // (Foundry's person is built in slices)
    for (const [kind, name] of [['walk', null], ['scooter', 'ghost-scooter'], ['bike', 'ghost-bike'], ['jetpack', 'ghost-jetpack'], ['scooter', 'ghost-scooter'], ['walk', null]]) {
      const r = await page.evaluate((k) => window.__ride(k), kind);
      check(r.vehicle === name && r.bones && r.figurePx > 4000 && (!name || r.vehiclePx > 300), `${kind}: the figure${name ? ' and its vehicle are' : ' is'} drawn`, r);
      if (out) await page.screenshot({ path: `${out}/${kind}.jpg`, type: 'jpeg', quality: 85 });
    }
    check(!errors.length, 'no page errors', errors);
  } finally { await b.close(); }
  process.exit(bad ? 1 : 0);
})();
