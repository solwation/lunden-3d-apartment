// The web's hidden fishing quest for the Windows game (#2699, part of #2355; its record lives in the statistics as #2343's).
// Writes fishquest-contract.json from src/fishquest.js FISH_QUEST (id, title, steps, the optional one), src/config.js
// SCORE.first.fishQuest (the one-time reward), the hooks in src/main.js that reach each step, the completion badge and the
// task list's secret-quest card (src/tasks.js renderUI), and fixtures of the web's own FishQuest.step on step orders (which
// step counts, when it completes, when it pays). build_tasks.py and river_fishing_quest.py read the JSON;
// `node tools/unreal-engine/fishquest-contract.mjs --check` fails when any of those sources changed.
import fs from 'node:fs';
import { createHash } from 'node:crypto';
import { FISH_QUEST, FishQuest, questState } from '../../src/fishquest.js';
import { SCORE } from '../../src/config.js';

const read = (path) => fs.readFileSync(new URL(`../../${path}`, import.meta.url), 'utf8').replaceAll('\r\n', '\n');
const hash = (input) => createHash('sha256').update(input).digest('hex');
const sources = Object.fromEntries(['src/fishquest.js', 'tools/unreal-engine/fishquest-contract.mjs'].map((p) => [p, hash(read(p))]));

// The web lines that reach the steps (main.js) and show the quest (main.js badge, tasks.js card). The Windows game calls the
// same steps from the same moments (`unreal`): build_river_fishing.py's station and its kept catches.
const HOOKS = [
  { step: 'rod', file: 'src/main.js', line: "onRod: () => fishQuest.step('rod'),", unreal: 'UseFishing: the rod taken with E (Phase HOME -> ROD)' },
  { step: 'catch', file: 'src/main.js', line: "fishQuest.step('rod'); fishQuest.step('catch'); },", unreal: 'LandCatch: a struck bite lands the fish (rod, then catch)' },
  { step: 'cook', file: 'src/main.js', line: "onTakenCooked: () => fishQuest.step('cook'),", unreal: 'TickKeep: a catch taken out of the pan cooked and not burnt' },
  { step: 'cook', file: 'src/fishing.js', line: 'takenOff(fish, from) { if (fish.cooked && !fish.burnt) this.onTakenCooked(fish, from.kind); }', unreal: 'cooked: KeptCook >= CookDone; burnt: KeptCook >= CookBurn' },
  { step: 'eat', file: 'src/main.js', line: "if (state === 'cooked' && fishQuest.has('cook')) fishQuest.step('eat'); },", unreal: 'EatCatch: the last bite of a cooked, not burnt catch' },
];
for (const h of HOOKS) if (!read(h.file).includes(h.line)) throw new Error(`${h.file} no longer reaches ${h.step} with: ${h.line}`);
const hooks = HOOKS.map(({ line, ...h }) => h);

// What the player sees: nothing until it is completed (no introduction, no progress); then the badge once and the card on top
// of the task list. The emoji (🎣, ☑ / ☐, ✓) are not in the Windows UI font; the texts are otherwise the web's.
const main = read('src/main.js'), tasksJs = read('src/tasks.js');
const points = SCORE.first.fishQuest;
if (!main.includes("badge(`🎣 Hemligt uppdrag klart: Fiskelycka! +${SCORE.first.fishQuest}`, false)")) throw new Error('src/main.js changed the quest badge');
if (!tasksJs.includes('`<span>🎣 Hemligt uppdrag: ${q.title}${q.points ? ` · +${q.points}` : ""}</span><span class="task-badge">✓ Utfört</span>`')) throw new Error('src/tasks.js changed the quest card');
if (!tasksJs.includes("${g.label}${g.optional ? ' (frivilligt)' : ''}")) throw new Error('src/tasks.js changed the quest steps');
const texts = {
  badge: `Hemligt uppdrag klart: ${FISH_QUEST.title}! +${points}`,
  card: `Hemligt uppdrag: ${FISH_QUEST.title} · +${points}`,
  done: 'Utfört',
  optional: ' (frivilligt)',
};

// Fixtures: the web's own FishQuest on step orders. `steps` = what each step() returned, `s` the record's steps, `done` whether
// `t` is set, `paid` how often pay() ran (a second run on the same record: `again`).
const ORDERS = [['cook'], ['catch'], ['rod', 'cook'], ['rod', 'catch', 'eat'], ['rod', 'catch', 'cook'], ['rod', 'rod', 'catch', 'cook', 'cook', 'eat'],
  ['catch', 'rod', 'catch', 'cook', 'eat'], ['rod', 'catch', 'cook', 'eat', 'nonsense']];
const run = (order, stats = {}) => {
  let paid = 0;
  const q = new FishQuest({ stats, pay: () => paid++, now: () => 1 });
  const steps = order.map((id) => q.step(id));
  return { steps, s: [...questState(stats).s], done: q.done, paid, stats };
};
const fixtures = ORDERS.map((order) => { const { stats, ...r } = run(order); return { order, ...r }; });
const first = run(['rod', 'catch', 'cook']);
const again = run(['rod', 'catch', 'cook', 'eat'], first.stats);
fixtures.push({ order: ['rod', 'catch', 'cook', '(restart)', 'rod', 'catch', 'cook', 'eat'], steps: again.steps, s: again.s, done: again.done, paid: first.paid + again.paid });

const contract = { formatVersion: 1, sources, id: FISH_QUEST.id, title: FISH_QUEST.title, points,
  steps: FISH_QUEST.steps.map((s) => ({ id: s.id, label: s.label, optional: !!s.optional })), texts, hooks, fixtures };
const output = new URL('./fishquest-contract.json', import.meta.url);
const bytes = JSON.stringify(contract, null, 2) + '\n';
if (process.argv.includes('--check')) {
  if (!fs.existsSync(output) || fs.readFileSync(output, 'utf8').replaceAll('\r\n', '\n') !== bytes) throw new Error('Fishing quest contract is out of date: run node tools/unreal-engine/fishquest-contract.mjs');
} else fs.writeFileSync(output, bytes);
console.log(`fishquest-contract: ${contract.steps.length} steps, ${hooks.length} hooks, ${fixtures.length} fixtures, +${points}`);
