// #3481: Förrådet. PLAYWRIGHT_MODULE=… node tools/storage3481browser.cjs http://localhost:8137 OUT [function|phone|heap|new]
// function: put away (with what stands on it), what falls, no collision/target/light/sound, the view, take out, cancel, place, reload,
// restore all. heap: everything put away, on a phone's budget: the heap stays in the cage, off the door, and looks the same twice.
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const path = require('path'), fs = require('fs'), three = path.join(__dirname, '../node_modules/three/');
const [game = 'http://localhost:8137', out = '/tmp/storage3481', only] = process.argv.slice(2);
let failed = 0;
const check = (ok, msg, extra) => { console.log(`${ok ? 'PASS' : 'FAIL'} ${msg}${extra === undefined ? '' : ` — ${JSON.stringify(extra)}`}`); if (!ok) failed++; };
async function open(browser, size, query, extra = {}) {
  const ctx = await browser.newContext({ viewport: size, ...extra }), page = await ctx.newPage();
  page.on('pageerror', (e) => check(false, 'no page error', e.message.slice(0, 200)));
  if (fs.existsSync(three)) await ctx.route('https://cdn.jsdelivr.net/npm/three@*/**', (r) => r.fulfill({ path: three + new URL(r.request().url()).pathname.split(/three@[^/]+\//)[1] }));
  page.start = async () => { await page.goto(`${game}/?test=lazy&shot&freeze&month=6&day=15&time=14&mess=0&weather=clear&${query}`, { waitUntil: 'commit' }); await page.waitForFunction(() => window.__app?.rearrange?.pieces && window.__app.renderer && window.__app.world?.garage?.pile, null, { timeout: 90000 }); };
  await page.start();
  await page.evaluate(() => { const R = __app.rearrange; clearInterval(R.timer); R.url = null; R.unlocked = true; R.enable(true); window.piece = (t) => R.pieces.find((p) => p.item.type === t); window.openStore = () => { document.getElementById('rearrange-storage').click(); const b = document.querySelector('.storage-toggle'); if (b.textContent.startsWith('Dölj')) b.click(); }; }); // (only what is put away, #3545)
  return page;
}
async function functions(browser) {
  const p = await open(browser, { width: 1100, height: 700 }, 'at=3.8,10.0,0,0,0');
  const first = await p.evaluate(async () => {
    const R = __app.rearrange, W = __app.world, table = piece('coffeetable'), tv = piece('tv'), segs = () => W.levels[0].segments.length;
    const loose = R.looseOn(table), y = loose.map((h) => { h.model.updateWorldMatrix(true, false); return h.model.matrixWorld.elements[13]; }), before = segs();
    const target = W.furnitureTargets.find((t) => t.kind === 'tv' && within(t.pickable, tv.object)); function within(o, r) { for (; o; o = o.parent) if (o === r) return true; return false; }
    if (!target.isOpen) target.toggle();
    const ok = await R.store(table); const fallen = loose.map((h, i) => { h.model.updateWorldMatrix(true, false); return y[i] - h.model.matrixWorld.elements[13]; });
    const bench = await R.store(piece('byas')), said = R.message;
    return { ok, loose: loose.length, fallen, shown: loose.every((h) => h.model.visible), before, after: segs(), hidden: !table.object.visible, bench, said, tvStored: tv.stored, tvOn: target.isOpen, list: R.storedPieces().map((q) => q.name) };
  });
  check(first.ok && first.hidden && first.after < first.before, 'a table put away takes no room', [first.before, first.after]);
  check(first.loose > 0 && first.shown && first.fallen.every((d) => d > 0.1), 'what lay on it lies lower, still there', first.fallen.map((d) => +d.toFixed(2)));
  check(first.bench && first.tvStored && !first.tvOn && first.list.includes('TV:n'), 'the TV follows its bench and is off', first.said);
  await p.evaluate(() => openStore());
  await p.waitForFunction(() => document.querySelectorAll('.storage-grid canvas').length === 11, null, { timeout: 20000 });
  check(await p.evaluate(() => [...document.querySelectorAll('.storage-grid canvas')].every((c) => { const d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data; let n = 0; for (let i = 3; i < d.length; i += 4) if (d[i] > 200) n++; return n > 1000; })), 'every picture shows something');
  await p.keyboard.press('Escape');
  check(await p.evaluate(() => document.getElementById('storage-view').hidden), 'Escape closes the view');
  const took = await p.evaluate(async () => {
    const R = __app.rearrange, table = piece('coffeetable'); document.getElementById('arm').hidden = true; if (!R.enabled) R.enable(true);
    openStore(); document.querySelector(`[data-piece="${table.id}"]`).click();
    const inHand = R.selected?.piece === table && document.getElementById('storage-view').hidden && R.ghost.children.length > 0; R.cancel();
    const back = table.stored && !table.object.visible && R.storedPieces().includes(table);
    R.take(table); const pose = table.object.matrixWorld.clone(); pose.elements[12] -= 0.6; R.candidate = pose; R.valid = true; const placed = await R.confirm();
    table.object.updateWorldMatrix(true, false);
    return { inHand, back, placed, out: !table.stored && table.object.visible, x: +(table.object.matrixWorld.elements[12] - pose.elements[12]).toFixed(4), away: R.storedPieces().length };
  });
  check(took.inHand, 'a press on a thing puts it in hand', took); check(took.back, 'cancelled, it is still in Förrådet');
  check(took.placed && took.out && took.x === 0 && took.away === 10, 'placed, it stands in the new spot');
  const lamp = await p.evaluate(async () => { const R = __app.rearrange, q = piece('pendant'); await R.store(q); const off = q.pendant.lamps.every((l) => l.away); R.take(q); const pose = q.object.matrixWorld.clone(); R.candidate = pose; R.valid = true; await R.confirm(); return [off, q.pendant.lamps.every((l) => !l.away)]; });
  check(lamp[0] && lamp[1], 'a ceiling lamp takes its light along both ways', lamp);
  await p.start();
  const again = await p.evaluate(() => { const R = __app.rearrange; clearInterval(R.timer); window.piece = (t) => R.pieces.find((q) => q.item.type === t); return { list: R.storedPieces().map((q) => q.name), seen: piece('byas').object.visible }; });
  check(again.list.length === 10 && !again.seen, 'still there after a reload', again);
  const all = await p.evaluate(async () => { const R = __app.rearrange; R.url = null; R.unlocked = true; R.enable(true); const ok = await R.restoreAll(); return [ok, R.storedPieces().length, piece('byas').object.visible, piece('tv').object.visible]; });
  check(all[0] && all[1] === 8 && all[2] && all[3], 'restoring everything leaves only what lies there from the start', all);
}
/** #3543, #3544: what lies there from the start, on both floors. `out`/new-*.png are its pictures. */
async function fresh(browser) {
  const p = await open(browser, { width: 1100, height: 700 }, 'at=1.75,1.9,20,-22,0');
  const start = await p.evaluate(() => { const R = __app.rearrange; return { names: R.storedPieces().map((q) => q.name), hidden: R.storedPieces().every((q) => !q.object.visible), inWay: __app.world.furniture.footprints[0].filter((q) => Math.abs(q[0][0] - 1.45) < 0.7 && q[0][1] > 9.2 && q[0][1] < 11.6).length }; });
  check(['bokhyllan', 'det vita skrivbordet', 'skrivbordsstolen'].every((n) => start.names.includes(n)) && start.hidden && !start.inWay, 'the three pieces lie in Förrådet from the start and take no room', start);
  for (const [level, at] of [[1, [4.0, 1.9]], [0, [1.5, 10.4]]]) {
    const r = await p.evaluate(async ([level, [x, z]]) => {
      const R = __app.rearrange, P = __app.player, out = [], floor = level ? 3.25 : 0; P.pos.set(x, floor, z + 1.1); P.level = level;
      for (const [t, dx] of [['plaindesk', 0], ['laiva', 0.3], ['deskchair', -0.3]]) {
        const q = piece(t); if (!q.stored) await R.store(q);
        __app.camera.position.set(x + dx, floor + 1.62, z + 1.1); __app.camera.lookAt(x + dx, floor, z + (t === 'deskchair' ? 0.25 : 0)); __app.camera.updateMatrixWorld();
        const took = R.take(q); R.update(); const valid = R.valid, ok = valid && await R.confirm(); q.object.updateWorldMatrix(true, false);
        const seat = q.object.userData.interact;
        out.push({ t, took, ok, stored: q.stored, level: q.level, shown: q.object.visible, y: +q.object.matrixWorld.elements[13].toFixed(3), foot: __app.world.furniture.footprints[level].length, seat: seat && [seat.level, ...seat.spots[0].pos.toArray().map((v) => +v.toFixed(2))], tops: R.supports(q).length, why: R.message });
      }
      return out;
    }, [level, at]);
    check(r.every((q) => q.took && q.ok && !q.stored && q.shown && q.level === level && Math.abs(q.y - (level ? 3.25 : 0)) < 0.03) && r[2].seat[0] === level && Math.abs(r[2].seat[2] - r[2].y - 0.4 - 0.7) < 0.35, `all three can stand on floor ${level}`, r);
  }
  // #3564, #3566, #3569–#3571: the oak cabinets, with every door and drawer
  for (const level of [0, 1]) {
    const r = await p.evaluate(async (level) => {
      const R = __app.rearrange, P = __app.player, out = [], floor = level ? 3.25 : 0, V = P.pos.constructor; P.level = level;
      for (const t of ['tonstad', 'alsted', 'anjavitrin', 'anjaskank', 'paula']) {
        const q = piece(t); if (!q.stored) await R.store(q);
        const took = R.take(q); let ok = false;
        for (const [x, z] of level ? [[4.0, 1.9], [4.4, 2.2], [1.4, 1.9], [4.2, 9.6], [1.5, 9.5], [4.4, 7]] : [[1.5, 10.4], [1.9, 9.8], [2.4, 10.6], [3, 9.6], [2.2, 6.5]]) {
          P.pos.set(x, floor, z + 1.1); __app.camera.position.set(x, floor + 1.62, z + 1.1); __app.camera.lookAt(x, floor, z); __app.camera.updateMatrixWorld(); R.update();
          if (R.valid && await R.confirm()) { ok = true; break; }
        }
        q.object.updateWorldMatrix(true, true); const T = q.object.userData.targets, was = T.map((d) => d.object.matrix.elements.join());
        for (const d of T) { d.toggle(); d.update(9); d.object.updateMatrix(); }
        const moved = T.every((d, i) => d.object.matrix.elements.join() !== was[i]); for (const d of T) { d.toggle(); d.update(9); d.object.updateMatrix(); }
        out.push({ t, took, ok, level: q.level, y: +q.object.matrixWorld.elements[13].toFixed(2), parts: T.length, moved, shut: T.every((d) => d.t === 0), tops: R.supports(q).length, why: R.message }); await R.store(q);
      }
      return out;
    }, level);
    check(r.every((q) => q.took && q.ok && q.level === level && q.moved && q.shut && q.tops) && r.map((q) => q.parts).join() === '6,3,2,2,5', `the five cabinets can stand on floor ${level} and open`, r);
  }
  const all = await p.evaluate(async () => { const R = __app.rearrange, ok = await R.restoreAll(); return [ok, R.storedPieces().map((q) => q.name), R.storedPieces().every((q) => !q.object.visible && q.level === q.homeLevel)]; });
  check(all[0] && all[1].length === 8 && all[2], 'restoring everything puts them back in Förrådet', all);
}
async function heaps(browser) {
  const p = await open(browser, { width: 844, height: 390 }, 'at=-3.9,4.3,180,-14,-3&touch', { hasTouch: true, isMobile: true, deviceScaleFactor: 2 });
  console.log('loaded'); const r = await p.evaluate(async () => {
    const R = __app.rearrange, G = __app.world.garage, pile = G.pile, wait = () => new Promise((f) => requestAnimationFrame(f)), times = [];
    const build = async () => { await wait(); for (let i = 0; i < 400; i++) { const t = performance.now(); pile.update(__app.camera); times.push(performance.now() - t); if (pile.shown.length === R.storedPieces().length && !pile.work) break; } };
    const some = R.pieces.filter((q) => ['armchair', 'sofa', 'rug', 'floorlamp', 'painting', 'byas', 'palm'].includes(q.item.type) && !q.stored);
    for (const q of some) if (!q.stored) await R.store(q); await build();
    window.few = pile.shown.length;
    return { few: pile.shown.length, near: pile.group.visible, times: [Math.round(Math.max(...times))] };
  });
  check(r.few > 5 && r.near, 'the heap is drawn when somebody is near', r);
  const shot = async (name, x = -3.35, z = 5.05, yaw = 205, pitch = -14) => { await p.evaluate(([x, z, yaw, pitch]) => { const c = __app.camera; __app.player.pos.x = x; __app.player.pos.z = z; __app.player.yaw = yaw * Math.PI / 180; c.position.set(x, -1.38, z); c.rotation.set(pitch * Math.PI / 180, yaw * Math.PI / 180, 0, 'YXZ'); c.updateMatrixWorld(); const g = __app.world.garage; Object.assign(g.pile.area, { on: true, hold: 99, flickT: 0 }); g.setLevel(g.pile.area, 1); g.pile.update(c); }, [x, z, yaw, pitch]); await p.addStyleTag({ content: '* { visibility: hidden !important; } canvas.lunden-view { visibility: visible !important; }' }); await p.evaluate(() => __app.renderer.domElement.classList.add('lunden-view')); await p.evaluate(() => { __app.testMode.setFull?.(true); for (let i = 0; i < 3; i++) __app.testMode.draw(); }); await p.screenshot({ path: `${out}/${name}.png` }); };
  await shot('hog-nagra');
  const full = await p.evaluate(async () => {
    const R = __app.rearrange, pile = __app.world.garage.pile, wait = () => new Promise((f) => requestAnimationFrame(f));
    const revision = R.state.revision + 1, pieces = { ...R.state.pieces };
    for (const q of R.pieces) { const m = q.object.matrixWorld, P = m.constructor; const pos = [m.elements[12], m.elements[13], m.elements[14]]; pieces[q.id] = { pos, quat: q.object.getWorldQuaternion(q.object.quaternion.clone()).toArray(), revision, stored: true }; }
    R.apply({ ...R.state, revision, pieces });
    await wait(); const T = performance.now(); for (let i = 0; i < 600; i++) { pile.update(__app.camera); if (pile.shown.length === R.storedPieces().length && !pile.work) break; } const ms = Math.round(performance.now() - T);
    const box = () => { let b = null; for (const m of pile.group.children) { m.geometry.computeBoundingBox(); b = b ? b.union(m.geometry.boundingBox) : m.geometry.boundingBox.clone(); } return b; };
    const b = box(), c = __app.world.garage.ourCage, sum = () => pile.group.children.reduce((n, m) => { const a = m.geometry.attributes.position.array; for (let i = 0; i < a.length; i += 97) n = (n * 31 + Math.round(a[i] * 1000)) % 1e9; return n; }, 7);
    const one = sum(), tris = pile.group.children.reduce((n, m) => n + m.geometry.attributes.position.count / 3, 0); pile.key = null;
    for (let i = 0; i < 600; i++) { pile.update(__app.camera); if (pile.key && !pile.work) break; }
    return { ms, n: pile.shown.length, box: [b.min.toArray(), b.max.toArray()].map((v) => v.map((x) => +x.toFixed(2))), cage: [c.x0, c.z0, c.x1, c.z1], floor: __app.world.garage.floorY, tris, draws: pile.group.children.length, same: one === sum() };
  });
  const [lo, hi] = full.box, [x0, z0, x1, z1] = full.cage;
  check(lo[0] > x0 && hi[0] < x1 && lo[2] > z0 + 0.95 && hi[2] < z1 && lo[1] > full.floor - 0.02 && hi[1] < full.floor + 2.2, 'everything at once stays inside the cage, off the door', full);
  check(full.tris < 80000, 'a phone gets a light heap', full.tris); check(full.same, 'the heap lies the same way when it is built again');
  await shot('hog-allt'); await shot('hog-allt-utifran', -3.4, 3.6, 190, -8);
}
async function phone(browser) {
  const p = await open(browser, { width: 844, height: 390 }, 'at=3.8,10.0,0,-15,0&touch', { hasTouch: true, isMobile: true });
  await p.evaluate(() => document.body.classList.add('touch'));
  const seen = () => p.evaluate(() => [...document.querySelectorAll('#rearrange-help button')].filter((b) => b.offsetWidth).map((b) => { const r = b.getBoundingClientRect(); return { id: b.id, text: b.innerText, ok: r.left >= 0 && r.right <= innerWidth && r.top >= 0 && r.bottom <= innerHeight && r.height >= 32 }; }));
  await p.evaluate(async () => { document.getElementById('hud').hidden = false; document.querySelectorAll('[role=dialog]').forEach((d) => { d.hidden = true; }); const R = __app.rearrange; for (const t of ['sofa', 'palm', 'bunk', 'cleaning', 'klk', 'painting', 'pendant', 'bed']) await R.store(piece(t)); openStore(); });
  await p.waitForFunction(() => { // a picture is made when its card comes into view
    const cards = [...document.querySelectorAll('.storage-grid > *')].slice(0, 16), next = cards.find((c) => !c.querySelector('canvas')); next?.scrollIntoView(); return cards.length === 16 && !next;
  }, null, { timeout: 30000, polling: 100 });
  await p.evaluate(() => document.querySelector('.storage-grid > *').scrollIntoView({ block: 'end' }));
  check(await p.evaluate(() => [...document.querySelectorAll('.storage-grid b')].every((b) => b.scrollWidth <= b.clientWidth + 1)), 'every name fits its card'); await p.screenshot({ path: `${out}/forradet-telefon.png` });
  await p.evaluate(() => document.querySelector('#storage-view .dialog-close').click());
  const idle = await seen(); check(idle.some((b) => b.id === 'rearrange-storage' && b.text.includes('(16)')) && idle.every((b) => b.ok), 'the way in is on the screen, with the number', idle);
  await p.evaluate(() => { openStore(); document.querySelector('.storage-grid button').click(); });
  const taken = await seen(); check(taken.some((b) => b.id === 'rearrange-cancel') && !taken.some((b) => b.id === 'rearrange-storage') && taken.every((b) => b.ok), 'a thing taken out can be turned and put back', taken);
  await p.evaluate(() => { const R = __app.rearrange; R.cancel(); R.begin(piece('armchair')); document.getElementById('rearrange-menu').click(); document.getElementById('terminal-close').click(); });
  const held = await seen(); check(held.some((b) => b.id === 'rearrange-store') && held.every((b) => b.ok), 'a held thing can be put away', held);
  await p.screenshot({ path: `${out}/knappar-telefon.png` });
}
(async () => {
  fs.mkdirSync(out, { recursive: true });
  const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH || undefined, args: ['--no-sandbox', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
  try { for (const [name, run] of Object.entries({ function: functions, phone, heap: heaps, new: fresh })) if (!only || only === name) await run(browser); } finally { await browser.close(); }
  console.log(failed ? `FAILED ${failed}` : 'OK storage3481browser'); process.exit(failed ? 1 : 0);
})().catch((e) => { console.log(String(e.stack).slice(0, 700)); process.exit(1); });
