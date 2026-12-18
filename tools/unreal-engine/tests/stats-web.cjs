// #2644: the web half of the statistics comparison: the same counters as test_stats.py's two players in the web's
// statistics panel and Meny → Medaljer (#2876: with steps, stairs, time at home, sitting and lying, and B's sandwiches, dishes and rubbish bags). Offline (&cloud= empty), so nothing reaches a Worker.
//   tools/browsertest.sh node tools/unreal-engine/tests/stats-web.cjs http://localhost:PORT OUT
const fs = require('node:fs'), path = require('node:path');
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const [site, out] = process.argv.slice(2);
const PLAYERS = {
  // #2876: A also walked, climbed, sat and lay (illustrative values; test_stats.py's walk gives its own)
  a: { name: 'Spelare A', stats: { doors: 2, lights: 1, fridge: 1, cabinets: 1, steps: 12, metres: 7.6, stairs: 2, sat: 1, lay: 1,
    seconds: 75, medalsSeeded: true } },
  b: { name: 'Spelare B', stats: { doors: 500, taps: 1, sandwiches: 1, cucumberSlices: 3, washed: 2, dishwasher: 1, rubbishOut: 1,
    medalsSeeded: true } },
};
(async () => {
  fs.mkdirSync(out, { recursive: true });
  const browser = await chromium.launch(process.env.CHROME_PATH ? { executablePath: process.env.CHROME_PATH } : {}), summary = {};
  try {
    for (const [key, player] of Object.entries(PLAYERS)) {
      const ctx = await browser.newContext({ viewport: { width: 1280, height: 720 } });
      const p = await ctx.newPage();
      await p.route('https://cdn.jsdelivr.net/npm/three@0.170.0/**', r => {
        const f = path.join(process.env.HOME, '.cache/three-0.170.0', r.request().url().split('three@0.170.0/')[1]);
        return fs.existsSync(f) ? r.fulfill({ path: f, contentType: 'text/javascript' }) : r.abort();
      });
      await p.addInitScript(([n, s]) => {
        localStorage.setItem('lunden.name', n); localStorage.setItem('lunden.playerId', `stats-2644-${n.slice(-1)}`);
        localStorage.setItem('lunden.stats', JSON.stringify(s)); sessionStorage.setItem('lunden.nameSkipped', '1');
      }, [player.name, player.stats]);
      await p.goto(`${site}/?shot&test=lazy&cloud=&freeze&time=12&month=12`, { waitUntil: 'commit' });
      await p.waitForFunction(() => window.__app?.medals?.ready, null, { timeout: 240000 });
      await p.evaluate(() => { __app.medals.check(); __app.medals.queue.length = 0; __app.medals.pop.hidden = true; });
      await p.evaluate(() => { document.getElementById('overlay').hidden = true; for (let e = document.getElementById('stats').parentElement; e; e = e.parentElement) e.hidden = false; document.getElementById('stats-btn').click(); });
      await p.waitForSelector('#stats:not([hidden])');
      summary[key] = { rows: await p.evaluate(() => [...document.querySelectorAll('#stats-body .stat-row')].map(r => r.innerText.replace(/\s+/g, ' ')).filter(t => /Dörrar|Kranar|Kylskåpet öppnat|Lampor|Steg|Trappturer|Satt ner|Lagt sig|Tid i lägenheten|Tvättat händerna|Vardagsuppdrag|Mackor|Diskat|Soppåsar/.test(t))) };
      await p.locator('#stats').screenshot({ path: `${out}/web-statistik-${key}.png` });
      await p.evaluate(() => { document.getElementById('stats-close').click(); document.getElementById('menu-medals').click(); });
      await p.waitForSelector('#medal-grid li');
      summary[key].count = await p.evaluate(() => document.getElementById('medal-count').textContent);
      summary[key].first = await p.evaluate(() => [...document.querySelectorAll('#medal-grid li')].slice(0, 3).map(li => li.innerText.replace(/\s+/g, ' ')));
      await p.locator('#medal-dialog .card').screenshot({ path: `${out}/web-medaljer-${key}.png` });
      await ctx.close();
    }
  } finally { await browser.close(); }
  fs.writeFileSync(`${out}/web-summary.json`, JSON.stringify(summary, null, 1) + '\n');
  console.log('STATS_WEB', JSON.stringify(summary));
})().catch(e => { console.error(e); process.exit(1); });
