// #2969: the web side of the fish feeding comparison: the real game page at the bed clump test_river_fish_feed.py used (its
// Saved/RiverFishFeed2969/result.json `clump`, the same as test_river_mussels.py's), driven through the web's own player, Mussels
// and RiverFish by stepping the main loop: a mussel taken at the bed and knocked open, the swimmer back at the surface holding
// still until a fish is lured (shot when it is close), takes the mussel (shot while it eats); a second cracked mussel, the next
// lured fish scared by a stroke (W held; shot after its dart).
//   PLAYWRIGHT_MODULE=… tools/browsertest.sh node tools/unreal-engine/tests/fish-feed-web.cjs http://localhost:PORT OUT_DIR RESULT_JSON
// Writes OUT_DIR/web-*.png and OUT_DIR/web-fish-feed.json (the camera and the feeding layer per shot).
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
    const run = (what, spotIndex) => page.evaluate(async ({ what, clump, OFFSET, spotIndex }) => {
      const {player, step, camera, mussels, riverFish} = window.__app;
      const THREE = await import('three');
      const { riverAt } = await import('/src/riverbridge.js');
      const { currentDir } = await import('/src/swim.js');
      const { swimBedY } = await import('/src/farwalk.js');
      const frames = async (n) => { for (let i = 0; i < n; i++) { step(1 / 60); if (i % 20 === 19) await new Promise((r) => setTimeout(r, 0)); } };
      window.__app.touch.enabled = true;
      mussels.build();
      const near = (c) => mussels.spots.reduce((b, s) => ((s.x - c.x) ** 2 + (s.z - c.z) ** 2 < (b.x - c.x) ** 2 + (b.z - c.z) ** 2 ? s : b));
      const spots = clump.map(near), flow = currentDir(riverAt(spots[0].x, spots[0].z));
      const lift = (s) => s.y + s.size * 0.34 * 0.5 - 0.012;
      const over = (s) => { player.pos.x = s.x - flow.x * OFFSET; player.pos.z = s.z - flow.z * OFFSET; };
      const lookAt = (x, y, z) => { camera.lookAt(x, y, z); camera.rotation.reorder('YXZ'); };
      const pitch = (deg) => camera.rotation.set(deg * Math.PI / 180, camera.rotation.y, 0, 'YXZ');
      const ahead = () => { lookAt(player.pos.x + flow.x * 3, camera.position.y - 0.8, player.pos.z + flow.z * 3); };
      const drawn = (id) => riverFish.shown.find((f) => f.id === id);
      const at = (f) => new THREE.Vector3(f.x + (f.off?.[0] ?? 0) + (f.school?.[0] ?? 0), f.drawnY, f.z + (f.off?.[2] ?? 0) + (f.school?.[2] ?? 0));
      const H = new THREE.Vector3();
      if (what === 'drift') { // #2969 (b): down at the clump, looking downstream a little down: the specks drifting under the surface
        const s = spots[0];
        player.pos.set(s.x - flow.x * OFFSET, swimBedY(s.x, s.z), s.z - flow.z * OFFSET);
        player.swimCheck();
        for (let i = 0; i < 240 && !player.swim; i++) await frames(1);
        if (!player.swim) throw Error('the player is not swimming at the clump');
        player.crouch = true; await frames(150); over(s); await frames(1);
        camera.rotation.set(-8 * Math.PI / 180, Math.atan2(-flow.x, -flow.z), 0, 'YXZ'); step(1 / 60);
        const drift = window.__app.riverDrift;
        return { drift: drift?.under ? { drawn: drift.under.points.visible, count: drift.under.C.count } : null, eye: camera.position.toArray(),
          rotation: camera.rotation.toArray().slice(0, 3) };
      }
      if (what === 'crack') { // down at the bed: take the spot's mussel, three knocks, back up at the surface
        const s = spots[spotIndex];
        if (!player.swim) {
          player.pos.set(s.x - flow.x * OFFSET, swimBedY(s.x, s.z), s.z - flow.z * OFFSET);
          player.swimCheck();
          for (let i = 0; i < 240 && !player.swim; i++) await frames(1);
          if (!player.swim) throw Error('the player is not swimming at the clump');
        }
        player.crouch = true; await frames(150);
        over(s); await frames(1); over(s); lookAt(s.x, lift(s), s.z); step(1 / 60);
        if (!mussels.takeAimed()) throw Error('the aimed mussel was not taken');
        for (let k = 0; k < 3; k++) { over(s); pitch(-70); step(1 / 60); mussels.strike(); await frames(30); }
        if (!mussels.held?.cracked) throw Error('the mussel did not crack');
        player.crouch = false; await frames(120); ahead(); await frames(2);
      }
      if (what === 'lured' || what === 'eating') { // holding still: until the lured fish is close to the hand / eating
        for (let i = 0; i < 60 * 120; i++) {
          step(1 / 60); if (i % 20 === 19) await new Promise((r) => setTimeout(r, 0));
          ahead();
          const e = [...riverFish.feed.off.values()].find((x) => x.mode === 'lure' || x.mode === 'eat');
          if (!e) continue;
          const f = drawn(e.id); mussels.heldPosition(H);
          if (what === 'lured' && e.mode === 'lure' && f && at(f).distanceTo(H) < 4) { // (under the surface for the picture: the web
            player.crouch = true; await frames(40); const g = drawn(e.id); if (g) lookAt(...at(g).toArray()); step(1 / 60); break; } // draws the whole fish to a diver)
          if (what === 'eating' && e.mode === 'eat' && f) { const p = at(f); lookAt(p.x, p.y, p.z); step(1 / 60); break; }
        }
      }
      if (what === 'fled') { // the next lured fish within 10 m of the eye: W held for 0.6 s, then its dart
        let id = null;
        for (let i = 0; i < 60 * 120 && id === null; i++) {
          step(1 / 60); if (i % 20 === 19) await new Promise((r) => setTimeout(r, 0));
          ahead();
          const e = [...riverFish.feed.off.values()].find((x) => x.mode === 'lure'), f = e && drawn(e.id);
          if (f && at(f).distanceTo(camera.position) < 10) id = e.id;
        }
        if (id === null) throw Error('no lured fish came close');
        player.crouch = true; await frames(40);
        player.keys.add('KeyW'); await frames(36); player.keys.delete('KeyW');
        await frames(80);
        const f = drawn(id); if (f) { lookAt(...at(f).toArray()); step(1 / 60); }
      }
      if (what === 'up') { player.crouch = false; await frames(120); }
      const feed = riverFish.feed;
      return { state: mussels.state(), swim: !!player.swim, eye: camera.position.toArray(), rotation: camera.rotation.toArray().slice(0, 3),
        fed: riverFish.fed, lure: feed.lure, off: [...feed.off.values()].map((e) => ({ id: e.id, mode: e.mode, x: e.x, y: e.y, z: e.z })) };
    }, { what, clump, OFFSET, spotIndex });
    for (const [name, what, spot] of [['web-drift', 'drift'], [null, 'crack', 0], ['web-lured', 'lured'], ['web-eating', 'eating'], [null, 'up'], [null, 'crack', 1], ['web-fled', 'fled']]) {
      const r = await run(what, spot);
      if (!name) { console.log(what, JSON.stringify(r.state ?? null)); continue; }
      result[name] = r;
      await page.waitForTimeout(400);
      await page.screenshot({path: path.join(out, name + '.png'), timeout: 240000});
      console.log(name, JSON.stringify(r));
    }
  } finally {
    await browser.close();
  }
  await fs.writeFile(path.join(out, 'web-fish-feed.json'), JSON.stringify(result, null, 1) + '\n');
}
main().catch((e) => { console.error(e); process.exit(1); });
