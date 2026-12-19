// #2988. Bake the web's own clubhouse canvases for Unreal: every poster design (src/posterdesigns.js posterDesigns, one
// atlas cell each, as src/playroomposters.js paints them), the three wall neon signs (neonSignCell: 8-BALL, GAME ON, SPEL PÅ)
// and the hall's four neon signs (src/clubhouse.js clubhouseSigns: LET'S PLAY!, BIO, BILJARD, SPEL; each its atlas row);
// #3000: the billiard balls' numeral atlas (BilliardNumbers).
// Serve imports only from the checkout and the pinned local three.js package (as export-cinema-textures.mjs).
//   PLAYWRIGHT_MODULE=… CHROME_PATH=… THREE_DIR=… node tools/unreal-engine/export-clubhouse-textures.mjs [--check]
import fs from 'node:fs/promises';
import path from 'node:path';
import { createRequire } from 'node:module';
import { ROOT } from './sources.mjs';

const require = createRequire(import.meta.url);
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const three = process.env.THREE_DIR || path.join(ROOT, 'node_modules/three');
const out = path.join(ROOT, 'tools/unreal-engine/clubhouse-textures');
const check = process.argv.includes('--check');
const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH, args: ['--no-sandbox'] });
try {
  const page = await browser.newPage();
  await page.route('**/*', async route => {
    const u = new URL(route.request().url());
    if (u.host === 'localhost' && u.pathname === '/') {
      const imports = { three: '/three/build/three.module.js', 'three/addons/': '/three/examples/jsm/' };
      return route.fulfill({ contentType: 'text/html', body: '<script type="importmap">' + JSON.stringify({ imports }) + '</script>' });
    }
    if (u.host !== 'localhost' || !/^\/(three|src)\/[\w./-]+\.js$/.test(u.pathname)) return route.abort();
    const file = u.pathname.startsWith('/three/') ? path.join(three, u.pathname.slice(7)) : path.join(ROOT, u.pathname);
    await route.fulfill({ contentType: 'text/javascript', body: await fs.readFile(file) });
  });
  await page.goto('http://localhost/');
  const images = await page.evaluate(async () => {
    const { PLAYROOM: R } = await import('/src/config.js');
    const { posterDesigns, neonSignCell } = await import('/src/posterdesigns.js');
    const { clubhouseLayout, clubhouseSigns } = await import('/src/clubhouse.js');
    const png = (canvas) => canvas.toDataURL('image/png').split(',')[1];
    const sheet = (w, h) => { const canvas = document.createElement('canvas'); canvas.width = w; canvas.height = h; return canvas; };
    const P = R.posters, [cw, ch] = P.cell, result = {};
    posterDesigns().forEach((draw, i) => { // src/playroomposters.js paint(): the atlas's dark ground, then the design scaled into its cell
      const c = sheet(cw, ch), g = c.getContext('2d');
      g.fillStyle = '#10121a'; g.fillRect(0, 0, cw, ch); g.scale(cw / 192, ch / 256); draw(g);
      result[`Poster${String(i).padStart(2, '0')}`] = png(c);
    });
    for (const name of Object.keys(P.neon.signs)) {
      const c = sheet(...P.sign);
      neonSignCell(c.getContext('2d'), name, P.sign);
      result[`NeonSign_${name}`] = png(c);
    }
    const plan = clubhouseLayout(), atlas = clubhouseSigns(plan).material.map.image, C = R.clubhouse, row = atlas.height / plan.signs.length;
    plan.signs.forEach((s, i) => { // the row the web maps onto the sign's plane (the swatch column left of it is the lamps')
      const c = sheet(atlas.width - C.swatch, row);
      c.getContext('2d').drawImage(atlas, C.swatch, i * row, atlas.width - C.swatch, row, 0, 0, atlas.width - C.swatch, row);
      result[`HallSign${i}`] = png(c);
    });
    // #3000: the billiard balls' numeral atlas (src/billiards.js #1638), the web's own canvas: its material's onBeforeCompile hands
    // the shader the atlas texture (tNum), so a stand-in shader receives it
    const { Billiards } = await import('/src/billiards.js');
    const shader = { uniforms: {}, vertexShader: '', fragmentShader: '' };
    new Billiards().mesh.material.onBeforeCompile(shader);
    result.BilliardNumbers = png(shader.uniforms.tNum.value.image);
    return result;
  });
  if (!check) await fs.mkdir(out, { recursive: true });
  for (const [name, value] of Object.entries(images)) {
    const file = path.join(out, name + '.png'), data = Buffer.from(value, 'base64');
    if (check) {
      if (!data.equals(await fs.readFile(file))) throw Error(name + ': web canvas differs from checked-in PNG');
    } else await fs.writeFile(file, data);
    console.log(name, data.length, 'bytes');
  }
} finally { await browser.close(); }
