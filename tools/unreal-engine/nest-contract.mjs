// #2354: the smart speakers' words and timing from the real web code, for the Unreal port (python/build_nest.py,
// tests/test_nest.py): src/nest.js (the lines, the wordless sounds, the time phrase, the hub and mini geometry),
// src/config.js NEST and the three FURNITURE items. A changed rule fails --check.
//   node tools/unreal-engine/nest-contract.mjs [--check]
import fs from 'node:fs';
import { createHash } from 'node:crypto';
import { FURNITURE, LEVELS, NEST as N } from '../../src/config.js';

const read = (path) => fs.readFileSync(new URL(`../../${path}`, import.meta.url), 'utf8').replaceAll('\r\n', '\n');
const hash = (text) => createHash('sha256').update(text).digest('hex');
const nest = read('src/nest.js');
const body = (text, start, end = '\n}\n') => { const i = text.indexOf(start); if (i < 0) throw new Error(`no ${start}`); return text.slice(i, text.indexOf(end, i) + end.length); };
// nest.js imports three.js, so its constants and the pure time phrase are evaluated from the source text
const constant = (name) => new Function(`return ${body(nest, `const ${name} = [`, '];\n').slice(`const ${name} = `.length, -2)}`)();
const HOURS = constant('HOURS'), WEEKDAYS = constant('WEEKDAYS'), MONTHS = constant('MONTHS');
const LINES = constant('LINES'), SOUNDS = constant('SOUNDS');
const timePhrase = new Function('HOURS', `${body(nest, 'export function timePhrase(hour) {').replace('export ', '')}return timePhrase;`)(HOURS);

const TRANSCRIBED = {
  answers: hash(body(nest, '  answers(sp) {', '\n  }\n')),
  weatherLine: hash(body(nest, '  weatherLine() {', '\n  }\n')),
  weatherNow: hash(body(nest, '  weatherNow() {', '\n  }\n')),
  choose: hash(body(nest, '  choose(sp, key = null) {', '\n  }\n')),
  reply: hash(body(nest, '  reply(sp, a) {', '\n  }\n')),
  update: hash(body(nest, '  update(dt) {', '\n  }\n')),
  draw: hash(body(nest, '  draw(s, dt) {', '\n  }\n')),
  nesthub: hash(body(nest, 'export function nesthub(item) {')),
  nestmini: hash(body(nest, 'export function nestmini(item) {')),
  speaker: hash(body(nest, 'class Speaker {')),
  sfx: hash(body(read('src/audio.js'), "  nest(pos, kind = 'wake') {", '\n  },\n')),
};
// Every Swedish sentence below is composed in the Blueprint; its fixed pieces must still be the web's.
const texts = {
  time: ['Klockan är ', '.'], date: ['I dag är det ', ' den ', '.'], christmas: ' Det är julafton!', countdown: ' dagar kvar till julafton.',
  brewing: 'Kaffet håller på att bryggas. Snart klart!', coffee: 'Kaffet är klart! Det står en kanna på bryggaren i köket.',
  where: ['Hej från ', '! Här händer det grejer.'],
  storm: 'Det är åska över Lund just nu. Räkna sekunderna mellan blixten och mullret!',
  snow: 'Det snöar i Lund! Perfekt väder för en snögubbe.', hail: 'Det haglar ute just nu. Kanske bäst att stanna inne en stund.',
  rain: 'Det regnar i Lund just nu. Ta med paraply om du ska ut.', night: 'Uppehåll i Lund i natt. Kanske syns stjärnorna.',
  cloudy: 'Uppehåll men molnigt i Lund just nu.', dry: 'Uppehållsväder i Lund. Fint läge för en promenad längs Höje å!',
  names: { hub: 'den smarta skärmen', mini: 'den smarta högtalaren' }, verb: 'Prata med ',
};
for (const s of [texts.brewing, texts.coffee, texts.storm, texts.snow, texts.hail, texts.rain, texts.night, texts.cloudy, texts.dry,
  texts.christmas, texts.countdown, texts.where[1], texts.names.hub, texts.names.mini]) {
  if (!nest.includes(s)) throw new Error(`src/nest.js no longer says ${JSON.stringify(s)}`);
}

// web metres: x east, y up, z south. A speaker's local +z faces the user; the furniture group is turned rot + 180 degrees
// about y (src/furniture.js: yaw = rot + PI, as in the export's quaternion).
const rot = (deg, [x, y, z]) => { const r = deg * Math.PI / 180, c = Math.cos(r), s = Math.sin(r); return [x * c + z * s, y, z * c - x * s]; };
const round = (v) => v.map((x) => +x.toFixed(5));
const items = FURNITURE.filter((f) => f.type === 'nesthub' || f.type === 'nestmini');
const speakers = items.map((f) => {
  const hub = f.type === 'nesthub', H = N.hub, M = N.mini;
  const origin = [f.x, LEVELS[f.level].floor + f.y, f.z], yaw = ((f.rot ?? 0) + 180) % 360;
  const world = (local) => round(rot(yaw, local).map((v, i) => v + origin[i]));
  const lean = H.lean * Math.PI / 180, a = H.h / 2 + 0.003, b = 0.0008 + 0.0005; // the screen, 0.5 mm proud of the exported one
  const face = hub ? [0, H.lift + a * Math.cos(lean) + b * Math.sin(lean), H.base.d / 2 - 0.006 - a * Math.sin(lean) + b * Math.cos(lean)]
    : [0, 0, M.mount + M.h * 0.985 + 0.0016];
  const normal = round(rot(yaw, hub ? [0, Math.sin(lean), Math.cos(lean)] : [0, 0, 1]));
  // the box the view ray meets: along the speaker's own x, up and z
  const box = hub ? { centre: world([0, (H.lift + H.h) / 2, 0]), half: [H.w / 2, (H.lift + H.h) / 2, H.base.d / 2 + 0.01] }
    : { centre: world([0, 0, (M.mount + M.h) / 2]), half: [M.r + 0.006, M.r + 0.006, (M.mount + M.h) / 2] };
  return { webId: `f-${f.type}-${f.level}-${f.x}-${f.z}-0-0`, kind: hub ? 'hub' : 'mini', room: f.room ?? '', yaw,
    face: world(face), normal, box };
});
if (speakers.length !== 3) throw new Error(`expected three smart speakers, found ${speakers.length}`);

const times = [0, 0.04, 6.3, 7.25, 9.99, 11.5, 12, 13.75, 17.9, 18.4, 21.58, 23.99].map((hour) => ({ hour, words: timePhrase(hour) }));
const contract = {
  formatVersion: 1, transcribed: TRANSCRIBED, texts,
  lines: LINES.map(([key, text]) => ({ key, text })), sounds: SOUNDS.map(([key, text, sound]) => ({ key, text, sound })),
  hours: HOURS, weekdays: WEEKDAYS, months: MONTHS, times,
  chime: N.chime, talk: N.talk, duck: N.duck, near: N.near, photoEvery: N.photoEvery, photoFor: N.photoFor, night: N.night,
  photo: N.photo, hub: { screen: N.hub.screen, px: N.hub.px }, mini: { r: N.mini.r }, speakers,
};
const file = new URL('./nest-contract.json', import.meta.url);
const stored = fs.existsSync(file) ? fs.readFileSync(file, 'utf8').replaceAll('\r\n', '\n') : '';
const text = JSON.stringify(contract, null, 1) + '\n';
if (process.argv.includes('--check')) {
  if (stored !== text) throw new Error('nest-contract.json is stale: run node tools/unreal-engine/nest-contract.mjs');
  console.log(`nest-contract: current, ${contract.lines.length} lines, ${speakers.length} speakers`);
} else {
  fs.writeFileSync(file, text);
  console.log(`nest-contract: ${contract.lines.length} lines, ${speakers.length} speakers`);
}
