// #2363: the web side of the Unreal rest check. Sit in the L1007 armchair and lie on the upstairs daybed with real E presses,
// get up again with E, and log where the visitor stands, the eye height and every landing the player reports meanwhile.
// The armchair and daybed are picked by their Unreal spot aims (cm, Unreal x = web x, Unreal y = web z), so
// tools/unreal-engine/tests/test_rest_pieces.py checks the same seats. The entry is written to result.json for that test.
//   tools/browsertest.sh node tools/restpieces2363browser.cjs http://localhost:8363 /tmp/rest-pieces-2363
const fs = require('node:fs'), path = require('node:path'), kit = require('./testkit.cjs');
const base = process.argv[2] || 'http://localhost:8363', out = process.argv[3] || '/tmp/rest-pieces-2363';
const CASES = [ // name, kind, Unreal aim (cm) of measurements.json spawn.rest spots 4 and 27, level
  { name: 'armchair', kind: 'sit', aim: [72, 832], level: 0 },
  { name: 'daybed', kind: 'lie', aim: [66, 1176], level: 1 },
];
const results = []; let pass = true;
const check = (ok, name, data) => { results.push({ ok: !!ok, name, data }); pass &&= !!ok; console.log(`${ok ? 'PASS' : 'FAIL'} ${name}${data ? ' ' + JSON.stringify(data) : ''}`); };
(async () => { const browser = await kit.launch(); try {
  const ctx = await browser.newContext({ viewport: kit.SMALL, deviceScaleFactor: 1 });
  const page = await ctx.newPage(), errors = []; page.on('pageerror', (e) => errors.push(e.message));
  await page.goto(`${base}/?shot&cloud=&month=6&time=14&freeze&weather=clear&test=lazy`, { waitUntil: 'commit' });
  await page.waitForFunction(() => window.__app?.world?.furnitureTargets, null, { timeout: 180000, polling: 100 });
  await kit.skipNameDialog(page); fs.mkdirSync(out, { recursive: true });
  const revision = await page.evaluate(async () => {
    const A = __app, C = await import('/src/config.js');
    A.showOverlay(true); A.renderer.setAnimationLoop(null);
    const landings = [];
    const onLand = A.player.onLand; A.player.onLand = (drop, gap) => { const r = onLand(drop, gap); landings.push({ drop, gap, r }); return r; };
    window.__probe = {
      landings,
      frames(n) { for (let i = 0; i < n; i++) A.step(1 / 60); },
      // the rest spot nearest the given aim (web metres) and a free standing point around it, nearest the spot's front first
      prepare(c) {
        if (A.rest.active) A.standUp();
        let best = null;
        for (const t of A.world.furnitureTargets) if (t.kind === 'rest') for (const s of t.spots) {
          if (s.kind !== c.kind) continue;
          const a = s.aimPos ?? s.pos, d = Math.hypot(a.x - c.aim[0] / 100, a.z - c.aim[1] / 100);
          if (!best || d < best.d) best = { t, s, d };
        }
        const { t, s } = best, floor = C.LEVELS[c.level].floor, tried = [];
        for (const dist of [1.1, 0.9, 1.3, 0.75]) for (const deg of [0, 30, -30, 60, -60, 90, -90, 120, -120, 150, -150, 180]) {
          const yaw = s.yaw + deg * Math.PI / 180, x = s.pos.x - Math.sin(yaw) * dist, z = s.pos.z - Math.cos(yaw) * dist;
          if (!A.player.isFree(x, z, c.level)) continue;
          A.player.spawn(x, z, 0);
          const g = A.player.groundAt(x, z, floor + 0.1);
          if (Math.abs(g - floor) > 0.05) continue;
          A.player.pos.y = g; A.player.eyeY = g + C.PLAYER.eye; A.camera.position.set(x, A.player.eyeY, z);
          // look at the seat itself: a seated eye is in the air above the cushion, and the web focuses the piece the ray hits
          const aim = (s.aimPos ?? s.pos).clone(), v = aim.setY(aim.y - (s.aimPos || s.kind !== 'sit' ? 0 : C.REST.sitEye - 0.1)).clone().sub(A.camera.position);
          A.camera.rotation.set(Math.atan2(v.y, Math.hypot(v.x, v.z)), Math.atan2(-v.x, -v.z), 0, 'YXZ');
          A.camera.updateMatrixWorld(true); A.step(0); A.step(0);
          if (A.focus().focused !== t) { tried.push([x, z, A.focus().focused?.name ?? null]); continue; }
          this.entry = A.player.pos.clone(); landings.length = 0;
          return { piece: t.name, spotAim: [aim.x, aim.y, aim.z], gapToAim: best.d, entry: this.entry.toArray(), level: A.player.level, cameraYaw: A.camera.rotation.y };
        }
        return { failed: true, piece: t.name, spot: s.pos.toArray(), yaw: s.yaw, tried };
      },
      state() {
        return { active: A.rest.active, kind: A.rest.kind, piece: A.rest.target?.name, camera: A.camera.position.toArray(), pitch: A.camera.rotation.x,
          feet: A.player.pos.toArray(), eyeOverFeet: A.player.eyeY - A.player.pos.y, level: A.player.level,
          gapToEntry: this.entry ? Math.hypot(A.player.pos.x - this.entry.x, A.player.pos.z - this.entry.z) : null,
          landings: landings.slice(), fallT: A.fall.t, fallPending: !!A.fall.pending };
      },
    };
    return { title: document.title, fov: A.camera.fov };
  });
  if (await page.locator('#start-go').isVisible()) await page.locator('#start-go').click();
  await page.evaluate(() => { __app.activeMode = 'mouse'; document.getElementById('game-canvas').requestPointerLock(); });
  await page.waitForFunction(() => !!document.pointerLockElement, null, { timeout: 10000 });
  const summary = { revision, cases: [] };
  for (const c of CASES) {
    const prep = await page.evaluate((c) => __probe.prepare(c), c);
    check(!prep.failed, `${c.name}: a free entry that focuses the piece`, prep);
    if (prep.failed) continue;
    await kit.shot(page, path.join(out, `web-${c.name}-before.png`));
    await page.keyboard.press('KeyE');
    const resting = await page.evaluate(() => { __probe.frames(45); return __probe.state(); });
    check(resting.active && resting.kind === c.kind, `${c.name}: E ${c.kind === 'lie' ? 'lies down' : 'sits down'}`, resting);
    await kit.shot(page, path.join(out, `web-${c.name}-${c.kind === 'lie' ? 'lying' : 'seated'}.png`));
    await page.keyboard.press('KeyE');
    const stood = await page.evaluate(() => { __probe.frames(90); return __probe.state(); });
    check(!stood.active && stood.gapToEntry < 1e-6 && stood.level === c.level, `${c.name}: E gets up at the entry on the same floor`, stood);
    check(stood.landings.every((l) => l.r === null) && stood.fallT < 0 && !stood.fallPending && Math.abs(stood.eyeOverFeet - 1.62) < 0.005,
      `${c.name}: no landing reaction (no thud, ouch or cover) and the eye back at standing height`, { landings: stood.landings, eye: stood.eyeOverFeet });
    await kit.shot(page, path.join(out, `web-${c.name}-standing.png`));
    summary.cases.push({ name: c.name, prep, resting, stood });
  }
  check(errors.length === 0, 'no browser page errors', errors);
  fs.writeFileSync(path.join(out, 'result.json'), JSON.stringify({ pass, results, summary }, null, 2));
} finally { await browser.close(); } if (!pass) process.exitCode = 1; })().catch((e) => { console.error(e); process.exitCode = 1; });
