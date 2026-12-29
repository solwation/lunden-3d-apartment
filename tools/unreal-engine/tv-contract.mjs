// #2687: the home TVs for the Unreal port (python/build_lounge_tv.py, home_tv.hlsl), from the real web code:
// src/screens.js (PROGRAMS: order, names and Ambilight glow(t); Screen.tune: the next channel, the join time and the snow;
// Screen.draw: the snow's glow), src/config.js (the FURNITURE TVs, REMOTE.reach) and src/furniture.js tv() (the
// Ambilight's soft follow). The fixtures run the web's own functions; Unreal's GlowAt and Tune must give the same.
//   node tools/unreal-engine/tv-contract.mjs [--check]
import fs from 'node:fs';
import { createHash } from 'node:crypto';
import { followLines, settleSources } from './contract-sources.mjs';

// src/screens.js draws on canvases: a minimal page for Node
const image = { data: new Uint8ClampedArray(4) };
const ctx = new Proxy({}, { get: (t, k) => (k in t ? t[k] : () => ({ addColorStop() {}, ...image })), set: (t, k, v) => { t[k] = v; return true; } });
globalThis.window ??= globalThis;
globalThis.localStorage ??= { getItem: () => null, setItem() {}, removeItem() {} };
globalThis.addEventListener ??= () => {};
globalThis.removeEventListener ??= () => {};
globalThis.document ??= { createElement: () => ({ getContext: () => ctx, width: 0, height: 0, style: {} }), addEventListener() {},
  body: { appendChild() {} }, getElementById: () => null, querySelector: () => null };
const { FURNITURE, REMOTE } = await import('../../src/config.js');
const { PROGRAMS, Screen } = await import('../../src/screens.js');

const hash = (input) => createHash('sha256').update(input).digest('hex');
export const SOURCES = ['src/config.js', 'src/screens.js', 'src/furniture.js', 'tools/unreal-engine/tv-contract.mjs'];
// What build_lounge_tv.py follows in the big src/furniture.js: tv()'s picture rate, glow, power LED and channel button.
const LINES = [
  "if (on) { scr.tune(); shine(scr.draw(0)); glowMat.color.copy(target);",
  "led.material.color.setHex(on ? 0xf4f4f4 : 0xff2a2a);",
  "mains(v) { supplied=v;led.material.color.setHex(!v ? 0x1a0a0a : on||interact.videoActive ? 0xf4f4f4 : 0xff2a2a); },",
  "channel() { if (!on) return false; scr.tune(); return true; },",
  "if (acc < 1 / item.fps) return;",
  "glowMat.color.lerp(target, 0.25);",
  "new THREE.PlaneGeometry(w * 1.9, h * 2.1), glowMat);",
  "glow.position.set(0, y0 + h / 2 + (wall ? h * 0.08 : 0), glowZ);",
  "glow.visible = item.ambilight !== false;",
];
const r6 = (v) => Math.round(v * 1e6) / 1e6;

/** CSS hsl() -> sRGB 0..1 (the colour the web's unlit, untone-mapped glow shows). */
function srgb([h, s, l]) {
  const a = s * Math.min(l, 1 - l), f = (n) => { const k = (n + h * 12) % 12; return l - a * Math.max(-1, Math.min(k - 3, 9 - k, 1)); };
  return [f(0), f(8), f(4)].map(r6);
}

/** Screen.tune with Math.random fixed to `r`: the channel picked after `from`, the programme time and the snow. */
function tuned(from, r) {
  const random = Math.random;
  Math.random = () => r;
  try { const s = new Screen(); s.channel = from; s.tune(); return { from, r, channel: s.channel, t: r6(s.t), snow: s.snow }; }
  finally { Math.random = random; }
}

export function contract() {
  followLines('src/furniture.js', fs.readFileSync(new URL('../../src/furniture.js', import.meta.url), 'utf8').replaceAll('\r\n', '\n'), LINES, 'tv-contract.mjs and build_lounge_tv.py');
  const snowy = new Screen();
  snowy.tune(0);
  const snowGlow = snowy.draw(0.01);
  const times = [0, 1.25, 7.3, 31.9, 59.5];
  return {
    issue: 2687,
    sources: Object.fromEntries(SOURCES.map((path) => [path, hash(fs.readFileSync(new URL(`../../${path}`, import.meta.url), 'utf8').replaceAll('\r\n', '\n'))])),
    programmes: PROGRAMS.map((p, index) => ({ index, name: p.name })),
    tune: { snowSeconds: snowy.snow + 0.01, joinSeconds: 60, snowGlow, fixtures: [0, 3, 6].flatMap((from) => [0, 0.5, 0.999].map((r) => tuned(from, r))) },
    glow: { follow: 0.25, samples: PROGRAMS.flatMap((p, channel) => times.map((t) => { const hsl = p.glow(t).map(r6); return { channel, t, hsl, srgb: srgb(hsl) }; })) },
    remote: { reachCm: REMOTE.reach * 100, cooldown: 0.25 },
    tvs: FURNITURE.filter((f) => f.type === 'tv').map((f) => ({
      id: f.mediaId, room: f.room ?? null, level: f.level, x: f.x, y: f.y, z: f.z, rot: f.rot, w: f.w, h: f.h, fps: f.fps,
      px: [f.px ?? 384, Math.round((f.px ?? 384) * 9 / 16)], mount: f.mount ?? 'stand', ambilight: f.ambilight !== false,
      unrealXY: [r6(f.x * 100), r6(f.z * 100)] })),
  };
}

if (import.meta.url === `file://${process.argv[1]}` || process.argv[1]?.endsWith('tv-contract.mjs')) {
  const output = new URL('./tv-contract.json', import.meta.url);
  const stored = fs.existsSync(output) ? fs.readFileSync(output, 'utf8').replaceAll('\r\n', '\n') : '';
  const bytes = JSON.stringify(settleSources(contract(), stored, 'tools/unreal-engine/tv-contract.mjs', ['src/furniture.js']), null, 1) + '\n';
  if (process.argv.includes('--check')) {
    if (stored !== bytes) { console.error('TV contract is out of date: run node tools/unreal-engine/tv-contract.mjs'); process.exit(1); }
  } else fs.writeFileSync(output, bytes);
  const c = JSON.parse(bytes);
  console.log('tv-contract:', c.programmes.map((p) => p.name).join(', '), '|', c.tvs.map((t) => `${t.id} ${t.px.join('x')}`).join(', '));
  process.exit(0);
}
