// #2350: the live acceptance of the shared games: one boule end and one 8-ball rack between a real browser on the real
// game page and the Windows game in PIE (test_games_live.py), in one private local room (cloudflare/dev.mjs, never
// production), with both reconnecting after each game. Run from WSL with the Windows build synced:
//   PLAYWRIGHT_MODULE=... node tools/unreal-engine/tests/games-live.cjs <dir on a Windows drive> <out dir> [run-editor]
// `run-editor` is a command taking `<log> <PowerShell command>` (an editor slot wrapper); without it powershell.exe runs
// directly. The launcher's bridge is unreal/Launcher.Tests/GamesLiveBridge.cs under Windows dotnet.
const { spawn, execFileSync } = require('node:child_process');
const fs = require('node:fs');
const http = require('node:http');
const path = require('node:path');
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');

const [dir, out, runEditor] = process.argv.slice(2);
const root = path.resolve(__dirname, '../../..');
const PORT = 8797;
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const log = [], note = (s, d) => { const line = d === undefined ? s : `${s} ${JSON.stringify(d)}`; log.push(line); console.log(line); };
const check = (ok, what, data) => { note(`${ok ? 'PASS' : 'FAIL'} ${what}`, data); if (!ok) throw new Error(what); };
const win = (p) => execFileSync('wslpath', ['-w', p]).toString().trim();
const until = async (f, what, seconds = 120) => {
  for (const end = Date.now() + seconds * 1000; Date.now() < end; await sleep(300)) { const v = await f(); if (v) return v; }
  throw new Error('timed out: ' + what);
};
const read = (f) => { try { return fs.readFileSync(f, 'utf8'); } catch { return null; } };
const children = [];

const TYPES = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.mjs': 'text/javascript', '.json': 'application/json',
  '.css': 'text/css', '.png': 'image/png', '.jpg': 'image/jpeg', '.svg': 'image/svg+xml', '.wasm': 'application/wasm' };
const server = http.createServer((req, res) => {
  const p = decodeURIComponent(new URL(req.url, 'http://x').pathname), file = path.join(root, p.endsWith('/') ? p + 'index.html' : p);
  fs.readFile(file, (err, body) => {
    if (err || !file.startsWith(root)) { res.writeHead(404); res.end(); return; }
    res.writeHead(200, { 'Content-Type': TYPES[path.extname(file)] ?? 'application/octet-stream', 'Cache-Control': 'no-store' });
    res.end(body);
  });
});

