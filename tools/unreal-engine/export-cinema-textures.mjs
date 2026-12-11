// #2677. Bake the web's own BIO canvases for Unreal: the screen at rest ("BION / Vad vill du se?", PlayroomDevices.drawIdle) and,
// per poster spot, the generic "Snart på bion" poster and the film poster's frame without picture or title (CinemaPosters.generic /
// film with no thumbnail and an empty title). The film's thumbnail, title and channel are added in Unreal at run time.
// Serve imports only from the checkout and the pinned local three.js package (as export-backdrop-textures.mjs).
//   PLAYWRIGHT_MODULE=… CHROME_PATH=… THREE_DIR=… node tools/unreal-engine/export-cinema-textures.mjs [--check]
import fs from 'node:fs/promises';
import path from 'node:path';
import { createRequire } from 'node:module';
import { ROOT } from './sources.mjs';

const require = createRequire(import.meta.url);
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const three = process.env.THREE_DIR || path.join(ROOT, 'node_modules/three');
const out = path.join(ROOT, 'tools/unreal-engine/cinema-textures');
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
    const { PlayroomDevices } = await import('/src/playroomdevices.js');
    const { CinemaPosters } = await import('/src/cinemaposters.js');
    const png = (canvas) => canvas.toDataURL('image/png').split(',')[1];
    const sheet = (w, h) => { const canvas = document.createElement('canvas'); canvas.width = w; canvas.height = h; return canvas; };
    const tv = R.furniture.tv, idle = sheet(R.devices.canvas[0], Math.round(R.devices.canvas[0] * tv.h / tv.w));
    PlayroomDevices.prototype.drawIdle.call({ tv: { canvas: idle, ctx: idle.getContext('2d'), texture: {} } });
    const result = { CinemaIdle: png(idle) };
    const [w, h] = R.cinemaPosters.cell, poster = { images: new Map(), wrap: CinemaPosters.prototype.wrap };
    R.cinemaPosters.spots.forEach((_, i) => {
      const generic = sheet(w, h);
      CinemaPosters.prototype.generic.call(poster, generic.getContext('2d'), w, h, i);
      result[`CinemaPosterGeneric${i}`] = png(generic);
      const film = sheet(w, h);
      CinemaPosters.prototype.film.call(poster, film.getContext('2d'), { id: '', title: '', channel: '' }, w, h, i);
      result[`CinemaPosterFilm${i}`] = png(film);
      // the layer the web paints over a thumbnail ("NU PÅ BION", the fade, the gold border), as an RGBA overlay: the poster drawn once
      // over a black and once over a white 480 × 360 picture (hqdefault's size) gives alpha = 1 − (white − black), colour = black / alpha
      const over = (shade) => {
        const img = sheet(480, 360), g = img.getContext('2d'); g.fillStyle = shade; g.fillRect(0, 0, 480, 360);
        const c = sheet(w, h);
        CinemaPosters.prototype.film.call({ images: new Map([['x', img]]), wrap: CinemaPosters.prototype.wrap }, c.getContext('2d'), { id: 'x', title: '', channel: '' }, w, h, i);
        return c.getContext('2d').getImageData(0, 0, w, h).data;
      };
      const black = over('#000'), white = over('#fff'), layer = sheet(w, h), g = layer.getContext('2d'), data = g.createImageData(w, h);
      for (let k = 0; k < black.length; k += 4) {
        const a = 1 - Math.max(0, Math.min(1, (white[k] - black[k] + white[k + 1] - black[k + 1] + white[k + 2] - black[k + 2]) / 765));
        for (let ch = 0; ch < 3; ch++) data.data[k + ch] = a > 0 ? Math.min(255, Math.round(black[k + ch] / a)) : 0;
        data.data[k + 3] = Math.round(a * 255);
      }
      g.putImageData(data, 0, 0);
      result[`CinemaPosterOverlay${i}`] = png(layer);
    });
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
