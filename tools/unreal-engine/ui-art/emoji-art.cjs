// #3122: the emoji of the web's statistics and medals as pictures (stats_window.py): Unreal's fonts have none.
//   emoji/<code points>.png        a statistics row's or a medal's emoji, drawn from Noto Color Emoji (icons/LICENSE.txt)
//   emoji/<code points>-grey.png   a locked medal's, src/medals.js .mc-icon's grayscale(1); the widget fades it
//   icons/medals.png               the menu row Medaljer
// The file holds the font's whole glyph (1.2477 em wide, 1.1743 em high), 72 px wide.
//   node tools/unreal-engine/stats-contract.mjs && node tools/unreal-engine/ui-art/emoji-art.cjs   (a Linux Chrome with Noto Color Emoji)
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const fs = require('node:fs');
const path = require('node:path');

const { medals, rows } = JSON.parse(fs.readFileSync(path.join(__dirname, '../stats-contract.json'), 'utf8'));
const LOCKED = '❔'; // src/medals.js render: a secret medal
const file = (icon) => [...icon].map((c) => c.codePointAt(0)).filter((c) => c !== 0xfe0f).map((c) => c.toString(16)).join('-');
const wanted = new Map();
for (const icon of [...rows, ...medals].map((x) => x.icon)) wanted.set(`emoji/${file(icon)}.png`, [icon, false]);
for (const icon of [LOCKED, ...medals.map((m) => m.icon)]) wanted.set(`emoji/${file(icon)}-grey.png`, [icon, true]);
wanted.set('icons/medals.png', ['🏅', false]);

(async () => {
  const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH || undefined });
  const page = await browser.newPage();
  fs.rmSync(path.join(__dirname, 'emoji'), { recursive: true, force: true });
  fs.mkdirSync(path.join(__dirname, 'emoji'));
  for (const [name, [icon, grey]] of wanted) {
    const high = name.startsWith('icons/') ? 72 : 68;
    await page.setViewportSize({ width: 72, height: high });
    await page.setContent(`<style>html,body{margin:0;background:transparent}div{width:72px;height:${high}px;display:grid;place-items:center;overflow:hidden;`
      + `font:${72 / 1.2477}px/1 'Noto Color Emoji';${grey ? 'filter:grayscale(1)' : ''}}</style><div><span>${icon}\ufe0f</span></div>`);
    if (await page.evaluate(() => Math.abs(document.querySelector('span').getBoundingClientRect().width - 72) > 1)) throw new Error(`${icon} is not one glyph of Noto Color Emoji`);
    await page.screenshot({ path: path.join(__dirname, name), omitBackground: true });
  }
  await browser.close();
  console.log('EMOJI_ART_OK', wanted.size);
})().catch((e) => { console.error(e); process.exit(1); });
