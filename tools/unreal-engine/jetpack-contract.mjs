// #3041: the jetpack (#359, src/jetpack.js Jetpack, JETPACK / jetThin in src/config.js, its flight in src/player.js update)
// for the Unreal port (python/build_jetpack.py, tests/test_jetpack.py). From the real web code:
//   * the model and the flames (packGeometry, flameGeometry): every triangle in Unreal cm (X = x, Y = z, Z = y), the pack's
//     grouped by its paint colour, the flames with their vertex colours;
//   * the hook, the home pose on it, the sign's words, the pick box, the flames' place on the back and every JETPACK number
//     the flight uses (thrust, down, climb, sink, speed, accel, ceiling, heat, drop, thin air);
//   * main.js's words (the badges indoors / under a roof, the prompts);
//   * two flights sampled every 0.05 s (a fixed 20 fps PIE frame) by a transcription of player.js's jet branch with the web's
//     own jetThin and Jetpack.prototype.lift on open, level ground: `climb` (Space 3 s, then 1.5 s let go) and
//     `cruise` (Space 2 s, then Space and W 2 s) and `hop` (Space 0.6 s, then nothing until it lands softly).
// The web bodies it transcribes are hashed: a change fails --check until the port is looked at again.
//   node tools/unreal-engine/jetpack-contract.mjs [--check]
import fs from 'node:fs';
import { createHash } from 'node:crypto';
import * as THREE from 'three';
import { JETPACK, jetThin, PLAYER } from '../../src/config.js';
import { Jetpack, packGeometry, flameGeometry } from '../../src/jetpack.js';

const read = (path) => fs.readFileSync(new URL(`../../${path}`, import.meta.url), 'utf8').replaceAll('\r\n', '\n');
const hash = (text) => createHash('sha256').update(text).digest('hex');
const body = (text, start, end) => { const i = text.indexOf(start); if (i < 0) throw new Error(`no ${start}`); return text.slice(i, text.indexOf(end, i) + end.length); };
const player = read('src/player.js'), config = read('src/config.js'), main = read('src/main.js'), jet = read('src/jetpack.js');
const TRANSCRIBED = {
  lift: hash(body(jet, '  lift(dt, grounded) {', '\n  }\n')),
  takeOff: hash(body(jet, '  takeOff(at = null) {', '\n  }\n')),
  update: hash(body(jet, '  update(dt) {', '\n    // smoke out of the nozzles')),
  JETPACK: hash(body(config, 'export const JETPACK = {', 'export function jetThin')),
  flight: hash(body(player, '    const jetOn = this.jet?.worn', '    this.crouched =')),
  across: hash(body(player, '    if (this.flying) { // flying across (#359)', '    } else if (this.fling)')),
  vertical: hash(body(player, '    // gravity (and the jetpack', '    if (this.swimCheck())')),
  landing: hash(body(player, '    if (this.fall && this.pos.y <= g) {', '    if (this.fling &&')),
  words: hash(body(main, 'jetpack.onIndoors = ', 'fall.onWake.push(() => jetpack.goHome());')),
};
const SOURCES = ['src/jetpack.js', 'src/flightcamera.js', 'tools/unreal-engine/jetpack-contract.mjs'];
const r4 = (v) => Math.round(v * 1e4) / 1e4 + 0;
const G = 9.8; // player.js GRAVITY
if (!player.includes(`const GRAVITY = ${G};`)) throw new Error('player.js GRAVITY changed');
const cm = (x, y, z) => [r4(x * 100), r4(z * 100), r4(y * 100)]; // web m -> Unreal cm (coordinates.mjs)

/** The triangles of a non-indexed or indexed geometry in Unreal cm, each [a, b, c] with its web normal (Unreal axes) and colour. */
function triangles(geo) {
  const p = geo.attributes.position, n = geo.attributes.normal, c = geo.attributes.color, idx = geo.index;
  const count = idx ? idx.count : p.count, out = [];
  for (let i = 0; i < count; i += 3) {
    const v = [0, 1, 2].map((k) => (idx ? idx.getX(i + k) : i + k));
    out.push({ p: v.map((j) => cm(p.getX(j), p.getY(j), p.getZ(j))), n: v.map((j) => [r4(n.getX(j)), r4(n.getZ(j)), r4(n.getY(j))]),
      c: v.map((j) => [r4(c.getX(j)), r4(c.getY(j)), r4(c.getZ(j))]) });
  }
  return out;
}
const hex = (rgb) => '#' + rgb.map((v) => Math.round(v * 255).toString(16).padStart(2, '0')).join('');
// the pack: one mesh, each triangle painted one colour (paint): grouped by it, the sRGB hex as the web wrote it
const pack = {};
for (const t of triangles(packGeometry())) {
  const key = hex(new THREE.Color(...t.c[0]).convertLinearToSRGB().toArray());
  (pack[key] ??= []).push([...t.p, ...t.n]);
}
const flames = triangles(flameGeometry()).map((t) => [...t.p, ...t.n, ...t.c.map((c) => hex(new THREE.Color(...c).convertLinearToSRGB().toArray()))]);

