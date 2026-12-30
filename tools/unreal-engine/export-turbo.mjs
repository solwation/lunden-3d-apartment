// #2835: the web's "Kaffeturbo!" contract for Unreal, read directly from the web's own modules (never typed in by hand).
// Writes tools/unreal-engine/turbo-contract.json, which tools/unreal-engine/python/build_turbo.py and turbo_audio.py
// use for BP_LundenTurbo, WBP_LundenTurbo and SW_LundenTurboMusic / SW_LundenCoffeeGulp, and which tests/test_turbo.py
// verifies in Play In Editor on L_Lunden.
//
//   node tools/unreal-engine/export-turbo.mjs [--check]
//
// --check: exit 1 when tools/unreal-engine/turbo-contract.json differs from the current web sources (stale), else 0.
import crypto from 'node:crypto';
import fs from 'node:fs';
import { register } from 'node:module';
import path from 'node:path';
import { followLines, settleSources } from './contract-sources.mjs';
import { fileURLToPath, pathToFileURL } from 'node:url';

const here = path.dirname(fileURLToPath(import.meta.url));
const root = path.resolve(here, '../..');
const OUT = path.join(here, 'turbo-contract.json');

// src/turbo.js and src/music.js import audioParts from ./audio.js (which pulls in three.js via roads.js).
// Stub ./audio.js so plain Node can run the real Turbo class with no external packages.
register('data:text/javascript,' + encodeURIComponent(
  `export async function resolve(s,c,n){if(s==='./audio.js')return{url:'data:text/javascript,export const audioParts=()=>null;',shortCircuit:true};return n(s,c);}`
));

globalThis.window ??= globalThis;
globalThis.localStorage ??= { getItem: () => null, setItem() {}, removeItem() {} };

const srcUrl = (f) => pathToFileURL(path.join(root, 'src', f)).href;
const readText = (rel) => fs.readFileSync(path.join(root, rel), 'utf8').replace(/\r\n/g, '\n');
const sha = (rel) => crypto.createHash('sha256').update(readText(rel)).digest('hex');

const { TURBO, CUPS, PLAYER, MUSIC } = await import(srcUrl('config.js'));
const { Turbo } = await import(srcUrl('turbo.js'));
const audioParams = JSON.parse(readText('tools/unreal-engine/audio-params.json'));

const fail = (what) => { console.error(`export-turbo: ${what} not found`); process.exit(3); };
const need = (re, rel, what) => re.exec(readText(rel)) ?? fail(`${rel} ${what}`);

// Extract literals from src/turbo.js, src/cups.js and src/audio.js so a web edit fails --check automatically.
const easeMatch = need(/this\.k \+= \(\(on \? 1 : 0\) - this\.k\) \* Math\.min\(1, dt \* \(on \? ([\d.]+) : ([\d.]+)\)\);/, 'src/turbo.js', 'k ease rates');
const floorMatch = need(/if \(this\.k < ([\d.]+)\) this\.k = 0;/, 'src/turbo.js', 'k floor');
const popMatch = need(/setTimeout\(\(\) => \{ this\.el\.classList\.remove\('pop'\); this\.el\.classList\.add\('small'\); \}, (\d+)\);/, 'src/turbo.js', 'pop duration');
const edgeMatch = need(/this\.edge\.style\.opacity = \(([\d.]+) \* this\.k\)\.toFixed/, 'src/turbo.js', 'edge opacity');
const rateMatch = need(/this\.recording\.update\(MUSIC\.game\[0\],null,ending\?([\d.]+):1\);/, 'src/turbo.js', 'ending music rate');
const sipRateMatch = need(/this\.sip = Math\.max\(0, \(this\.sip \?\? 0\) - dt \* ([\d.]+)\);/, 'src/cups.js', 'sip decay rate');
// #3443: the rest of cups.js (the mug's model, the cabinet) is not the contract's business; how a sip counts is.
followLines('src/cups.js', readText('src/cups.js'), [
  'if (!this.held || this.fill <= 0.01 || this.sip > 0) return;',
  'this.sip = 1;',
  'const a = this.contents.a, coffee = Math.min(C.sip, this.fill) * (a.coffee ?? 0) / this.fill;',
  "this.onSip?.(this.kask ? 'kask' : this.contents.main, coffee);",
], 'export-turbo.mjs and build_coffee.py');
const hueMatch = need(/animation: turbo-hue ([\d.]+)s linear infinite;/, 'index.html', 'edge hue period');
const blinkMatch = need(/#turbo\.ending \{ animation: turbo-blink ([\d.]+)s steps\(2\) infinite; \}/, 'index.html', 'ending blink period');
const labelMatch = need(/<div id="turbo" hidden role="status">([^<]+)<span/, 'index.html', 'turbo HUD text');
const gulpMatch = need(/\n  gulp\([^)]*\) \{\n([\s\S]*?)\n  \},\n/, 'src/audio.js', 'sfx.gulp body');

