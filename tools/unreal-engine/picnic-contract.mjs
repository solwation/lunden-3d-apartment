// #2700: the roof picnic from the real web code, for the Unreal port (python/build_picnic.py, tests/test_picnic.py,
// unreal/Launcher/SharedPicnic.cs). The site (src/config.js ROOF_PICNIC on Karpvägen 6–8's roof): the blanket with its
// woven stripes, the two cushions, the board and its six cheese and six charcuterie portions, the two glasses and the
// bottle at their homes (src/picnicwire.js picnicHome), the three lanterns shown at dusk (daylight < nightAt), all in
// Unreal centimetres and degrees as src/roofpicnic.js places them in its rotated group; the drink rules the room applies
// (cloudflare/picnic.js: a sip, a pour, the glass's and the bottle's ml); and the words. A change to the web's picnic
// files fails --check until the port is looked at again.
//   node tools/unreal-engine/picnic-contract.mjs [--check]
import fs from 'node:fs';
import { createHash } from 'node:crypto';
import * as T from 'three';
import { ROOF_PICNIC as C, DRINKS as D, HOLD, REST } from '../../src/config.js';
import { restTarget, restAnchor } from '../../src/rest.js';
import { picnicHome, newPicnic, publicPicnic } from '../../src/picnicwire.js';
import { webToUnrealRounded as unreal, webRotationYToUnrealYaw, webYawToUnrealYaw, webPitchToUnrealPitch, roundCm } from './coordinates.mjs';

const read = (path) => fs.readFileSync(new URL(`../../${path}`, import.meta.url), 'utf8').replaceAll('\r\n', '\n');
const hash = (text) => createHash('sha256').update(text).digest('hex');
const SOURCES = ['src/roofpicnic.js', 'src/picnicclient.js', 'src/picnicwire.js', 'src/rest.js', 'cloudflare/picnic.js', 'tools/unreal-engine/picnic-contract.mjs'];
const sources = Object.fromEntries(SOURCES.map((p) => [p, hash(read(p))]));
const configBody = (() => { const t = read('src/config.js'), i = t.indexOf('export const ROOF_PICNIC = {'); return hash(t.slice(i, t.indexOf('\n};\n', i) + 4)); })();

// the group's frame (RoofPicnic: position at, y = the roof; rotation.y = yaw)
const cos = Math.cos(C.yaw), sin = Math.sin(C.yaw), y0 = C.shared.roofY;
const world = (x, y, z) => [C.at[0] + x * cos + z * sin, y0 + y, C.at[1] - x * sin + z * cos];
const yaw = Math.round(webRotationYToUnrealYaw(C.yaw) * 1000) / 1000;
const hex = (c) => typeof c === 'string' ? Number.parseInt(c.slice(1), 16) : c;
// a box by its centre (web y = its middle) and size [w, h, d] along the group's axes
const box = (role, colour, [w, h, d], x, yb, z, extra = {}) => ({ role, colour: hex(colour), centre: unreal(world(x, yb + h / 2, z)),
  sizeCm: [w, d, h].map((v) => Math.round(v * 1000) / 10), yaw, ...extra });
const [bx, by, bz] = C.board;
const boxes = [
  box('blanket', C.colors.cloth, [C.blanket[0], C.lift, C.blanket[1]], 0, 0, 0),
  ...C.seats.map(([x, z]) => box('cushion', C.colors.pillow, C.cushion, x, C.lift, z)),
  box('board', C.colors.wood, C.boardSize, bx, C.lift + by, bz),
];
// the portions (RoofPicnic's loop): k 0 cheese (with its rind), k 1 charcuterie (a salami slice); drawn from the first
const foodY = C.lift + by + C.boardSize[1] + .004;
const food = [0, 1].map((k) => Array.from({ length: C.portions }, (_, i) => {
  const x = bx + (k ? .14 : -.14) + (i % 3 - .8) * .07, z = bz + (Math.floor(i / 3) - .5) * .08;
  return k ? { kind: 'salami', centre: unreal(world(x, foodY + .004, z)), radiusCm: 4.3, heightCm: .8, colour: C.colors.salami, fat: C.colors.fat }
    : { kind: 'cheese', centre: unreal(world(x, foodY + .009, z)), sizeCm: [5.5, 4.5, 1.8], yaw, colour: C.colors.cheese, rind: C.colors.rind };
}));
// the food's pick boxes (the web's 0.3 × 0.12 × 0.38 m targets, at the board's half)
const foodPick = [0, 1].map((k) => ({ centre: unreal(world(bx + (k ? .16 : -.16), C.lift + by + .06, bz)), sizeCm: [30, 38, 12], yaw }));
// the glass (the lathe's outline: 3.5 cm at most, 19.4 cm tall; the bowl from 8.9 cm) and the bottle (src/roofpicnic.js)
const glass = { radiusCm: 3.5, heightCm: 19.4, bowlFromCm: 8.9, bowlToCm: 19.0, capacityMl: D.ml.glass, colour: 0xf1f8f8, opacity: .3,
  wine: D.wine.color, wineOpacity: D.wine.opacity };
