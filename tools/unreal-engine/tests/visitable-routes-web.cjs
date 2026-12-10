// #2330: the web side of the three visitable routes walked in Unreal (test_visitable_routes.py, test_visits.py,
// test_campus.py): the production page's own Player, driven by KeyW and the view direction only, at 60 Hz.
//   1. L1007's living room against the shut patio door (held), the door opened, out over the patio, through the hedge
//      gap onto the lawn; the neighbour's screen wall and the pergola's table stop the player (tools/walktest.html);
//   2. START along the street to L1004's front door: shut it holds, open the player walks 1 m in (test_visits.py);
//   3. Freinet to Sankt Thomas schoolyard along export-campus.js's route (test_campus.py).
// tools/browsertest.sh node tools/unreal-engine/tests/visitable-routes-web.cjs http://localhost:PORT OUT_DIR
// Writes OUT_DIR/web-routes-result.json and prints PASS/FAIL lines.
const fs = require('node:fs'), path = require('node:path'), kit = require('../../testkit.cjs');
const base = process.argv[2] || 'http://localhost:8137', out = process.argv[3] || '/tmp/routes2330';

// packaged-gamepad/route-*.steps: start (web metres), web yaw (0 north, 90 west; Unreal yaw = 270 − web), pitch (−3 unless
// given; only the pictures use it), then W / S seconds, E on the door with that doorway centre, shots
const legs = [
  { name: 'l1007', x: 1.4, z: 11.2, yawDeg: 167.3, pitchDeg: -14, steps: [['shot', '01'], ['W', 2], ['shot', '02'], ['S', 0.7], ['shot', '03'],
    ['E', [1.45, 12.70]], ['shot', '04'], ['W', 1.5], ['shot', '05'], ['W', 2], ['shot', '06'], ['W', 2], ['shot', '07']] },
  { name: 'patio-straight', x: 1.4, z: 14.8, yawDeg: 180, steps: [['shot', '01'], ['W', 2.5], ['shot', '02']] },
  { name: 'lawn-west', x: 2.5, z: 20, yawDeg: 90, steps: [['shot', '01'], ['W', 3], ['shot', '02'], ['W', 3], ['shot', '03'], ['W', 4], ['shot', '04']] },
  { name: 'screen-wall', x: -2, z: 20, yawDeg: 0, steps: [['shot', '01'], ['W', 3], ['shot', '02']] },
  { name: 'l1004-street', x: -23.5, z: -5, yawDeg: 180, steps: [['shot', '01'], ['W', 2.5], ['shot', '02']] },
  { name: 'l1004-door', x: -23.3, z: -1.4, yawDeg: 180, steps: [['shot', '01'], ['W', 1.5], ['shot', '02'], ['S', 0.9], ['shot', '03'],
    ['E', [-23.52, 0]], ['shot', '04'], ['W', 1.5], ['shot', '05'], ['W', 1.5], ['shot', '06']] },
  { name: 'strip-hedge', x: -15, z: -5, yawDeg: 180, steps: [['shot', '01'], ['W', 2.5], ['shot', '02']] },
  { name: 'schoolyard', x: 72, z: -108, yawDeg: 90, steps: [['shot', '01'], ['W', 3], ['shot', '02'], ['W', 3], ['shot', '03'], ['W', 3], ['shot', '04']] },
];

