// The web's daily everyday tasks for the Windows game (#2645, part of #2343).
// Writes tasks-contract.json from src/tasks.js TASK_DEFINITIONS (ids, titles, goals, hints, hidden), src/config.js
// SCORE.tasks (first / repeat reward), SCORE.taskDayBonus and TASK_POOL.active, and the panel's texts in index.html.
// `signals` lists the goals the Windows game can register today, each with the web event it stands for; every other
// goal waits for its flow to be ported (`waiting`). build_tasks.py reads the JSON;
// `node tools/unreal-engine/tasks-contract.mjs --check` fails when the web changed.
import fs from 'node:fs';
import { createHash } from 'node:crypto';
import { SCORE, TASK_POOL, CHORE_SYNC, TASK_NOTE } from '../../src/config.js';

const read = path => fs.readFileSync(new URL(`../../${path}`, import.meta.url), 'utf8').replaceAll('\r\n', '\n');
const hash = input => createHash('sha256').update(input).digest('hex');
const tasksJs = read('src/tasks.js');
const sources = { 'src/tasks.js': hash(tasksJs), 'tools/unreal-engine/tasks-contract.mjs': hash(read('tools/unreal-engine/tasks-contract.mjs')) };

// src/tasks.js imports three and the browser's storage, so its plain definition literal is read rather than imported.
const start = tasksJs.indexOf('export const TASK_DEFINITIONS = [');
const end = tasksJs.indexOf('\n];\n', start);
if (start < 0 || end < 0) throw new Error('src/tasks.js has no TASK_DEFINITIONS literal');
const definitions = new Function(`return ${tasksJs.slice(tasksJs.indexOf('[', start), end + 2)}`)();

const tasks = definitions.map(d => {
  const reward = SCORE.tasks[d.id];
  if (!reward) throw new Error(`SCORE.tasks has no reward for ${d.id}`);
  return { id: d.id, title: d.title, hidden: !!d.hidden, discovery: d.discovery ?? null, hint: d.hint, first: reward.first, again: reward.again,
    goals: d.goals.map(g => ({ id: g.id, label: g.label })) };
});

// The goals the Windows game registers, with the web line that completes the same goal. bedRumpled is emitted by
// src/bedcare.js when a rest begins on a lie spot of a bed (every lie spot the export has is one); Unreal's
// BPC_LundenRest gives the same moment (Spot becomes a lie spot).
const SIGNALS = [{ task: 'makeBed', goal: 'rest', event: 'bedRumpled', line: "if (kind === 'bedRumpled') this.completeGoal('makeBed', 'rest');",
  unreal: 'BPC_LundenRest: a rest begins on a lie spot' },
// #2651: src/dishes.js emits 'washed' when something is washed up by hand at the kitchen tap; BPC_LundenDishes.Finish
// registers both goals that event completes.
{ task: 'washDish', goal: 'wash', event: 'washed', line: "if (kind === 'washed' && (item || data.what)) this.completeGoal('washDish', 'wash');",
  unreal: 'BPC_LundenDishes: a scrub at the running kitchen tap makes a used or dirty thing clean' },
{ task: 'resetKitchen', goal: 'dishes', event: 'washed', line: "if ((kind === 'washed' && (item || data.what)) || (kind === 'dishwasher' && data.washed?.length)) {",
  unreal: 'BPC_LundenDishes: a scrub at the running kitchen tap (the dishwasher is not ported yet)' },
// #2652: src/bedcare.js makeBed's commit emits bedMade; BPC_LundenBedCare.Finish (build_bedcare.py) calls CompleteGoal
{ task: 'makeBed', goal: 'bed', event: 'bedMade', line: "if (kind === 'bedMade') this.completeGoal('makeBed', 'bed');",
  unreal: 'BPC_LundenBedCare.Finish: E on a rumpled bed makes it' },
// #2899: src/hallcare.js emits hallTidied when the jacket or the shoes go into a tidy store (HALL_CARE.tidy); BPC_LundenHand's
// HallWatch (hall_hand.py) calls CompleteGoal with the thing's type as the goal
...['hallJacket', 'hallShoes'].map((goal) => ({ task: 'tidyHall', goal, event: 'hallTidied',
  line: "if (kind === 'hallTidied' && this.isShown('tidyHall')) this.completeGoal('tidyHall', data.item?.type);",
  unreal: `BPC_LundenHand.HallWatch: E puts the ${goal === 'hallJacket' ? 'jacket on the hook or the wardrobe rod' : 'shoes on the shoe rack'}` })),
// #2900: src/vacuum.js emits 'vacuumed' when the running vacuum takes floor spots; BP_LundenMess.VacuumTick (build_mess.py)
{ task: 'snackClean', goal: 'crumbs', event: 'vacuumed', line: "if (kind === 'vacuumed' && data.amount > 0) this.completeGoal('snackClean', 'crumbs');",
  unreal: 'BP_LundenMess.VacuumTick: the running vacuum in the hand sucks up floor spots' },
// #2901: src/cloth.js wipe emits 'wipe' with the point; a point on a kitchen worktop (life.worktopAt) completes the goal.
// BP_LundenMess.ClothClick (build_mess.py) tests the same worktop boxes (interaction.mess.cloth.worktops)
{ task: 'resetKitchen', goal: 'wipe', event: 'wipe', line: "if (kind === 'wipe' && data.point && this.life.worktopAt([data.point.x, data.point.y, data.point.z])) {",
  unreal: 'BP_LundenMess.ClothClick: a click with the clean dishcloth wipes a kitchen worktop' },
// #2916: src/cooking.js spread / addTopping emit 'prepared' and eat emits 'bite' / 'ate' for a breadSlice with parts.
{ task: 'makeSandwich', goal: 'prep', event: 'prepared', line: "if (sandwich && ['prepared', 'bite', 'ate'].includes(kind)) {",
  unreal: 'BP_LundenSandwich: butter spread or a topping laid on the slice of bread' },
{ task: 'makeSandwich', goal: 'eat', event: 'ate', line: "if (kind === 'ate') this.completeGoal('makeSandwich', 'eat');",
  unreal: 'BP_LundenSandwich.Bite: the last bite of a slice with something on it' },
// #2898: src/waste.js dropBag emits 'rubbishOut' with amount > 0; BP_LundenWaste.RubbishGoal / Watch (build_waste.py)
// call CompleteGoal on rubbish drop-off and on washed/dishwasher/wipe when no bin or bag holds rubbish.
{ task: 'resetKitchen', goal: 'rubbish', event: 'rubbishOut', line: "if (kind === 'rubbishOut' && data.amount > 0) this.completeGoal('resetKitchen', 'rubbish');",
  unreal: 'BP_LundenWaste: dropping a rubbish bag with contents, or washing/wiping with no rubbish left' }];
