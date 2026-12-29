// #2694: the computers' game catalogue for the Unreal port (python/lime_catalogue.py, lime_meteors.py,
// tests/test_lime_catalogue.py). From the real web code:
//   * the apps a computer offers, in the panel's order (src/computerhub.js: the app buttons, ARCADE's titles, texts and top
//     lists, Ormstriden's card), with what each is and where it may go: our own code, or explicit external rights;
//   * the NES cartridges (src/nestitles.js: every title's licence, notice, source, credit and ROM digest) and the emulator
//     (src/vendor/jsnes, Apache-2.0); candidates reviewed and left out are in #2238's selection record;
//   * the per-profile storage of finished rounds (src/gameboards.js: GAME_BOARDS.local best rounds per top list);
//   * Meteoriter's rules (src/meteors.js MeteorsGame, METEORS) with a fixture: a seeded game under scripted input.
// Each entry says what Unreal does with it (`unreal`): 'ported', 'later' with the reason, or 'not-a-game'.
// The web bodies it transcribes are hashed: a change fails --check until the port is looked at again.
//   node tools/unreal-engine/game-catalogue.mjs [--check]
import fs from 'node:fs';
import { createHash } from 'node:crypto';
import { settleSources } from './contract-sources.mjs';
import { METEORS, GAME_BOARDS, BLOCKS, COMPUTER_MEDIA } from '../../src/config.js';
import { NES_TITLES } from '../../src/nestitles.js';
import { MeteorsGame } from '../../src/meteors.js';

const read = (path) => fs.readFileSync(new URL(`../../${path}`, import.meta.url), 'utf8').replaceAll('\r\n', '\n');
const hash = (text) => createHash('sha256').update(text).digest('hex');
const exists = (path) => fs.existsSync(new URL(`../../${path}`, import.meta.url));
const SOURCES = ['src/config.js', 'src/computerhub.js', 'src/nestitles.js', 'src/meteors.js', 'src/arcadeview.js', 'src/gameboards.js',
  'src/blocks.js', 'data/nes/homebrew/README.md', 'tools/unreal-engine/game-catalogue.mjs'];
const sources = Object.fromEntries(SOURCES.map((p) => [p, hash(read(p))]));
const hub = read('src/computerhub.js'), view = read('src/arcadeview.js');
const body = (text, start, end) => { const i = text.indexOf(start); if (i < 0) throw new Error(`no ${start}`); return text.slice(i, text.indexOf(end, i) + end.length); };
const TRANSCRIBED = {
  meteors: hash(read('src/meteors.js')),
  drawMeteors: hash(body(view, 'export function drawMeteors(', '\n}\n')),
  overlay: hash(body(view, 'function overlay(', '\n}\n')),
  submit: hash(body(read('src/gameboards.js'), '  async submit(game,result) {', '\n  }\n')),
  apps: hash(body(hub, "for(const [app,label]of [['menu'", ']]) {')),
};

