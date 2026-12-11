// #2695: Meteoriter pictures as the web's own code writes and reads them (src/screenshare.js encodeMeteors / decodeMeteors),
// for SharedMeteors.cs: each case is a real MeteorsGame state, the game's `shared scr` fields for it (lime_meteors.py's
// ShareMeteors), the web's frame text and its decoded picture. One case has so many rocks that the frame falls back to the grid.
//   node tools/unreal-engine/tests/meteors-wire.mjs > cases.json
import { MeteorsGame } from '../../../src/meteors.js';
import { encodeMeteors, decodeMeteors } from '../../../src/screenshare.js';

let seed = 2695;
const lcg = () => { seed = (seed * 16807) % 2147483647; return seed / 2147483647; };
const offer = (g, screen = 'pc-lime') => {
  const s = g.ship;
  return ['shared', 'scr', screen, 'meteors', g.score, g.wave, g.lives, g.running ? 'r' : g.over ? 'o' : 'i', s.alive ? 1 : 0,
    g.ms < s.safeUntil ? 1 : 0, g.input.thrust ? 1 : 0, Math.floor(g.ms / 60) % 4, s.x, s.y, s.a,
    g.bullets.map((b) => `${b.x},${b.y}`).join(';'), g.rocks.map((r) => `${r.x},${r.y},${r.spin},${r.size}`).join(';')].map(String);
};
const cases = [];
const take = (g, why) => { const f = encodeMeteors(g); cases.push({ why, offer: offer(g), f, decoded: decodeMeteors(f) }); };
const g = new MeteorsGame(lcg);
take(g, 'idle start card');
g.start();
for (let t = 1; t <= 900; t++) {
  g.input = { left: t % 240 < 60, right: t % 240 >= 150 && t % 240 < 180, thrust: t % 120 < 30, fire: t % 20 < 2 };
  g.tick(1 / 60);
  if (t % 150 === 0) take(g, `playing t=${t}`);
}
// the grid form: more rocks than individual outlines fit in SCREEN_SHARE.maxFrame
for (let i = 0; i < 80; i++) g.rocks.push({ x: (i * 7.3) % 32, y: (i * 3.1) % 20, vx: 0, vy: 0, size: i % 3, r: 1, spin: i * .37 });
take(g, 'grid');
g.rocks.length = 4; g.lives = 0; g.ship.alive = false; g.running = false; g.over = true; // (as tick's last life ends it)
take(g, 'game over');
process.stdout.write(JSON.stringify(cases, null, 1) + '\n');