for (const s of SIGNALS) if (!tasksJs.includes(s.line)) throw new Error(`src/tasks.js no longer completes ${s.task}.${s.goal} with: ${s.line}`);
if (!read('src/bedcare.js').includes("if(spot.kind!=='lie')return;")) throw new Error('src/bedcare.js no longer rumples a bed only on a lie spot');
if (!read('src/bedcare.js').includes("life.emit('bedMade',{id:u.id})")) throw new Error('src/bedcare.js makeBed no longer emits bedMade');
if (!tasksJs.includes("if (['washed', 'dishwasher', 'wipe'].includes(kind) && !this.hasRubbish()) this.completeGoal('resetKitchen', 'rubbish');")) throw new Error('src/tasks.js no longer completes resetKitchen.rubbish when no rubbish remains');
const signals = SIGNALS.map(({ line, ...s }) => s);
// #2646: the day's chores shared with the other players (#1976), as build_tasks.py follows them (Register, Hello, ReadRow):
// a goal of somebody else counts for our task, we are paid only with one goal of our own, the welcome re-sends our own goals
// and the room's rows of another day are skipped. The launcher's SharedRoom speaks src/choresync.js to the room.
const SHARED = [['src/tasks.js', "if (by === null || by === true) task.own.add(goalId); else task.helpers.add(String(by));"],
  ['src/tasks.js', "} else { task.points = 0; this.onDoneByOthers?.(task); }"],
  ['src/main.js', "for (const t of tasks.tasks) if (t.active) for (const g of t.own) ghosts.chores({ t: 'ch', k: 'g', u: choreKey, d: tasks.day, i: t.id, g });"],
  ['src/main.js', "if (!r || r.d !== tasks.day) continue;"]];
for (const [file, line] of SHARED) if (!read(file).includes(line)) throw new Error(`${file} no longer shares the chores with: ${line}`);
const shared = { every: CHORE_SYNC.every, name: CHORE_SYNC.name };
// #2919: the badges main.js shows for the room's word (tasks.onDoneByOthers, ghosts.onChores) and stats.js badge's time
const mainJs = read('src/main.js');
const BADGES = ['tasks.onDoneByOthers = (t) => badge(`"${t.title}" blev klart av de andra – inga poäng den här gången`, false);',
  "&& !r.mine) badge(`${r.name || 'En annan spelare'} hjälpte till med ett uppdrag`, false);"];