const r6 = (v) => (typeof v === 'number' ? Math.round(v * 1e6) / 1e6 + 0 : v);
const ASPECT = 16 / 9;
const horizontalFov = (verticalDeg) => r6((2 * Math.atan(Math.tan((verticalDeg * Math.PI) / 360) * ASPECT) * 180) / Math.PI);

const easeInRate = Number(easeMatch[1]);
const easeOutRate = Number(easeMatch[2]);
const kFloor = Number(floorMatch[1]);
const popSeconds = Number(popMatch[1]) / 1000;
const edgeOpacity = Number(edgeMatch[1]);
const endingRate = Number(rateMatch[1]);
const sipCooldown = r6(1 / Number(sipRateMatch[1]));
const hueSeconds = Number(hueMatch[1]);
const blinkSeconds = Number(blinkMatch[1]);
const label = labelMatch[1].trim();
const masterGain = audioParams.masterGain;
const track = MUSIC.game[0];
const basename = path.basename(track.files[0], path.extname(track.files[0]));

// Run the real web Turbo class on deterministic scenarios so Unreal tests compare directly against web answers.
function makeTurbo() {
  let t = 0;
  const turbo = new Turbo({ now: () => t });
  turbo.music = () => {}; // no Web Audio in Node
  return { turbo, setTime: (v) => { t = v; }, getTime: () => t };
}

function runThresholdFixture() {
  const { turbo, setTime } = makeTurbo();
  const sips = [];
  for (let i = 1; i <= 15; i++) {
    setTime(i * 1.0);
    turbo.drink(CUPS.sip);
    sips.push({ sip: i, t: i * 1.0, active: turbo.active, left: r6(turbo.left), count: turbo.count });
  }
  return { sipAmount: CUPS.sip, sipsBeforeStart: 14, startAtSip: 15, after14: sips[13], after15: sips[14] };
}

function runWindowExpiryFixture() {
  const { turbo, setTime } = makeTurbo();
  setTime(0);
  turbo.drink(1.0);
  setTime(10);
  turbo.drink(1.0);
  const beforeExpiry = { t: 10, active: turbo.active, sips: turbo.sips.length };
  // Past window (300 s): the first two cups are pruned when a new cup arrives at t = 311.
  setTime(311);
  turbo.drink(1.0);
  setTime(312);
  turbo.drink(1.0);
  const afterTwoFresh = { t: 312, active: turbo.active, sips: turbo.sips.length, count: turbo.count };
  setTime(313);
  turbo.drink(1.0);
  const afterThirdFresh = { t: 313, active: turbo.active, left: r6(turbo.left), count: turbo.count };
  return { beforeExpiry, afterTwoFresh, afterThirdFresh };
}