(async () => {
  const browser = await kit.launch();
  let pass = true;
  try {
    const { ctx, page } = await kit.open(browser, `${base}/?shot&cloud=&month=6&time=14&freeze&weather=clear&at=1.4,12,180,0,0`);
    if (process.env.THREE_DIR) await ctx.route('https://cdn.jsdelivr.net/npm/three@0.170.0/**', (route) => route.fulfill({
      path: path.join(process.env.THREE_DIR, new URL(route.request().url()).pathname.split('three@0.170.0/')[1]), contentType: 'text/javascript' }));
    const errors = []; page.on('pageerror', (e) => errors.push(e.message));
    await kit.skipNameDialog(page);
    const result = await page.evaluate(async (legs) => {
      const A = window.__app, p = A.player, dt = 1 / 60;
      const { START } = await import('/src/config.js');
      const doors = [...A.world.doors, ...A.world.units.flatMap((u) => u.doors)];
      const tick = (n) => { for (let i = 0; i < n; i++) { for (const d of doors) d.update?.(dt); p.keys = new Set(); p.update(dt); } };
      const feet = () => p.pos.toArray().map((v) => +v.toFixed(3));
      // W towards (x, z) until within 12 cm (the Unreal test's tolerance) or 0.8 s without 2 cm of progress.
      const walk = (label, x, z, tol = 0.12) => {
        let nearest = Infinity, idle = 0, arrived = false;
        for (let i = 0; i < 60 * 60; i++) {
          const d = Math.hypot(x - p.pos.x, z - p.pos.z);
          if (d <= tol) { arrived = true; break; }
          if (d < nearest - 0.02) { nearest = d; idle = 0; } else if ((idle += dt) > 0.8) break;
          A.camera.rotation.set(0, Math.atan2(-(x - p.pos.x), -(z - p.pos.z)), 0, 'YXZ');
          p.keys = new Set(['KeyW']); p.update(dt);
          for (const d of doors) d.update?.(dt);
        }
        tick(12);
        return { label, target: [x, z], arrived, feet: feet(), level: p.level };
      };
      // the door whose doorway centre is nearest (a visited flat's hinges are in its own frame; opening() is in the world's)
      const mid = (d) => d.opening?.().center ?? d.hinge ?? [Infinity, Infinity];
      const near = (x, z) => doors.slice().sort((a, b) => Math.hypot(mid(a)[0] - x, mid(a)[1] - z) - Math.hypot(mid(b)[0] - x, mid(b)[1] - z))[0];
      const setDoor = (d, open) => { if (d.isOpen !== open) d.toggle(); tick(150); };
      const r = { l1007: [], stuck: {}, l1004: {}, campus: [] };

      // 1. L1007 → patio → hedge gap → lawn
      const patio = near(1.45, 12.70);
      setDoor(patio, false);
      p.spawn(1.4, 12.0, Math.PI); tick(20);
      r.livingRoom = feet();
      const shut = walk('patio door, shut', 1.4, 13.5);
      r.patioDoor = { hinge: patio.hinge, heldShut: !shut.arrived && p.pos.z < 12.70, stoppedAt: shut.feet };
      setDoor(patio, true);
      for (const [label, x, z] of [['patio door, open', 1.4, 13.5], ['patio', 1.4, 15.2], ['hedge gap, north', 0.6, 16.4],
        ['hedge gap, south', 0.6, 18.4], ['lawn', 2.5, 20.0]]) r.l1007.push(walk(label, x, z));
      for (const [name, pts] of Object.entries({ "neighbour's screen wall": [[-2.0, 20.0], [-2.0, 14.0], [-1.0, 14.0]],
        'pergola table': [[2.5, 20.0], [-10, 20.0], [-17.4, 22.0], [-17.4, 25.0]] })) {
        p.spawn(pts[0][0], pts[0][1], Math.PI); tick(20);
        r.stuck[name] = null;
        for (const [x, z] of pts.slice(1)) {
          const w = walk(`${name} → (${x}, ${z})`, x, z);
          if (!w.arrived) { r.stuck[name] = { towards: [x, z], feet: w.feet }; break; }
        }
      }
      setDoor(patio, false);

      // 2. START → along the street → L1004's front door (test_visits.py: (2.87, −3.0) → (−23.5, −3.0), door ± 1 m). The web's
      // entrance strip (SITE.life.strip, z −3.5…−2.9) has hedge runs between the openings. The street leg stays at z −4.
      p.spawn(START.x, START.z, Math.PI); tick(20);
      const direct = [walk('street, L1004', -23.5, -4.0, 0.25), walk('L1004, straight across the strip', -23.5, -1.0)];
      p.spawn(START.x, START.z, Math.PI); tick(20);
      const way = [walk('street, L1007', 2.87, -4.0, 0.25), walk('street, existing opening', -9.6, -4.0, 0.25),
        walk('existing opening in the strip', -9.6, -1.3, 0.25), walk('entrance path, L1004', -23.5, -1.3, 0.25)];
      const unit = A.world.units.find((u) => -23.5 > u.box.x0 - 1 && -23.5 < u.box.x1 + 1 && u.box.z0 > -4);
      const front = unit.doors.filter((d) => d.exterior && d.hinge).sort((a, b) =>
        Math.hypot(a.opening().center[0] + 23.5, a.opening().center[1] + 1) - Math.hypot(b.opening().center[0] + 23.5, b.opening().center[1] + 1))[0];
      const { center: c } = front.opening();
      setDoor(front, false);
      const outside = walk('L1004 front door, outside', c[0], c[1] - 1.0, 0.05);
      const held = walk('L1004 front door, shut', c[0], c[1] + 1.0);
      walk('L1004 front door, step back', c[0] + 0.25, c[1] - 1.3, 0.05); // its leaf swings out, west of the doorway
      setDoor(front, true);
      const inside = walk('L1004 front door, open → 1 m in', c[0], c[1] + 1.0, 0.03);
      r.l1004 = { unit: unit.id, door: { hinge: front.hinge, center: c }, direct, way, outside, held, inside,
        heldShut: !held.arrived && held.feet[2] < c[1], walkedIn: inside.arrived, floorInside: inside.feet[1] };
      setDoor(front, false);

      const { husLLayout } = await import('/src/exterior.js');
      const [west, east] = husLLayout().portik;
      const portikX = (west + east) / 2;
      p.spawn(portikX, -5, Math.PI); tick(20);
      r.portik = walk('street to the portik', portikX, -1.3);
      p.spawn(-19, -5, Math.PI); tick(20);
      r.entranceHedge = walk('street into a continuous part of the hedge', -19, -1.3);

      // 3. Freinet → Sankt Thomas schoolyard (export-campus.js route)
      p.spawn(72, -108, Math.PI / 2); tick(30);
      r.campus.push({ label: 'Freinet', target: [72, -108], arrived: true, feet: feet() });
      for (const [x, z] of [[63, -108], [56, -108], [53, -104]]) r.campus.push(walk(`campus (${x}, ${z})`, x, z));

      // 4. The packaged client's legs (packaged-gamepad/route-*.steps): the same start, a fixed view, W held for the same
      // times at the walk pace, E as a door toggle. Each `shot` gives the web pose for the image comparison.
      r.legs = {};
      for (const leg of legs) {
        const yaw = leg.yawDeg * Math.PI / 180, row = r.legs[leg.name] = [];
        for (const [x, z] of leg.open ?? []) { const d = near(x, z); if (!d.isOpen) d.toggle(); }
        tick(150);
        p.spawn(leg.x, leg.z, yaw); tick(20);
        for (const step of leg.steps) {
          if (step[0] === 'W' || step[0] === 'S') {
            for (let i = 0; i < step[1] * 60; i++) { A.camera.rotation.set(0, yaw, 0, 'YXZ'); p.keys = new Set(['Key' + step[0]]); p.update(dt); for (const d of doors) d.update?.(dt); }
            tick(12);
          } else if (step[0] === 'E') { const d = near(...step[1]); d.toggle(); tick(150); }
          else row.push({ shot: step[1], feet: feet() });
        }
      }
      return r;
    }, legs);
    const check = (ok, name, data) => { pass &&= !!ok; console.log(`${ok ? 'PASS' : 'FAIL'} ${name} ${JSON.stringify(data)}`); };
    check(result.patioDoor.heldShut, 'the shut patio door holds the player', result.patioDoor);
    for (const w of result.l1007) check(w.arrived, `L1007 route: ${w.label}`, w.feet);
    for (const [name, s] of Object.entries(result.stuck)) check(s, `${name} stops the player`, s);
    check(result.l1004.direct.every((w) => w.arrived), 'straight from the street to L1004', result.l1004.direct);
    check(result.portik.arrived, 'straight from the street to the portik', result.portik);
    check(!result.entranceHedge.arrived && result.entranceHedge.feet[2] < -3.4, 'the remaining entrance hedge still stops the player', result.entranceHedge);
    check(result.l1004.way.every((w) => w.arrived), 'START along the street, through the existing strip opening, to L1004', result.l1004.way.map((w) => w.feet));
    check(result.l1004.heldShut, "L1004's shut front door holds the player", result.l1004.held.feet);
    check(result.l1004.walkedIn, 'open, the player walks 1 m into L1004', result.l1004.inside.feet);
    for (const w of result.campus) check(w.arrived, `schoolyard: ${w.label}`, w.feet);
    for (const [name, row] of Object.entries(result.legs)) console.log(`LEG ${name} ${row.map((r) => r.shot + ' ' + JSON.stringify(r.feet)).join(' | ')}`);
    check(!errors.length, 'no page errors', errors);
    fs.mkdirSync(out, { recursive: true });
    fs.writeFileSync(path.join(out, 'web-routes-result.json'), JSON.stringify({ base, pass, ...result, errors }, null, 1) + '\n');
  } finally { await browser.close(); }
  if (!pass) process.exitCode = 1;
})().catch((e) => { console.error(e); process.exitCode = 1; });
