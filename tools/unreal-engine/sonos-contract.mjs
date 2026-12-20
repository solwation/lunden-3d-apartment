// #2689: the SYMFONISK speakers' music rules from the real web code, for the Unreal port (python/build_sonos.py,
// tests/test_sonos.py). The channels and their licensed recordings (src/config.js MUSIC / SONOS, music/CREDITS.md),
// the volume steps and the mix gain (src/sonos.js Sonos.gain), each speaker's panner (Sonos.ensureBus: Web Audio's
// inverse distance law from the speaker 0.15 m over its furniture position), the room rule (Sonos.update: a speaker on
// another level than the listener counts SONOS.floor, one behind a wall or slab SONOS.wall, main.js behindWall and
// throughSlab for our own flat), the panel's Swedish lines, and fixtures: listeners in L1007's rooms against every
// speaker with the room factor and the whole gain the web gives them. #3017: the status light, the Kaffeturbo duck, the
// statistics counter, the roof's muffling (player.aloft over our flat) and the load-failure line. A changed rule fails --check.
//   node tools/unreal-engine/sonos-contract.mjs [--check]
import fs from 'node:fs';
import { createHash } from 'node:crypto';
import { EXTRA_WALLS, FURNITURE, LEVELS, OPTIONS, SONOS as S, STAIR, SYMFONISK, UNIT_TOP } from '../../src/config.js';

const read = (path) => fs.readFileSync(new URL(`../../${path}`, import.meta.url), 'utf8').replaceAll('\r\n', '\n');
const hash = (text) => createHash('sha256').update(text).digest('hex');
const SOURCES = ['src/config.js', 'src/sonos.js', 'src/music.js', 'src/keep.js', 'music/CREDITS.md', 'data/plan.json', 'src/vacuum.js',
  'tools/unreal-engine/audio-params.json', 'tools/unreal-engine/sonos-contract.mjs'];
const sources = Object.fromEntries(SOURCES.map((p) => [p, hash(read(p))]));

// The web code this file transcribes: a change to any of these bodies fails --check until the port is looked at again.
const main = read('src/main.js'), sonos = read('src/sonos.js');
const body = (text, start, end = '\n}\n') => { const i = text.indexOf(start); if (i < 0) throw new Error(`no ${start}`); return text.slice(i, text.indexOf(end, i) + end.length); };
const TRANSCRIBED = {
  throughSlab: hash(body(main, 'function throughSlab(a, b) {')),
  behindWall: hash(body(main, 'function behindWall(p) {')),
  sonosUpdate: hash(body(sonos, '  update(level, muffled) {', '\n  }\n')),
  sonosGain: hash(body(sonos, '  get gain() {', '\n')),
  ensureBus: hash(body(sonos, '  ensureBus() {', '\n  }\n')),
  keep: hash(body(read('src/keep.js'), '  sonos: {', '\n  },\n')),
  setDuck: hash(body(sonos, '  setDuck(f) {', '\n  }\n')),
  play: hash(body(sonos, '  play() {', '\n  }\n')),
  next: hash(body(sonos, '  next(d) {', '\n  }\n')),
  startTrack: hash(body(sonos, '  startTrack(A) {', '\n  }\n')),
  aloft: hash(body(read('src/player.js'), '  get aloft() {', '\n  }\n')),
};

// #3017: main.js's lines this port follows (the duck, the counter, the roof) and the status light (Sonos.update)
const rules = {
  duck: 'sonos.setDuck(turbo.active ? 0.3 : car.radio.playing && car.occupied ? CAR.music.duckHouse : clipsNear ? LAPTOP.duck : nests.talkingNear(camera.position) ? NEST.duck : (vacuum.running && vacuum.nearSonos(sonos)) ? 0.45 : 1);',
  songs: "sonos.onPlay = (ch) => bump('songs', 1, ch);",
  roof: 'sonos.update(player.aloft ? -1 : player.level, (p) => behindWall(p));',
  roofWall: 'if (player.aloft && p.y < UNIT_TOP && p.x > 0 && p.x < world.size.x && p.z > 0 && p.z < world.size.z) return true;',
  led: 'sonosLed.color.setHex(this.playing ? 0xffffff : 0x4a4a4a);',
  aloftOver: 'return this.inFootprint(p.x, p.z) ? p.y > UNIT_TOP - 0.3 : p.y > groundY(p.x, p.z) + ROOFS.aloft;',
  // src/vacuum.js nearSonos asks for `s.pos` of the speakers' interaction targets, which have none (src/furniture.js):
  // on the web a running vacuum never ducks the music (#3218), so neither does this port
  vacuum: 'return sonos.speakers.some((s) => s.pos && s.pos.distanceTo(p) < 6.0);',
  noPos: "g.userData.interact = { name: item.kind === 'lamp' ? 'högtalaren i lampan' : 'högtalaren', kind: 'speaker', verb: 'spela musik på', pickable: g, object: g, level: item.level };",
};
const ruleHomes = { duck: 'src/main.js', songs: 'src/main.js', roof: 'src/main.js', roofWall: 'src/main.js', led: 'src/sonos.js',
  aloftOver: 'src/player.js', vacuum: 'src/vacuum.js', noPos: 'src/furniture.js' };