function runExtendAndCapFixture() {
  const { turbo, setTime } = makeTurbo();
  setTime(0);
  turbo.drink(TURBO.cups);
  const started = { t: 0, left: r6(turbo.left), count: turbo.count };
  setTime(10);
  turbo.drink(1.0);
  const afterOneMore = { t: 10, left: r6(turbo.left), count: turbo.count };
  setTime(20);
  turbo.drink(TURBO.cups);
  const capped = { t: 20, left: r6(turbo.left), count: turbo.count };
  return { started, afterOneMore, capped };
}

function runEaseFixture() {
  const { turbo, setTime } = makeTurbo();
  let t = 0;
  setTime(t);
  turbo.drink(TURBO.cups);
  const easeIn = [];
  for (let i = 1; i <= 15; i++) {
    t = r6(t + 0.1);
    setTime(t);
    turbo.update(0.1);
    if (i === 1 || i === 5 || i === 10 || i === 15) {
      easeIn.push({ step: i, dt: 0.1, k: r6(turbo.k), speed: r6(turbo.speed), fov: r6(PLAYER.fov + TURBO.fov * turbo.k) });
    }
  }
  // Jump to expiry and ease out
  t = TURBO.seconds + 0.1;
  setTime(t);
  const easeOut = [];
  for (let i = 1; i <= 50; i++) {
    t = r6(t + 0.1);
    setTime(t);
    turbo.update(0.1);
    if (i === 1 || i === 5 || i === 10 || i === 20 || i === 50) {
      easeOut.push({ step: i, dt: 0.1, k: r6(turbo.k), speed: r6(turbo.speed), active: turbo.active });
    }
  }
  return { easeIn, easeOut };
}

function runEndingAndRestartFixture() {
  const { turbo, setTime } = makeTurbo();
  setTime(0);
  turbo.drink(TURBO.cups);
  setTime(TURBO.seconds - TURBO.ending - 1);
  const beforeEnding = { t: TURBO.seconds - TURBO.ending - 1, active: turbo.active, left: r6(turbo.left), ending: turbo.active && turbo.left < TURBO.ending };
  setTime(TURBO.seconds - TURBO.ending + 1);
  const duringEnding = { t: TURBO.seconds - TURBO.ending + 1, active: turbo.active, left: r6(turbo.left), ending: turbo.active && turbo.left < TURBO.ending, musicRate: endingRate };
  setTime(TURBO.seconds + 0.1);
  turbo.update(0.1);
  const ended = { t: r6(TURBO.seconds + 0.1), active: turbo.active, left: r6(turbo.left), count: turbo.count };
  setTime(TURBO.seconds + 5);
  turbo.drink(1.0);
  const oneCupAfter = { t: TURBO.seconds + 5, active: turbo.active, count: turbo.count };
  setTime(TURBO.seconds + 6);
  turbo.drink(2.0);
  const restarted = { t: TURBO.seconds + 6, active: turbo.active, left: r6(turbo.left), count: turbo.count };
  return { beforeEnding, duringEnding, ended, oneCupAfter, restarted };
}

