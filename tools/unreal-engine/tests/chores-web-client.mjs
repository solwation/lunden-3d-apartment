// #2646: a web player's shared daily chores (#1976) for the Windows two-client tests, with the web's own code: src/choresync.js
// (helper key, goal check), TasksManager.completeGoal as src/tasks.js has it and main.js's ghosts.onChores handler, both read
// from their source text (tasks.js and main.js import three and the DOM, so they are not imported whole; the run fails when
// either text is not found). Drives one /players connection of a private local Worker (cloudflare/dev.mjs), never production.
//   node tools/unreal-engine/tests/chores-web-client.mjs ws://127.0.0.1:<port>/players <name> <helper key | new> <day> <task,...>
// stdin lines: `goal <task> <goal>` (our hands complete a goal: tasks.completeGoal(task, goal)), `again <task> <goal>` (the same
// goal message once more, as a repeated event would send it), `state`, `reconnect` (the socket
// closes and opens again, the page's state kept), `quit`.
// stdout: one JSON line per event: {ev:'welcome', i, key}, {ev:'sent', m}, {ev:'heard', m}, {ev:'paid', task, points},
//   {ev:'others', task} (done wholly by the others), {ev:'badge', text}, {ev:'state', day, tasks}, {ev:'closed'}.
import fs from 'node:fs';
import readline from 'node:readline';
import { SCORE } from '../../../src/config.js';
import { helperKey, newHelperKey, cleanGoal } from '../../../src/choresync.js';

const say = (m) => process.stdout.write(JSON.stringify(m) + '\n');
const [url, name = 'Webb', keyArg = 'new', day, list = 'makeBed'] = process.argv.slice(2);
const read = (path) => fs.readFileSync(new URL(`../../../${path}`, import.meta.url), 'utf8').replaceAll('\r\n', '\n');
function slice(text, from, to, what) {
  const start = text.indexOf(from), end = text.indexOf(to, start + from.length);
  if (start < 0 || end < 0) throw new Error(`${what} not found: the web changed; update chores-web-client.mjs`);
  return text.slice(start, end);
}
const tasksJs = read('src/tasks.js'), mainJs = read('src/main.js');
const definitions = new Function(`return ${slice(tasksJs, 'export const TASK_DEFINITIONS = [', '\n];\n', 'TASK_DEFINITIONS').slice(32)}\n]`)();
// TasksManager.completeGoal, verbatim
const completeBody = slice(tasksJs, '  completeGoal(taskId, goalId, by = null) {', '\n  triggerTaskComplete(task) {', 'TasksManager.completeGoal');
// main.js: the room's chore messages, verbatim
const onChoresBody = slice(mainJs, 'ghosts.onChores = (m) => {', '\n};\n', 'main.js ghosts.onChores') + '\n};';

const counts = {}; // stats.taskCounts (a fresh synthetic profile)
const taskReward = (id) => { const r = SCORE.tasks[id]; return r ? (counts[id] ? r.again : r.first) : 0; };
const key = keyArg === 'new' ? newHelperKey() : helperKey(keyArg);
if (!key) throw new Error('bad helper key');
const picked = list.split(',');
const tasks = {
  day, life: {},
  tasks: definitions.map((d) => ({ ...d, active: picked.includes(d.id), isDone: false, points: null, completions: 0,
    completedGoals: new Set(), own: new Set(), helpers: new Set() })),
  ensureDay() {}, persist() {}, renderUI() {},
  triggerTaskComplete(task) { counts[task.id] = (counts[task.id] ?? 0) + 1; say({ ev: 'paid', task: task.id, points: task.points }); },
  onDoneByOthers(task) { say({ ev: 'others', task: task.id }); },
};
tasks.completeGoal = new Function('taskReward', `return function ${completeBody.trim()}`)(taskReward);
let ws = null, open = false;
const ghosts = {
  chores(msg) { if (!open) return false; ws.send(JSON.stringify(msg)); say({ ev: 'sent', m: msg }); return true; },
};
const badge = (text) => say({ ev: 'badge', text });
const choreKey = key;
tasks.onGoal = (i, g, d) => { ghosts.chores({ t: 'ch', k: 'g', u: choreKey, d, i, g }); }; // main.js
new Function('ghosts', 'tasks', 'badge', 'cleanGoal', 'choreKey', onChoresBody)(ghosts, tasks, badge, cleanGoal, choreKey);

const state = () => say({ ev: 'state', day, tasks: Object.fromEntries(tasks.tasks.filter((t) => t.active).map((t) => [t.id, {
  goals: [...t.completedGoals].sort(), own: [...t.own].sort(), helpers: [...t.helpers].sort(), done: t.isDone, points: t.points,
  count: counts[t.id] ?? 0 }])) });
let leaving = false;
function connect() { // (ghosts.js: a reconnect keeps the page, so the tasks' state stays as it is)
  ws = new WebSocket(`${url}?n=${encodeURIComponent(name)}`);
  ws.addEventListener('open', () => { open = true; ws.send(JSON.stringify({ p: [-4.5, 1.2, 7.25], r: 0 })); });
  ws.addEventListener('message', (e) => {
    if (typeof e.data !== 'string' || !e.data.startsWith('{')) return;
    const m = JSON.parse(e.data);
    if (m.t === 'w') { say({ ev: 'welcome', i: m.i, key }); ghosts.onChores({ welcome: true }); } // (ghosts.js: on every welcome)
    if (m.t === 'ch') { say({ ev: 'heard', m }); ghosts.onChores(m); state(); }
  });
  ws.addEventListener('close', () => { open = false; say({ ev: 'closed' }); if (leaving) process.exit(0); else connect(); });
}
connect();
readline.createInterface({ input: process.stdin }).on('line', (line) => {
  const [cmd, task, goal] = line.trim().split(' ');
  if (cmd === 'goal') { tasks.completeGoal(task, goal); state(); }
  if (cmd === 'again') ghosts.chores({ t: 'ch', k: 'g', u: choreKey, d: day, i: task, g: goal });
  if (cmd === 'state') state();
  if (cmd === 'reconnect') ws.close();
  if (cmd === 'quit') { leaving = true; ws.close(); }
});
