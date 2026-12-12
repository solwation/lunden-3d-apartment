// The fridge's issue post-its for the Windows game (#2717, part of #2361 and #2327), from the web's own src/todo.js.
// The web reads data/todo.json (tools/todo.py writes it from the open issues when the site is published) through
// loadTodo (missing priority = low, text = the "Lapp:" line or cleanTitle(title), kind from the title, sorted
// high → medium → low, oldest first) and buildTodoNotes shows at most TODO_NOTES.cols × rows notes: with more issues the
// last place becomes "+ N till …". Each note keeps a seeded tilt and offset (rnd(n * 7919 + 17)).
// The launcher's TodoBridge (unreal/Launcher/TodoBridge.cs) does the same projection for the game; this contract runs the
// web's functions on fixed inputs and writes the expected notes to todo-contract.json, which the launcher tests compare
// with TodoBridge.Project note for note. `node tools/unreal-engine/todo-contract.mjs --check` fails when src/todo.js,
// TODO_NOTES or the fixtures give other notes than the committed file.
import fs from 'node:fs';
import { createHash } from 'node:crypto';
import { cleanTitle, byPriority } from '../../src/todo.js';
import { TODO_NOTES } from '../../src/config.js';

const read = (path) => fs.readFileSync(new URL(`../../${path}`, import.meta.url), 'utf8').replaceAll('\r\n', '\n');
const hash = (input) => createHash('sha256').update(input).digest('hex');
const todoSource = read('src/todo.js');
const PUBLISHED = 'https://solwation.github.io/lunden-3d-apartment/data/todo.json';
const ISSUES = 'https://github.com/solwation/lunden-3d-apartment/issues';

// The web's projection, line for line from src/todo.js (loadTodo's map and sort, buildTodoNotes' selection, colours and
// seeded placement). The guards below fail when those lines change, so the copy cannot drift silently.
for (const line of [
  "return list.map((t) => ({ ...t, prio: t.prio in PRIO ? t.prio : 'low', text: t.text || cleanTitle(t.title ?? ''), kind: t.kind ?? (/^bugg/i.test(t.title ?? '') ? 'bugg' : 'nytt') }))",
  '.sort(byPriority);',
  'const shown = items.length > max ? items.slice(0, max - 1) : items.slice(0, max);',
  "if (items.length > max) notes.push({ n: 0, text: `+ ${items.length - shown.length} till …`, color: COLORS[0], kind: null });",
  'const r = Math.floor(i / T.cols), k = i % T.cols, rand = rnd(item.n * 7919 + 17);',
  'const x = (T.margin + k * (T.size + T.gap) + T.size / 2) * T.ppm + (rand() - 0.5) * T.gap * T.ppm;',
  'const y = (T.margin + r * (T.size + T.gap) + T.size / 2) * T.ppm + (rand() - 0.5) * T.gap * T.ppm;',
  'g.rotate((rand() * 2 - 1) * TODO_NOTES.tilt * Math.PI / 180);',
  "const rnd = (seed) => () => { seed = (seed * 16807 + 11) % 2147483647; return (seed % 10000) / 10000; };",
  "const COLORS = ['#fff17a', '#ffa8cf', '#b9f0a2', '#a6dcff']; // yellow, pink, green, blue",
]) if (!todoSource.includes(line)) throw new Error(`src/todo.js changed: ${line}`);
const PRIO = { high: 0, medium: 1, low: 2 };
const COLORS = ['#fff17a', '#ffa8cf', '#b9f0a2', '#a6dcff'];
const rnd = (seed) => () => { seed = (seed * 16807 + 11) % 2147483647; return (seed % 10000) / 10000; };
const round = (v) => Math.round(v * 10000) / 10000;

