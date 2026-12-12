// #2711: the launcher's bounded crash report from a real Windows build to a local receiver, never the production Worker.
// Runs on Windows with node.exe from the repository root. Starts cloudflare/dev.mjs (memory storage, its own admin token)
// behind tools/unreal-engine/tests/crash-receipt-proxy.mjs, then runs a launcher built from this checkout against the
// installed test-channel game (`--channel test --manifest <its own signed manifest> --worker <proxy>`, so every Worker
// route is local) and ends the real game in each way:
//   normal     the game window is closed (WM_CLOSE): exit 0, nothing is sent
//   startup    the game is forcibly ended right after it starts (synthetic failed start): one startup-exit report
//   game       the game is forcibly ended after 20 s of play: one game-exit report
//   offline    --offline, ended at start: nothing is sent, the report waits on the computer
//   unreachable the receiver is down, ended at start: the send fails, the report waits (two reports now)
//   retry      receiver up again, a normal start and close: both waiting reports go out at start with their first sig
//   optout     --no-crash-reports, ended at start: nothing kept, nothing sent
//   node tools/unreal-engine/tests/crash-launcher-e2e.mjs LAUNCHER.exe MANIFEST.json OUT_DIR
// Writes OUT_DIR/receipt.jsonl (the proxy's record of each POST /crash), OUT_DIR/e2e.json (steps, pending files, the
// Worker's stored reports read with the local token and its public view).
import { spawn, execFileSync } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';

const [launcher, manifest, out] = process.argv.slice(2);
fs.mkdirSync(out, { recursive: true });
const receipt = path.join(out, 'receipt.jsonl');
fs.rmSync(receipt, { force: true });
const WORKER = 18711, PROXY = 18712, TOKEN = 'crash-e2e-token';
const userData = path.join(process.env.LOCALAPPDATA, 'Lunden-Test');
const pendingFile = path.join(userData, 'crash-reports.json');
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const result = { launcher, manifest, steps: [] };

function start(cmd, args, env = {}) {
  const p = spawn(cmd, args, { stdio: ['ignore', 'pipe', 'pipe'], env: { ...process.env, ...env } });
  p.stdout.on('data', () => {}); p.stderr.on('data', () => {});
  return p;
}
const ready = async (port) => { for (let i = 0; i < 50; i++) { try { await fetch(`http://127.0.0.1:${port}/crash/public`); return; } catch { await sleep(200); } } throw new Error('no ' + port); };
const games = () => {
  const text = execFileSync('powershell.exe', ['-NoProfile', '-Command',
    "Get-CimInstance Win32_Process -Filter \"Name='UnrealGame-Win64-Shipping.exe'\" | Where-Object { $_.ExecutablePath -like '*Lunden-Test*' } | ForEach-Object { $_.ProcessId }"], { encoding: 'utf8' });
  return text.split(/\s+/).filter(Boolean).map(Number);
};
const windowShown = (pid) => execFileSync('powershell.exe', ['-NoProfile', '-Command', `(Get-Process -Id ${pid} -ErrorAction SilentlyContinue).MainWindowHandle -ne 0`], { encoding: 'utf8' }).trim() === 'True';
const pending = () => { try { return JSON.parse(fs.readFileSync(pendingFile, 'utf8')); } catch { return []; } };
const posts = () => (fs.existsSync(receipt) ? fs.readFileSync(receipt, 'utf8').trim().split('\n').filter(Boolean).map((l) => JSON.parse(l)) : []);

async function run(name, { args = [], end, wait = 0 }) {
  const before = posts().length;
  const t0 = Date.now();
  const l = spawn(launcher, ['--channel', 'test', '--manifest', manifest, '--worker', `http://127.0.0.1:${PROXY}/`, ...args], { stdio: 'ignore' });
  const exited = new Promise((r) => l.on('exit', (code) => r(code)));
  let pid = null;
  for (let i = 0; i < 600 && !pid; i++) { pid = games()[0] ?? null; if (!pid) await sleep(100); }
  if (!pid) throw new Error(name + ': the game did not start');
  const startedAfterMs = Date.now() - t0;
  if (end === 'close') {
    for (let i = 0; i < 240 && !windowShown(pid); i++) await sleep(500);
    await sleep(wait);
    execFileSync('taskkill.exe', ['/PID', String(pid)]); // WM_CLOSE: the game's own clean exit
  } else {
    await sleep(wait);
    execFileSync('taskkill.exe', ['/F', '/PID', String(pid)]); // a forced end: exit code 1
  }
  const code = await Promise.race([exited, sleep(120000).then(() => 'timeout')]);
  const step = { name, args, end, waitMs: wait, gamePid: pid, startedAfterMs, launcherExit: code, posts: posts().slice(before), pending: pending() };
  result.steps.push(step);
  console.log(name, JSON.stringify({ launcherExit: code, posts: step.posts.map((p) => [p.status, p.body]), pending: step.pending.length }));
  return step;
}

if (games().length) throw new Error('A Lunden-Test game is already running');
fs.rmSync(pendingFile, { force: true });
const worker = start('node.exe', ['cloudflare/dev.mjs', String(WORKER), TOKEN], { LUNDEN_DEV_LOOPBACK: '1' });
let proxy = start('node.exe', ['tools/unreal-engine/tests/crash-receipt-proxy.mjs', String(PROXY), String(WORKER), receipt]);
try {
  await ready(WORKER); await ready(PROXY);
  await run('normal', { end: 'close', wait: 3000 });
  await run('startup', { end: 'kill', wait: 1500 });
  await run('game', { end: 'kill', wait: 20000 });
  await run('offline', { args: ['--offline'], end: 'kill', wait: 1500 });
  proxy.kill(); await sleep(500);
  await run('unreachable', { end: 'kill', wait: 1500 });
  proxy = start('node.exe', ['tools/unreal-engine/tests/crash-receipt-proxy.mjs', String(PROXY), String(WORKER), receipt]);
  await ready(PROXY);
  await run('retry', { end: 'close', wait: 3000 });
  await run('optout', { args: ['--no-crash-reports'], end: 'kill', wait: 1500 });
  const auth = { headers: { Authorization: `Bearer ${TOKEN}` } };
  const list = await (await fetch(`http://127.0.0.1:${WORKER}/crash`, auth)).json();
  result.stored = await Promise.all(list.map(async (row) => (await fetch(`http://127.0.0.1:${WORKER}/crash/${row.id}`, auth)).json()));
  result.publicView = await (await fetch(`http://127.0.0.1:${WORKER}/crash/public`)).json();
} finally {
  proxy.kill(); worker.kill();
  for (const pid of games()) try { execFileSync('taskkill.exe', ['/F', '/PID', String(pid)]); } catch {}
  fs.writeFileSync(path.join(out, 'e2e.json'), JSON.stringify(result, null, 1) + '\n');
}
