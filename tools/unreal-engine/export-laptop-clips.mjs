// #3221: bake the laptop's "Klipp" feed (src/laptop.js CLIPS and Feed.overlay) for the Windows game: each clip's column
// (the clip's own drawing with its user, caption, likes and progress bar) at LAPTOP_CLIPS.fps frames a second over its
// LAPTOP.swipe seconds, in one atlas per clip (cols x rows frames, row by row), and clips.json with the feed's order
// (Feed's shuffle for the laptop's seed), each clip's key and page colour, and the screen's sizes. The browser chrome
// round the column (the tab bar, the app's name and menu, the dimmed page) is drawn by the game (lime_clips.py).
//   tools/browsertest.sh node tools/unreal-engine/export-laptop-clips.mjs [--check]
import fs from 'node:fs/promises';
import path from 'node:path';
import { createRequire } from 'node:module';
import { createHash } from 'node:crypto';
import { ROOT } from './sources.mjs';
const require = createRequire(import.meta.url);
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const three = path.join(ROOT, 'node_modules/three');
const out = path.join(ROOT, 'tools/unreal-engine/laptop-clips');
const check = process.argv.includes('--check');
const FPS = 6;      // baked frames a second (the web redraws at LAPTOP.fps 12; *guess*, half keeps the atlases small)
const COLS = 7;     // frames per atlas row
const SEED = 11;    // src/laptop.js laptop(): new Feed(item.seed ?? 11); the laptop's FURNITURE row has no seed
const sources = ['src/laptop.js', 'tools/unreal-engine/export-laptop-clips.mjs']; // (and LAPTOP's values in clips.json)
const hash = createHash('sha256');
for (const file of sources) hash.update((await fs.readFile(path.join(ROOT, file), 'utf8')).replaceAll('\r\n', '\n'));
const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH, args: ['--no-sandbox'] });
try {
  const page = await browser.newPage();
  await page.route('**/*', async route => {
    const url = new URL(route.request().url());
    if (url.host === 'localhost' && url.pathname === '/') return route.fulfill({contentType: 'text/html', body:
      '<script type="importmap">' + JSON.stringify({imports: {three: '/three/build/three.module.js', 'three/addons/': '/three/examples/jsm/'}}) + '</script>'});
    if (url.host !== 'localhost' || !/^\/(three|src)\/[\w./-]+\.js$/.test(url.pathname)) return route.abort();
    const file = url.pathname.startsWith('/three/') ? path.join(three,url.pathname.slice(7)) : path.join(ROOT,url.pathname);
    return route.fulfill({contentType: 'text/javascript', body: await fs.readFile(file)});
  });
  await page.goto('http://localhost/');
  const baked = await page.evaluate(async ({ FPS, COLS, SEED }) => {
    const { CLIPS, Feed } = await import('/src/laptop.js');
    const { LAPTOP: L } = await import('/src/config.js');
    const feed = new Feed(SEED);
    const [W, H] = L.px, ch = H - 18, cw = Math.round(ch * 9 / 16);   // Feed.draw's column
    const frames = Math.ceil(L.swipe * FPS), rows = Math.ceil(frames / COLS);
    const atlases = {};
    for (const clip of CLIPS) {
      const canvas = Object.assign(document.createElement('canvas'), { width: cw * COLS, height: ch * rows });
      const g = canvas.getContext('2d');
      for (let f = 0; f < frames; f++) {
        const t = f / FPS;
        g.save(); g.translate((f % COLS) * cw, Math.floor(f / COLS) * ch);
        g.beginPath(); g.rect(0, 0, cw, ch); g.clip();
        clip.draw(g, cw, ch, t); feed.overlay(g, clip, cw, ch, t);
        g.restore();
      }
      atlases[clip.key] = canvas.toDataURL('image/png').split(',')[1];
    }
    return { atlases, spec: { fps: FPS, cols: COLS, rows, frames, swipe: L.swipe, slide: L.slide, px: L.px,
      column: { x: Math.round((W - cw) / 2), y: 18, w: cw, h: ch },
      order: feed.order.map(i => CLIPS[i].key), clips: CLIPS.map(c => ({ key: c.key, bg: c.bg })) } };
  }, { FPS, COLS, SEED });
  const spec = { what: '#3221: the laptop Klipp feed baked from src/laptop.js (export-laptop-clips.mjs)', sourceHash: hash.digest('hex'), ...baked.spec };
  const files = { 'clips.json': Buffer.from(JSON.stringify(spec, null, 1) + '\n') };
  for (const [key, b64] of Object.entries(baked.atlases)) files[`T_LaptopClip_${key}.png`] = Buffer.from(b64, 'base64');
  if (!check) await fs.mkdir(out, { recursive: true });
  for (const [name, data] of Object.entries(files)) {
    const file = path.join(out, name);
    if (check) {
      // (the PNG bytes can differ between Chromium builds; the source hash and the layout are the contract)
      if (name === 'clips.json' && !data.equals(await fs.readFile(file))) throw Error(`${name} differs: run without --check`);
    } else await fs.writeFile(file, data);
    console.log(name, data.length, 'bytes');
  }
} finally { await browser.close(); }
