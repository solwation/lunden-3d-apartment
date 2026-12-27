// #2689: the SYMFONISK speakers' music rules from the real web code, for the Unreal port (python/build_sonos.py,
// tests/test_sonos.py). The channels and their licensed recordings (src/config.js MUSIC / SONOS, music/CREDITS.md),
// the volume steps and the mix gain (src/sonos.js Sonos.gain), each speaker's panner (Sonos.ensureBus: Web Audio's
// inverse distance law from the speaker 0.15 m over its furniture position), the room rule (Sonos.update: a speaker on
// another level than the listener counts SONOS.floor, one behind a wall or slab SONOS.wall, main.js behindWall and
// throughSlab for our own flat), the panel's Swedish lines, and fixtures: listeners in L1007's rooms against every
// speaker with the room factor and the whole gain the web gives them. #3017: the status light, the Kaffeturbo duck, the
// statistics counter, the roof's muffling (player.aloft over our flat) and the load-failure line; the vacuum's duck (#3218) and
// the visited flats (L1004, L1201: their slabs and walls, main.js behindWall with player.unit); the other roofs (player.aloft
// outside our footprint: the feet more than ROOFS.aloft over src/surroundings.js groundY). A changed rule fails --check.
//   node tools/unreal-engine/sonos-contract.mjs [--check]
import fs from 'node:fs';
import { createHash } from 'node:crypto';
import { settleSources } from './contract-sources.mjs';
import { EXTRA_WALLS, FURNITURE, HUS_L, L1201, LEVELS, NEST, OPTIONS, ROOFS, SONOS as S, STAIR, SYMFONISK, UNIT_TOP, VISIT_UNITS, storeyFloor } from '../../src/config.js';
import { L1201_PLAN } from '../../src/l1201plan.js';
import { groundY } from '../../src/surroundings.js';

const read = (path) => fs.readFileSync(new URL(`../../${path}`, import.meta.url), 'utf8').replaceAll('\r\n', '\n');
const hash = (text) => createHash('sha256').update(text).digest('hex');
const SOURCES = ['src/config.js', 'src/sonos.js', 'src/music.js', 'src/keep.js', 'music/CREDITS.md', 'data/plan.json', 'src/vacuum.js', 'src/l1201plan.js',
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
  // #3017: the visited flats: where they stand, what counts as inside, their levels and slabs
  husLLayout: hash(body(read('src/exterior.js'), 'export function husLLayout(W = 5.75) {')),
  unitContains: hash(body(read('src/visitunit.js'), '  contains(x, z, y) {', '\n  }\n')),
  unitThroughSlab: hash(body(read('src/visitunit.js'), '  throughSlab(a, b) {', '\n  }\n')),
  playerLevel: hash(body(read('src/player.js'), '  get level() {', '\n  }\n')),
};

// #3017: main.js's lines this port follows (the duck, the counter, the roof) and the status light (Sonos.update)
const rules = {
  duck: 'sonos.setDuck(turbo.active ? 0.3 : car.radio.playing && car.occupied ? CAR.music.duckHouse : clipsNear ? LAPTOP.duck : nests.talkingNear(camera.position) ? NEST.duck : (vacuum.running && vacuum.nearSonos(sonos)) ? 0.45 : 1);',
  songs: "sonos.onPlay = (ch) => bump('songs', 1, ch);",
  roof: 'sonos.update(player.aloft ? -1 : player.level, (p) => behindWall(p));',
  roofWall: 'if (player.aloft && p.y < UNIT_TOP && p.x > 0 && p.x < world.size.x && p.z > 0 && p.z < world.size.z) return true;',
  led: 'sonosLed.color.setHex(this.playing ? 0xffffff : 0x4a4a4a);',
  aloftOver: 'return this.inFootprint(p.x, p.z) ? p.y > UNIT_TOP - 0.3 : p.y > groundY(p.x, p.z) + ROOFS.aloft;',
  vacuum: 'return sonos.speakers.some((s) => s.object.getWorldPosition(speakerPosition).distanceTo(p) < 6.0);',
  unitLevel: '  levelAt(y) { return y > this.levels[0].floor + 1.6 ? 1 : 0; }',
  unitRect: 'const rect = (f) => ({ x0: Math.min(0, ...f.walls.flatMap((w) => w.outer.map((q) => q[0]))), x1: f.size.x, z0: 0, z1: f.size.z });',
  unitLevels: 'const levels = L.map((v, i) => ({ ...v, rect: rect(plan.floors[i]), hole: i === 1 ? (own ? P.hole : STAIR.hole) : null }));',
  unitStoreys: 'const L = own ? P.levels.map((v, i) => ({ name: v.name, floor: storeyFloor(3 + i), ceiling: v.rh, top: storeyFloor(4 + i) }))',
  unitOrigin: 'const oz = own ? HUS_L.loftgangDepth : 0;',
  unitSlot: 'const ox = slots.find((u) => u.lower === U.slot || u.upper === U.slot).ox;',
  unitWalls: 'this.walls = built.map((l) => l.wallSegments.map((s) => shift(s, ox, oz)));',
  levelWalls: 'if (!w.half) { group.add(prism(w.outer, y0, yC, M.wall)); wallSegments.push(...polySegments(w.outer)); }',
  speakerTarget: "g.userData.interact = { name: item.kind === 'lamp' ? 'högtalaren i lampan' : 'högtalaren', kind: 'speaker', verb: 'spela musik på', pickable: g, object: g, level: item.level };",
};
const ruleHomes = { duck: 'src/main.js', songs: 'src/main.js', roof: 'src/main.js', roofWall: 'src/main.js', led: 'src/sonos.js',
  aloftOver: 'src/player.js', vacuum: 'src/vacuum.js', speakerTarget: 'src/furniture.js', unitLevel: 'src/visitunit.js',
  unitRect: 'src/world.js', unitLevels: 'src/world.js', unitStoreys: 'src/world.js', unitOrigin: 'src/world.js', unitSlot: 'src/world.js',
  unitWalls: 'src/visitunit.js', levelWalls: 'src/world.js' };