for (const [key, file] of Object.entries(ruleHomes)) if (!read(file).includes(rules[key])) throw new Error(`${file} no longer has ${key}: ${rules[key]}`);
// the duck that has a source in the game (Kaffeturbo, BP_LundenTurbo Active); the car radio, the laptop clips and Nest have none yet
const duck = { turbo: 0.3, ease: 0.3 };
// Sonos.update's light (furniture.js sonosLed, MeshBasicMaterial: unlit), sRGB
const led = { on: 0xffffff, off: 0x4a4a4a };
// player.aloft over our flat (its footprint): the feet within `margin` m of UNIT_TOP; then every speaker is on another level
// and behind the roof (behindWall)
const roof = { unitTop: UNIT_TOP, margin: 0.3 };

// the panel (index.html #sonos-panel), the aim labels (main.js) and the status lines (sonos.js render / trackName)
const texts = {
  help: 'A D byter kanal · W S volym · Mellanslag spelar/pausar · E stänger (musiken spelar vidare)',
  play: 'Spela musik', steer: 'Styr musiken', now: 'Spelas nu: ', failed: 'Musiken kunde inte laddas',
  pause: 'Pausa', start: 'Spela',
};
const homes = { help: 'index.html', play: 'src/main.js', steer: 'src/main.js', now: 'src/sonos.js', failed: 'src/sonos.js', pause: 'src/sonos.js', start: 'src/sonos.js' };
for (const [key, file] of Object.entries(homes)) if (!read(file).includes(texts[key])) throw new Error(`${file} no longer says ${JSON.stringify(texts[key])}`);

// channels and their licensed recordings: every file exists and every recording has its row in music/CREDITS.md
const credits = read('music/CREDITS.md');
const channels = S.channels.map(({ id, name, tracks }) => ({
  id, name, tracks: tracks.map((t) => {
    const basename = /music\/([\w-]+)\.ogg$/.exec(t.files[0])?.[1];
    if (!basename) throw new Error(`${name}: ${t.title} has no .ogg first`);
    for (const f of t.files) if (!fs.existsSync(new URL(`../../${f}`, import.meta.url))) throw new Error(`missing ${f}`);
    const row = credits.split('\n').find((l) => l.includes(`| \`${basename}\` |`));
    if (!row || !row.startsWith(`| ${name} |`) || !row.includes(t.title) || !row.includes(t.artist)) throw new Error(`music/CREDITS.md has no ${name} row for ${basename}`);
    return { basename, title: t.title, artist: t.artist, files: t.files };
  }),
}));

const masterGain = JSON.parse(read('tools/unreal-engine/audio-params.json')).masterGain;
const gainOf = (volume) => S.gain * (volume / S.steps) ** 1.5; // Sonos.gain while playing (no duck)
const volumes = Array.from({ length: S.steps + 1 }, (_, v) => ({ volume: v, gain: gainOf(v) }));

// the speakers: FURNITURE items whose interact kind is 'speaker' (src/furniture.js: every SYMFONISK, the lamp too)
// `size`: its box along x, y (up) and z over its foot (src/furniture.js symfonisk), which the view has to meet (#3018)
const L = SYMFONISK.lamp, B = SYMFONISK.speaker;
const sizeOf = (f) => {
  if ((f.rot ?? 0) % 180) throw new Error(`${f.kind} at ${f.x}, ${f.z}: turned speakers need a turned box`);
  if (f.kind === 'lamp') return [2 * L.outerR, +(L.baseH + L.stem + L.outerH).toFixed(4), 2 * L.outerR];
  return f.lying ? [B.h, B.w, B.d] : [B.w, B.h, B.d];
};
const speakers = FURNITURE.filter((f) => f.type === 'symfonisk').map((f) => ({
  webId: `f-symfonisk-${f.level}-${f.x}-${f.z}-0-0`, level: f.level, kind: f.kind, size: sizeOf(f),
}));
const lift = 0.15; // ensureBus: the panner 0.15 m above the speaker's object

