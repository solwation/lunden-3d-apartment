// #3578: glasses and bottles in the oak cabinets, in the game. PLAYWRIGHT_MODULE=… tools/browsertest.sh node tools/showcase3578browser.cjs http://127.0.0.1:8137 OUT
// BESTÅ is put away above a TONSTAD: what stood in it stands behind TONSTAD's glass, after a reload too, and goes back with BESTÅ. With the doors open
// a bottle is taken from a shelf and put on another with E; with them shut the door is in the way.
const { launch } = require('./testkit.cjs');
const path = require('path'), fs = require('fs'), three = path.join(__dirname, '../node_modules/three/');
const [game, out] = process.argv.slice(2); fs.mkdirSync(out, { recursive: true });
let failed = 0;
const check = (ok, msg, extra) => { console.log(`${ok ? 'PASS' : 'FAIL'} ${msg}${extra === undefined ? '' : ` — ${JSON.stringify(extra)}`}`); if (!ok) failed++; };
(async () => {
  const browser = await launch();
  try {
    const ctx = await browser.newContext({ viewport: { width: 1000, height: 700 } }), page = await ctx.newPage(); page.on('pageerror', (e) => check(false, 'no page error', e.message.slice(0, 200)));
    await ctx.addInitScript(() => sessionStorage.setItem('lunden.nameSkipped', '1')); await ctx.route('https://cdn.jsdelivr.net/npm/three@*/**', (r) => r.fulfill({ path: three + new URL(r.request().url()).pathname.split(/three@[^/]+\//)[1] }));
    const start = async () => {
      await page.goto(`${game}/?test=lazy&shot&freeze&month=6&day=15&time=14&mess=0&weather=clear&at=3.8,10.0,0,0,0`, { waitUntil: 'commit' });
      await page.waitForFunction(() => window.__app?.rearrange?.pieces && window.__app.heldItem, null, { timeout: 300000, polling: 500 });
      await page.evaluate(async () => {
        const a = __app, R = a.rearrange, T = await import('three'); a.renderer.setAnimationLoop(null); a.showOverlay(false); a.touch.enabled = true; clearInterval(R.timer); R.url = null;
        const at = (h) => { h.model.updateWorldMatrix(true, false); return h.model.matrixWorld.elements.slice(12, 15); }, piece = (t) => R.pieces.find((p) => p.item.type === t);
        window.S = { a, R, T, at, besta: piece('besta'), ton: piece('tonstad'), mine: R.belongs.get(piece('besta')).filter((h) => h.kind === 'glass' || h.drink),
          step(n = 24) { for (let i = 0; i < n; i++) a.step(1 / 60); },
          set(list) { const pieces = { ...R.state.pieces }; let n = R.state.revision; for (const [p, m, stored] of list) { const q = new T.Quaternion(), pos = new T.Vector3(); m.decompose(pos, q, new T.Vector3()); pieces[p.id] = { revision: ++n, pos: pos.toArray(), quat: q.toArray(), stored }; } R.apply({ ...R.state, revision: n, pieces }); a.scene.updateMatrixWorld(true); },
          inside() { // how many stand on a shelf behind the glass, and how many on the top
            const s = a.world.furniture.surfaces.filter((m) => { for (let o = m; o; o = o.parent) if (o === S.ton.object) return true; return false; }).map((m) => ({ b: new T.Box3().setFromObject(m), glass: !!m.userData.showcase }));
            const on = (h, f) => s.some((q) => { const [x, y, z] = at(h); return f(q) && Math.abs(y - q.b.max.y) < .03 && x >= q.b.min.x - .01 && x <= q.b.max.x + .01 && z >= q.b.min.z - .01 && z <= q.b.max.z + .01; });
            return [S.mine.filter((h) => on(h, (q) => q.glass)).length, S.mine.filter((h) => on(h, (q) => !q.glass)).length, S.mine.length]; },
          look(p, from, free) { // (`free`: the camera at `from`, for a picture; else the visitor stands there)
            a.player.spawn(from[0], from[2], 0); a.player.crouch = false; S.step(6); if (free) a.camera.position.set(...from); const d = new T.Vector3(...p).sub(a.camera.position); a.camera.rotation.set(Math.atan2(d.y, Math.hypot(d.x, d.z)), Math.atan2(-d.x, -d.z), 0, 'YXZ'); a.camera.updateMatrixWorld(true); },
          shot() { a.scene.updateMatrixWorld(true); a.renderer.render(a.scene, a.camera); a.renderer.render(a.scene, a.camera); return a.renderer.domElement.toDataURL('image/jpeg', .9).split(',')[1]; } };
      });
    };
    const keep = async (name) => fs.writeFileSync(path.join(out, name), Buffer.from(await page.evaluate(() => S.shot()), 'base64'));
    await start();
    const before = await page.evaluate(() => { S.was = S.mine.map((h) => h.model.matrixWorld.clone()); return S.mine.length; }); check(before === 18, 'BESTÅ has 12 glasses and 6 bottles', before);
    const moved = await page.evaluate(() => {
      const { T, besta, ton } = S, m = besta.object.matrixWorld.clone(), wall = new T.Vector3().setFromMatrixPosition(m), f = new T.Vector3(0, 0, 1).transformDirection(m);
      S.out = [f.x, 0, f.z]; const at = wall.clone().addScaledVector(f, .2); at.y = 0; S.place = new T.Matrix4().compose(at, new T.Quaternion().setFromRotationMatrix(m), new T.Vector3(1, 1, 1));
      S.set([[ton, S.place, false], [besta, m, true]]); const c = ton.object.localToWorld(new T.Vector3(0, .65, 0)), e = c.clone().addScaledVector(f, 2.1); S.look(c.toArray(), [e.x, 1.5, e.z], true); return S.inside();
    });
    check(moved[0] === 18 && moved[1] === 0, 'put away above TONSTAD: everything stands behind the glass, nothing on top', moved); await keep('1-bakom-glaset.jpg');
    const use = await page.evaluate(() => {
      const { a, T, ton, R } = S, doors = ton.object.userData.targets.filter((t) => t.object.userData.kind === 'glass'), bottle = S.mine.find((h) => h.drink && Math.abs(ton.object.worldToLocal(new T.Vector3(...S.at(h))).x) > .05), r = {};
      const eye = (p, back = .75) => { const e = new T.Vector3(...p).addScaledVector(new T.Vector3(...S.out), back); return [e.x, 1.25, e.z]; }, aim = (p) => { S.look(p, eye(p)); S.step(12); return a.focus().focused; };
      const mid = (h) => { const p = S.at(h); p[1] += .1; return p; };
      let f = aim(mid(bottle)); r.shut = doors.includes(f) || [f?.name, a.camera.position.toArray(), a.camera.rotation.toArray(), mid(bottle)]; const side = Math.sign(ton.object.worldToLocal(new T.Vector3(...S.at(bottle))).x);
      const door = doors.includes(f) ? f : doors[0]; door.toggle(); for (let i = 0; i < 120; i++) door.update(1 / 60); S.step(2);
      f = aim(mid(bottle)); r.take = f?.item === bottle || f?.name; if (f?.item === bottle) a.use(f); r.held = a.heldItem() === bottle;
      const shelves = a.world.furniture.surfaces.filter((m) => m.userData.showcase && m.parent === ton.object), s = shelves.map((m) => new T.Box3().setFromObject(m)).sort((p, q) => p.max.y - q.max.y)[1], local = ton.object.worldToLocal(new T.Vector3(...S.at(bottle))); S.local = local.toArray();
      const spot = ton.object.localToWorld(new T.Vector3(side * .2, 0, .12)); spot.y = s.max.y; f = aim(spot.toArray()); r.place = [f?.kind, f?.name]; if (f?.kind === 'place') a.use(f); S.step(3); r.putY = +(S.at(bottle)[1] - s.max.y).toFixed(3); r.placed = bottle.placed && !a.heldItem();
      if (a.heldItem()) a.heldItem().putBack(); S.bottle = bottle; return r;
    });
    check(use.shut === true, 'with the doors shut E is the door', use.shut); check(use.take === true && use.held, 'with the door open the bottle is taken from its shelf', use.take);
    check(use.place[0] === 'place' && use.placed && Math.abs(use.putY) < .01, 'and put down on another shelf', use); await keep('2-dorren-oppen.jpg');
    const wood = await page.evaluate(() => { // behind a wooden door, and the way it was before when that is shut
      const { a, T, ton } = S, b = S.bottle, doors = ton.object.userData.targets.filter((t) => t.object.userData.kind === 'wood'), d = doors[0], r = {}; b.take(); S.step(2);
      const shelf = a.world.furniture.surfaces.filter((m) => m.parent === ton.object && !m.userData.showcase).map((m) => { const q = new T.Box3().setFromObject(m), c = ton.object.worldToLocal(q.getCenter(new T.Vector3())); return { q, c }; }).filter(({ q, c }) => q.max.y < 1 && Math.sign(c.x) === Math.sign(ton.object.worldToLocal(d.object.getWorldPosition(new T.Vector3())).x)).sort((p, q) => q.q.max.y - p.q.max.y)[0];
      const at = (dx) => { const p = ton.object.localToWorld(new T.Vector3(shelf.c.x + dx, 0, .12)); p.y = shelf.q.max.y; return p; }, aim = (p) => { const e = p.clone().addScaledVector(new T.Vector3(...S.out), .75); S.look(p.toArray(), [e.x, 1.25, e.z]); S.step(12); return a.focus().focused; };
      r.shut = aim(at(0))?.kind; for (const x of doors) { if (Math.sign(ton.object.worldToLocal(x.object.getWorldPosition(new T.Vector3())).x) === Math.sign(shelf.c.x)) { x.toggle(); for (let i = 0; i < 120; i++) x.update(1 / 60); break; } } S.step(2);
      for (const dx of [-.2, .2, 0]) { const f = aim(at(dx)); r.open = f?.kind; if (f?.kind === 'place') { a.use(f); break; } } S.step(2); r.put = b.placed; if (a.heldItem()) b.putBack(); return r;
    });
    check(wood.shut !== 'place' && wood.open === 'place' && wood.put, 'a wooden door the same way', wood);
    await page.evaluate(() => { S.bottle.take(); S.bottle.putBack(); S.step(2); }); await start(); await page.evaluate(() => S.step(4)); const again = await page.evaluate(() => S.inside()); check(again[0] === 18, 'after a reload they still stand there', again);
    const back = await page.evaluate(() => { const { T, besta, ton, R } = S, m = new T.Matrix4().compose(new T.Vector3(...R.state.pieces[besta.id].pos), new T.Quaternion(...R.state.pieces[besta.id].quat), new T.Vector3(1, 1, 1)), inv = m.clone().invert(); S.set([[besta, m, false]]); return S.mine.map((h) => { const p = new T.Vector3(...S.at(h)).applyMatrix4(inv); return [+p.x.toFixed(3), +p.y.toFixed(3), +p.z.toFixed(3)]; }); });
    await page.evaluate(() => localStorage.removeItem('lunden.furniture.layout')); await start(); const first = await page.evaluate(() => { const inv = S.besta.object.matrixWorld.clone().invert(); return S.mine.map((h) => { const p = new S.T.Vector3(...S.at(h)).applyMatrix4(inv); return [+p.x.toFixed(3), +p.y.toFixed(3), +p.z.toFixed(3)]; }); });
    const off = Math.max(...back.map((p, i) => Math.hypot(...p.map((v, k) => v - first[i][k])))); check(off < .003, 'taken out again, BESTÅ has them where they were', off);
  } finally { await browser.close(); }
  console.log(failed ? `${failed} FAILED` : 'ALL PASS'); process.exitCode = failed ? 1 : 0;
})().catch((e) => { console.error(e.message); process.exitCode = 1; });