for (const [key, file] of Object.entries(ruleHomes)) if (!read(file).includes(rules[key])) throw new Error(`${file} no longer has ${key}: ${rules[key]}`);
// the ducks that have a source in the game: Kaffeturbo (BP_LundenTurbo Active), the car radio (BP_LundenSonos.CarDuck, #3229),
// a talking smart speaker within 6 m of the player (BP_LundenNest Talking, #2354) and the running vacuum within 6 m of a
// speaker (BP_LundenMess Running and Vacuum, #3218); Tilly's laptop clips have none yet (the laptop runs the Lime computer,
// #3024)
const duck = { turbo: 0.3, ease: 0.3, nest: NEST.duck, nestRadiusCm: 100 * NEST.near, vacuum: 0.45, vacuumRadiusCm: 600 };
// Sonos.update's light (furniture.js sonosLed, MeshBasicMaterial: unlit), sRGB
const led = { on: 0xffffff, off: 0x4a4a4a };
// player.aloft over our flat (its footprint): the feet within `margin` m of UNIT_TOP; elsewhere (not in a visited flat or a
// stairwell) the feet more than `aloft` m (ROOFS.aloft) over the ground (surroundings.js groundY); then every speaker is on
// another level and behind the roof (behindWall)
const roof = { unitTop: UNIT_TOP, margin: 0.3, aloft: ROOFS.aloft };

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

// #3017: the visited flats (world.js visitFlatParts, VisitUnit): each at its slot in Hus L's row (exterior.js husLLayout,
// transcribed: it lives with three.js), its storeys and footprints (levels[i].rect; the upper level's hole, which
// throughSlab skips on the lower level's faces) and its walls per level (levelParts: the plan's walls but the half ones; the
// standard finish has no EXTRA_WALLS), in world coordinates. In one, player.level is 0 (not in our footprint) and
// behindWall uses its slabs, ours and its walls on the visitor's level (levelAt: the feet over its floor + 1.6 m).
function husLLayout(W = 5.75) {
  const H = HUS_L, P = H.pitch, c = H.wall, units = [];
  const span = (ox) => (Math.abs(ox) < 1e-6 ? { ox, x0: 0, x1: W }
    : ox < 0 ? { ox, x0: ox + c, x1: Math.min(ox + c + P, 0) } : { ox, x0: Math.max(ox + c, W), x1: ox + c + P });
  const coreX1 = -H.before * P, coreX0 = coreX1 - H.core.w;
  for (let k = H.west; k >= 1; k--) units.push(span(coreX0 - k * P));
  for (let k = -H.before; k <= H.after; k++) units.push(span(k * P));
  const id = (n) => `L1${String(n).padStart(3, '0')}`;
  units.forEach((u, i) => Object.assign(u, { lower: id(i + 1), upper: id(200 + i + (i < H.west ? 1 : 2)) }));
  return units;
}
const slots = husLLayout(size.x);
const units = VISIT_UNITS.map((U) => {
  const own = U.plan === 'L1201', unitPlan = own ? L1201_PLAN : plan;
  const ox = slots.find((u) => u.lower === U.slot || u.upper === U.slot).ox, oz = own ? HUS_L.loftgangDepth : 0;
  const storeys = own ? L1201.levels.map((v, i) => ({ floor: storeyFloor(3 + i), ceiling: v.rh, top: storeyFloor(4 + i) }))
    : LEVELS.map((v) => ({ floor: v.floor, ceiling: v.ceiling, top: v.top }));
  const rect = (f) => ({ x0: Math.min(0, ...f.walls.flatMap((w) => w.outer.map((q) => q[0]))), x1: f.size.x, z0: 0, z1: f.size.z });
  const move = (r) => r && { x0: r.x0 + ox, x1: r.x1 + ox, z0: r.z0 + oz, z1: r.z1 + oz };
  const shift = (s) => [s[0] + ox, s[1] + oz, s[2] + ox, s[3] + oz];
  return {
    id: U.id, ox, oz, hole: move(own ? L1201.hole : STAIR.hole),
    levels: storeys.map((v, i) => ({ ...v, rect: move(rect(unitPlan.floors[i])) })),
    walls: unitPlan.floors.map((f) => f.walls.filter((w) => !w.half).flatMap((w) => polySegments(w.outer)).map(shift)),
  };
});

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

