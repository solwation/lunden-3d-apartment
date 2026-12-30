// #3229: the car radio (src/sonos.js CarRadio, src/car.js, src/carmodel.js drawScreen) for Unreal (build_car_radio.py).
// Writes car-radio.json: the levels, the low-pass per way of hearing it, the screen's place and its picture's numbers.
// The channels and recordings are sonos-contract.json's (the same six as the speakers at home).
//   node tools/unreal-engine/car-radio.mjs [--check]
import fs from 'node:fs';
import path from 'node:path';
import { createHash } from 'node:crypto';
import { fileURLToPath } from 'node:url';
import { CAR, RAIN_SURFACE } from '../../src/config.js';
import { SCREEN_BUTTONS } from '../../src/carmodel.js';

const root = fileURLToPath(new URL('../..', import.meta.url)), FILE = path.join(root, 'tools/unreal-engine/car-radio.json');
const code = (name) => fs.readFileSync(path.join(root, name), 'utf8').replaceAll('\r\n', '\n');
// the web's lines this follows: a change here means build_car_radio.py must be looked at again
const RULES = {
  'src/sonos.js': ['get gain() { return this.playing ? CAR.music.gain * this.duck : 0; }', 'const k = inside ? M.inside : doorOpen ? M.open : M.shut;',
    'if (!this.playing) { this.play(); return; } // ⏮ ⏭ on a silent screen: that song', "return { name: this.name, track: this.trackName, playing: this.playing, progress: e / L, time: `${mmss(e)} / ${mmss(L)}` };",
    "lp.type = 'lowpass'", "pan.distanceModel = 'inverse'; pan.refDistance = M.ref; pan.rolloffFactor = M.rolloff;"],
  'src/car.js': ['const half = new THREE.Mesh(new THREE.PlaneGeometry(0.31, 0.19)', 'half.position.set(0.155, 0, 0.004);',
    "this.button = y < SCREEN_BUTTONS ? null : x < 262 + 244 / 3 ? 'prev' : x > 262 + 488 / 3 ? 'next' : null;",
    "toggle() { if (this.button) radio.next(this.button === 'next' ? 1 : -1); else radio.toggle(); car.drawScreen(); } };",
    'if (this.doors.some((d) => d.target > 0) || this.occupied || this.radio.playing) this.awake = 20;', 'this.doors.some((d) => d.angle > 0.15)',
    'this.screenMat.emissiveIntensity += ((this.awake > 0 ? 0.9 : 0) - this.screenMat.emissiveIntensity) * Math.min(1, dt * 3);',
    "leave() {\n    this.radio.stop();", '...(seated?.car === this ? [this.musicTarget] : [])];', "if (s.music && this.state !== 'leaving')"],
  'src/carmodel.js': ["g.fillStyle = '#121a24'; g.fillRect(262, 6, 244, 148);", "g.fillText(music.name, 322, 28);", "g.fillText(music.time, 496, 28);",
    "g.fillText(sub, 322, 47);", "g.fillRect(272, 60, 224 * music.progress, 4);", "g.fillText(t, 262 + 244 * (i + 0.5) / 3, 96)", '`Spelas nu: ${music.track}`',
    'scr.position.set(0.64, 1.02, -0.13); scr.rotation.set(0, -Math.PI / 2, 0); scr.rotateX(-0.25);'],
  'src/rainsurface.js': ['export const metalNearness = (dist) => 1 - smooth(0, S.near, dist);'],
  'src/main.js': ['metal: car.occupied ? 1 : cb ? metalNearness(Math.hypot(', "car.radio.onPlay = (ch) => bump('carMusic', 1, ch);", 'car.radio.setDuck(turbo.active ? 0.3 : 1);',
    'sonos.setDuck(turbo.active ? 0.3 : car.radio.playing && car.occupied ? CAR.music.duckHouse :'],
};
for (const [file, lines] of Object.entries(RULES)) { const text = code(file); for (const line of lines) if (!text.includes(line)) throw new Error(`${file} no longer has: ${line}`); }

const M = CAR.music;
const data = { what: "#3229: the car radio (tools/unreal-engine/car-radio.mjs); build_car_radio.py reads it. Lengths in cm, the car's Unreal frame (+X forward, +Y right).",
  gain: M.gain, ref: M.ref, rolloff: M.rolloff, duckHouse: M.duckHouse, duckTurbo: 0.3, inside: M.inside, open: M.open, shut: M.shut,
  redraw: M.redraw, doorOpenDeg: 0.15 * 180 / Math.PI, awakeSeconds: 20, screenEmissive: 0.9, screenEase: 3, counter: 'carMusic',
  // the rain on its sheet metal while it stands (src/car.js box(), src/rainsurface.js metalNearness)
  rain: { half: [CAR.l * 50, CAR.w * 50], near: RAIN_SURFACE.near * 100 },
  // the sheet's centre and lean; its right half (31 x 19 cm, 256 x 160 px of the canvas) is the centre screen
  sheet: { at: [64, -13, 102], leanDeg: 0.25 * 180 / Math.PI }, half: { right: 15.5, size: [31, 19], px: [256, 160], buttonsFrom: SCREEN_BUTTONS, buttons: [6, 244] } };
const out = JSON.stringify(data, null, 1) + '\n';
if (process.argv.includes('--check')) {
  if (!fs.existsSync(FILE) || fs.readFileSync(FILE, 'utf8').replaceAll('\r\n', '\n') !== out) { console.error('car-radio.json is stale: run node tools/unreal-engine/car-radio.mjs'); process.exit(1); }
} else fs.writeFileSync(FILE, out);
console.log(`car-radio: ${createHash('sha256').update(out).digest('hex').slice(0, 12)}`);
