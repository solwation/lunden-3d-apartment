// #2365: which top-level src entries the web client loads after the ordinary "Spela online" entry (no test params).
const fs = require('fs');
const { chromium } = require(process.env.PLAYWRIGHT_MODULE);
const [base, listFile, out] = process.argv.slice(2);
const want = fs.readFileSync(listFile, 'utf8').trim().split('\n');
(async () => {
  const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH, args: ['--no-sandbox', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
  const page = await browser.newPage({ viewport: { width: 960, height: 600 } });
  const errors = []; page.on('pageerror', e => errors.push(e.message));
  const reqs = new Set(); browser.contexts()[0].on('request', r => { try { if (!r.serviceWorker()) reqs.add(new URL(r.url()).pathname); } catch {} });
  const t0 = Date.now(); const steps = [];
  await page.goto(base + '/index.html', { waitUntil: 'domcontentloaded' });
  await page.waitForSelector('[data-splash-play]', { state: 'visible', timeout: 60000 });
  steps.push('splash visible'); await page.click('[data-splash-play]'); steps.push('clicked Spela online');
  await page.waitForFunction(() => window.__app?.player, null, { timeout: 240000, polling: 500 }); steps.push('game app ready');
  const dlg = await page.$('#player-dialog:not([hidden])'); if (dlg) { steps.push('player dialog shown'); }
  await page.waitForTimeout(5000);
  // open the look dialog the ordinary way so its on-demand preview is requested too
  const opened = await page.evaluate(() => { try { window.__app.openAvatarCustomizer(); return true; } catch (e) { return String(e); } });
  steps.push('look dialog opened: ' + opened); await page.waitForTimeout(3000);
  const loaded = [...reqs].filter(p => p.includes('/src/'));
  const names = new Set(loaded.map(p => p.replace(/^.*\/src\//, '').replace(/\.js$/, '')));
  const missing = want.filter(m => !names.has(m));
  const res = { base, seconds: Math.round((Date.now() - t0) / 1000), steps, checked: want.length, loaded: want.length - missing.length, missing, pageErrors: errors.slice(0, 5) };
  fs.writeFileSync(out, JSON.stringify(res, null, 1)); console.log(JSON.stringify(res));
  await browser.close();
})().catch(e => { console.error(e); process.exit(1); });
