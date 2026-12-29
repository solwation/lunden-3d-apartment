// #3096 (from #2362): bake the courtyard's brick paving (src/courtyard.js herringbone, a 256 px canvas per metre) for Unreal.
// The canvas only fills whole-pixel rectangles, so the source function runs here on a plain RGBA array. --check verifies.
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { ROOT } from './sources.mjs';
import { png, unpng } from './rgba-png.mjs';

/** The CSS colours the function uses: #rrggbb and hsl(h, s%, l%), as 8-bit sRGB. */
function rgb(css) {
  if (css[0] === '#') return [1, 3, 5].map((i) => parseInt(css.slice(i, i + 2), 16));
  const [h, s, l] = css.match(/[\d.]+/g).map(Number), a = s / 100 * Math.min(l / 100, 1 - l / 100);
  return [0, 8, 4].map((n) => { const k = (n + h / 30) % 12; return Math.round(255 * (l / 100 - a * Math.max(-1, Math.min(k - 3, 9 - k, 1)))); });
}
export function courtBrick() {
  const source = fs.readFileSync(path.join(ROOT, 'src/courtyard.js'), 'utf8').match(/^function herringbone\(\) \{[\s\S]*?^\}/m)?.[0];
  assert.ok(source, 'src/courtyard.js has no herringbone() any more');
  const canvas = { width: 0, height: 0, getContext: () => context };
  let px = null;
  const context = { fillStyle: '', fillRect(x, y, w, h) {
    assert.ok([x, y, w, h].every(Number.isInteger), 'the paving canvas fills part of a pixel');
    px ??= new Uint8Array(canvas.width * canvas.height * 4).fill(255);
    const c = rgb(this.fillStyle);
    for (let j = Math.max(0, y); j < Math.min(canvas.height, y + h); j++) for (let i = Math.max(0, x); i < Math.min(canvas.width, x + w); i++) px.set(c, (j * canvas.width + i) * 4);
  } };
  const THREE = { CanvasTexture: class {}, RepeatWrapping: 1, SRGBColorSpace: 1 };
  new Function('document', 'THREE', `${source}\nreturn herringbone();`)({ createElement: () => canvas }, THREE);
  // a three.js canvas texture has v = 0 at its last row (flipY); glTF and Unreal at the first
  const { width, height } = canvas, row = width * 4, out = new Uint8Array(px.length);
  for (let y = 0; y < height; y++) out.set(px.subarray(y * row, (y + 1) * row), (height - 1 - y) * row);
  return { width, height, px: out };
}

if (process.argv[1]?.endsWith('export-court-brick.mjs')) {
  const file = path.join(ROOT, 'tools/unreal-engine/court-brick/Colour.png'), { width, height, px } = courtBrick();
  if (process.argv.includes('--check')) {
    const [w, h, saved] = unpng(fs.readFileSync(file));
    assert.deepEqual([w, h], [width, height]);
    assert.ok(Buffer.from(saved).equals(Buffer.from(px)), 'court-brick/Colour.png differs from src/courtyard.js herringbone(): run export-court-brick.mjs');
  } else { fs.mkdirSync(path.dirname(file), { recursive: true }); fs.writeFileSync(file, png(width, height, px)); }
  console.log(`COURT_BRICK_OK ${width} x ${height}`);
}
