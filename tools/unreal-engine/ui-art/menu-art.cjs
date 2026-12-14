// #3122: the pictures of the Unreal menu (build_ui.py) that are drawn from the web's own menu, so they cannot drift by hand:
//   backdrop.jpg     icons/welcome-lunden.webp (Unreal imports no WebP)
//   veil.png         index.html .welcome::before, the left-to-right gradient over it
//   dialog-shadow.png, board-shadow.png   the box-shadows of .card and .welcome-board as nine-slice boxes (MARGIN px round the box)
//   qr.png           icons/qr-site.svg
//   arrow, open, closed, cross, portrait   the small signs: ↗, ▼, ▶, × and the neutral portrait of src/playerportraits.js
// art.json keeps the sources' hashes: build_ui.py refuses to build when the web's picture or styles have changed since.
//   PLAYWRIGHT_MODULE=… CHROME_PATH=… node tools/unreal-engine/ui-art/menu-art.cjs
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const crypto = require('node:crypto');
const fs = require('node:fs');
const path = require('node:path');

const root = path.resolve(__dirname, '../../..');
const read = (p) => fs.readFileSync(path.join(root, p));
const sha = (data) => crypto.createHash('sha256').update(data).digest('hex');
const html = read('index.html').toString('utf8').replace(/\r\n/g, '\n');
const rule = (selector) => {
  const line = html.split('\n').find((l) => l.trim().startsWith(selector + ' {'));
  if (!line) throw new Error('index.html has no rule ' + selector);
  return line.trim();
};
const value = (selector, property) => new RegExp(`[{;]\\s*${property}:\\s*([^;}]+)`).exec(rule(selector))[1].trim();
const RULES = ['.welcome', '.welcome::before', '.card', '.welcome-board'];

(async () => {
  const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH || undefined });
  const page = await browser.newPage();
  const draw = async (name, w, h, body, type = 'png') => {
    await page.setViewportSize({ width: w, height: h });
    await page.setContent(`<style>html,body{margin:0;background:transparent}</style>${body}`);
    await page.evaluate(() => Promise.all([...document.images].map((i) => i.decode())));
    await page.screenshot({ path: path.join(__dirname, name), type, omitBackground: type === 'png', ...(type === 'jpeg' ? { quality: 94 } : {}) });
  };
  const uri = (p, mime) => `data:${mime};base64,${read(p).toString('base64')}`;
  const picture = uri('icons/welcome-lunden.webp', 'image/webp');
  await page.setContent(`<img src="${picture}">`);
  const [w, h] = await page.evaluate(async () => { const i = document.images[0]; await i.decode(); return [i.naturalWidth, i.naturalHeight]; });
  await draw('backdrop.jpg', w, h, `<img src="${picture}" style="display:block">`, 'jpeg');
  await draw('veil.png', 1024, 8, `<div style="width:1024px;height:8px;background:${value('.welcome::before', 'background')}"></div>`);
  const shadow = (name, margin, radius, css) => draw(name, 2 * margin + 64, 2 * margin + 64,
    `<div style="position:absolute;left:${margin}px;top:${margin}px;width:64px;height:64px;border-radius:${radius};box-shadow:${css}"></div>`);
  await shadow('dialog-shadow.png', 64, value('.card', 'border-radius'), value('.card', 'box-shadow'));
  await shadow('board-shadow.png', 96, value('.welcome-board', 'border-radius'), value('.welcome-board', 'box-shadow'));
  await draw('qr.png', 400, 400, `<img src="${uri('icons/qr-site.svg', 'image/svg+xml')}" style="display:block;width:400px;height:400px">`);
  const sign = (name, shape) => draw(name, 64, 64, `<svg viewBox="0 0 16 16" width="64" height="64" style="display:block">${shape}</svg>`);
  const stroke = 'fill="none" stroke="#fff" stroke-linecap="round"'; // white: the widget tints them
  await sign('arrow.png', `<path ${stroke} stroke-width="1.5" d="M4.2 11.8 11.4 4.6M6 4.4h5.6V10"/>`);
  await sign('open.png', '<path fill="#fff" d="M2 4h12L8 13z"/>');
  await sign('closed.png', '<path fill="#fff" d="M4 2v12l9-6z"/>');
  await sign('cross.png', `<path ${stroke} stroke-width="1.5" d="M3 3l10 10M13 3 3 13"/>`);
  await draw('portrait.png', 136, 224, `<svg viewBox="0 0 34 56" width="136" height="224" style="display:block"><defs><clipPath id="c"><rect width="34" height="56" rx="4"/></clipPath></defs>
    <g clip-path="url(#c)"><rect width="34" height="56" fill="#3a4a5c"/><circle cx="17" cy="22" r="7.5" fill="#8a9bb0"/><ellipse cx="17" cy="58" rx="13.5" ry="24" fill="#8a9bb0"/></g></svg>`);
  await browser.close();
  fs.writeFileSync(path.join(__dirname, 'art.json'), JSON.stringify({ about: 'Written by menu-art.cjs (#3122)', size: [w, h],
    sources: { 'icons/welcome-lunden.webp': sha(read('icons/welcome-lunden.webp')), 'icons/qr-site.svg': sha(read('icons/qr-site.svg').toString('utf8').replace(/\r\n/g, '\n')) },
    rules: Object.fromEntries(RULES.map((r) => [r, rule(r)])) }, null, 2) + '\n');
  console.log('MENU_ART_OK', w, h);
})().catch((e) => { console.error(e); process.exit(1); });
