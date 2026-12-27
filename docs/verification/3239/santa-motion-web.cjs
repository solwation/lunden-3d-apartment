// #3239: the web side of Santa's living figure, for the comparison with tests/test_santa_motion.py: the real game page in
// the L1007 living room on Christmas Eve, Santa sitting (looking at the TV), in the middle of a sip, greeted from a step in
// front of him (the wave, the head turned to the visitor, the speech bubble), and asleep in the middle of a nod.
//   PLAYWRIGHT_MODULE=… [THREE_DIR=…] tools/browsertest.sh node docs/verification/3239/santa-motion-web.cjs http://localhost:PORT OUT_DIR
const fs = require('node:fs/promises');
const path = require('node:path');
const {chromium} = require(process.env.PLAYWRIGHT_MODULE || 'playwright');

// test_santa_motion.py SOFA: Unreal eye (377, 905, 150), yaw 90, pitch -12; CLOSE: (377, 1010, 150), yaw 90, pitch -20
const SOFA = {x: 3.77, z: 9.05, yaw: 180, pitch: -12}, CLOSE = {x: 3.77, z: 10.10, yaw: 180, pitch: -20};
const SHOTS = [
  ['web-sitting', [15, 30, 0], SOFA, 'rest'], ['web-sip', [15, 30, 0], SOFA, 'sip'], ['web-sleeping', [18, 0, 0], SOFA, 'nod'],
  ['web-greeting', [15, 30, 0], CLOSE, 'greet'], // (last: the greeting puts a gift in the hand)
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
    u.search = new URLSearchParams({shot: '', at: `${SOFA.x},${SOFA.z},${SOFA.yaw},${SOFA.pitch}`, quality: '4', res: 'full', cloud: '',
      time: '15.5', year: '2026', month: '12', day: '24', weather: 'clear', freeze: ''});
    await page.goto(u.href, {waitUntil: 'commit'});
    await page.waitForFunction(() => !!window.__app?.renderer && !!window.__app?.santa, null, {polling: 500, timeout: 600000});
    await page.waitForTimeout(3000);
    await page.evaluate(() => document.getElementById('player-skip')?.click());
    await page.evaluate(() => { document.getElementById('hud').hidden = false; document.getElementById('corner-qr').hidden = true; });
    for (const [name, [h, mi, s], view, act] of SHOTS) {
      const r = await page.evaluate(async ({h, mi, s, view, act}) => {
        const {day, santa, step, frame, camera, player, use, greet} = window.__app;
        const set = () => { day.year = 2026; day.month = 12; day.date = 24; day.hour = h + mi / 60 + s / 3600; };
        const place = () => { player.spawn(view.x, view.z, view.yaw * Math.PI / 180); camera.position.y = player.eyeY - 0.12;
          camera.rotation.order = 'YXZ'; camera.rotation.x = view.pitch * Math.PI / 180; };
        set(); place();
        for (let i = 0; i < 6; i++) { set(); step(1 / 60); }
        const run = (n) => { for (let i = 0; i < n; i++) { set(); place(); step(1 / 60); } };
        if (act === 'rest') { santa.t = 5; run(90); }                  // between sips, the head settled on the TV
        if (act === 'sip') { santa.t = 14 + 0.6; run(60); }            // the middle of the second sip (14 + 1.6 s)
        if (act === 'greet') { santa.t = 5; run(30); use(santa.interact); run(36); } // 0.6 s into the greeting
        if (act === 'nod') { santa.t = 7; run(180); }                  // the head sagging towards the nod (11 s cycle)
        place(); set(); frame(1 / 60);
        const P = santa.pose;
        return { state: santa.state, t: santa.t, sips: santa.sips, greeting: santa.greeting, head: { yaw: P.yaw, pitch: P.pitch, roll: P.roll },
          left: santa.fig.left.rotation.x, right: santa.fig.right.rotation.x, torso: santa.fig.torso.rotation.x, talking: greet?.talking ?? null };
      }, {h, mi, s, view, act});
      result[name] = r;
      await page.waitForTimeout(300);
      await page.screenshot({path: path.join(out, name + '.png'), timeout: 240000});
      console.log(name, JSON.stringify(r));
    }
  } finally {
    await browser.close();
  }
  await fs.writeFile(path.join(out, 'web-santa-motion.json'), JSON.stringify(result, null, 1) + '\n');
}
main().catch((e) => { console.error(e); process.exit(1); });
