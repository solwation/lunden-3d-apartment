// #2690: the clubhouse DJ booth's rules from the real web code, for the Unreal port (python/build_dj.py, dj_shared.py,
// tests/test_dj_shared.py, Launcher SharedDj.cs). The two decks' bounded state and its operations (src/djstate.js), the
// booth's controls on its black panel and what E and ←/→ do on each (src/playroomdj.js), the master gain law and the
// deck level (src/playroommusic.js setVolume, djLevel), the room level and the four corner speakers' panners
// (PlayroomMusic.roomLevel, routeMix: PLAYROOM.speakers), the shipped licensed tracks (PLAYROOM_TRACKS, music/CREDITS.md;
// the ones #2689's SYMFONISK channels already import are marked `sonos`), the panel's Swedish labels and fixtures: a
// played sequence of actions with the state applyDJ and snapshotDJ give. A changed rule fails --check.
//   node tools/unreal-engine/dj-contract.mjs [--check]
import fs from 'node:fs';
import { createHash } from 'node:crypto';
import { settleSources } from './contract-sources.mjs';
import { DANCE, MUSIC, PLAYROOM as R, PLAYROOM_TRACKS, SONOS as S } from '../../src/config.js';
import { freshDJ, cleanDJ, applyDJ, snapshotDJ, djLevel } from '../../src/djstate.js';

const read = (path) => fs.readFileSync(new URL(`../../${path}`, import.meta.url), 'utf8').replaceAll('\r\n', '\n');
const hash = (text) => createHash('sha256').update(text).digest('hex');
const SOURCES = ['src/config.js', 'src/djstate.js', 'src/playroomdj.js', 'src/playroommusic.js', 'music/CREDITS.md',
  'tools/unreal-engine/audio-params.json', 'tools/unreal-engine/dj-contract.mjs'];
const sources = Object.fromEntries(SOURCES.map((p) => [p, hash(read(p))]));

// The web code this file transcribes: a change to any of these bodies fails --check until the port is looked at again.
const dj = read('src/playroomdj.js'), music = read('src/playroommusic.js');
const body = (text, start, end = '\n  }\n') => { const i = text.indexOf(start); if (i < 0) throw new Error(`no ${start}`); return text.slice(i, text.indexOf(end, i) + end.length); };
const TRANSCRIBED = {
  djstate: hash(read('src/djstate.js')),
  setAt: hash(body(dj, '  setAt(c,s,p) {')),
  labels: hash(body(dj, '  update() {')), // #3027: the atlas's words and sizes, the handles and the master pointer (build_dj.py install, Draw)
  step: hash(body(dj, '  step(c,s,dir) {', '\n')),
  controls: hash(body(dj, '    for(let s=0;s<2;s++) {', "    // MASTER has")),
  djAction: hash(body(music, '  djAction(action) {')),
  changeDJTrack: hash(body(music, '  changeDJTrack(side, direction) {')),
  setVolume: hash(body(music, '  setVolume(n) {')),
  roomLevel: hash(body(music, '  static roomLevel(pos) {')),
  routeMix: hash(body(music, '  routeMix(A) {')),
  begin: hash(body(music, '  begin(A, { ix, pos, mx }) {')),
  // #3026: DANSA, the G key and the seconds on the floor (python/dj_dance.py)
  danceActive: hash(body(music, '  get danceActive() {')), danceTick: hash(body(music, '  tick(pos) {')),
  toggleDance: hash(body(music, '  toggleDance() {', '\n')), cycleDance: hash(body(music, '  cycleDance() {', '\n')),
  danceTime: hash(body(read('src/dancescore.js'), 'export class DanceTime {', '\n}\n')),
};

