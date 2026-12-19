// #2707: the web side of the swimming comparison: the real game page, where the Unreal player arrives as the room sends it
// (`{ t: 's', i, p, r, c, av }` into src/ghosts.js Ghosts.message, five a second: its feet on the bed of the local swim reach
// as river_swim.py keeps them, `c` while it dives) and is drawn by the web's own ghost code. The web player watches from
// the north bank, then from under the water while both dive, then the other player standing on the far bank.
// #3036: also one swim stroke (a row whose step jumps the speed through the water, as the jump button's stroke does), shot
// 0.25 s into it, and the diver's mask (ghost avatar kickT / mask in the JSON).
//   PLAYWRIGHT_MODULE=… [THREE_DIR=…] tools/browsertest.sh node tools/unreal-engine/tests/peer-swim-web.cjs http://localhost:PORT OUT_DIR
// Writes OUT_DIR/web-sees-unreal-*.png and OUT_DIR/web-peer-swim.json (the ghost's swim, dive and sink per shot).
const fs = require('node:fs/promises');
const path = require('node:path');
const {chromium} = require(process.env.PLAYWRIGHT_MODULE || 'playwright');

const LOOK = '012340100177'; // (the Unreal test player's look, test_peer_swim.py)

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
    u.search = new URLSearchParams({shot: '', at: '40.5,116.3,180,0', quality: '4', res: 'full', cloud: '', time: '14', year: '2026',
      month: '6', day: '15', weather: 'clear', freeze: ''});
    await page.goto(u.href, {waitUntil: 'commit'});
    await page.waitForFunction(() => !!window.__app?.renderer && !!window.__app?.player && !!window.__app?.ghosts, null, {polling: 500, timeout: 600000});
    const skip = page.locator('#player-skip');
    if (await skip.isVisible().catch(() => false)) await skip.click();
    await page.evaluate(() => { document.getElementById('hud').hidden = false; document.getElementById('corner-qr').hidden = true; });
    const run = (what) => page.evaluate(async ({ what, LOOK }) => {
      const {player, step, ghosts, camera} = window.__app;
      const { swimBedY, surfaceY } = await import('/src/farwalk.js');
      const { waterYAt } = await import('/src/riverbridge.js');
      window.__swim ??= { x: 39.4, z: 120.0, c: false, wet: true };
      // the others are drawn only with multiplayer on; this page never joins a room (no socket: the rows come from here)
      ghosts.connect = () => {}; ghosts.on = true;
      const S = window.__swim;
      window.__app.touch.enabled = true; // (main.js active(): the loop moves the player only with the pointer locked or touch on)
      const send = () => {
        const y = S.wet ? swimBedY(S.x, S.z) + 0.02 : surfaceY(S.x, S.z, 0);
        ghosts.message(JSON.stringify({ t: 's', i: 'unreal-1', n: 'Unreal', av: LOOK, p: [S.x, y, S.z], r: -Math.PI / 2, look: [0, 0], c: S.c }));
      };
      const frames = async (seconds, move = 0) => { // five rows a second, the page's own frames in between
        for (let t = 0; t < seconds; t += 0.2) {
          if (move) S.x = Math.min(42.5, S.x + move * 0.2);
          send();
          for (let i = 0; i < 12; i++) { step(1 / 60); ghosts.update(1 / 60); } // (as main.js frame does, without drawing each one)
          await new Promise((r) => setTimeout(r, 200));
        }
      };
      const face = (tx, ty, tz) => {
        const e = camera.position, dx = tx - e.x, dz = tz - e.z;
        camera.rotation.order = 'YXZ';
        camera.rotation.y = Math.atan2(-dx, -dz);
        camera.rotation.x = Math.atan2(ty - e.y, Math.hypot(dx, dz));
      };
      if (what === 'swim') { // the Unreal player swims upstream in front of the web player on the bank
        S.wet = true; S.c = false;
        await frames(3, 0.5);
      }
      if (what === 'stroke') { // #3036: one stroke as the jump button's (SWIM.kick: 1.8 m/s fading over 0.8 s) on top of the
        // ordinary 0.5 m/s, five rows a second; ghosts.js sees the jump. The shot when the ghost's stroke is 0.25 s in.
        S.wet = true; S.c = false;
        await frames(1.2, 0.5);
        const kicked = () => { const k = ghosts.others.get('unreal-1')?.avatar?.kickT ?? 9; return k >= 0.25 && k < 0.6; };
        let done = false;
        for (let r = 0; r < 8 && !done; r++) {
          const t0 = r * 0.2, t1 = t0 + 0.2, extra = (t) => 1.8 * (t - (t * t) / 1.6); // (the push's distance after t s, until 0.8 s)
          S.x = Math.min(42.5, S.x + 0.5 * 0.2 + (r < 4 ? extra(t1) - extra(t0) : 0)); send();
          for (let i = 0; i < 12 && !done; i++) { step(1 / 60); ghosts.update(1 / 60); done = kicked(); if (!done) await new Promise((res) => setTimeout(res, 16)); }
        }
      }
      if (what === 'dive') { // it dives; the web player swims out beside it and dives too (player.js swimCheck, crouch)
        S.c = true;
        player.pos.set(40.2, swimBedY(40.2, 121.2), 121.2); player.swimCheck(); player.crouch = true;
        await frames(3, 0.2);
      }
      if (what === 'ashore') { // it climbs out on the far bank; the web player back on the north bank
        S.wet = false; S.c = false; S.z = 125.6;
        player.crouch = false; player.swim = null;
        player.spawn(40.5, 116.3, Math.PI);
        await frames(2.5);
      }
      const g = ghosts.others.get('unreal-1'), at = g?.root.position;
      if (at) face(at.x, at.y + (g.swimDy ?? 0) + 1.0 * (what === 'dive' ? 0.3 : 1), at.z);
      window.__app.renderer.setAnimationLoop(null); // (one drawn frame for the shot; the rows above step the page by hand)
      window.__app.frame(1 / 60);
      return { ghost: !!g, swim: !!g?.swim, diveAmt: g?.avatar?.diveAmt ?? null, swimAmt: g?.avatar?.swimAmt ?? null, swimDy: g?.swimDy ?? null,
        kickT: g?.avatar?.kickT ?? null, mask: !!g?.avatar?.mask?.visible, feet: at ? [at.x, at.y, at.z] : null, water: at ? waterYAt(at.x, at.z) : null, eye: camera.position.toArray() };
    }, { what, LOOK });
    for (const what of (process.env.SHOTS || 'swim,dive,ashore').split(',')) {
      result[what] = await run(what);
      await page.waitForTimeout(400);
      await page.screenshot({path: path.join(out, `web-sees-unreal-${({ swim: 'swimming', dive: 'diving', stroke: 'stroke' })[what] ?? what}.png`), timeout: 240000});
      console.log(what, JSON.stringify(result[what]));
    }
  } finally {
    await browser.close();
  }
  await fs.writeFile(path.join(out, 'web-peer-swim.json'), JSON.stringify(result, null, 1) + '\n');
}
main().catch((e) => { console.error(e); process.exit(1); });
