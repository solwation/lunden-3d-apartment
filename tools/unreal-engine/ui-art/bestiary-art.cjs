// #3122: the creatures' pictures in the Unreal Djurpärm (bestiary_ui.py), drawn by the web's own binder (src/bestiaryimages.js) from its
// own models: bestiary/<number>.png, 320 px as on a card, drawn four times as large and scaled down for smooth edges. The unseen ones'
// silhouettes are the same pictures tinted black. bestiary/art.json says which model each was drawn from. Also the web's own styles
// (index.html) as pictures: paper-<0 … 4>.png, an open card's paper and edge for each rarity with its foil, glitter and stars standing still,
// glow.png, the light behind a picture (.dex-art), and the signs the menu's typeface lacks, white to be tinted: mark-<name>.png.
//   python3 tools/devserve.py 8193 . ; PLAYWRIGHT_MODULE=… CHROME_PATH=… node tools/unreal-engine/ui-art/bestiary-art.cjs http://localhost:8193 [--check] [number …]
// --check draws nothing and fails when a card is new or has another model or modelVersion than its picture, or when the card's styles have
// changed; numbers draw only those pictures.
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const fs = require('node:fs'), path = require('node:path'), { createHash } = require('node:crypto');
const [base = 'http://localhost:8193', ...rest] = process.argv.slice(2), only = rest.filter((a) => /^\d+$/.test(a)).map(Number);
const folder = path.join(__dirname, 'bestiary'), manifest = path.join(folder, 'art.json'), SIZE = 320, FINER = 4;
const PAPER = [532, 1052], GLOW = 128, MARK = 64; // px: an open card of ordinary height (sides divisible by four: block compression)
const styles = fs.readFileSync(path.join(__dirname, '../../../index.html'), 'utf8').split('\n').map((l) => l.trim());
const rules = styles.filter((l) => /^#binder-view \.(card|dex-card|dex-art)\b/.test(l)).join('\n'), digest = createHash('sha256').update(rules).digest('hex');
const line = (d) => `<path d="${d}" fill="none" stroke="#fff" stroke-width="7" stroke-linecap="round" stroke-linejoin="round"/>`;
const MARKS = { // the web writes them as letters: ← → ✓ ◉ ★
  left: line('M54 32H11M28 14 10 32l18 18'), right: line('M10 32h43M36 14l18 18-18 18'), tick: line('M12 35l13 14L52 13'),
  eye: '<circle cx="32" cy="32" r="22" fill="none" stroke="#fff" stroke-width="5"/><circle cx="32" cy="32" r="13" fill="#fff"/>',
  star: '<path fill="#fff" d="M32 5l7.2 19.1 20.4.9-16 12.7 5.5 19.7L32 46 14.9 57.4l5.5-19.7-16-12.7 20.4-.9z"/>' };
const page = `<!DOCTYPE html><script type="importmap">{"imports":{"three":"/node_modules/three/build/three.module.js","three/addons/":"/node_modules/three/examples/jsm/"}}</script>
<script type="module">
import * as THREE from 'three';
import { registry } from '/src/bestiary.js';
import { BestiaryImages } from '/src/bestiaryimages.js';
import { createBestiaryModel } from '/src/bestiarymodels.js';
import { PORTED_FAMILIES } from '/tools/unreal-engine/export-bestiary.js';
await Promise.all(['cat', 'ducks', 'squirrels', 'paddock', 'riverfish', 'outdoorcats', 'marks', 'santa', 'olof', 'pingping', 'hedgehogs'].map((m) => import('/src/' + m + '.js')));
window.cards = registry.list().filter((e) => PORTED_FAMILIES.includes(e.family.id)).map((e) => ({ id: e.id, number: e.no, model: JSON.stringify(e.model) + ' v' + e.modelVersion }));
window.draw = async (id) => {
  const images = window.images ??= new BestiaryImages({ registry, renderer: new THREE.WebGLRenderer() });
  const model = await createBestiaryModel(registry.get(id).model), large = new Image();
  large.src = images.render(model.object, ${SIZE * FINER}); model.dispose(); await large.decode();
  let canvas = large;
  for (let size = ${SIZE * FINER} / 2; size >= ${SIZE}; size /= 2) { const next = document.createElement('canvas'); next.width = next.height = size; next.getContext('2d').drawImage(canvas, 0, 0, size, size); canvas = next; }
  return canvas.toDataURL('image/png').split(',')[1];
};
window.colours = [...new Map(registry.list().map((e) => [e.rarity.level, e.rarity.color])).entries()].sort((a, b) => a[0] - b[0]).map((r) => r[1]);
window.ready = true;
</script>`;
// src/catbinder.js decorate(), with the stars where it puts them
const paper = (level, colour, fx) => {
  const kind = fx.level[level], layers = kind < 2 ? [] : ['foil', 'shine', ...(kind >= 3 ? ['glitter', 'holo'] : [])].map((n) => `<span class="fx ${n}"></span>`);
  const stars = kind < 2 ? [] : Array.from({ length: fx.stars[level] }, (_, i) => `<span class="fx star-fx" style="left:${50 + 46 * Math.cos(i * 2.39996)}%;top:${50 + 46 * Math.sin(i * 2.39996)}%">★</span>`);
  return `<!DOCTYPE html><style>*{animation:none!important}body{margin:0;background:transparent}${rules}</style><div id="binder-view"><article class="card dex-card fx-${kind}" style="--rarity:${colour};width:${PAPER[0]}px;height:${PAPER[1]}px">${layers.join('')}${stars.join('')}</article></div>`;
};
(async () => {
  const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH || undefined, args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
  const tab = await browser.newPage();
  tab.on('pageerror', (e) => console.error(String(e)));
  await tab.route('**/bestiary-art-page', (r) => r.fulfill({ contentType: 'text/html', body: page }));
  await tab.goto(base + '/bestiary-art-page'); await tab.waitForFunction(() => window.ready, null, { timeout: 120000 });
  const cards = await tab.evaluate(() => window.cards), was = fs.existsSync(manifest) ? JSON.parse(fs.readFileSync(manifest, 'utf8')) : {}, old = was.pictures ?? {};
  const stale = cards.filter((c) => old[c.id]?.model !== c.model || !fs.existsSync(path.join(folder, c.number + '.png')));
  if (rest.includes('--check')) { await browser.close(); if (was.styles !== digest) throw Error('The card\'s styles have changed: run bestiary-art.cjs'); if (stale.length) throw Error('Draw anew: bestiary-art.cjs ' + stale.map((c) => c.number).join(' ')); console.log('BESTIARY_ART_OK', cards.length, 'pictures are today\'s'); return; }
  fs.mkdirSync(folder, { recursive: true });
  for (const c of only.length ? cards.filter((c) => only.includes(c.number)) : cards) { fs.writeFileSync(path.join(folder, c.number + '.png'), Buffer.from(await tab.evaluate((id) => window.draw(id), c.id), 'base64')); old[c.id] = { number: c.number, model: c.model }; }
  const { colours, fx } = await tab.evaluate(async () => ({ colours: window.colours, fx: (await import('/src/config.js')).CAT_CARD.fx }));
  const shoot = async (name, width, height, html) => { const sheet = await browser.newPage({ viewport: { width, height }, reducedMotion: 'reduce' }); await sheet.setContent(html); await sheet.screenshot({ path: path.join(folder, name + '.png'), omitBackground: true }); await sheet.close(); };
  if (!only.length) {
    for (const [level, colour] of colours.entries()) await shoot('paper-' + level, ...PAPER, paper(level, colour, fx));
    await shoot('glow', GLOW, GLOW, `<style>body{margin:0;background:transparent}${rules}</style><div id="binder-view"><div class="dex-art" style="width:${GLOW}px;height:${GLOW}px"></div></div>`);
    for (const [name, shape] of Object.entries(MARKS)) await shoot('mark-' + name, MARK, MARK, `<style>body{margin:0}svg{display:block}</style><svg width="${MARK}" height="${MARK}">${shape}</svg>`);
  }
  const pictures = Object.fromEntries(cards.filter((c) => old[c.id]).map((c) => [c.id, old[c.id]]));
  fs.writeFileSync(manifest, JSON.stringify({ about: 'Written by bestiary-art.cjs (#3122)', size: SIZE, styles: only.length ? was.styles : digest, colours, pictures }, null, 1) + '\n');
  await browser.close(); console.log('BESTIARY_ART_OK', Object.keys(pictures).length);
})().catch((e) => { console.error(e); process.exit(1); });
