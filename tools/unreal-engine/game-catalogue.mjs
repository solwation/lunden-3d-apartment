// #3356: Klossar is the sole game on the computers. Check the game, media and menu against the web panel.
//   node tools/unreal-engine/game-catalogue.mjs [--check]
import fs from 'node:fs';
import { createHash } from 'node:crypto';
import { settleSources } from './contract-sources.mjs';
import { GAME_BOARDS, BLOCKS, COMPUTER_MEDIA } from '../../src/config.js';
const read = (path) => fs.readFileSync(new URL(`../../${path}`, import.meta.url), 'utf8').replaceAll('\r\n', '\n');
const hash = (text) => createHash('sha256').update(text).digest('hex');
const SOURCES = ['src/config.js', 'src/computerhub.js', 'src/arcadeview.js', 'src/gameboards.js',
  'src/blocks.js', 'tools/unreal-engine/game-catalogue.mjs'];
const sources = Object.fromEntries(SOURCES.map((p) => [p, hash(read(p))]));
const hub = read('src/computerhub.js'), view = read('src/arcadeview.js');
const body = (text, start, end) => { const i = text.indexOf(start); if (i < 0) throw new Error(`no ${start}`); return text.slice(i, text.indexOf(end, i) + end.length); };
const TRANSCRIBED = {
  drawBlocks: hash(body(view, 'export function drawBlocks(', '\n}\n')),
  drawMenu: hash(body(view, 'export function drawComputerMenu(', '\n}\n')),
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
  if (app === 'menu') return { ...base, kind: 'menu', rights: { own: true, note: OWN, source: ['src/arcadeview.js'] }, unreal: 'ported',
    why: 'the start page (#2353 / #2691)' };
  if (app === 'youtube') return { ...base, kind: 'media', rights: { own: false, note: 'films are third-party YouTube content shown in YouTube\'s own player; nothing is shipped' },
    unreal: 'not-a-game', why: 'the home TVs\' and BIO\'s film choice is its own work (#3016); no game catalogue entry' };
  if (app === 'blocks') return { ...base, kind: 'game', title: say('Klossar'), board: 'klossar', players: 'one',
    about: say('Vrid och flytta bitarna så att hela rader försvinner. Varje nivå går lite fortare.'),
    rights: { own: true, note: OWN, source: ['src/blocks.js', 'src/arcadeview.js'] }, unreal: 'ported', why: 'the Lime monitor (#2353)' };
  throw new Error(`a new computer app ${app}: decide its place in the catalogue`);
});

if (order.map(({app}) => app).join(',') !== 'menu,youtube,blocks') throw new Error('Review computer panel order');

const contract = {
  formatVersion: 2, sources, transcribed: TRANSCRIBED, stations: COMPUTER_MEDIA.stations.map((s) => s.id), apps,
  storage: { webKey: 'lunden.gameBest.<board>', local: GAME_BOARDS.local, row: ['name', 'score', 'avatar'], minScore: 1,
    note: 'GameBoards.submit: a finished round with a score above 0 joins the profile\'s best rounds, highest first, at most `local`' },
  blocks: { cols: BLOCKS.cols, rows: BLOCKS.rows },
  texts: { top: 'Topplista', none: 'Inga resultat än' },
};
for (const t of ['Topplista', 'Inga resultat än']) if (!view.includes(t)) throw new Error(`arcadeview.js no longer says ${t}`);

const out = new URL('./game-catalogue.json', import.meta.url);
const stored = fs.existsSync(out) ? fs.readFileSync(out, 'utf8').replaceAll('\r\n', '\n') : '';
const text = JSON.stringify(settleSources(contract, stored, 'tools/unreal-engine/game-catalogue.mjs'), null, 1) + '\n';
if (process.argv.includes('--check')) {
  if (stored !== text) { console.error('game-catalogue.json is stale: run node tools/unreal-engine/game-catalogue.mjs'); process.exit(1); }
  console.log('game-catalogue.json is current');
} else {
  fs.writeFileSync(out, text);
  console.log('wrote game-catalogue.json');
}