// the room rule for our own flat (main.js behindWall without a visited flat, a roof or a lift; throughSlab)
const plan = JSON.parse(read('data/plan.json'));
const size = plan.floors[0].size;
const polySegments = (pts) => pts.map((p, i) => { const q = pts[(i + 1) % pts.length]; return [p[0], p[1], q[0], q[1]]; });
const walls = plan.floors.map((floor, li) => [
  ...floor.walls.filter((w) => !w.half).flatMap((w) => polySegments(w.outer)),
  ...EXTRA_WALLS.filter((w) => w.level === li && OPTIONS[w.option]).flatMap((r) => polySegments([[r.x0, r.z0], [r.x1, r.z0], [r.x1, r.z1], [r.x0, r.z1]])),
]);
const slabs = LEVELS.map((L, i) => ({ faces: [L.floor + L.ceiling, L.top], hole: i === 0 ? STAIR.hole : null }));
function throughSlab(a, b) {
  for (const { faces, hole: h } of slabs) for (const y of faces) {
    if ((a.y - y) * (b.y - y) >= 0) continue;
    const t = (y - a.y) / (b.y - a.y), x = a.x + (b.x - a.x) * t, z = a.z + (b.z - a.z) * t;
    if (x <= 0 || x >= size.x || z <= 0 || z >= size.z) continue;
    if (h && x > h.x0 - 0.05 && x < h.x1 + 0.05 && z > h.z0 - 0.05 && z < h.z1 + 0.05) continue;
    return true;
  }
  return false;
}
function behindWall(eye, level, p) {
  if (throughSlab(eye, p)) return true;
  return (walls[Math.max(0, level)] ?? []).some(([cx, cz, dx, dz]) => {
    const ax = eye.x, az = eye.z, bx = p.x, bz = p.z;
    const d = (bx - ax) * (dz - cz) - (bz - az) * (dx - cx);
    if (Math.abs(d) < 1e-9) return false;
    const t = ((cx - ax) * (dz - cz) - (cz - az) * (dx - cx)) / d;
    const u = ((cx - ax) * (bz - az) - (cz - az) * (bx - ax)) / d;
    return t > 0 && t < 0.98 && u > 0 && u < 1;
  });
}
const roomFactor = (eye, level, speaker, p) => (speaker.level !== level ? S.floor : 1) * (behindWall(eye, level, p) ? S.wall : 1);
const inverse = (d) => 1 / (1 + 1.1 * (Math.max(d, 1) - 1)); // PannerNode inverse, refDistance 1, rolloffFactor 1.1

// listeners: standing eyes in L1007's rooms (the room names of data/plan.json; eye 1.62 m over the level's floor)
const at = (level, x, z) => ({ level, x, z, y: LEVELS[level].floor + 1.62 });
const listeners = {
  'vardagsrum': at(0, 4.2, 11.0), 'kok': at(0, 4.6, 1.6), 'hall': at(0, 2.75, 6.2),
  'sovrum-1': at(1, 4.3, 1.4), 'sovrum-2': at(1, 4.6, 10.5),
};
const furniture = (s) => FURNITURE.find((f) => `f-symfonisk-${f.level}-${f.x}-${f.z}-0-0` === s.webId);
const speakerAt = (s) => { const f = furniture(s); return { x: f.x, y: LEVELS[f.level].floor + f.y + lift, z: f.z }; };
const fixtures = Object.entries(listeners).map(([room, eye]) => ({
  room, eye: [eye.x, eye.y, eye.z], level: eye.level,
  speakers: speakers.map((s) => {
    const p = speakerAt(s), d = Math.hypot(p.x - eye.x, p.y - eye.y, p.z - eye.z);
    const k = roomFactor(eye, eye.level, s, p);
    return { webId: s.webId, at: [p.x, p.y, p.z].map((v) => +v.toFixed(4)), distance: +d.toFixed(4), room: k,
      level: +(masterGain * gainOf(S.start) * k * inverse(d)).toFixed(6) };
  }),
}));

const contract = {
  formatVersion: 2, sources, transcribed: TRANSCRIBED, texts, channels,
  steps: S.steps, start: S.start, gain: S.gain, wall: S.wall, floor: S.floor, masterGain, volumes,
  panner: { model: 'inverse', refDistance: 1, rolloff: 1.1, lift },
  speakers, size, levels: LEVELS.map((L) => ({ floor: L.floor, ceiling: L.ceiling, top: L.top })), stairHole: STAIR.hole,
  walls, fixtures, duck, led, roof, counter: 'songs',
};
const file = new URL('./sonos-contract.json', import.meta.url);
const stored = fs.existsSync(file) ? fs.readFileSync(file, 'utf8').replaceAll('\r\n', '\n') : '';
// #3263: ** 1.5 can differ by one floating-point step across JS engines. Keep that
// last bit of the saved volume curve, including on regeneration. Everything else
// (including the source hashes and each volume index) still compares byte for byte.
let previous;
try { previous = JSON.parse(stored)?.volumes; }
catch (error) { if (!(error instanceof SyntaxError)) throw error; } // missing or broken: regenerate below
for (const row of volumes) {
  const saved = previous?.[row.volume]?.gain;
  if (Number.isFinite(saved) && Math.abs(row.gain - saved) <= Number.EPSILON * row.gain) row.gain = saved;
}
const text = JSON.stringify(contract, null, 1) + '\n';
if (process.argv.includes('--check')) {
  if (stored !== text) throw new Error('sonos-contract.json is stale: run node tools/unreal-engine/sonos-contract.mjs');
  console.log(`sonos-contract: current, ${channels.length} channels, ${speakers.length} speakers, ${fixtures.length} rooms`);
} else {
  fs.writeFileSync(file, text);
  console.log(`sonos-contract: ${channels.length} channels, ${speakers.length} speakers, ${fixtures.length} rooms`);
}