// the hook (Jetpack constructor): `face` = the way the wall faces (±1 along x), the floor under it
const H = JETPACK.hook, s = H.face ?? -1, hy = H.floor + H.h, HEIGHT = 0.68;
const home = { x: H.x + s * 0.045, y: hy - HEIGHT + 0.03, z: H.z, yaw: s < 0 ? -Math.PI / 2 : Math.PI / 2 };
if (!jet.includes('const HEIGHT = 0.68;')) throw new Error('jetpack.js HEIGHT changed');

// ---- the web's flight on open level ground (player.js update's jet branch, transcribed; lift is the web's own) ----------
function fly(name, plan, seconds, land = true) {
  const dt = 0.05, keys = new Set();
  const p = { keys, outdoors: true, pos: new THREE.Vector3(), below: false, inCore: false, world: {} };
  const pack = Object.assign(Object.create(Jetpack.prototype), { player: p, heat: 0, cut: false, warnT: 0, touchUp: false, touchDown: false });
  pack.onFlight = () => { flights++; };
  let flights = 0, vy = 0, jx = 0, jz = 0, landed = null;
  const samples = [];
  for (let i = 0, t = 0; t < seconds - 1e-9; i++, t = r4(i * dt)) {
    keys.clear();
    for (const k of plan(t)) keys.add(k);
    const g0 = 0, grounded = p.pos.y <= g0 + 0.02;
    const lift = pack.lift(dt, grounded);
    const flying = p.pos.y > g0 + 0.02 || lift > G;
    const thin = jetThin(p.pos.y - g0);
    const fwd = keys.has('KeyW') ? 1 : 0; // yaw 0: forward = −z
    if (flying) {
      const v = JETPACK.speed * thin.speed * (fwd ? 1 : 0), k = Math.min(1, JETPACK.accel * thin.speed * dt);
      const tz = fwd ? -v : 0;
      jx += (0 - jx) * k; jz += (tz - jz) * k;
      p.pos.x += jx * dt; p.pos.z += jz * dt;
    }
    let impact = 0;
    if (p.pos.y > g0 || lift > G || vy > 0) {
      vy += (lift * thin.climb - G * thin.gravity) * dt;
      if (lift > 0) vy = Math.min(vy, JETPACK.climb * thin.climb);
      else if (lift < 0) vy = Math.max(vy, Math.min(-JETPACK.sink, vy - lift * dt));
      p.pos.y = Math.max(g0, p.pos.y + vy * dt);
      if (p.pos.y === g0) { impact = -vy; vy = 0; if (t > 0.5 && !landed) landed = { t: r4(t + dt), impact: r4(impact), drop: r4(Math.max(0, impact) ** 2 / (2 * G)) }; }
    }
    samples.push({ t: r4(t + dt), y: r4(p.pos.y), vy: r4(vy), along: r4(-p.pos.z), speed: r4(Math.hypot(jx, jz)), heat: r4(pack.heat), cut: pack.cut, thrust: !!pack.thrusting });
    if (landed) break;
  }
  if (land && !landed) throw new Error(`${name}: no landing within ${seconds} s`);
  return { name, dt, samples, landed, flights, top: r4(Math.max(...samples.map((q) => q.y))) };
}
const climb = fly('climb', (t) => (t < 3 ? ['Space'] : []), 4.5, false);
const cruise = fly('cruise', (t) => (t < 2 ? ['Space'] : t < 4 ? ['Space', 'KeyW'] : []), 4, false);
const hop = fly('hop', (t) => (t < 0.6 ? ['Space'] : []), 5); // a short hop: lands softly (no fall damage)
// the heat: Space held from the ground until it cuts out (45 s of thrust at heat.up) and how long it takes to cool to resume
const heat = { cutAfter: r4(1 / JETPACK.heat.up), resumeAfterAir: r4((1 - JETPACK.heat.resume) / JETPACK.heat.cool), resumeAfterGround: r4((1 - JETPACK.heat.resume) / JETPACK.heat.ground) };

