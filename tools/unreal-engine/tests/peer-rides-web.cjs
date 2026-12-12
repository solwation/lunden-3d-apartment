// #2704: the web side of the riding comparison: the real game page, where another player arrives as the room sends a rider
// (`{ t: 's', i, p, r, bk | sc, av }` into src/ghosts.js Ghosts.message, five a second) and is drawn by the web's own ghost
// code (setBike / poseBike / poseScooter). Same places as tools/unreal-engine/tests/test_peer_rides.py: our player behind the
// chosen scooter, the other player two metres to its right, on a bicycle at the scooter's heading + 30 degrees, then on an
// e-scooter at + 90 degrees.
//   PLAYWRIGHT_MODULE=… [THREE_DIR=…] node tools/unreal-engine/tests/peer-rides-web.cjs http://localhost:PORT OUT_DIR SCOOTER_JSON
// SCOOTER_JSON: { "home": [x, y, z] Unreal cm, "yaw": Unreal degrees } (test_peer_rides.py result.json "scooter").
// Writes OUT_DIR/web-sees-rider-{cycling,scooter}.png and OUT_DIR/web-peer-rides.json.
const fs = require('node:fs/promises');
const path = require('node:path');
const {chromium} = require(process.env.PLAYWRIGHT_MODULE || 'playwright');

const LOOK = '012340100177'; // (the test's look, test_peer_rides.py)

async function main() {
  const [base = 'http://localhost:8846', out = '.', scooterJson = '{}'] = process.argv.slice(2);
  const scooter = JSON.parse(scooterJson);
  await fs.mkdir(out, {recursive: true});
  const yaw = scooter.yaw * Math.PI / 180, ax = Math.cos(yaw), az = Math.sin(yaw); // (Unreal x, y = the web's x, z)
  const home = [scooter.home[0] / 100, scooter.home[2] / 100, scooter.home[1] / 100];
  const stand = [home[0] - ax * 1.3, home[2] - az * 1.3];
  const browser = await chromium.launch({executablePath: process.env.CHROME_PATH || undefined,
    args: ['--no-sandbox', '--use-angle=swiftshader', '--enable-unsafe-swiftshader']});
  const result = {spot: scooter};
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
    const heading = Math.round(((-Math.atan2(az, ax) * 180 / Math.PI) + 90 + 360) % 360); // (the page's at= heading, degrees)
    u.search = new URLSearchParams({shot: '', at: `${stand[0].toFixed(2)},${stand[1].toFixed(2)},${heading},0`, quality: '4', res: 'full', cloud: '',
      time: '14', year: '2026', month: '6', day: '15', weather: 'clear', freeze: ''});
    await page.goto(u.href, {waitUntil: 'commit'});
    await page.waitForFunction(() => !!window.__app?.renderer && !!window.__app?.player && !!window.__app?.ghosts, null, {polling: 500, timeout: 600000});
    const skip = page.locator('#player-skip');
    if (await skip.isVisible().catch(() => false)) await skip.click();
    await page.evaluate(() => { document.getElementById('hud').hidden = false; document.getElementById('corner-qr').hidden = true; });
    const run = (what) => page.evaluate(async ({ what, LOOK, home, ax, az, yawDeg }) => {
      const {step, ghosts, camera} = window.__app;
      const { surfaceY } = await import('/src/farwalk.js');
      ghosts.connect = () => {}; ghosts.on = true; // (the others are drawn only with multiplayer on; no socket: the rows come from here)
      window.__app.touch.enabled = true;
      const rx = -az, rz = ax; // the scooter's right (Unreal +y turned)
      window.__ride ??= { x: home[0] + rx * 2, z: home[2] + rz * 2 };
      const R = window.__ride;
      // main.js: r = the look (camera yaw); bk / sc = atan2(-cos(ry), sin(ry)) of the vehicle's rotation.y = -Unreal yaw
      const camYaw = (unrealDeg) => { const ry = -unrealDeg * Math.PI / 180; return Math.atan2(-Math.cos(ry), Math.sin(ry)); };
      const kind = what === 'cycling' ? 'bk' : 'sc', rideDeg = yawDeg + (what === 'cycling' ? 30 : 90);
      const send = () => ghosts.message(JSON.stringify({ t: 's', i: 'unreal-1', n: 'Cyklist', av: LOOK, p: [R.x, surfaceY(R.x, R.z, 0), R.z],
        r: camYaw(yawDeg + 90), look: [0, 0], [kind]: camYaw(rideDeg) }));
      for (let t = 0; t < 2.4; t += 0.2) { // five rows a second, the page's own frames in between
        send();
        for (let i = 0; i < 12; i++) { step(1 / 60); ghosts.update(1 / 60); }
        await new Promise((r) => setTimeout(r, 200));
      }
      const g = ghosts.others.get('unreal-1'), at = g?.root.position;
      if (at) {
        const e = camera.position, dx = at.x - e.x, dz = at.z - e.z;
        camera.rotation.order = 'YXZ'; camera.rotation.y = Math.atan2(-dx, -dz); camera.rotation.x = Math.atan2(at.y + 0.9 - e.y, Math.hypot(dx, dz));
      }
      window.__app.frame(1 / 60);
      return { ghost: !!g, bike: !!g?.bikeMesh, scooter: !!g?.bikeMesh?.userData.scooter, bikeYaw: g?.bikeYaw ?? null,
        feet: at ? [at.x, at.y, at.z] : null, eye: camera.position.toArray() };
    }, { what, LOOK, home, ax, az, yawDeg: scooter.yaw });
    for (const what of ['cycling', 'scooter']) {
      result[what] = await run(what);
      await page.waitForTimeout(400);
      await page.screenshot({path: path.join(out, `web-sees-rider-${what}.png`), timeout: 240000});
      console.log(what, JSON.stringify(result[what]));
    }
  } finally {
    await browser.close();
  }
  await fs.writeFile(path.join(out, 'web-peer-rides.json'), JSON.stringify(result, null, 1) + '\n');
}
main().catch((e) => { console.error(e); process.exit(1); });