export function project(list) {
  const T = TODO_NOTES;
  const items = list.map((t) => ({ ...t, prio: t.prio in PRIO ? t.prio : 'low', text: t.text || cleanTitle(t.title ?? ''), kind: t.kind ?? (/^bugg/i.test(t.title ?? '') ? 'bugg' : 'nytt') }))
    .sort(byPriority);
  const max = T.cols * T.rows;
  const shown = items.length > max ? items.slice(0, max - 1) : items.slice(0, max);
  const notes = shown.map((t, i) => ({ n: t.n, text: t.text, kind: t.kind, inProgress: !!t.inProgress, color: i % COLORS.length }));
  if (items.length > max) notes.push({ n: 0, text: `+ ${items.length - shown.length} till …`, kind: null, inProgress: false, color: 0 });
  return { total: items.length, notes: notes.map((note, i) => {
    const rand = rnd(note.n * 7919 + 17);
    // offsets in metres on the door (x right, y down, as the canvas), the tilt in degrees (clockwise, as canvas rotate)
    const dx = (rand() - 0.5) * T.gap, dy = (rand() - 0.5) * T.gap, tilt = (rand() * 2 - 1) * T.tilt;
    return { ...note, row: Math.floor(i / T.cols), col: i % T.cols, dx: round(dx), dy: round(dy), tilt: round(tilt),
      url: note.n ? `${ISSUES}/${note.n}` : ISSUES };
  }) };
}

// Fixed inputs: the committed sample, a published-shaped list longer than the door, and titles that need cleaning.
const sample = JSON.parse(read('data/todo.sample.json'));
const long = Array.from({ length: 15 }, (_, i) => ({ n: 3000 + (i * 37) % 15, text: i % 4 ? `Lapp nummer ${i}` : '',
  title: [`Bugg: Köket: kranen droppar (#${i}), ibland`, 'Rum: en mycket lång titel som inte får plats på en enda liten lapp på kylen alls',
    'Unreal efter release 1: väder – snö', '"Citat" i titeln - och mer'][i % 4], kind: i % 5 ? undefined : 'bugg',
  inProgress: i % 3 === 0, prio: ['high', 'medium', 'low', 'urgent', undefined][i % 5] }));
const cleaning = [
  { n: 12, title: 'Bugg – Sovrum 1: lampan blinkar (se #11), ibland' },
  { n: 13, title: 'Hallen: "spegeln" ska ha ram; och krok', prio: 'high' },
  { n: 14, title: 'åäö börjar med liten bokstav och fortsätter med en lång förklaring av allt', text: '' },
  { n: 15, title: 'Bugg: x', text: 'Egen lapptext', kind: 'nytt', inProgress: true, prio: 'medium' },
];
const FIXTURES = { sample, long, cleaning, empty: [] };

const contract = {
  formatVersion: 1, published: PUBLISHED, issues: ISSUES,
  sources: { 'src/todo.js': hash(todoSource), 'tools/todo.py': hash(read('tools/todo.py')) },
  notesConfig: TODO_NOTES, colors: COLORS,
  fixtures: Object.fromEntries(Object.entries(FIXTURES).map(([name, input]) => [name, { input, output: project(input) }])),
  cleanTitle: [...cleaning, ...long].map(({ title }) => [title, cleanTitle(title)]),
};
const output = new URL('./todo-contract.json', import.meta.url);
const bytes = JSON.stringify(contract, null, 1) + '\n';
if (process.argv[1] && import.meta.url.endsWith(process.argv[1].replaceAll('\\', '/').split('/').pop())) {
  if (process.argv.includes('--check')) {
    if (!fs.existsSync(output) || fs.readFileSync(output, 'utf8').replaceAll('\r\n', '\n') !== bytes) throw new Error('Todo contract is out of date: run node tools/unreal-engine/todo-contract.mjs');
  } else fs.writeFileSync(output, bytes);
  console.log(`todo-contract: ${Object.keys(FIXTURES).length} fixtures, ${Object.values(contract.fixtures).map((f) => f.output.notes.length).join('/')} notes, ${contract.cleanTitle.length} titles`);
}
