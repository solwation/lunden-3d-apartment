// #3205, #3209: bake SPEL's flat-looking web geometry into pictures for Unreal (tools/unreal-engine/clubhouse-textures/):
// the framed game posters between the stations, the pattern rug, each gaming PC's front and side glass and the wing
// monitors' pictures (tools/unreal-engine/clubhouse-spel.js spelPictures). Plain Node, no browser: a small z-buffered
// rasteriser draws the web's own triangles in their vertex colours, seen straight on, 3 x 3 supersampled.
// RGBA PNG: RGB is the sRGB colour, A the glow mask (255 where the web's LED colour is above 1.0, #1598; every pixel of a
// wing picture), which clubhouse_panels.py turns into emission. --check compares the decoded pixels with the files.
//   node tools/unreal-engine/export-spel-textures.mjs [--check]
import fs from 'node:fs';
import path from 'node:path';
import zlib from 'node:zlib';
import { ROOT } from './sources.mjs';
import { spelPictures } from './clubhouse-spel.js';

const out = path.join(ROOT, 'tools/unreal-engine/clubhouse-textures');
const check = process.argv.includes('--check');
const SS = 3;
const SHADE = [.62, .38]; // a lit look for the flattened 3-D parts: ambient + facing share (our choice, depth cue only)

const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const srgb = (c) => { c = Math.min(1, Math.max(0, c)); return c <= .0031308 ? 12.92 * c : 1.055 * c ** (1 / 2.4) - .055; };
const linear = (hex) => [16, 8, 0].map(s => { const c = ((hex >> s) & 255) / 255; return c <= .04045 ? c / 12.92 : ((c + .055) / 1.055) ** 2.4; });

/** One picture as [width, height, Float32 RGBA (linear RGB, glow 0/1)]. */
function bake(p) {
  // power-of-two sides (stretched over the plane), so Unreal builds the mip chain and the rug does not shimmer far off
  const pow2 = (n) => 2 ** Math.round(Math.log2(n));
  const W = pow2(p.size[0] * p.px), H = pow2(p.size[1] * p.px), w = W * SS, h = H * SS;
  const rgba = new Float32Array(w * h * 4), z = new Float32Array(w * h).fill(-Infinity), bg = linear(p.background ?? 0);
  for (let i = 0; i < w * h; i++) { rgba.set(bg, i * 4); rgba[i * 4 + 3] = 0; }
  if (p.pixel) {
    for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
      const c = p.pixel((x + .5) / w, (y + .5) / h), glow = p.glow || Math.max(...c) > 1;
      rgba.set([...c, glow ? 1 : 0], (y * w + x) * 4);
    }
  } else {
    const { centre: o, normal: n, right: r, up: u } = p, [near, far] = p.depth;
    for (const g of p.geometry()) {
      const pos = g.getAttribute('position'), nor = g.getAttribute('normal'), col = g.getAttribute('color'), idx = g.index;
      const count = idx ? idx.count : pos.count, vi = (k) => (idx ? idx.getX(k) : k);
      for (let t = 0; t < count; t += 3) {
        const v = [0, 1, 2].map(k => vi(t + k)), pts = v.map(i => {
          const d = [pos.getX(i) - o[0], pos.getY(i) - o[1], pos.getZ(i) - o[2]];
          return [(dot(d, r) / p.size[0] + .5) * w, (.5 - dot(d, u) / p.size[1]) * h, dot(d, n)];
        });
        if (pts.some(q => q[2] < near || q[2] > far)) continue;
        const area = (pts[1][0] - pts[0][0]) * (pts[2][1] - pts[0][1]) - (pts[2][0] - pts[0][0]) * (pts[1][1] - pts[0][1]);
        if (Math.abs(area) < 1e-9) continue;
        const facing = v.reduce((s, i) => s + dot([nor.getX(i), nor.getY(i), nor.getZ(i)], n), 0) / 3;
        if (facing <= 0) continue; // seen from behind
        const cs = v.map(i => [col.getX(i), col.getY(i), col.getZ(i)]);
        const x0 = Math.max(0, Math.floor(Math.min(...pts.map(q => q[0])))), x1 = Math.min(w - 1, Math.ceil(Math.max(...pts.map(q => q[0]))));
        const y0 = Math.max(0, Math.floor(Math.min(...pts.map(q => q[1])))), y1 = Math.min(h - 1, Math.ceil(Math.max(...pts.map(q => q[1]))));
        for (let y = y0; y <= y1; y++) for (let x = x0; x <= x1; x++) {
          const px = x + .5, py = y + .5;
          const b0 = ((pts[1][0] - px) * (pts[2][1] - py) - (pts[2][0] - px) * (pts[1][1] - py)) / area;
          const b1 = ((pts[2][0] - px) * (pts[0][1] - py) - (pts[0][0] - px) * (pts[2][1] - py)) / area;
          const b2 = 1 - b0 - b1;
          if (b0 < -1e-7 || b1 < -1e-7 || b2 < -1e-7) continue;
          const d = b0 * pts[0][2] + b1 * pts[1][2] + b2 * pts[2][2], k = y * w + x;
          if (d <= z[k]) continue;
          z[k] = d;
          const c = [0, 1, 2].map(ch => b0 * cs[0][ch] + b1 * cs[1][ch] + b2 * cs[2][ch]), glow = Math.max(...c) > 1;
          const shade = glow ? 1 : SHADE[0] + SHADE[1] * Math.min(1, facing);
          rgba.set([c[0] * shade, c[1] * shade, c[2] * shade, glow ? 1 : 0], k * 4);
        }
      }
    }
  }
  const px = new Uint8Array(W * H * 4); // average the SS x SS samples (linear), then encode
  for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) {
    const sum = [0, 0, 0, 0];
    for (let j = 0; j < SS; j++) for (let i = 0; i < SS; i++) {
      const k = ((y * SS + j) * w + x * SS + i) * 4;
      for (let c = 0; c < 4; c++) sum[c] += Math.min(1, rgba[k + c]);
    }
    for (let c = 0; c < 4; c++) {
      const m = sum[c] / (SS * SS);
      px[(y * W + x) * 4 + c] = Math.round(255 * (c < 3 ? srgb(m) : m));
    }
  }
  return [W, H, px];
}

