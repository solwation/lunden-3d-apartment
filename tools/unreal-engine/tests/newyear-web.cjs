// #2709: the web side of the New Year comparison: the real game page in the L1007 living room at the times
// test_new_year.py visits (the page's own DayCycle set to the civil date and hour, NewYear.update in its frame), the TV
// countdown, the greeting, the flutes and, from the courtyard, the fireworks.
//   PLAYWRIGHT_MODULE=… [THREE_DIR=…] tools/browsertest.sh node tools/unreal-engine/tests/newyear-web.cjs http://localhost:PORT OUT_DIR
// Writes OUT_DIR/web-*.png and OUT_DIR/web-newyear.json (phase, number, flutes and TV states per picture).
const fs = require('node:fs/promises');
const path = require('node:path');
const {chromium} = require(process.env.PLAYWRIGHT_MODULE || 'playwright');

// the room view (test_new_year.py ROOM: Unreal eye (330, 1180, 150) cm, yaw -76, pitch -8) and the courtyard view
const ROOM = {x: 3.3, z: 11.8, eye: 1.5, yaw: -14, pitch: -8};
const YARD = {x: -16, z: 14, eye: 1.62, yaw: 180, pitch: 35, run: 6}; // (Unreal yaw 90: south)
const SHOTS = [
  ['web-before', [2026, 12, 31, 23, 59, 45], ROOM], ['web-count5', [2026, 12, 31, 23, 59, 55.5], ROOM],
  ['web-cheer', [2027, 1, 1, 0, 0, 2], ROOM], ['web-fireworks', [2027, 1, 1, 0, 0, 2], YARD],
  ['web-after', [2027, 1, 1, 0, 1, 5], ROOM], ['web-gone', [2027, 1, 1, 4, 0, 5], ROOM],
];

async function main() {
  const [base = 'http://localhost:8846', out = '.'] = process.argv.slice(2);
  await fs.mkdir(out, {recursive: true});
  const browser = await chromium.launch({executablePath: process.env.CHROME_PATH || undefined,
    args: ['--no-sandbox', '--use-angle=swiftshader', '--enable-unsafe-swiftshader']});
  const result = {};
  try {
    const ctx = await browser.newContext({viewport: {width: 1280, height: 720}, deviceScaleFactor: 1});
    if (process.env.THREE_DIR) {
      const prefix = 'https://cdn.jsdelivr.net/npm/three@0.170.0/';
      await ctx.route(prefix + '**', (route) => route.fulfill({contentType: 'text/javascript',
        path: path.join(process.env.THREE_DIR, route.request().url().slice(prefix.length))}));
    }
    const page = await ctx.newPage();
    page.on('pageerror', (err) => console.error(err.message));
    const u = new URL(base);
    u.search = new URLSearchParams({shot: '', at: `${ROOM.x},${ROOM.z},${ROOM.yaw},${ROOM.pitch}`, quality: '4', res: 'full', cloud: '',
      time: String(23 + 59 / 60 + 45 / 3600), year: '2026', month: '12', day: '31', weather: 'clear', freeze: ''});
    await page.goto(u.href, {waitUntil: 'commit'});
    await page.waitForFunction(() => !!window.__app?.renderer && !!window.__app?.newYear, null, {polling: 500, timeout: 600000});
    await page.waitForTimeout(3000);
    await page.evaluate(() => document.getElementById('player-skip')?.click()); // (the avatar chooser: skip it)
    await page.evaluate(() => { document.getElementById('hud').hidden = false; document.getElementById('corner-qr').hidden = true; });
    for (const [name, [y, mo, d, h, mi, s], view] of SHOTS) {
      const r = await page.evaluate(async ({y, mo, d, h, mi, s, view}) => {
        const {day, newYear, step, frame, camera, player, showFireworks} = window.__app;
        window.__app.touch.enabled = true;
        // (the DayCycle's own fields: the date, then the hour; stepping lets NewYear.update and the fireworks run)
        const target = h + mi / 60 + s / 3600;
        const set = () => { day.year = y; day.month = mo; day.date = d; day.hour = target; };
        set();
        const place = () => { player.spawn(view.x, view.z, view.yaw * Math.PI / 180); camera.position.y = player.eyeY;
          camera.rotation.order = 'YXZ'; camera.rotation.x = view.pitch * Math.PI / 180; };
        place();
        for (let i = 0; i < 6; i++) { set(); step(1 / 60); }
        if (view.run) for (let i = 0; i < view.run * 30; i++) step(1 / 30); // (the show goes on; the clock stays frozen)
        place();
        set(); frame(1 / 60);
        const tvs = window.__app.world.furnitureTargets.filter((t) => t.kind === 'tv');
        return { civil: [y, mo, d, h, mi, s], phase: newYear.phase, left: newYear.st?.left ?? 0, out: newYear.out,
          flutes: newYear.flutes.filter((f) => f.decor).length, tvsOpen: tvs.map((t) => !!t.isOpen), forced: newYear.forced.size,
          fireworks: showFireworks.stats() };
      }, {y, mo, d, h, mi, s, view});
      result[name] = r;
      await page.waitForTimeout(300);
      await page.screenshot({path: path.join(out, name + '.png'), timeout: 240000});
      console.log(name, JSON.stringify(r));
    }
  } finally {
    await browser.close();
  }
  await fs.writeFile(path.join(out, 'web-newyear.json'), JSON.stringify(result, null, 1) + '\n');
}
main().catch((e) => { console.error(e); process.exit(1); });
