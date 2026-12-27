// #3044: the web side of the slide comparison: the real game page, where another player rides the courtyard slide as the
// room sends it (`{ t: 's', i, p, r, av }` into src/ghosts.js Ghosts.message, five a second: the web sends nothing new for a
// ride, its feet `p` follow slideSample) and is drawn by the web's own ghost code. The rows are slide-contract.json's ride
// from the ladder, facing east; the feed stops at 1.8 s (on the deck) and 2.2 s (in the chute), as
// tools/unreal-engine/tests/test_peer_slide.py does, and the camera stands where that test's player watches.
// Also a picture of the courtyard timber's grain (#3044) from beside the ladder.
//   PLAYWRIGHT_MODULE=… [THREE_DIR=…] node tools/unreal-engine/tests/peer-slide-web.cjs http://localhost:PORT OUT_DIR
// Writes OUT_DIR/web-sees-rider-{deck,chute}.png, OUT_DIR/web-slide-wood.png and OUT_DIR/web-peer-slide.json.
const fs = require('node:fs/promises');
const path = require('node:path');
const {chromium} = require(process.env.PLAYWRIGHT_MODULE || 'playwright');

const LOOK = '012340100177'; // (test_peer_slide.py's look)
const C = require('../slide-contract.json');

async function main() {
  const [base = 'http://localhost:8846', out = '.'] = process.argv.slice(2);
  await fs.mkdir(out, {recursive: true});
  const S = C.slide, watch = [S.x + 0.5, S.z + 4.5], target = [S.x, S.h + 0.5, S.z];
  const browser = await chromium.launch({executablePath: process.env.CHROME_PATH || undefined,
    args: ['--no-sandbox', '--use-angle=swiftshader', '--enable-unsafe-swiftshader']});
  const result = {watch, target};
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
    u.search = new URLSearchParams({shot: '', at: `${watch[0].toFixed(2)},${watch[1].toFixed(2)},0,0`, quality: '4', res: 'full', cloud: '',
      time: '14', year: '2026', month: '6', day: '15', weather: 'clear', freeze: ''});
    await page.goto(u.href, {waitUntil: 'commit'});
    await page.waitForFunction(() => !!window.__app?.renderer && !!window.__app?.player && !!window.__app?.ghosts, null, {polling: 500, timeout: 600000});
    const skip = page.locator('#player-skip');
    if (await skip.isVisible().catch(() => false)) await skip.click();
    await page.evaluate(() => { document.getElementById('hud').hidden = false; document.getElementById('corner-qr').hidden = true; });
    const aim = (eye, at) => page.evaluate(({ eye, at }) => {
      const {camera, player} = window.__app;
      player.pos.x = eye[0]; player.pos.z = eye[2];
      camera.position.set(eye[0], eye[1], eye[2]);
      const dx = at[0] - eye[0], dz = at[2] - eye[2];
      camera.rotation.order = 'YXZ'; camera.rotation.y = Math.atan2(-dx, -dz); camera.rotation.x = Math.atan2(at[1] - eye[1], Math.hypot(dx, dz));
      window.__app.frame(1 / 60);
      return camera.position.toArray();
    }, { eye, at });
    const ride = (stop) => page.evaluate(async ({ stop, LOOK, samples }) => {
      const {step, ghosts} = window.__app;
      ghosts.connect = () => {}; ghosts.on = true; // (no socket: the rows come from here)
      const at = (t) => samples[Math.min(samples.length - 1, Math.round(t / 0.05))].at;
      const send = (t) => ghosts.message(JSON.stringify({ t: 's', i: 'unreal-1', n: 'Åkare', av: LOOK, p: at(t), r: -Math.PI / 2, look: [0, 0] }));
      for (let t = 0; t <= stop + 1e-6; t = Math.round((t + 0.2) * 1000) / 1000) {
        send(t);
        for (let i = 0; i < 12; i++) { step(1 / 60); ghosts.update(1 / 60); }
        await new Promise((r) => setTimeout(r, 200));
      }
      for (let i = 0; i < 30; i++) { step(1 / 60); ghosts.update(1 / 60); } // (0.5 s on: the figure reaches the last row)
      const g = ghosts.others.get('unreal-1'), p = g?.root.position;
      return { ghost: !!g, visible: !!g?.root.visible, feet: p ? [p.x, p.y, p.z] : null, sent: at(stop) };
    }, { stop, LOOK, samples: C.rides[0].samples });
    const eye = [watch[0], 1.62, watch[1]];
    for (const [name, stop] of [['deck', 1.8], ['chute', 2.2]]) {
      await aim(eye, target);
      result[name] = await ride(stop);
      await aim(eye, target);
      await page.waitForTimeout(400);
      await page.screenshot({path: path.join(out, `web-sees-rider-${name}.png`), timeout: 240000});
      console.log(name, JSON.stringify(result[name]));
      await page.evaluate(() => { const {ghosts} = window.__app, g = ghosts.others.get('unreal-1'); g?.dispose(); ghosts.others.delete('unreal-1'); }); // (gone: the next stop starts from the ladder again)
    }
    // the timber: from 1.2 m west and 1 m south of the ladder's foot, at the ladder and the deck (test_peer_slide.py's too)
    const L = C.layout;
    result.woodEye = await aim([L.ladder.web[0] - 1.2, 1.62, L.ladder.web[2] + 1.0], [L.ladder.web[0] + 0.3, S.h * 0.7, L.ladder.web[2]]); // (Unreal's standing eye)
    await page.waitForTimeout(400);
    await page.screenshot({path: path.join(out, 'web-slide-wood.png'), timeout: 240000});
  } finally {
    await browser.close();
  }
  await fs.writeFile(path.join(out, 'web-peer-slide.json'), JSON.stringify(result, null, 1) + '\n');
}
main().catch((e) => { console.error(e); process.exit(1); });