for (const line of BADGES) if (!mainJs.includes(line)) throw new Error(`src/main.js changed the shared chore badges: ${line}`);
if (!read('src/stats.js').includes('b.timer = setTimeout(() => b.remove(), 2600);')) throw new Error('src/stats.js changed the badge time');
Object.assign(shared, { helped: ' hjälpte till med ett uppdrag', anyone: 'En annan spelare', doneBefore: '"',
  doneAfter: '" blev klart av de andra – inga poäng den här gången', badgeSeconds: 2.6, badgeLines: 4 });
const ported = new Set(signals.map(s => `${s.task}.${s.goal}`));
const waiting = tasks.flatMap(t => t.goals.filter(g => !ported.has(`${t.id}.${g.id}`)).map(g => `${t.id}.${g.id}`));

// The panel (index.html #task-note) and its heading / bonus lines (src/tasks.js renderUI)
const html = read('index.html');
const panel = { title: 'Vardagsuppdrag', intro: 'Välj själv vad du vill göra. Du kan göra delarna i valfri ordning.' };
if (!html.includes(`<h2>📋 ${panel.title}</h2>`) || !html.includes(`<p class="task-intro">${panel.intro}</p>`)) throw new Error('index.html #task-note changed');
for (const text of ['`Dagens uppdrag · ${this.day}`', '` · ${this.selected.length} tillgängliga`', '`Alla uppdrag avklarade · +${this.bonusPoints}`', '`💡 Tips: ${task.hint}`', '✓ Utfört'])
  if (!tasksJs.includes(text)) throw new Error(`src/tasks.js renderUI no longer has ${text}`);

// #2888: the note on the cup cabinet door's inside (TasksManager.build3DCard, TASK_NOTE: size in m, roll tilt in rad,
// inset in m off the inner face, height / across as fractions of the door), its first lines, reading it (read(): the hidden
// tasks without a `discovery` event join the list) and the tips toggle (lunden.taskHints, on unless 'false').
const NOTE_LINES = ["g.fillText('📋 DAGENS UPPDRAG', 24, 55);", "const added = this.tasks.filter((t) => !t.shown && !t.discovery);",
  "return v !== null ? v === 'true' : true;", "this.hintsBtn.textContent = this.hints ? 'På' : 'Av';", "if (this.hints && !task.isDone && task.hint) {",
  "name: 'uppdragslappen',", "blockedText: 'Öppna skåpet',", "verb: 'läsa',"];
for (const line of NOTE_LINES) if (!tasksJs.includes(line)) throw new Error(`src/tasks.js changed the task note: ${line}`);
if (!html.includes('<span>Tips:</span>')) throw new Error('index.html #task-note no longer labels the tips button Tips:');
const note = { ...TASK_NOTE, title: 'DAGENS UPPDRAG', name: 'uppdragslappen', verb: 'läsa', blocked: 'Öppna skåpet', hintsDefault: true,
  hintsLabel: 'Tips:', hintsOn: 'På', hintsOff: 'Av' };

// #3157: the chicken task starts over (failChickenCycle) when the placed bird burns or a bird that is not raw is laid on the
// grill or tried at the pan, with this line; the next update clears its goals and lays out a new raw chicken (renewForTask).
const retry = 'Kycklingen blev inte gyllene. Du får en ny rå kyckling att försöka med.';
const RETRY_LINES = [`this.life.say('${retry}');`, "if (data.state !== 'raw') this.failChickenCycle();",
  "if (data.state && data.state !== 'raw') this.failChickenCycle();",
  "if (kind === 'chickenBurnt' && item.id === chickenTask.placedBird) this.failChickenCycle();",
  "if (!task?.active || task.isDone || task.failed) return;", "this.life.emit('chickenTaskReady', { task: t.id });"];
for (const line of RETRY_LINES) if (!tasksJs.includes(line)) throw new Error(`src/tasks.js changed the chicken task's restart: ${line}`);
const chicken = { retry };

const contract = { formatVersion: 1, sources, active: TASK_POOL.active, dayBonus: SCORE.taskDayBonus, panel, note, tasks, signals, waiting, shared, chicken };
const output = new URL('./tasks-contract.json', import.meta.url);
const bytes = JSON.stringify(contract, null, 2) + '\n';
if (process.argv.includes('--check')) {
  if (fs.readFileSync(output, 'utf8').replaceAll('\r\n', '\n') !== bytes) throw new Error('Tasks contract is out of date: run node tools/unreal-engine/tasks-contract.mjs');
} else fs.writeFileSync(output, bytes);
console.log(`tasks-contract: ${tasks.length} tasks, ${signals.length} ported goal(s), ${waiting.length} waiting`);
