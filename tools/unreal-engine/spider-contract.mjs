// #3042: the Spider-Man suit's movement rules from the real web code, for the Unreal port (python/build_spider_suit.py,
// python/spider_suit.py, tests/test_spider_suit.py). The suit (src/spidersuit.js, #597 / #600 / #636) lies in the second
// drawer of the MALM in Sovrum 2; E on it in the open drawer puts it on. With it on, outdoors, walking or falling into a
// façade holds you on it (player.js grab / climbStep: W S up and down, A D sideways, over the edge onto a roof within
// reach, Space lets go), a click shoots a web that pulls you to where it sticks (attach / swingStep / arrive), letting go
// carries the speed on (release, the fling), Space jumps SPIDER.jump m/s and no fall hurts (fall.js). Values in
// centimetres. A change to any of these bodies fails --check until the port is looked at again.
//   node tools/unreal-engine/spider-contract.mjs [--check]
import fs from 'node:fs';
import { createHash } from 'node:crypto';
import { SPIDER as S, HAND, PLAYER, FURNITURE } from '../../src/config.js';

const read = (path) => fs.readFileSync(new URL(`../../${path}`, import.meta.url), 'utf8').replaceAll('\r\n', '\n');
const hash = (text) => createHash('sha256').update(text).digest('hex');
const method = (text, start) => {
  const i = text.indexOf(start); if (i < 0) throw new Error(`no ${start}`);
  const end = text.indexOf('\n  }\n', i); return text.slice(i, end + 5);
};
const body = (text, start, end = '\n}\n') => { const i = text.indexOf(start); if (i < 0) throw new Error(`no ${start}`); return text.slice(i, text.indexOf(end, i) + end.length); };
const player = read('src/player.js'), suit = read('src/spidersuit.js'), config = read('src/config.js'), fall = read('src/fall.js');
const TRANSCRIBED = {
  canClimb: hash(method(player, '  get canClimb() {')),
  roofAhead: hash(method(player, '  roofAhead(x, z, dx, dz) {')),
  letGo: hash(method(player, '  letGo() {')),
  climbStep: hash(method(player, '  climbStep(dt, fwd, side, pressed) {')),
  attach: hash(method(player, '  attach(a, n, shot = null) {')),
  release: hash(method(player, '  release() {')),
  swingStep: hash(method(player, '  swingStep(dt, pressed) {')),
  arrive: hash(method(player, '  arrive() {')),
  grab: hash(method(player, '  grab(n) {')),
  putOn: hash(method(suit, '  putOn() {')),
  shoot: hash(method(suit, '  shoot() {')),
  update: hash(method(suit, '  update(dt) {')),
  stick: hash(method(suit, '  stick(p, n) {')),
  SPIDER: hash(body(config, 'export const SPIDER = {', '\n};\n')),
  fallSuit: hash(fall.split('\n').filter((line) => line.includes('suit')).join('\n')),
};
// the walk into a façade and the fling into one (player.js update): the lines that decide a grab
const grabLines = player.split('\n').filter((line) => line.includes('flungIn') || line.includes('this.grab(wallN)')).join('\n');
TRANSCRIBED.walkGrab = hash(grabLines);
const texts = { name: 'Spindelmannendräkten', verb: 'ta på dig' };
for (const key of Object.keys(texts)) if (!suit.includes(`'${texts[key]}'`)) throw new Error(`src/spidersuit.js no longer says ${texts[key]}`);
const malm = FURNITURE.find((f) => f.type === 'malm' && f.suit);
const cm = (v) => Math.round(v * 1000) / 10;
const contract = {
  formatVersion: 1, what: '#3042: the web Spider-Man suit\'s climbing, web swinging, fling, jump and soft landings for the Unreal port',
  transcribed: TRANSCRIBED,
  // the suit's drawer: the MALM with `suit: true` (Sovrum 2), its second row (furniture.js malm: r === 1, one drawer)
  drawer: { room: malm?.room ?? 'Sovrum 2', x: malm?.x ?? null, z: malm?.z ?? null, row: 1 },
  climb: { upCm: cm(S.climb), sideCm: cm(S.side), minWallCm: cm(S.minWall), reachCm: cm(S.reach), probeCm: cm(S.probe), leanCm: 4,
    letGoCm: 8, mantleCm: 30, overEdgeCm: 25 },
  web: { rangeCm: cm(S.web.range), life: S.web.life, max: S.web.max, speedCm: cm(S.web.speed), sizeCm: cm(S.web.size),
    fade: 0.5, splatFade: 1.5, palmCm: HAND.suit.webAt.map(cm) },
  swing: { pullCm: cm(S.swing.pull), reelCm: cm(S.swing.reel), speedCm: cm(S.swing.speed), gravity: S.swing.gravity,
    arriveCm: cm(S.swing.arrive), max: S.swing.max, stall: S.swing.stall, fling: S.swing.fling, closerCm: 5, keepOnArrive: 0.25,
    ownWall: 0.7, wallNormal: 0.7 },
  jumpCm: cm(S.jump),
  player: { eyeCm: cm(PLAYER.eye), radiusCm: cm(PLAYER.radius) },
  colors: { red: S.colors.red, blue: S.colors.blue },
  fold: { wCm: 32, hCm: 7, dCm: 24 },
  later: ['the arms (hand.js suit: climbing hands, the web-shooter pose, red and blue hands)', 'laying it down (E with nothing in focus) and F home',
    'the suit on other players (`sp`) and its keep.js state', 'the drawn top (topTexture) on the folded suit', 'webs indoors (a splat without a swing)'],
  texts,
};
const target = new URL('./spider-contract.json', import.meta.url);
const text = JSON.stringify(contract, null, 1) + '\n';
if (process.argv.includes('--check')) {
  if (!fs.existsSync(target) || fs.readFileSync(target, 'utf8').replaceAll('\r\n', '\n') !== text) {
    console.error('spider-contract.json is stale: the web Spider-Man suit changed; review the Unreal port, then run node tools/unreal-engine/spider-contract.mjs');
    process.exit(1);
  }
  console.log('spider-contract.json is current');
} else { fs.writeFileSync(target, text); console.log(`wrote ${target.pathname}`); }
