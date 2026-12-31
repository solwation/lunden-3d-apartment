// #3471: "Idag" in the calendar strip: the date and the time back to now, by click, key N and touch, and the strip's row on a narrow
// phone. The page's own HTML and CSS with the calendar and the clock alone (no 3D scene).
// NODE_PATH=… node tools/calendartoday3471browser.cjs ORIGIN [OUT]
const assert = require('node:assert/strict'), path = require('node:path'), kit = require('./testkit.cjs');
const [origin, out] = process.argv.slice(2), three = path.join(__dirname, '../node_modules/three/');
const app = `import { DayCycle } from '/src/daycycle.js'; import { CatCalendar, CalendarPanel } from '/src/calendar.js'; import { ClockPanel } from '/src/wallclock.js';
const day = Object.create(DayCycle.prototype), sent = []; // the clock and the date alone, without the sky
Object.assign(day, { hour: 12, month: 6, date: 15, year: 2026, paused: false, spool: 0, update() {} });
const clock = new ClockPanel(day, document.getElementById('clock-panel')), cal = new CatCalendar(day), panel = new CalendarPanel(cal, document.getElementById('cal-panel'));
clock.onChange = (kind) => sent.push(kind ?? 'set'); panel.onChange = () => sent.push('set'); panel.onToday = () => clock.toNow();
for (const id of ['splash', 'loading', 'overlay', 'install', 'rotate', 'fatal-error']) document.getElementById(id)?.remove();
panel.show(true); Object.assign(window, { day, panel, cal, sent, ready: true });`;
(async () => {
  const browser = await kit.launch(), errors = [];
  try {
    for (const [name, options] of [['desktop', { viewport: { width: 900, height: 600 } }], ['mobil', { viewport: { width: 360, height: 740 }, hasTouch: true, isMobile: true, deviceScaleFactor: 2 }]]) {
      const ctx = await browser.newContext(options), page = await ctx.newPage();
      page.on('pageerror', (e) => errors.push(`${name}: ${e.message}`));
      await ctx.route('https://cdn.jsdelivr.net/npm/three@*/**', (r) => r.fulfill({ path: three + new URL(r.request().url()).pathname.split(/three@[^/]+\//)[1] }));
      await page.route('**/src/bootstrap.js*', (r) => r.fulfill({ contentType: 'text/javascript', body: app }));
      await page.goto(origin + '/'); await page.waitForFunction(() => window.ready, null, { timeout: 12000 }).catch((e) => { throw new Error(errors.join() || e.message); });
      const state = () => page.evaluate(() => { const n = new Date(); return { today: day.year === n.getFullYear() && day.month === n.getMonth() + 1 && day.date === n.getDate(),
        now: Math.abs(day.hour - n.getHours() - n.getMinutes() / 60) < 0.05, paused: day.paused, on: document.querySelector('#cal-panel .days .on')?.textContent, date: String(n.getDate()),
        title: document.querySelector('#cal-panel .title').textContent, month: new Intl.DateTimeFormat('sv', { month: 'long', year: 'numeric' }).format(n), last: sent.at(-1) }; });
      const away = () => page.evaluate(() => { panel.page(-1); panel.page(-1); panel.choose(3); day.hour = (day.hour + 9) % 24; day.paused = true; });
      const back = async (how) => { const s = await state(); assert(s.today && s.now && !s.paused, `${name} ${how}: ${JSON.stringify(s)}`); assert.equal(s.on, s.date); assert.equal(s.title, s.month); assert.equal(s.last, 'now', 'a shared room gets the clock\'s now'); };
      await away(); assert(!(await state()).today);
      const button = page.getByRole('button', { name: /^Idag/ });
      if (out) await page.locator('#cal-panel').screenshot({ path: path.join(out, `${name}.png`) });
      await (options.hasTouch ? button.tap() : button.click()); await back('button');
      await away(); await page.evaluate(() => panel.key('KeyN', true)); await back('N');
      await page.evaluate(() => { day.addDays(40); cal.update(); }); // the room's clock moved the date while the strip is open
      assert.notEqual((await state()).title, (await state()).month, 'the strip follows a date set elsewhere');
      const box = await page.evaluate(() => { const r = (q) => document.querySelector('#cal-panel ' + q).getBoundingClientRect(), p = r('.row'); const t = r('[data-act=today]'), x = r('#cal-close'), n = r('[data-act=next]');
        return { over: document.querySelector('#cal-panel').getBoundingClientRect().right > innerWidth, clash: !(t.right <= x.left || t.bottom <= x.top || x.bottom <= t.top), line: Math.abs(t.top - n.top) < 4, h: t.height }; });
      console.log(name, JSON.stringify(box)); assert(!box.over && !box.clash && box.h >= 36);
      await ctx.close();
    }
    assert.deepEqual(errors, []); console.log('calendartoday3471: OK');
  } finally { await browser.close(); }
})().catch((e) => { console.error(e); process.exit(1); });