const bottle = { radiusCm: C.shared.bottleR * 100, heightCm: C.shared.bottleH * 100, colour: 0x244b32, label: 0xe6d7b7, seal: 0x69233c };
const homes = [0, 1, 2].map((i) => ({ location: unreal(picnicHome(i)), yaw: 0 }));
const lanterns = C.lanterns.map(([x, z]) => ({ centre: unreal(world(x, 0, z)) }));
const lantern = { radiusCm: C.lanternRadius * 100, heightCm: C.lanternHeight * 100, metal: C.colors.metal, wax: C.colors.wax, glow: C.colors.glow,
  glowRadiusCm: C.glowRadius * 100 };
// #3029: the two cushions as RoofPicnic's rest target (the blanket's pick, its userData.rest, src/rest.js restTarget at the roof):
// the seated eye, the way it faces, the start view toward C.look and the network's sitting root (restAnchor, as export-player.js)
const deg = (r) => r * 180 / Math.PI;
const lookLocal = [cos * (C.look[0] - C.at[0]) - sin * (C.look[1] - C.at[1]), sin * (C.look[0] - C.at[0]) + cos * (C.look[1] - C.at[1]), .3];
const seatPick = new T.Object3D();
seatPick.position.set(...world(0, C.lift, 0)); seatPick.rotation.y = C.yaw;
seatPick.userData.rest = { kind: 'sit', name: 'picknickfilten', verb: 'sätta dig på',
  spots: C.seats.map(([x, z]) => ({ x, y: C.lift + C.cushion[1], z, legsUp: true, dir: [0, -1], look: lookLocal })) };
const seatTarget = restTarget(seatPick, { x: C.at[0], z: C.at[1], level: 0 }, y0);
const seats = seatTarget.spots.map((sp) => {
  const look = sp.lookPos, eye = sp.pos, dx = look.x - eye.x, dz = look.z - eye.z;
  const root = restAnchor(sp, false, 0), full = restAnchor(sp, false, 1);
  return { eye: unreal([eye.x, eye.y, eye.z]), yaw: roundCm(webYawToUnrealYaw(deg(sp.yaw))),
    startYaw: roundCm(webYawToUnrealYaw(deg(Math.atan2(-dx, -dz)))),
    startPitch: roundCm(webPitchToUnrealPitch(deg(Math.atan2(look.y - eye.y, Math.hypot(dx, dz))))),
    networkRoot: { baseCm: unreal(root), perBodyScaleCm: unreal(full.map((v, i) => v - root[i])) } };
});
const start = publicPicnic(newPicnic());
const contract = {
  formatVersion: 1, what: '#2700: the roof picnic site, rules and words from src/roofpicnic.js, src/picnicwire.js and cloudflare/picnic.js',
  sources, roofPicnicConfig: configBody,
  site: { centre: unreal(world(0, 0, 0)), yaw, roofCm: Math.round(y0 * 1000) / 10, liftCm: Math.round(C.lift * 1000) / 10, drawDistCm: C.drawDist * 100,
    nightAt: C.nightAt, cloth: { base: hex(C.colors.cloth), stripe: hex(C.colors.stripe), accent: hex(C.colors.accent), size: 128, every: 16, width: 4, alpha: .6 } },
  boxes, food, foodPick, glass, bottle, homes, lanterns, lantern, seats, seatItem: `picnic:${seatTarget.name}`, seatName: seatTarget.name,
  rules: { portions: C.portions, wine: C.wine, glassMl: start.objects[0].ml, bottleMl: C.shared.bottleMl, sipMl: D.sip * D.ml.glass,
    glassFullMl: D.pour.glass.wine.to * D.ml.glass, reachCm: Math.round(HOLD.reach * 1000) / 10, roomReachCm: Math.round(C.shared.reach * 1000) / 10, leaseMs: C.shared.leaseMs,
    everyMs: C.shared.everyMs, biteSeconds: C.biteSeconds,
    sitReachCm: Math.round(REST.reach.sit * 1000) / 10 },
  texts: { waiting: 'Picknicken väntar på rummet', heldElsewhere: 'Någon annan håller föremålet', glass: 'vinglaset på taket',
    bottle: 'picknickens vinflaska', cheese: 'äta en bit ost', charcuterie: 'äta en skiva chark', nothing: 'Det finns inget kvar',
    sit: 'sätta dig på', taken: 'Upptaget' },
};
for (const [key, file] of [['waiting', 'src/picnicclient.js'], ['heldElsewhere', 'src/picnicclient.js'], ['glass', 'src/roofpicnic.js'],
  ['bottle', 'src/roofpicnic.js'], ['cheese', 'src/roofpicnic.js'], ['charcuterie', 'src/roofpicnic.js'], ['nothing', 'src/roofpicnic.js'],
  ['sit', 'src/roofpicnic.js'], ['taken', 'src/rest.js']])
  if (!read(file).includes(contract.texts[key])) throw new Error(`${file} no longer says ${JSON.stringify(contract.texts[key])}`);

const target = new URL('./picnic-contract.json', import.meta.url);
const text = JSON.stringify(contract, null, 1) + '\n';
if (process.argv.includes('--check')) {
  if (!fs.existsSync(target) || fs.readFileSync(target, 'utf8').replaceAll('\r\n', '\n') !== text) {
    console.error('picnic-contract.json is stale: the web picnic changed; review the Unreal port, then run node tools/unreal-engine/picnic-contract.mjs');
    process.exit(1);
  }
  console.log('picnic-contract.json is current');
} else { fs.writeFileSync(target, text); console.log(`wrote ${target.pathname}`); }