const crouchWalk = r6(PLAYER.walk * PLAYER.crouchSpeed);
const data = {
  formatVersion: 1,
  kind: 'lunden-turbo-contract',
  generator: 'tools/unreal-engine/export-turbo.mjs',
  owner: '#2835',
  sources: {
    'src/config.js': sha('src/config.js'),
    'src/turbo.js': sha('src/turbo.js'),
    'src/cups.js': sha('src/cups.js'),
    'src/music.js': sha('src/music.js'),
    'src/audio.js': sha('src/audio.js'),
    'index.html': sha('index.html'),
    'tools/unreal-engine/audio-params.json': sha('tools/unreal-engine/audio-params.json'),
    'tools/unreal-engine/export-turbo.mjs': sha('tools/unreal-engine/export-turbo.mjs'),
  },
  turbo: {
    cups: TURBO.cups,
    window: TURBO.window,
    seconds: TURBO.seconds,
    max: TURBO.max,
    extend: TURBO.extend,
    speed: TURBO.speed,
    fov: TURBO.fov,
    ending: TURBO.ending,
    volume: TURBO.volume,
    masterGain,
    effectiveVolume: r6(masterGain * TURBO.volume),
    endingRate,
    easeInRate,
    easeOutRate,
    kFloor,
    popSeconds,
    edgeOpacity,
    hueSeconds,
    blinkSeconds,
    label,
  },
  cup: {
    sip: CUPS.sip,
    sipCooldown,
    sipsPerCup: Math.round(1 / CUPS.sip),
    sipsForTurbo: Math.round(TURBO.cups / CUPS.sip),
    potSharePerCup: CUPS.pour,
  },
  player: {
    walk: PLAYER.walk,
    run: PLAYER.run,
    runOutdoor: PLAYER.runOutdoor,
    crouchSpeed: PLAYER.crouchSpeed,
    crouchWalk,
    fov: PLAYER.fov,
    aspect: r6(ASPECT),
    speedsMs: {
      normal: { walk: PLAYER.walk, run: PLAYER.run, runOutdoor: PLAYER.runOutdoor, crouch: crouchWalk },
      turbo: {
        walk: r6(PLAYER.walk * TURBO.speed),
        run: r6(PLAYER.run * TURBO.speed),
        runOutdoor: r6(PLAYER.runOutdoor * TURBO.speed),
        crouch: r6(crouchWalk * TURBO.speed),
      },
    },
    speedsCm: {
      normal: {
        walk: r6(100 * PLAYER.walk),
        run: r6(100 * PLAYER.run),
        runOutdoor: r6(100 * PLAYER.runOutdoor),
        crouch: r6(100 * crouchWalk),
      },
      turbo: {
        walk: r6(100 * PLAYER.walk * TURBO.speed),
        run: r6(100 * PLAYER.run * TURBO.speed),
        runOutdoor: r6(100 * PLAYER.runOutdoor * TURBO.speed),
        crouch: r6(100 * crouchWalk * TURBO.speed),
      },
    },
    fovDeg: {
      normalVertical: PLAYER.fov,
      turboVertical: r6(PLAYER.fov + TURBO.fov),
      normalHorizontal: horizontalFov(PLAYER.fov),
      turboHorizontal: horizontalFov(PLAYER.fov + TURBO.fov),
    },
  },
  track: {
    channel: 'game',
    index: 0,
    basename,
    title: track.title,
    artist: track.artist,
    files: track.files,
  },
  sounds: {
    gulp: {
      sha256: crypto.createHash('sha256').update(gulpMatch[1]).digest('hex'),
      lines: gulpMatch[1].split('\n').length,
    },
  },
  fixtures: {
    threshold: runThresholdFixture(),
    windowExpiry: runWindowExpiryFixture(),
    extendAndCap: runExtendAndCapFixture(),
    ease: runEaseFixture(),
    endingAndRestart: runEndingAndRestartFixture(),
  },
};

const existing = fs.existsSync(OUT) ? fs.readFileSync(OUT, 'utf8').replace(/\r\n/g, '\n') : '';
const jsonText = JSON.stringify(settleSources(data, existing, 'tools/unreal-engine/export-turbo.mjs', ['index.html', 'src/cups.js']), null, 1) + '\n';
if (process.argv.includes('--check')) {
  if (!fs.existsSync(OUT)) {
    console.error(`export-turbo: missing ${OUT}`);
    process.exit(1);
  }
  if (existing !== jsonText) {
    console.error(`export-turbo: ${OUT} is stale (run: node tools/unreal-engine/export-turbo.mjs)`);
    process.exit(1);
  }
  console.log('LUNDEN_TURBO_CONTRACT_OK');
} else {
  fs.writeFileSync(OUT, jsonText, 'utf8');
  console.log(`Wrote ${OUT}`);
}
