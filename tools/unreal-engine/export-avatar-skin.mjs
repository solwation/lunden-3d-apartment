// Decode the same WebP as the browser for Interchange, which expects a PNG.
// Run next to avatar-parts.mjs --out DIR before importing a new atlas.
import fs from 'node:fs/promises';
import path from 'node:path';
import { createRequire } from 'node:module';
import { createHash } from 'node:crypto';
import { ROOT } from './sources.mjs';

const { chromium } = createRequire(import.meta.url)(process.env.PLAYWRIGHT_MODULE || 'playwright');
const out = process.argv[2] || path.join(ROOT, 'unreal/Lunden/Saved/avatar-parts');
const src = await fs.readFile(path.join(ROOT, 'textures/avatar-skin-desktop.webp'));
const browser = await chromium.launch({executablePath:process.env.CHROME_PATH, args:['--no-sandbox']});
try {
  const page = await browser.newPage();
  const png = await page.evaluate(async data => {
    const image = new Image();
    image.src = 'data:image/webp;base64,' + data;
    await image.decode();
    const canvas = document.createElement('canvas');
    canvas.width = image.width;
    canvas.height = image.height;
    canvas.getContext('2d').drawImage(image, 0, 0);
    return canvas.toDataURL().split(',')[1];
  }, src.toString('base64'));
  await fs.mkdir(out, {recursive:true});
  await fs.writeFile(path.join(out, 'T_AvatarPortrait.png'), Buffer.from(png,'base64'));
  await fs.writeFile(path.join(out, 'T_AvatarPortrait.sha256'), createHash('sha256').update(src).digest('hex'));
} finally {
  await browser.close();
}
