// #2969: the web side of the mussel comparison: the real game page at the bed clump test_river_mussels.py used (its
// Saved/RiverMussels2969/result.json `clump`), the player put in the water OFFSET m upstream of the clump's first mussel and
// driven through the web's own player, Mussels and Mussel by stepping the main loop: under the surface at the bed, the mussel
// taken (closed in the hand), three knocks on the bed (cracked in the hand) and the cracked mussel put down on the bed.
//   PLAYWRIGHT_MODULE=… tools/browsertest.sh node tools/unreal-engine/tests/mussels-web.cjs http://localhost:PORT OUT_DIR RESULT_JSON
// Writes OUT_DIR/web-*.png and OUT_DIR/web-mussels.json (the camera, the mussel state per shot).
const fs = require('node:fs/promises');
const path = require('node:path');
const {chromium} = require(process.env.PLAYWRIGHT_MODULE || 'playwright');

const OFFSET = 0.45; // m upstream (test_river_mussels.py OFFSET)

async function main() {
  const [base = 'http://localhost:8846', out = '.', resultFile] = process.argv.slice(2);
  const unreal = JSON.parse(await fs.readFile(resultFile, 'utf8'));
  const clump = unreal.measured.clump.map(([x, y]) => ({x: x / 100, z: y / 100})); // (Unreal X, Y cm → web x, z m)
  await fs.mkdir(out, {recursive: true});
  const browser = await chromium.launch({executablePath: process.env.CHROME_PATH || undefined,
    args: ['--no-sandbox', '--use-angle=swiftshader', '--enable-unsafe-swiftshader']});
  const result = {clump};
  try {
    const ctx = await browser.newContext({viewport: {width: 1280, height: 720}, deviceScaleFactor: 1});
    const page = await ctx.newPage();
    page.on('pageerror', (err) => console.error(err.message));
    const u = new URL(base);
    u.search = new URLSearchParams({shot: '', at: [clump[0].x, clump[0].z, 0, 0].join(','), quality: '4', res: 'full', cloud: '',
      time: '14', year: '2026', month: '6', day: '15', weather: 'clear', freeze: ''});
    await page.goto(u.href, {waitUntil: 'commit'});
    await page.waitForFunction(() => !!window.__app?.renderer && !!window.__app?.player, null, {polling: 500, timeout: 600000});
    const skip = page.locator('#player-skip');
    if (await skip.isVisible().catch(() => false)) await skip.click();
    await page.evaluate(() => { document.getElementById('hud').hidden = false; document.getElementById('corner-qr').hidden = true; });
    const run = (what) => page.evaluate(async ({ what, clump, OFFSET }) => {
      const {player, step, camera, mussels} = window.__app;
      const THREE = await import('three');
      const { riverAt } = await import('/src/riverbridge.js');
      const { currentDir } = await import('/src/swim.js');
      const frames = async (n) => { for (let i = 0; i < n; i++) { step(1 / 60); if (i % 20 === 19) await new Promise((r) => setTimeout(r, 0)); } };
      window.__app.touch.enabled = true;
      mussels.build();
      const near = (c) => mussels.spots.reduce((b, s) => ((s.x - c.x) ** 2 + (s.z - c.z) ** 2 < (b.x - c.x) ** 2 + (b.z - c.z) ** 2 ? s : b));
      const spots = clump.map(near), flow = currentDir(riverAt(spots[0].x, spots[0].z));
      const lift = (s) => s.y + s.size * 0.34 * 0.5 - 0.012;
      const over = (s) => { player.pos.x = s.x - flow.x * OFFSET; player.pos.z = s.z - flow.z * OFFSET; };
      const lookAt = (x, y, z) => { camera.lookAt(x, y, z); camera.rotation.reorder('YXZ'); };
      const pitch = (deg) => camera.rotation.set(deg * Math.PI / 180, camera.rotation.y, 0, 'YXZ');
      if (what === 'bed') {
        const { swimBedY } = await import('/src/farwalk.js');
        const s = spots[0];
        player.pos.set(s.x - flow.x * OFFSET, swimBedY(s.x, s.z), s.z - flow.z * OFFSET);
        player.swimCheck();
        for (let i = 0; i < 240 && !player.swim; i++) await frames(1);
        if (!player.swim) throw Error('the player is not swimming at the clump');
        player.crouch = true; await frames(150);
        over(s); await frames(1);
        lookAt(s.x + flow.x * 0.6, lift(s), s.z + flow.z * 0.6); step(1 / 60);
      }
      if (what === 'closed') {
        const s = spots[0];
        over(s); lookAt(s.x, lift(s), s.z); step(1 / 60);
        if (!mussels.takeAimed()) throw Error('the aimed mussel was not taken');
        pitch(-10); await frames(20);
      }
      if (what === 'cracked') {
        for (let k = 0; k < 3; k++) { over(spots[0]); pitch(-70); step(1 / 60); mussels.strike(); await frames(30); }
        pitch(-10); await frames(30);
      }
      if (what === 'down') {
        over(spots[2]); pitch(-70); step(1 / 60);
        const ray = new THREE.Raycaster(); ray.setFromCamera(new THREE.Vector2(0, 0), camera);
        const spot = mussels.bedSpot(ray.ray), m = mussels.held;
        if (!spot || !m) throw Error('no bed spot or no mussel in the hand');
        m.placeAt(spot.point, camera.rotation.y); await frames(5);
        lookAt(m.model.position.x, m.model.position.y, m.model.position.z); pitch(-45); step(1 / 60);
      }
      return { state: mussels.state(), diving: player.diving, eye: camera.position.toArray(), rotation: camera.rotation.toArray().slice(0, 3),
        spot: spots[0] && { x: spots[0].x, y: spots[0].y, z: spots[0].z, size: spots[0].size } };
    }, { what, clump, OFFSET });
    for (const [name, what] of [['web-bed', 'bed'], ['web-held-closed', 'closed'], ['web-held-cracked', 'cracked'], ['web-cracked-on-bed', 'down']]) {
      result[name] = await run(what);
      await page.waitForTimeout(400);
      await page.screenshot({path: path.join(out, name + '.png'), timeout: 240000});
      console.log(name, JSON.stringify(result[name]));
    }
  } finally {
    await browser.close();
  }
  await fs.writeFile(path.join(out, 'web-mussels.json'), JSON.stringify(result, null, 1) + '\n');
}
main().catch((e) => { console.error(e); process.exit(1); });