// listeners in the visited flats: what main.js behindWall gives there (u.throughSlab, ours, u.walls[unitLevel]) with
// player.level 0, from standing eyes on each storey
const inRect = (r, x, z) => x > r.x0 && x < r.x1 && z > r.z0 && z < r.z1;
function unitSlab(u, a, b) {
  for (let i = 0; i < u.levels.length; i++) {
    const L = u.levels[i];
    for (const y of [L.floor + L.ceiling, L.top]) {
      if ((a.y - y) * (b.y - y) >= 0) continue;
      const t = (y - a.y) / (b.y - a.y), x = a.x + (b.x - a.x) * t, z = a.z + (b.z - a.z) * t;
      if (!inRect(L.rect, x, z)) continue;
      if (i === 0 && inRect(u.hole, x, z)) continue;
      return true;
    }
  }
  return false;
}
const crosses = (segs, eye, p) => segs.some(([cx, cz, dx, dz]) => {
  const ax = eye.x, az = eye.z, bx = p.x, bz = p.z;
  const d = (bx - ax) * (dz - cz) - (bz - az) * (dx - cx);
  if (Math.abs(d) < 1e-9) return false;
  const t = ((cx - ax) * (dz - cz) - (cz - az) * (dx - cx)) / d;
  const u = ((cx - ax) * (bz - az) - (cz - az) * (bx - ax)) / d;
  return t > 0 && t < 0.98 && u > 0 && u < 1;
});
const unitSpots = { L1004: [[-20.625, 11.0, 0], [-20.225, 10.5, 1]], L1201: [[-38.5, 4.0, 0], [-38.5, 4.0, 1]] };
const unitFixtures = units.flatMap((u, ui) => unitSpots[u.id].map(([x, z, li]) => {
  const eye = { x, z, y: u.levels[li].floor + 1.62 };
  if (!inRect(u.levels[li].rect, x, z)) throw new Error(`${u.id}: ${x}, ${z} is outside its level ${li}`);
  return { unit: u.id, index: ui, unitLevel: li, eye: [x, eye.y, z], speakers: speakers.map((s) => {
    const p = speakerAt(s);
    const behind = unitSlab(u, eye, p) || throughSlab(eye, p) || crosses(u.walls[li], eye, p);
    return { webId: s.webId, room: (s.level !== 0 ? S.floor : 1) * (behind ? S.wall : 1) };
  }) };
}));

// #3017: the other roofs: an Å-hus's hip roof (its top over the stairwell, which ends under it) and the grass beside it.
// Aloft (feet over groundY + ROOFS.aloft) the listener's level is -1 and behindWall's first rule takes every speaker of our
// flat; on the ground it is level 0 with our slabs and level 0's walls, as in our own rooms' fixtures.
const aloftFactor = (s, p) => (s.level !== -1 ? S.floor : 1) * (p.x > 0 && p.x < size.x && p.z > 0 && p.z < size.z && p.y < UNIT_TOP ? S.wall : 1);
const roofSpots = { 'a-hus-roof': [-0.24, 40.82], 'a-hus-grass': [-13.0, 40.82] };
const roofFixtures = Object.entries(roofSpots).map(([spot, [x, z]]) => {
  const ground = +groundY(x, z).toFixed(4), eye = { x, z, y: ground + 1.62 };
  return { spot, at: [x, z], ground, speakers: speakers.map((s) => {
    const p = speakerAt(s);
    return { webId: s.webId, aloft: aloftFactor(s, p), ground: roomFactor(eye, 0, s, p) };
  }) };
});

const contract = {
  formatVersion: 2, sources, transcribed: TRANSCRIBED, texts, channels,
  steps: S.steps, start: S.start, gain: S.gain, wall: S.wall, floor: S.floor, masterGain, volumes,
  panner: { model: 'inverse', refDistance: 1, rolloff: 1.1, lift },
  speakers, size, levels: LEVELS.map((L) => ({ floor: L.floor, ceiling: L.ceiling, top: L.top })), stairHole: STAIR.hole,
  walls, fixtures, duck, led, roof, counter: 'songs', units, unitFixtures, roofFixtures,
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
const text = JSON.stringify(settleSources(contract, stored, 'tools/unreal-engine/sonos-contract.mjs'), null, 1) + '\n';
if (process.argv.includes('--check')) {
  if (stored !== text) throw new Error('sonos-contract.json is stale: run node tools/unreal-engine/sonos-contract.mjs');
  console.log(`sonos-contract: current, ${channels.length} channels, ${speakers.length} speakers, ${fixtures.length} rooms`);
} else {
  fs.writeFileSync(file, text);
  console.log(`sonos-contract: ${channels.length} channels, ${speakers.length} speakers, ${fixtures.length} rooms`);
}
