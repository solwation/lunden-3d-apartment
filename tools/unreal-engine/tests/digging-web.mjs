// What tests/digging_test.py measures python/build_digging.py against: the web's own DIGGING numbers and its stab curve (src/digging.js
// stab, read from the source so that a changed curve is noticed). One line of JSON.
import { readFileSync } from 'node:fs';
import { COURTYARD, DIGGING as D, HEDGEHOGS } from '../../../src/config.js';

const source = readFileSync(new URL('../../../src/digging.js', import.meta.url), 'utf8');
const body = source.slice(source.indexOf('  stab(c, k, job) {'), source.indexOf('  rest(c) {'));
const stab = new Function('D', 'sfx', `return ({ ${body} }).stab`)(D, { dig() {} });
const held = { pos: { x: 0.186, y: -0.154, z: -0.519 }, rot: { x: 0.55, y: 3, z: 0 } }, steps = [];
for (let i = 0; i <= 60; i++) {
  const to = {}, put = (name) => ({ set: (...v) => { to[name] = v; } }), k = i / 60;
  stab({ heldView: { held: true, heldPose: held, model: { position: put('pos'), rotation: put('rot') } } }, k, { at: {} });
  steps.push([k, ...to.pos, to.rot[0]]);
}
const cm = (v) => 100 * v, rect = (s) => [s.x0, s.z0, s.x1, s.z1].map(cm), say = Object.fromEntries(['sand', 'bed', 'floor', 'road', 'hard', 'gravel', 'frozen', 'near', 'none', 'many', 'found'].map((k) => [k, k]));
console.log(JSON.stringify({ held, steps, rows: {
  epoch: HEDGEHOGS.epoch, seconds: D.seconds, stabs: D.stabs, liftCm: cm(D.lift), dipDeg: D.dip * 180 / Math.PI, aheadCm: 10, inward: 0.35, spaceCm: cm(D.space), besideCm: cm(D.beside),
  maxHoles: D.maxHoles, regrow: D.regrow, fade: D.fade, chance: D.chance, wet: D.wet, rainMemory: D.rainMemory, stay: D.stay, spread: D.spread, burrow: D.burrow, wormTurn: 1.2 * 180 / Math.PI,
  sandboxes: COURTYARD.sandboxes.map(rect), beds: COURTYARD.beds.map(rect), say, toys: [{ spade: true }, { spade: false }], worm: { ids: Array.from({ length: D.maxWorms }, (_, n) => `earthworm_${n}`) },
} }));
