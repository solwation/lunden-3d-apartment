// #3122: the web half of the menu comparison with capture_ui.py: the start screen of a returning player, the pause menu
// (closed and with "Fler val" scrolled), the settings dialog and its instructions at 1280 x 720 and 1920 x 1080, and the
// measured boxes, fonts and colours of their parts (menu-web.json). Offline (&cloud= empty). Windows node with Chrome:
//   PLAYWRIGHT_MODULE=… CHROME_PATH=… node tools/unreal-engine/tests/menu-web.cjs OUT_DIR [BASE_URL]
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const fs = require('node:fs');

const [out, base = 'http://localhost:8137'] = process.argv.slice(2);
const PARTS = ['.welcome-layout', '#menu-kicker', '#menu-title', '#menu-desc', '.welcome-highlights', '#player-badge', '#player-new', '#share-note',
  '#start-mouse', '#start-touch', '#menu-settings', '#welcome-more summary', '#welcome-more .menu-section-title', '#to-start', '#quit',
  '.welcome-board', '.welcome-board-kicker', '.welcome-board h2', '.welcome-board-desc', '.welcome-score-status', '.welcome-board-foot', '.welcome-foot', '#corner-qr',
  '#settings-dialog .card', '#settings-close', '#settings-dialog .kicker', '#settings-title', '#settings-dialog .menu-section-title', '#menu-chat-setting',
  '#quality-level', '#quality-level button', '#quality-level button[aria-checked="true"]', '#quality-note', '#toggle-instructions', '#instructions', '#instructions kbd'];

const measure = (page) => page.evaluate((parts) => Object.fromEntries(parts.map((sel) => {
  const el = document.querySelector(sel);
  if (!el || !el.getClientRects().length) return [sel, null];
  const r = el.getBoundingClientRect(), s = getComputedStyle(el);
  return [sel, { box: [r.x, r.y, r.width, r.height].map((n) => Math.round(n * 10) / 10), font: `${s.fontWeight} ${s.fontSize}/${s.lineHeight} ${s.fontFamily}`,
    spacing: s.letterSpacing, color: s.color, background: s.backgroundColor, border: `${s.borderTopWidth} ${s.borderTopColor}`, radius: s.borderRadius,
    text: el.innerText.slice(0, 60) }];
})), PARTS);

(async () => {
  fs.mkdirSync(out, { recursive: true });
  const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH || undefined });
  const result = {};
  try {
    for (const [w, h] of [[1280, 720], [1920, 1080]]) {
      const page = await (await browser.newContext({ viewport: { width: w, height: h } })).newPage();
      page.on('pageerror', (e) => console.error('page error', e.message));
      await page.goto(`${base}/?cloud=&freeze&time=12&month=6`, { waitUntil: 'commit' });
      await page.waitForFunction(() => ['done', 'drawn', 'skipped'].includes(window.__app?.warm?.state), null, { timeout: 600000, polling: 1000 });
      await page.waitForTimeout(1500);
      const keep = async (name) => { result[`${name}-${h}`] = await measure(page); await page.screenshot({ path: `${out}/web-${name}-${h}.png` }); };
      await page.evaluate(() => { const d = document.getElementById('player-dialog'); if (d && !d.hidden) [...d.querySelectorAll('button')].find((b) => /Hoppa/.test(b.textContent))?.click(); });
      await page.waitForTimeout(800);
      await keep('start');
      await page.hover('#start-mouse'); await page.waitForTimeout(300);
      await page.evaluate(() => document.getElementById('menu-settings').click());
      await page.waitForTimeout(500);
      await keep('settings');
      await page.evaluate(() => document.getElementById('toggle-instructions').click());
      await page.evaluate(() => document.getElementById('toggle-instructions').scrollIntoView({ block: 'start' }));
      await page.waitForTimeout(300);
      await keep('instructions');
      await page.evaluate(() => document.getElementById('settings-close').click());
      await page.evaluate(() => { window.__app.showOverlay(false); }); // played once: the same overlay is the pause menu
      await page.waitForTimeout(1500);
      await page.evaluate(() => window.__app.showOverlay(true));
      await page.waitForTimeout(800);
      await keep('pause');
      await page.evaluate(() => document.getElementById('overlay').scrollTo(0, 1e6));
      await page.waitForTimeout(300);
      await keep('pause-end');
      await page.context().close();
    }
  } finally {
    await browser.close();
  }
  fs.writeFileSync(`${out}/menu-web.json`, JSON.stringify(result, null, 1) + '\n');
  console.log('MENU_WEB_OK');
})().catch((e) => { console.error(e); process.exit(1); });