const FLAME = jet.match(/hot = new THREE\.Color\(0x([0-9a-f]{6})\), tip = new THREE\.Color\(0x([0-9a-f]{6})\)/)?.slice(1).map((h) => '#' + h);
if (!FLAME || !jet.includes('new THREE.ConeGeometry(0.045, 0.4, 10, 3, true)')) throw new Error('jetpack.js flameGeometry changed');
const W = main.match(/jetpack\.onIndoors = \(\) => badge\('🚀 ([^']+)'/)?.[1], R = main.match(/jetpack\.onRoofed = \(\) => badge\('🚀 ([^']+)'/)?.[1];
if (!W || !R) throw new Error('main.js jetpack badges changed');
const contract = {
  issue: 3041,
  sources: Object.fromEntries(SOURCES.map((p) => [p, hash(read(p))])),
  transcribed: TRANSCRIBED,
  jetpack: {
    thrust: JETPACK.thrust * 100, down: JETPACK.down * 100, climb: JETPACK.climb * 100, sink: JETPACK.sink * 100,
    speed: JETPACK.speed * 100, accel: JETPACK.accel, ceiling: JETPACK.ceiling * 100, drop: JETPACK.drop * 100, gravity: G * 100,
    heat: JETPACK.heat, thin: { ...JETPACK.thin, from: JETPACK.thin.from * 100, full: JETPACK.thin.full * 100 },
    headroom: PLAYER.headroom * 100,
  },
  // #3475: the flight seen from behind (src/flightcamera.js; python/flight_view.py), cm and s
  view: Object.fromEntries(Object.entries(JETPACK.view).map(([k, v]) => [k, k === 'ease' ? v : r4(v * 100)])),
  // the hook's three bars, the home pose (its back plate against the wall), the sign and the pick (Unreal cm, yaw in degrees)
  hook: {
    bars: [[H.x + s * 0.0075, hy, H.z, 0.015, 0.12, 0.09], [H.x + s * 0.035, hy - 0.02, H.z, 0.07, 0.018, 0.018], [H.x + s * 0.07, hy, H.z, 0.018, 0.045, 0.018]]
      .map(([x, y, z, w, h, d]) => ({ centre: cm(x, y, z), half: [r4(w * 50), r4(d * 50), r4(h * 50)] })),
    colour: '#34383c',
    sign: { centre: cm(H.x + s * 0.01, hy + JETPACK.sign.over, H.z), w: JETPACK.sign.w * 100, h: JETPACK.sign.w * 50, face: s,
      lines: ['Låna Jetpack', 'på eget ansvar.', 'Se upp för', 'fiskmåsar.'], colour: '#f3cf2a', ink: '#111111' },
  },
  home: { at: cm(home.x, home.y, home.z), yaw: r4(-home.yaw * 180 / Math.PI) },
  pick: { centre: cm(0, 0.38, 0.03), half: [25, 22, 39] }, // BoxGeometry(0.5, 0.78, 0.44) at (0, 0.38, 0.03), model-local
  flamesOnBack: cm(0, 0.86, 0.14), // the rig: the nozzles' tips on the visitor's back (model-local, +Y behind)
  look: { roughness: 0.45, metalness: 0.35, flameOpacity: 0.9 },
  flameHot: FLAME[0], flameTip: FLAME[1], flameLength: 40, // flameGeometry: ConeGeometry(0.045, 0.4): hot at the nozzle, `tip` at its end
  pack, flames,
  texts: { name: 'jetpacken', on: 'Ta på dig jetpacken', off: 'Ta av dig jetpacken', indoors: W, roofed: R, hot: 'För varm!', hud: 'Jetpacken: värme' },
  heat,
  flights: [climb, cruise, hop],
};
const file = new URL('./jetpack-contract.json', import.meta.url);
const text = JSON.stringify(contract) + '\n';
if (process.argv.includes('--check')) {
  const old = fs.existsSync(file) ? fs.readFileSync(file, 'utf8').replaceAll('\r\n', '\n') : '';
  if (old !== text) { console.error('jetpack-contract.json is stale: run node tools/unreal-engine/jetpack-contract.mjs'); process.exit(1); }
  console.log('jetpack contract ok');
} else {
  fs.writeFileSync(file, text);
  console.log(`jetpack contract: ${Object.values(pack).reduce((n, l) => n + l.length, 0)} pack triangles in ${Object.keys(pack).length} colours, ${flames.length} flame triangles; climb top ${climb.top} m, cruise top ${cruise.top} m, hop lands ${hop.landed.t} s at ${hop.landed.impact} m/s (drop ${hop.landed.drop} m)`);
}
