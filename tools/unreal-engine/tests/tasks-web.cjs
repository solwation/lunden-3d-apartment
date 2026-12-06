// #2645: the web half of the everyday-task comparison: the same day, selection and events as test_tasks.py in the
// web's own TasksManager and its panel (#task-note). Offline (&cloud= empty), so nothing reaches a Worker.
//   tools/browsertest.sh node tools/unreal-engine/tests/tasks-web.cjs http://localhost:PORT OUT
const fs = require('node:fs'), path = require('node:path');
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const [site, out] = process.argv.slice(2);
const PICK = ['makeBed', 'washDish', 'snackClean'];
(async () => {
  fs.mkdirSync(out, { recursive: true });
  const browser = await chromium.launch(process.env.CHROME_PATH ? { executablePath: process.env.CHROME_PATH } : {}), summary = {};
  try {
    const ctx = await browser.newContext({ viewport: { width: 1280, height: 900 } });
    const p = await ctx.newPage();
    await p.route('https://cdn.jsdelivr.net/npm/three@0.170.0/**', r => {
      const f = path.join(process.env.HOME, '.cache/three-0.170.0', r.request().url().split('three@0.170.0/')[1]);
      return fs.existsSync(f) ? r.fulfill({ path: f, contentType: 'text/javascript' }) : r.abort();
    });
    await p.addInitScript(() => {
      localStorage.setItem('lunden.name', 'Spelare A'); localStorage.setItem('lunden.playerId', 'tasks-2645-a');
      localStorage.setItem('lunden.stats', JSON.stringify({ medalsSeeded: true })); sessionStorage.setItem('lunden.nameSkipped', '1');
    });
    await p.goto(`${site}/?shot&test=lazy&cloud=&freeze&time=12&month=12`, { waitUntil: 'commit' });
    await p.waitForFunction(() => window.__app?.tasks && window.__app?.medals?.ready, null, { timeout: 240000 });
    const state = () => p.evaluate(() => {
      const t = __app.tasks, s = __app.stats;
      return { day: t.day, selected: [...t.selected], goals: t.activeTasks().flatMap(x => [...x.completedGoals].map(g => `${x.id}.${g}`)),
        done: t.activeTasks().filter(x => x.isDone).map(x => x.id), points: Object.fromEntries(t.activeTasks().filter(x => x.points !== null).map(x => [x.id, x.points])),
        counts: { ...s.taskCounts }, tasks: s.tasks, bonus: t.bonusPoints };
    });
    const pick = () => p.evaluate(pick => {
      const t = __app.tasks; t.selected = [...pick];
      for (const x of t.tasks) x.active = pick.includes(x.id);
      t.persist(); t.renderUI();
    }, PICK);
    const emit = (kind, data) => p.evaluate(([k, d]) => __app.life.emit(k, d), [kind, data]);
    const shot = async name => {
      await p.evaluate(() => { document.getElementById('overlay').hidden = true; __app.showTaskNote(true); });
      await p.waitForSelector('#task-note:not([hidden])');
      summary[name] = { list: await p.evaluate(() => document.getElementById('task-list').innerText) };
      await p.locator('#task-note .paper').screenshot({ path: `${out}/web-${name}.png` });
      await p.evaluate(() => __app.showTaskNote(false));
    };
    await p.evaluate(() => __app.tasks.update(0));
    summary.start = await state();
    await pick();
    await emit('bedRumpled', { id: 'furn_bed:bed:0' });
    await emit('bedRumpled', { id: 'furn_bed:bed:0' }); // lying down again
    summary.rest = await state();
    await shot('rest');
    await emit('bedMade', { id: 'furn_bed:bed:0' });
    await emit('washed', { what: 'plate' });
    await emit('vacuumed', { amount: 1 });
    await emit('washed', { what: 'plate' }); await emit('bedMade', { id: 'furn_bed:bed:0' }); // repeats
    summary.done = await state();
    await shot('done');
    await p.evaluate(() => { const t = __app.tasks, real = t.now; t.now = () => new Date(real().getTime() + 86400000); t.update(0); });
    summary.nextStart = await state();
    await pick();
    await emit('bedRumpled', { id: 'furn_bed:bed:0' }); await emit('bedMade', { id: 'furn_bed:bed:0' });
    summary.next = await state();
    await shot('next-day');
    await ctx.close();
  } finally { await browser.close(); }
  fs.writeFileSync(`${out}/web-summary.json`, JSON.stringify(summary, null, 1) + '\n');
  console.log('TASKS_WEB', JSON.stringify(summary));
})().catch(e => { console.error(e); process.exit(1); });