// the licensed tracks: every file exists and has its row in music/CREDITS.md
const credits = read('music/CREDITS.md');
const sonos = new Set(S.channels.flatMap((c) => c.tracks.map((t) => t.files[0])));
const tracks = PLAYROOM_TRACKS.map((t) => {
  const basename = /music\/([\w-]+)\.ogg$/.exec(t.files[0])?.[1];
  if (!basename) throw new Error(`${t.title} has no .ogg first`);
  for (const f of t.files) if (!fs.existsSync(new URL(`../../${f}`, import.meta.url))) throw new Error(`missing ${f}`);
  if (!credits.split('\n').some((l) => l.includes(`| \`${basename}\` |`) && l.includes(t.title))) throw new Error(`music/CREDITS.md has no row for ${basename}`);
  return { basename, title: t.title, artist: t.artist, file: t.files[0], sonos: sonos.has(t.files[0]) };
});

// the booth: web metres in the panel's frame (x east, z south from its centre) → Unreal cm offsets (X = x, Y = z)
const D = R.dj, C = D.controls, cm = (v) => +(v * 100).toFixed(3);
const origin = [cm(R.x + D.x), cm(R.z + D.z), cm(D.h + D.panel.top)];
const controls = [];
const add = (id, kind, s, x, z, w, d, extra = {}) => controls.push({ id, kind, s, at: [cm(x), cm(z)], size: [cm(w), cm(d)], ...extra });
for (let s = 0; s < 2; s++) {
  const x = C.deckX[s];
  add(`record${s}`, 'record', s, x, 0, .32, .31);
  add(`play${s}`, 'play', s, x, C.playZ, ...C.button);
  for (const dir of [-1, 1]) add(`track${s}${dir < 0 ? 'prev' : 'next'}`, 'track', s, x - dir * .13, C.browseZ, ...C.button, { dir });
  add(`gain${s}`, 'gain', s, C.faderX[s], C.faderZ, .075, C.faderSpan + .04);
}
add('cross', 'cross', 0, 0, C.crossZ, C.crossSpan + .04, .07);
add('master', 'master', 0, ...C.master, ...C.button);
add('stop', 'stop', 0, ...C.stop, ...C.button);
add('shuffle', 'shuffle', 0, ...C.shuffle, ...C.button);
add('dance', 'dance', 0, ...C.dance, ...C.button);

const texts = {
  play: 'PLAY', pause: 'PAUSE', stop: 'STOP', shuffleOn: 'SLUMP PÅ', shuffleOff: 'SLUMP AV', cross: 'A  ←  CROSSFADER  →  B',
  volume: ' VOLYM', master: 'MASTER', deckNames: ['A', 'B'],
  use: { record: 'byta låt · ←/→ väljer på denna skiva', play: 'spela/pausa denna skiva', track: 'välja föregående/nästa låt på denna skiva',
    gain: 'ställa kanalvolym · ←/→ finjusterar', cross: 'blanda vänster och höger skiva · ←/→ finjusterar',
    master: 'ställa mastervolym · ←/→ sänker/höjer', stop: 'stänga av musiken', shuffle: 'slå på/av slumpad låtordning', dance: 'dansa floss / sluta dansa' },
  dance: 'DANSA', danceNext: ['Dansa floss', 'Gangnam Style', 'Sluta dansa'], // (the G button of src/main.js updateDanceButton, by the dance now)
};
for (const t of texts.danceNext) if (!read('src/main.js').includes(`'${t}'`)) throw new Error(`main.js no longer says ${t}`);
for (const t of [texts.cross, texts.stop, texts.dance, texts.shuffleOn, texts.shuffleOff, ...Object.values(texts.use)]) if (!dj.includes(t)) throw new Error(`playroomdj.js no longer says ${t}`);

