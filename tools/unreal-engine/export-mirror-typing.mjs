// #2348. Bake the web's own "Skriver…" atlas of the mirror image (src/mirrortyping.js mirrorTypingCanvas, #743) for the
// Unreal mirror, with its frame layout, sprite size and anchor (src/config.js CHAT.mirrorTyping, GHOSTS.tag*) and the
// typing deadline (CHAT.typingMs, src/chat.js ghosts.mirrorTyping) beside it.
// Serve imports only from the checkout and the pinned local three.js package (as export-cinema-textures.mjs).
//   PLAYWRIGHT_MODULE=… CHROME_PATH=… THREE_DIR=… node tools/unreal-engine/export-mirror-typing.mjs [--check]
import fs from 'node:fs/promises';
import path from 'node:path';
import { createRequire } from 'node:module';
import { ROOT } from './sources.mjs';

const require = createRequire(import.meta.url);
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const three = process.env.THREE_DIR || path.join(ROOT, 'node_modules/three');
const out = path.join(ROOT, 'tools/unreal-engine/mirror-typing');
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
  const baked = await page.evaluate(async () => {
    const { CHAT, GHOSTS } = await import('/src/config.js');
    const { mirrorTypingCanvas } = await import('/src/mirrortyping.js');
    const C = CHAT.mirrorTyping, canvas = mirrorTypingCanvas();
    return { png: canvas.toDataURL('image/png').split(',')[1],
      spec: { frames: C.frames, columns: C.columns, rows: Math.ceil(C.frames / C.columns), period: C.period, deadline: CHAT.typingMs / 1000,
        width: GHOSTS.tagWidth, height: GHOSTS.tagHeight, y: GHOSTS.tagY, tallLift: 1.8, pixels: [canvas.width, canvas.height] } };
  });
  const files = { 'MirrorTyping.png': Buffer.from(baked.png, 'base64'),
    'mirror-typing.json': Buffer.from(JSON.stringify({ source: 'src/mirrortyping.js, src/config.js CHAT.mirrorTyping / typingMs / GHOSTS.tag*, src/ghosts.js mirrorTyping, src/chat.js', ...baked.spec }, null, 1) + '\n') };
  if (!check) await fs.mkdir(out, { recursive: true });
  for (const [name, data] of Object.entries(files)) {
    const file = path.join(out, name);
    if (check) {
      // (the PNG's text is drawn with the machine's system-ui font: only the layout is compared for it)
      if (name.endsWith('.json') && !data.equals(await fs.readFile(file))) throw Error(name + ': the web layout differs from the checked-in file');
    } else await fs.writeFile(file, data);
    console.log(name, data.length, 'bytes');
  }
} finally { await browser.close(); }
