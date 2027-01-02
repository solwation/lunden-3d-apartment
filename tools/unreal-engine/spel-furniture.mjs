// #3096 (from #3205, #3209): SPEL's racing chairs, keyboards, mats, headsets, monitor arms and LED strips as the web builds them
// (src/computerfurniture.js computerFurniture), one mesh in a station's own frame and a palette picture per station, and the room's LED
// lines and game emblems, for Unreal (python/clubhouse_station.py). Plain Node: node tools/unreal-engine/spel-furniture.mjs [--check]
// Not here: the desk top, legs, screen and its pole (rows of export-clubhouse.js and, for pc-lime, export-clubhouse-blocks.js), the curved
// wings and the PC (their pictures are baked panels, clubhouse-spel.js).
import fs from 'node:fs';
import path from 'node:path';
import * as THREE from 'three';
import { COMPUTER_MEDIA as C, PLAYROOM as R } from '../../src/config.js';
import { computerFurniture } from '../../src/computerfurniture.js';
import { webToUnrealRounded } from './coordinates.mjs';
import { clubhouseLedPieces } from '../../src/clubhouseleds.js';
import { POSTER_WALLS } from '../../src/posterlayout.js';
import { rowColour, spelShelfParts } from './clubhouse-spel.js';
import { png, unpng } from './rgba-png.mjs';
import { ROOT } from './sources.mjs';

const OUT = path.join(ROOT, 'tools/unreal-engine/spel-furniture.json'), PICTURES = path.join(ROOT, 'tools/unreal-engine/clubhouse-textures'), D = C.desk;
const COLUMNS = 32, CELL = 4; // a palette picture: 32 colours of 4 x 4 pixels
/** What a part is, by its box in the station's frame, when another row already draws it. */
const ELSEWHERE = [
  ['pc', 18, (c) => c.x > D.width / 2 + 0.01],
  ['wing', 4, (c, s) => Math.abs(c.x) > D.monitorWidth / 2 && Math.abs(c.y - D.monitorY) < 0.05 && s.y > 0.2],
  ['top', 1, (c, s) => Math.abs(s.x - D.width) < 1e-4],
  ['leg', 4, (c, s) => Math.abs(s.y - (D.height - D.top)) < 1e-4],
  ['screen', 1, (c, s) => Math.abs(s.y - D.monitorHeight - 0.024) < 1e-4 && Math.abs(c.x) < 1e-4],
  ['pole', 1, (c, s) => Math.abs(s.y - (D.monitorY + 0.1 - D.height)) < 1e-4 && Math.abs(s.x - 0.034) < 1e-4],
];

/** One mesh of web parts ({ geometry (metres), colours: a row colour for each place }) in Unreal's axes, centimetres in `step`s. */
function model(name, places, parts, step) {
  const groups = new Map(), pos = [], nor = [], index = [], slots = [], seen = new Map();
  for (const { geometry, colours } of parts) {
    const key = JSON.stringify(colours);
    if (!groups.has(key)) groups.set(key, { colours, list: [] });
    groups.get(key).list.push(geometry);
  }
  if (groups.size > COLUMNS) throw Error(`${name} has ${groups.size} colours, the palette has room for ${COLUMNS}`);
  for (const { colours, list } of groups.values()) {
    const first = index.length; seen.clear();
    for (const g of list) for (let i = 0, p = g.getAttribute('position'), q = g.getAttribute('normal'); i < p.count; i++) { // (x, z, y): the mirror also turns the winding to Unreal's
      const v = [p.getX(i), p.getZ(i), p.getY(i)].map((x) => Math.round(x * 100 / step)), m = [q.getX(i), q.getZ(i), q.getY(i)].map((x) => Math.round(x * 127)), key = `${v},${m}`;
      if (!seen.has(key)) { seen.set(key, pos.length / 3); pos.push(...v); nor.push(...m); }
      index.push(seen.get(key));
    }
    slots.push({ triangles: (index.length - first) / 3, colours });
  }
  if (Math.max(...pos.map(Math.abs)) > 32767 || pos.length / 3 > 65535) throw Error(`${name} is too large for the packed numbers`);
  const pack = (a) => Buffer.from(a.buffer).toString('base64');
  return { name, step, places: places.map((p) => ({ name: p.name, at: p.at, yaw: p.yaw })), vertices: pos.length / 3, triangles: index.length / 3, slots,
    position: pack(new Int16Array(pos)), normal: pack(new Int8Array(nor)), index: pack(new Uint16Array(index)) };
}

/** The colour of a part whose vertex colours are linear; an LED value above 1.0 (#1598) glows. */
const colourOf = (c) => rowColour(Math.max(c.r, c.g, c.b) > 1 ? c.clone() : c.getHex());

/** `make` with every station at the origin: out at the clubhouse (1.5 km from it) 32-bit corners are 0.1 mm coarse. */
function atOrigin(stations, make) {
  const real = stations.map(({ x, z, yaw }) => ({ x, z, yaw }));
  try { for (const s of stations) Object.assign(s, { x: 0, z: 0, yaw: 0 }); return make(); } finally { stations.forEach((s, i) => Object.assign(s, real[i])); }
}