const crcTable = Array.from({ length: 256 }, (_, n) => { let c = n; for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1; return c >>> 0; });
const crc = (buf) => { let c = 0xffffffff; for (const b of buf) c = crcTable[(c ^ b) & 255] ^ (c >>> 8); return (c ^ 0xffffffff) >>> 0; };
function chunk(type, data) {
  const len = Buffer.alloc(4), body = Buffer.concat([Buffer.from(type, 'latin1'), data]), sum = Buffer.alloc(4);
  len.writeUInt32BE(data.length); sum.writeUInt32BE(crc(body));
  return Buffer.concat([len, body, sum]);
}
function png(W, H, px) {
  const head = Buffer.alloc(13);
  head.writeUInt32BE(W, 0); head.writeUInt32BE(H, 4); head[8] = 8; head[9] = 6; // 8-bit RGBA
  const raw = Buffer.alloc((W * 4 + 1) * H);
  for (let y = 0; y < H; y++) Buffer.from(px.buffer, y * W * 4, W * 4).copy(raw, y * (W * 4 + 1) + 1);
  return Buffer.concat([Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]), chunk('IHDR', head), chunk('IDAT', zlib.deflateSync(raw, { level: 9 })), chunk('IEND', Buffer.alloc(0))]);
}
/** The pixels of a PNG this script wrote (filter 0 rows, so the check does not depend on the zlib build). */
function unpng(buf) {
  const W = buf.readUInt32BE(16), H = buf.readUInt32BE(20), parts = [];
  for (let at = 8; at < buf.length;) {
    const len = buf.readUInt32BE(at), type = buf.toString('latin1', at + 4, at + 8);
    if (type === 'IDAT') parts.push(buf.subarray(at + 8, at + 8 + len));
    at += 12 + len;
  }
  const raw = zlib.inflateSync(Buffer.concat(parts)), px = new Uint8Array(W * H * 4);
  for (let y = 0; y < H; y++) px.set(raw.subarray(y * (W * 4 + 1) + 1, (y + 1) * (W * 4 + 1)), y * W * 4);
  return [W, H, px];
}

let bad = 0;
if (!check) fs.mkdirSync(out, { recursive: true });
for (const p of spelPictures()) {
  const [W, H, px] = bake(p), file = path.join(out, p.name + '.png');
  if (check) {
    const old = fs.existsSync(file) ? unpng(fs.readFileSync(file)) : null;
    if (!old || old[0] !== W || old[1] !== H || Buffer.compare(Buffer.from(old[2]), Buffer.from(px))) { console.log(p.name + ': differs from the web'); bad++; }
  } else fs.writeFileSync(file, png(W, H, px));
  if (process.env.SPEL_PREVIEW) { // an opaque copy (alpha 255) to look at
    const o = Uint8Array.from(px); for (let i = 3; i < o.length; i += 4) o[i] = 255;
    fs.writeFileSync(path.join(process.env.SPEL_PREVIEW, p.name + '.png'), png(W, H, o));
  }
  console.log(p.name, W + 'x' + H);
}
process.exit(bad ? 1 : 0);