// the panel's app buttons, in order (ComputerHub: `for(const [app,label]of [...]`)
const order = [...body(hub, "for(const [app,label]of [['menu'", ']]) {').matchAll(/\['(\w+)','([^']+)'\]/g)].map((m) => ({ app: m[1], label: m[2] }));
const say = (text) => { if (!hub.includes(text)) throw new Error(`computerhub.js no longer says ${text}`); return text; };
const OWN = 'Lunden\'s own code (this repository, published with the project)';
const apps = order.map(({ app, label }) => {
  const base = { app, label };
  if (app === 'menu') return { ...base, kind: 'menu', rights: { own: true, note: OWN, source: ['src/snakeview.js'] }, unreal: 'ported',
    why: 'the start page (#2353 / #2691)' };
  if (app === 'youtube') return { ...base, kind: 'media', rights: { own: false, note: 'films are third-party YouTube content shown in YouTube\'s own player; nothing is shipped' },
    unreal: 'not-a-game', why: 'the home TVs\' and BIO\'s film choice is its own work (#3016); no game catalogue entry' };
  if (app === 'snake') return { ...base, kind: 'game', title: 'Ormstriden', board: 'ormstriden', players: 'many',
    about: say('Ät ljuspunkter och väx. Få de andra att krocka med din kropp och ät det som blir kvar. Vid huvudkrock vinner den större ormen. Undvik väggarna!'),
    rights: { own: true, note: OWN, source: ['src/snakeview.js', 'cloudflare/snake.js'] }, unreal: 'later',
    why: 'a shared arena the room runs (cloudflare/snake.js); the game needs its own room transport first' };
  if (app === 'blocks') return { ...base, kind: 'game', title: say('Klossar'), board: 'klossar', players: 'one',
    about: say('Vrid och flytta bitarna så att hela rader försvinner. Varje nivå går lite fortare.'),
    rights: { own: true, note: OWN, source: ['src/blocks.js', 'src/arcadeview.js'] }, unreal: 'ported', why: 'the Lime monitor (#2353)' };
  if (app === 'meteors') return { ...base, kind: 'game', title: say('Meteoriter'), board: 'meteoriter', players: 'one',
    about: say('Skjut sönder meteoriterna innan de träffar skeppet. Stora stenar spricker i mindre.'),
    help: say('← → svänger, ↑ gasar och mellanslag skjuter. Esc / E lämnar datorn.'),
    rights: { own: true, note: OWN, source: ['src/meteors.js', 'src/arcadeview.js'] }, unreal: 'ported', why: 'this issue (#2694)' };
  if (app === 'nes') return { ...base, kind: 'cartridges', title: 'NES', players: 'one',
    rights: { own: false, note: 'an unmodified emulator and cartridges with explicit licences (below); no Nintendo code, BIOS or commercial ROM',
      emulator: { name: 'jsnes 1.2.1', license: 'Apache-2.0', notice: 'src/vendor/jsnes/LICENSE', credit: 'Ben Firshman with others' } },
    unreal: 'later', why: 'jsnes is JavaScript; Unreal needs a native NES emulator with its own licence review before any cartridge runs' };
  throw new Error(`a new computer app ${app}: decide its place in the catalogue`);
});

// the cartridges: each ROM present with its digest and its licence text / source next to it
const cartridges = NES_TITLES.map((t) => {
  for (const p of [t.rom, t.notice]) if (!exists(p)) throw new Error(`${t.id}: missing ${p}`);
  if (!/^https:\/\//.test(t.source) && !exists(t.source)) throw new Error(`${t.id}: missing source ${t.source}`);
  const digest = createHash('sha256').update(fs.readFileSync(new URL(`../../${t.rom}`, import.meta.url))).digest('hex');
  if (digest !== t.sha256) throw new Error(`${t.id}: ${t.rom} digest differs from nestitles.js`);
  return { id: t.id, title: t.title, own: t.id === 'lightcatch', license: t.license, notice: t.notice, source: t.source,
    credit: t.credit, rom: t.rom, sha256: t.sha256, bytes: t.bytes, about: t.about, unreal: 'later', why: 'waits for the NES emulator (app nes)' };
});
const excluded = { record: 'https://github.com/solwation/lunden-3d-apartment/issues/2238#issuecomment-7048631878',
  note: 'the reviewed NES candidates without clear redistribution rights (commercial ROMs, unclear or non-free licences) are left out; ' +
    'the selection record lists them. Nothing without a verified licence enters src/nestitles.js or this catalogue.' };

// Meteoriter: a seeded game (a small LCG) under scripted input, sampled every 30 ticks (the port must match it)
// (Park-Miller: every product stays below 2^53, so JavaScript's doubles and Blueprint's int64 agree exactly)
const lcg = (seed) => () => { seed = (seed * 16807) % 2147483647; return seed / 2147483647; };
const game = new MeteorsGame(lcg(2694));
game.start();
const script = (t) => ({ left: t % 240 < 60, right: t % 240 >= 150 && t % 240 < 180, thrust: t % 120 < 30, fire: t % 20 < 2 });
const samples = [];
for (let t = 1; t <= 7200; t++) {
  Object.assign(game.input, script(t));
  game.tick(METEORS.step);
  if (!game.running) { samples.push({ t, over: true, score: game.score, lives: game.lives, wave: game.wave }); break; }
  if (t % 30 === 0) samples.push({ t, ship: { x: +game.ship.x.toFixed(6), y: +game.ship.y.toFixed(6), a: +game.ship.a.toFixed(6), alive: game.ship.alive },
    rocks: game.rocks.length, bullets: game.bullets.length, score: game.score, lives: game.lives, wave: game.wave, running: game.running });
}

const contract = {
  formatVersion: 1, sources, transcribed: TRANSCRIBED, stations: COMPUTER_MEDIA.stations.map((s) => s.id), apps, cartridges, excluded,
  storage: { webKey: 'lunden.gameBest.<board>', local: GAME_BOARDS.local, row: ['name', 'score', 'avatar'], minScore: 1,
    note: 'GameBoards.submit: a finished round with a score above 0 joins the profile\'s best rounds, highest first, at most `local`' },
  meteors: { ...METEORS, random: 'lcg(2694): seed = seed * 16807 % (2^31 - 1); seed / (2^31 - 1)',
    script: 'left t%240<60, right 150<=t%240<180, thrust t%120<30, fire t%20<2', samples },
  blocks: { cols: BLOCKS.cols, rows: BLOCKS.rows },
  texts: { menu: 'Välj spel', over: 'Slut! ', points: ' poäng', again: 'Mellanslag: spela igen', start: 'Starta med mellanslag',
    meteorsHint: 'Pilar: sväng och gasa', wave: 'Våg ', top: 'Topplista', none: 'Inga resultat än' },
};
for (const t of ['Mellanslag: spela igen', 'Starta med mellanslag', 'Pilar: sväng och gasa', 'Inga resultat än']) if (!view.includes(t)) throw new Error(`arcadeview.js no longer says ${t}`);

const out = new URL('./game-catalogue.json', import.meta.url);
const stored = fs.existsSync(out) ? fs.readFileSync(out, 'utf8').replaceAll('\r\n', '\n') : '';
const text = JSON.stringify(settleSources(contract, stored, 'tools/unreal-engine/game-catalogue.mjs'), null, 1) + '\n';
if (process.argv.includes('--check')) {
  if (stored !== text) { console.error('game-catalogue.json is stale: run node tools/unreal-engine/game-catalogue.mjs'); process.exit(1); }
  console.log('game-catalogue.json is current');
} else {
  fs.writeFileSync(out, text);
  console.log(`wrote game-catalogue.json: ${apps.length} apps (${apps.filter((a) => a.unreal === 'ported').map((a) => a.app).join(', ')} ported), ` +
    `${cartridges.length} cartridges, ${samples.length} Meteoriter samples`);
}