function stationModel() {
  const stations = C.stations.filter((s) => s.clubhouse), all = atOrigin(stations, computerFurniture), n = all.length / stations.length, left = new Map(), parts = [];
  const box = new THREE.Box3(), c = new THREE.Vector3(), s = new THREE.Vector3();
  for (let i = 0; i < n; i++) {
    const geometry = all[i]; box.setFromBufferAttribute(geometry.getAttribute('position')); box.getCenter(c); box.getSize(s);
    const other = ELSEWHERE.find(([, , is]) => is(c, s));
    if (other) left.set(other[0], (left.get(other[0]) ?? 0) + 1);
    else parts.push({ geometry, colours: stations.map((_, k) => colourOf(new THREE.Color().fromArray(all[i + k * n].getAttribute('color').array))) });
  }
  for (const [name, count] of ELSEWHERE) if (name !== 'pc' && left.get(name) !== count) throw Error(`src/computerfurniture.js: ${left.get(name) ?? 0} parts look like a station's ${name}, not ${count}`);
  // (Unreal's yaw turns the other way; webRotationYToUnrealYaw gives the way a thing faces, not its turn)
  return model('SpelStation', stations.map((t) => ({ name: t.id.replace(/-/g, '_'), at: webToUnrealRounded([t.x, 0, t.z]), yaw: Math.round(-t.yaw * 180 / Math.PI * 1000) / 1000 })), parts, 0.01);
}

/** The south wall's chains of diamonds (src/clubhouseleds.js) and the game boxes' emblems (src/clubhouseshelves.js), round the room's centre. */
function wallModel() {
  const N = R.posters.leds.lines, W = POSTER_WALLS[N.wall], box = new THREE.Box3(), c = new THREE.Vector3(), parts = [];
  for (const { geometry, color } of clubhouseLedPieces()) {
    box.setFromBufferAttribute(geometry.getAttribute('position')).getCenter(c);
    if (Math.abs(c.z - W.plane - W.n * N.off) < 1e-3 && Math.abs(c.y - N.y) < N.amp) parts.push({ geometry, colours: [{ colour: color.getHex(), emissive: true }] }); // (the web draws them unlit)
  }
  if (!parts.length) throw Error('src/clubhouseleds.js: no LED lines found on the south wall');
  for (const { points, normal, colour, emissive } of spelShelfParts().emblems) {
    const at = (p) => [p[0] - R.x + normal * 0.001, p[1], p[2] - R.z], pos = []; // (1 mm out: Unreal's depth is coarser)
    for (let i = 1; i < points.length - 1; i++) {
      const t = [points[0], points[i], points[i + 1]].map(at), [a, b, d] = t, out = (b[1] - a[1]) * (d[2] - a[2]) - (b[2] - a[2]) * (d[1] - a[1]);
      pos.push(...(out * normal > 0 ? [a, b, d] : [a, d, b]).flat());
    }
    const geometry = new THREE.BufferGeometry().setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); geometry.computeVertexNormals();
    parts.push({ geometry, colours: [{ colour, emissive }] });
  }
  return model('SpelWall', [{ name: 'room', at: webToUnrealRounded([R.x, 0, R.z]), yaw: 0 }], parts, 0.05);
}

export const spelFurniture = () => ({ version: 1, columns: COLUMNS, models: [stationModel(), wallModel()],
  what: "#3096: SPEL's chairs, desk parts, LED lines and game emblems for Unreal. Generated by tools/unreal-engine/spel-furniture.mjs; never edit by hand." });

/** A place's colours as a picture, CELL px a colour: RGB the colour, A = glows (as export-spel-textures.mjs). */
function palette(slots, place) {
  const W = COLUMNS * CELL, px = new Uint8Array(W * CELL * 4);
  for (let y = 0; y < CELL; y++) for (let x = 0; x < W; x++) {
    const c = slots[Math.floor(x / CELL)]?.colours[place] ?? { colour: 0, emissive: false };
    px.set([c.colour >> 16 & 255, c.colour >> 8 & 255, c.colour & 255, c.emissive ? 255 : 0], (y * W + x) * 4);
  }
  return [W, CELL, px];
}

if (path.resolve(process.argv[1] ?? '') === path.join(ROOT, 'tools/unreal-engine/spel-furniture.mjs')) {
  const check = process.argv.includes('--check'), made = spelFurniture(), text = JSON.stringify(made, null, 1) + '\n', stale = [];
  const keep = (file, same, data) => { if (!check) fs.writeFileSync(file, data); else if (!fs.existsSync(file) || !same(fs.readFileSync(file))) stale.push(path.relative(ROOT, file)); };
  keep(OUT, (old) => old.toString('utf8').replaceAll('\r\n', '\n') === text, text);
  for (const m of made.models) m.places.forEach((p, k) => {
    const [W, H, px] = palette(m.slots, k);
    keep(path.join(PICTURES, `${m.name}_${p.name}.png`), (old) => Buffer.from(unpng(old)[2]).equals(Buffer.from(px)), png(W, H, px));
  });
  if (stale.length) { console.error(`Out of date, run node tools/unreal-engine/spel-furniture.mjs: ${stale.join(', ')}`); process.exit(1); }
  for (const m of made.models) console.log(`SPEL_FURNITURE_OK ${m.name}: ${m.vertices} vertices, ${m.triangles} triangles, ${m.slots.length} colours, ${m.places.length} places`);
}