(async () => {
  fs.mkdirSync(dir, { recursive: true }); fs.mkdirSync(out, { recursive: true });
  for (const f of ['bridge.txt', 'stop']) fs.rmSync(path.join(dir, f), { force: true });
  server.listen(8793, '127.0.0.1');
  const worker = spawn('node', ['cloudflare/dev.mjs', String(PORT)], { cwd: root, env: { ...process.env, LUNDEN_DEV_LOOPBACK: '1' }, stdio: ['ignore', 'pipe', 'inherit'] });
  children.push(worker);
  await new Promise((r) => worker.stdout.once('data', r));
  const launcher = spawn(process.env.WINDOWS_DOTNET || '/mnt/c/Program Files/dotnet/dotnet.exe', ['test', 'unreal\\Launcher.Tests', '--filter', 'FullyQualifiedName~GamesLiveBridge'],
    { cwd: root, stdio: ['ignore', fs.openSync(path.join(out, 'launcher.log'), 'w'), 'inherit'], env: { ...process.env,
      LUNDEN_TEST_GAMES_LIVE_DIR: win(dir), LUNDEN_TEST_GAMES_LIVE_ENDPOINT: `ws://127.0.0.1:${PORT}/players`,
      WSLENV: `${process.env.WSLENV ?? ''}:LUNDEN_TEST_GAMES_LIVE_DIR:LUNDEN_TEST_GAMES_LIVE_ENDPOINT` } });
  children.push(launcher);
  const bridgeWin = (await until(() => read(path.join(dir, 'bridge.txt')), 'the launcher bridge', 600)).trim();
  const bridge = execFileSync('wslpath', ['-u', bridgeWin]).toString().trim();
  note('room and bridge', { port: PORT, bridge: bridgeWin });
  fs.copyFileSync(path.join(root, 'tools/unreal-engine/tests/test_games_live.py'), path.join(root, 'unreal/Lunden/Content/Python/test_games_live.py'));
  const ps = `& tools\\unreal-engine\\run-tests.ps1 -WithRhi -FixedFps 20 -Filter Editor.Python.Lunden.test_games_live -ExtraArgs '-LundenPlayersBridge=${bridgeWin.replace(/%/g, '%25').replace(/ /g, '%20')}'`;
  const editorLog = path.join(out, 'editor.log');
  const editor = runEditor ? spawn(runEditor, [editorLog, ps], { cwd: root, stdio: 'ignore' })
    : spawn('powershell.exe', ['-NoProfile', '-ExecutionPolicy', 'Bypass', '-Command', ps], { cwd: root, stdio: ['ignore', fs.openSync(editorLog, 'w'), 'inherit'] });
  children.push(editor);
  let editorDone = false; editor.on('exit', () => { editorDone = true; });

  let n = 0;
  const state = () => { try { return JSON.parse(fs.readFileSync(path.join(bridge, 'games-state.json'), 'utf8')); } catch { return null; } };
  fs.rmSync(path.join(bridge, 'games-state.json'), { force: true });
  await until(() => { if (editorDone) throw new Error('the editor stopped before PIE answered'); return state()?.n === 0; }, 'PIE', 1800);
  const game = async (cmd, extra = {}) => {
    const number = ++n, file = path.join(bridge, 'games-cmd.json');
    fs.writeFileSync(file + '.tmp', JSON.stringify({ n: number, cmd, ...extra })); fs.renameSync(file + '.tmp', file);
    return until(() => { if (editorDone) throw new Error('the editor stopped during ' + cmd); const s = state(); return s?.n === number && s; }, 'the game: ' + cmd, 120);
  };

  const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH, args: ['--no-sandbox', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
  let ctx, page;
  const open = async () => {
    ctx = await browser.newContext({ viewport: { width: 1000, height: 650 } });
    page = await ctx.newPage(); page.on('pageerror', (e) => note('pageerror ' + e.message));
    await page.addInitScript(() => { localStorage.setItem('lunden.name', 'Webb'); sessionStorage.setItem('lunden.nameSkipped', '1'); });
    await page.goto(`http://127.0.0.1:8793/?shot&time=14&month=6&freeze&weather=clear&cloud=${encodeURIComponent(`http://127.0.0.1:${PORT}`)}`, { waitUntil: 'commit' });
    await page.waitForFunction(() => window.__app?.renderer && window.__ghosts?.connected, null, { timeout: 600000 });
    await page.evaluate(async () => {
      const a = window.__app; a.showOverlay(false); if (a.rest.active) a.standUp(); a.renderer.setAnimationLoop(null);
      const render = a.renderer.render.bind(a.renderer); a.renderer.render = () => {};
      window.__shot = () => { a.renderer.render = render; a.step(0); render(a.scene, a.camera); a.renderer.render = () => {}; };
      setInterval(() => { a.step(0.05); window.__ghosts.update(0.05); }, 50);
    });
  };
  const reload = async () => { await ctx.close(); await open(); };
  const shot = async (name) => { await page.evaluate(() => window.__shot()); await page.screenshot({ path: path.join(out, `web-${name}.png`), timeout: 600000 }); };
  try {
    await open();
    note('web joined');

    // ---- boule: one end
    const toCircle = () => page.evaluate(() => { const a = window.__app, b = a.world.boule; a.player.spawn(b.circle.x, b.circle.z - 0.2, Math.PI); a.step(0.05); });
    // (the web player steps out of the circle after its throws: a figure in view takes the Windows player's E first)
    const aside = async () => { await page.evaluate(() => { const a = window.__app, b = a.world.boule; a.player.spawn(b.circle.x + 2.2, b.circle.z - 1.2, Math.PI); a.step(0.05); }); await sleep(800); };
    const webBoule = () => page.evaluate(() => { const b = window.__app.world.boule, c = b.net, r = b.rules; return { q: c.q, busy: !!c.trace || !!c.pending,
      phase: r.phase, next: r.next, turn: r.turn, scores: [...r.scores], mene: r.mene, message: r.message,
      balls: b.physics.objects.map((o) => [!!o.active, +(o.x * 100).toFixed(2), +(o.z * 100).toFixed(2)]) }; });
    const sameBoule = (w, g) => w.q === g.q && w.turn === g.turn && w.mene === g.mene && JSON.stringify(w.scores) === JSON.stringify(g.scores)
      && w.balls.every((x, i) => x[0] === g.balls[i][0] && (!x[0] || Math.hypot(x[1] - g.balls[i][1], x[2] - g.balls[i][2]) < 0.1));
    const agreeBoule = async (minQ, label) => {
      let w, g;
      try {
        await until(async () => { w = await webBoule(); g = (await game('info')).boule; return !w.busy && w.q >= minQ && sameBoule(w, g); }, label, 45);
      } catch { check(false, label, { web: w, game: g }); }
      check(true, label, { q: w.q, turn: w.turn, next: w.next, scores: w.scores, message: w.message });
      return w;
    };
    await toCircle(); await sleep(1500);
    const webThrow = (dx, dz) => page.evaluate(([dx, dz]) => { const a = window.__app, b = a.world.boule; return b.throw(a.camera, { x: b.circle.x + dx, z: b.circle.z + dz }); }, [dx, dz]);
    const circle = await page.evaluate(() => window.__app.world.boule.circle);
    let w = await webBoule(), webThrows = 0, gameThrows = 0;
    for (let i = 0; i < 16 && w.next !== 'collect'; i++) {
      const q = w.q, jack = w.next === 'jack';
      if (jack || w.turn === 0) {
        // (the room judges the thrower by the last position it heard: a slow software-rendered page may need a second try)
        for (let attempt = 0; attempt < 3; attempt++) {
          await toCircle(); await sleep(1500); note('web throws', await webThrow(jack ? 0 : 0.25, 5));
          if (await until(async () => (await webBoule()).q > q, 'the room takes the throw', 8).then(() => true, () => false)) break;
        }
        webThrows++; await sleep(300); await aside();
      }
      else { await game('boule-throw', { aim: [(circle.x - 0.3) * 100, (circle.z + 5.1) * 100] }); gameThrows++; }
      w = await agreeBoule(q + 1, `boule throw ${i + 1} (${jack || w.turn === 0 ? 'web' : 'Windows'}): the same court on both`);
    }
    check(w.next === 'collect' && w.scores[0] + w.scores[1] > 0, 'boule: the end was played to a score', { scores: w.scores, webThrows, gameThrows });
    await game('shot', { name: 'boule-end' });
    await toCircle(); await page.evaluate(() => { const a = window.__app, b = a.world.boule; a.camera.position.set(b.circle.x, 1.62, b.circle.z - 0.1); a.camera.lookAt(b.circle.x, 0.03, b.circle.z + 5.2); });
    await shot('boule-end');
    await reload(); await game('away'); await toCircle(); await sleep(2000);
    w = await agreeBoule(w.q, 'boule: the same turn and result after both reconnected');

    // ---- billiards: one 8-ball rack to a winner
    const enter = () => page.evaluate(async () => {
      const a = window.__app, { PLAYROOM: R } = await import('./src/config.js'), r = a.world.playroom, o = r.billiards.object.position;
      r.setInside(true); a.player.spawn(o.x, o.z + R.billiards.length / 2 + 0.65, 0); a.step(0.05);
    });
    const webPool = () => page.evaluate(() => { const b = window.__app.world.playroom.billiards, r = b.rules; return { q: b.seq, rolling: b.physics.moving || b.inShot,
      mode: r.mode === 'eight' ? 1 : 0, turn: r.turn, over: r.over, winner: r.winner ?? -1, message: r.message, seats: b.seats.map((s) => s ?? ''), me: window.__ghosts.me,
      active: b.physics.balls.map((x) => !!x.active), positions: b.physics.balls.map((x) => [x.x, x.z]) }; });
    const samePool = (w, g) => w.q === g.q && w.mode === g.mode && w.turn === g.turn && w.over === g.over && (!w.over || w.winner === g.winner)
      && w.message === g.message && w.active.every((x, i) => x === g.active[i] && (!x || Math.hypot(w.positions[i][0] - g.positions[i][0], w.positions[i][1] - g.positions[i][1]) < 0.002));
    const agreePool = async (minQ, label) => {
      let w, g;
      try {
        await until(async () => { w = await webPool(); g = (await game('info')).billiards; return g.shared && !g.rolling && !w.rolling && w.q >= minQ && samePool(w, g); }, label, 45);
      } catch { check(false, label, { web: w, game: g }); }
      check(true, label, { q: w.q, turn: w.turn, over: w.over, winner: w.winner, message: w.message });
      return { ...w, game: g };
    };
    const plan = (goals) => page.evaluate(async (goals) => {
      const S = await import('./src/billiardsync.js'), { PLAYROOM: R } = await import('./src/config.js');
      const b = window.__app.world.playroom.billiards, snap = S.snapshotTable(b.physics, b.rules, b.seq), cue = b.physics.balls[0];
      const aim = (x) => Math.atan2(x.z - cue.z, x.x - cue.x), sweep = Array.from({ length: 72 }, (_, i) => i * Math.PI / 36);
      for (const goal of goals) {
        const near = b.physics.balls.filter((x) => x.id > 0 && x.active && (goal !== 'eight' || x.id === 8)).flatMap((x) => Array.from({ length: 11 }, (_, i) => aim(x) + (i - 5) * Math.PI / 180));
        for (const w of goal === 'nohit' ? [0.5] : [0.7, 1, 0.5]) for (const t of goal === 'nohit' ? sweep : [...near, ...sweep]) {
          const d = [Math.round(Math.cos(t) * 1e4) / 1e4, Math.round(Math.sin(t) * 1e4) / 1e4], r = S.simulateStroke(R.billiards, snap, d, w);
          if (r.error) continue;
          const e = r.snap;
          if (goal === 'eight' ? e.o === 1 : goal === 'nohit' ? e.s.startsWith('Foul: ingen boll') && !e.o : (snap.a & ~e.a & ~1) !== 0 && !!(e.a & 1) && !e.o) return { d, w, goal };
        }
      }
      return { d: [1, 0.02], w: 0.8, goal: 'any' };
    }, goals);
    const stepBack = async () => { await page.evaluate(async () => { const { PLAYROOM: R } = await import('./src/config.js'), a = window.__app, o = a.world.playroom.billiards.object.position; a.player.spawn(o.x - 3, o.z + 1.5, 0); a.step(0.05); }); await sleep(500); };
    await enter(); await sleep(2000);
    let g = (await game('cue')).billiards;
    check(g.hasCue, 'billiards: the Windows player takes a cue with E', { cue: g.cue });
    const webCue = await until(() => page.evaluate((taken) => { const cues = window.__app.billiardCues, i = cues.findIndex((c, k) => k !== taken && c.inRack); if (i < 0) return null; cues[i].take(); return { i }; }, g.cue), 'a web cue', 20);
    await until(async () => (await game('info')).billiards.taken[webCue.i], 'the web cue leaves the Windows rack', 30);
    check(true, 'billiards: each sees the other\'s cue taken', { windows: g.cue, web: webCue.i });
    await until(async () => (await webPool()).q >= 0 && (await game('info')).billiards.shared, 'the table on both', 30);
    let p = await webPool();
    await page.evaluate(() => window.__app.world.playroom.billiards.toggleMode());
    p = await agreePool(p.q + 1, 'billiards: the web chooses 8-ball and Windows follows');
    let strokes = { web: 0, game: 0 };
    for (let i = 0; i < 14 && !p.over; i++) {
      const owner = p.seats[p.turn], actor = owner ? (owner === p.me ? 'web' : 'game') : (p.seats.includes(p.me) ? 'game' : strokes.game ? 'web' : 'game');
      const q = p.q;
      if (actor === 'web') {
        const s = await plan(strokes.game >= 2 || i >= 6 ? ['eight', 'sink', 'nohit'] : ['nohit', 'sink']);
        note('web stroke', s);
        await enter(); await sleep(300);
        await page.evaluate((s) => window.__app.world.playroom.billiards.netSend('s', s.d, s.w), s);
        await sleep(500); await stepBack();
      } else {
        const s = await plan(strokes.game === 0 ? ['any'] : ['sink', 'nohit']);
        note('Windows stroke', s);
        await stepBack();
        await game('stroke', { dir: s.d, hold: 0.7 });
      }
      p = await agreePool(q + 1, `billiards stroke ${i + 1} (${actor === 'web' ? 'web' : 'Windows'}): the same table on both`);
      strokes[actor]++;
    }
    check(p.over && strokes.web > 0 && strokes.game > 0, 'billiards: the rack was played to a winner', { winner: p.winner, strokes, message: p.message });
    await game('shot', { name: 'billiards-end' });
    await page.evaluate(async () => { const a = window.__app, o = a.world.playroom.billiards.object.position; a.camera.position.set(o.x + 1.9, 1.62, o.z + 0.4); a.camera.lookAt(o.x, 0.8, o.z - 0.3); });
    await shot('billiards-end');
    const result = { winner: p.winner, message: p.message };
    // (one at a time: the room drops the table when the last player leaves the children's room, as between two web players)
    await reload(); await enter(); await sleep(2000);
    await agreePool(p.q, 'billiards: the same turn and result after the web reconnected');
    await game('away');
    p = await agreePool(p.q, 'billiards: the same turn and result after Windows reconnected');
    check(p.over && p.winner === result.winner && p.message === result.message, 'billiards: the winner survives the reconnect', result);
    note('LUNDEN_GAMES_ACCEPTANCE_OK', { commit: execFileSync('git.exe', ['rev-parse', 'HEAD'], { cwd: root }).toString().trim() });
    await game('done');
    await until(() => editorDone, 'the editor to stop', 600);
  } finally {
    fs.writeFileSync(path.join(out, 'games-live.log'), log.join('\n') + '\n');
    await browser.close();
  }
})().then(() => 0, (e) => { console.error(e); return 1; }).then(async (code) => {
  fs.writeFileSync(path.join(dir, 'stop'), '');
  fs.rmSync(path.join(root, 'unreal/Lunden/Content/Python/test_games_live.py'), { force: true });
  await sleep(3000);
  for (const c of children) if (c.exitCode === null && !c.spawnargs.join(' ').includes('run.sh')) c.kill();
  server.close(); process.exit(code);
});