// fixtures: a played sequence (ms) through cleanDJ + applyDJ, with the snapshot a joining player gets afterwards
const steps = [
  [0, { c: 'play', s: 0 }], [4000, { c: 'track', s: 1, v: 5 }], [4500, { c: 'play', s: 1 }], [6000, { c: 'cross', v: 0.7 }],
  [7000, { c: 'gain', s: 0, v: 0.4 }], [9000, { c: 'play', s: 0 }], [9500, { c: 'volume', v: 7 }], [10000, { c: 'shuffle' }],
  [12000, { c: 'play', s: 0 }], [15000, { c: 'stop' }],
];
const d = freshDJ(S.start), sequence = [];
for (const [t, m] of steps) {
  const a = cleanDJ(m, tracks.length, S.steps); if (!a) throw new Error(`refused ${JSON.stringify(m)}`);
  applyDJ(d, a, t);
  sequence.push({ t, action: a, after: snapshotDJ(structuredClone(d), t + 1000), at: t + 1000, levels: [djLevel(d, 0), djLevel(d, 1)] });
}
const setAt = [-0.1, 0, 0.03, 0.06, 0.1].map((dx) => ({ cross: { dx: cm(dx), v: Math.round(Math.max(0, Math.min(1, .5 - dx / C.crossSpan)) * 10) / 10 },
  gain: { dz: cm(dx), v: Math.round(Math.max(0, Math.min(1, .5 + dx / C.faderSpan)) * 10) / 10 } }));

const contract = {
  formatVersion: 1, sources, transcribed: TRANSCRIBED, tracks, steps: S.steps, start: S.start, gain: S.gain,
  masterGain: JSON.parse(read('tools/unreal-engine/audio-params.json')).masterGain, step: C.step,
  crossSpan: cm(C.crossSpan), faderSpan: cm(C.faderSpan), faderZ: cm(C.faderZ), faderX: C.faderX.map(cm), deckX: C.deckX.map(cm),
  displayZ: cm(C.displayZ), playZ: cm(C.playZ), crossZ: cm(C.crossZ), crossLabelZ: cm(C.crossLabelZ), master: C.master.map(cm),
  pixel: cm(D.w / 1536), // #3027: one pixel of the label atlas (PlayroomDJ.update's 1536 across the panel)
  knob: { at: [0, cm(C.master[1] + .035)], low: 1.1, high: 3.9, diameter: 5.3, pointerZ: 3.4, pointer: [.7, 3.1, 1.4], from: 135, turn: 270 }, // (the master knob, its marker's yaw at volume 0 and its turn)
  bezel: cm(C.bezel), stop: C.stop.map(cm), shuffle: C.shuffle.map(cm), buttonHeight: cm(C.buttonHeight), pressDepth: cm(C.pressDepth), activeColor: C.activeColor,
  origin, controls, texts, titleLength: 29,
  speakers: { ref: R.speakers.ref, rolloff: R.speakers.rolloff, share: 0.5, bounds: R.speakers.bounds, rooms: R.speakers.rooms,
    front: R.clubhouse.front, room: [R.x, R.z] },
  dance: { stepAway: cm(DANCE.stepAway), size: [cm(R.w), cm(R.d)], color: 0x863aab },
  crossfadeMs: MUSIC.crossfade * 1000, // (Launcher SharedDj.Crossfade)
  room: { every: 0.4, refuseMs: 320 }, fixtures: { sequence, setAt },
};
const out = new URL('./dj-contract.json', import.meta.url);
const stored = fs.existsSync(out) ? fs.readFileSync(out, 'utf8').replaceAll('\r\n', '\n') : '';
const text = JSON.stringify(settleSources(contract, stored, 'tools/unreal-engine/dj-contract.mjs'), null, 1) + '\n';
if (process.argv.includes('--check')) {
  if (stored !== text) { console.error('dj-contract.json is stale: run node tools/unreal-engine/dj-contract.mjs'); process.exit(1); }
  console.log('dj-contract.json is current');
} else { fs.writeFileSync(out, text); console.log(`wrote dj-contract.json: ${tracks.length} tracks (${tracks.filter((t) => t.sonos).length} from Sonos), ${controls.length} controls`); }
