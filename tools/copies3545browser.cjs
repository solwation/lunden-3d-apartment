// #3545: copies of furniture. PLAYWRIGHT_MODULE=… node tools/copies3545browser.cjs http://localhost:8137 OUT [function|kinds|phone]
// function: a copy in hand, cancelled, placed, its own colour and light, reload, put away, out again on the other floor, thrown away, restore all.
// kinds: every piece of furniture in the home is copied, placed, put away and thrown away, and nothing of it is left behind.
// phone: the view over everything and the buttons on a small screen; the cost of many copies.
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const path = require('path'), fs = require('fs'), three = path.join(__dirname, '../node_modules/three/');
const [game = 'http://localhost:8137', out = '/tmp/copies3545', only] = process.argv.slice(2);
let failed = 0;
const check = (ok, msg, extra) => { console.log(`${ok ? 'PASS' : 'FAIL'} ${msg}${extra === undefined ? '' : ` — ${JSON.stringify(extra)}`}`); if (!ok) failed++; };
async function open(browser, size, query, extra = {}) {
  const ctx = await browser.newContext({ viewport: size, ...extra }), page = await ctx.newPage();
  page.on('pageerror', (e) => check(false, 'no page error', e.stack.slice(0, 400)));
  page.on('console', (m) => { if (m.type() === 'error' && /Shader|WebGL/.test(m.text())) check(false, 'no shader error', m.text().slice(0, 300)); });
  if (fs.existsSync(three)) await ctx.route('https://cdn.jsdelivr.net/npm/three@*/**', (r) => r.fulfill({ path: three + new URL(r.request().url()).pathname.split(/three@[^/]+\//)[1] }));
  page.start = async () => {
    await page.goto(`${game}/?test=lazy&shot&freeze&month=6&day=15&time=14&mess=0&weather=clear&${query}`, { waitUntil: 'commit' });
    await page.waitForFunction(() => window.__app?.rearrange?.pieces.length > 50 && window.__app.ready !== false, null, { timeout: 120000 });
    await page.evaluate(() => {
      const R = window.R = __app.rearrange; clearInterval(R.timer); R.url = null; R.unlocked = true; document.getElementById('arm').hidden = true; R.enable(true);
      window.piece = (t, level) => R.pieces.find((p) => p.item.type === t && !p.copyOf && (level === undefined || p.level === level));
      // put what is in hand `dx`, `dz` beside where the piece it is like stands
      window.put = async (like, dx = 0, dz = 0) => { like.object.updateWorldMatrix(true, false); const m = like.object.matrixWorld.clone(); m.elements[12] += dx; m.elements[14] += dz; R.candidate = m; R.valid = true; return R.confirm(); };
    });
  };
  await page.start();
  return page;
}
async function functions(browser) {
  const p = await open(browser, { width: 1100, height: 700 }, 'at=3.8,10.0,0,0,0');
  const first = await p.evaluate(async () => {
    const chair = piece('sofa'), n = R.pieces.length, segs = () => __app.world.levels[0].segments.length, before = segs();
    await R.setShape(chair, chair.object.userData.variant.form.encode({ ...chair.object.userData.variant.form.decode('original'), width: 2.4 }));
    await (async () => { if (R.beginConfig(chair)) { R.configure('textile', 'upholstery-olive'); await R.confirmConfig(); } })();
    const made = R.duplicate(chair), inHand = R.selected?.piece, ghost = R.ghost.children.length; R.cancel();
    const gone = R.pieces.length === n && !inHand.object.parent && segs() === before;
    R.duplicate(chair); const ok = await put(chair, -1, 1), copy = R.pieces[R.pieces.length - 1], v = copy.object.userData.variant;
    const width = (q) => q.object.userData.footprint.reduce((w, r) => Math.max(w, r.x1), -9), cloth = (q) => q.object.userData.materialSurfaces.find((s) => s.id === 'textile').choice;
    const seat = __app.world.furnitureTargets.filter((t) => t.kind === 'rest' && t.pickable === copy.object);
    window.copyId = copy.id;
    return { made, ghost, gone, ok, said: R.message, id: copy.id, shape: v.choice === chair.object.userData.variant.choice, width: [width(copy), width(chair)], cloth: [cloth(copy), cloth(chair)], seats: seat.length, dx: seat[0]?.spots[0].pos.x - chair.object.userData.interact.spots[0].pos.x, more: segs() - before, shown: copy.object.visible };
  });
  check(first.made && first.ghost > 0 && first.gone, 'a copy is in hand; cancelled, nothing of it is left', first);
  check(first.ok && first.id.startsWith('f-copy-1-sofa') && first.shown && first.more > 0, 'put down, it stands there and takes room', first.said);
  check(first.shape && first.width[0] === first.width[1] && first.cloth[0] === 'upholstery-olive' && first.cloth[1] === 'upholstery-olive', 'it looks like the one it was made from', [first.width, first.cloth]);
  check(first.seats === 1 && Math.abs(first.dx + 1) < 0.01, 'and can be sat on where it stands', first.dx);
  const lamp = await p.evaluate(async () => {
    const L = __app.lights, source = piece('floorlamp'), count = () => [L.floorLamps.length, L.wash.entries.length, L.wash.uniforms.uLampCount?.value ?? Object.entries(L.wash.uniforms).find(([k]) => k.startsWith('uLampCount'))?.[1].value], before = count();
    R.duplicate(source); await put(source, 0.8, 0); const copy = R.pieces[R.pieces.length - 1], f = L.floorLamps.find((x) => x.spec.object === copy.object || (() => { let o = x.spec.object; while (o && o !== copy.object) o = o.parent; return !!o; })());
    const own = L.floorLamps.find((x) => x !== f && (() => { let o = x.spec.object; while (o && o !== source.object) o = o.parent; return !!o; })());
    own.set(false); f.set(true); L.update?.(0.1, __app.camera, 0);
    const x = f.room.lamps[0].pos.x - own.room.lamps[0].pos.x, after = count(); window.lampId = copy.id;
    return { before, after, on: [f.isOpen, own.isOpen], x };
  });
  check(lamp.after.every((n, i) => n > lamp.before[i]) && lamp.on[0] && !lamp.on[1] && Math.abs(lamp.x - 0.8) < 0.01, 'a copied lamp has a switch and a light of its own', lamp);
  const other = await p.evaluate(async () => { // the original changes, the copy does not
    const chair = piece('sofa'); await R.restoreOriginal(chair); R.beginConfig(chair); R.configure('textile', 'original'); await R.confirmConfig();
    const copy = R.byId.get(copyId); return [chair.object.userData.variant.choice, copy.object.userData.variant.choice, copy.object.userData.materialSurfaces.find((s) => s.id === 'textile').choice];
  });
  check(other[0] === 'original' && other[1] !== 'original' && other[2] === 'upholstery-olive', 'each keeps its own choices', other);
  await p.start();
  const again = await p.evaluate(() => { const copies = R.pieces.filter((q) => q.copyOf); return copies.map((q) => [q.id, q.object.visible, q.stored, q.object.userData.variant?.choice, q.object.userData.materialSurfaces?.find((s) => s.id === 'textile')?.choice]); });
  check(again.length === 2 && again.every((c) => c[1] && !c[2]) && again.some((c) => c[3] !== 'original' && c[4] === 'upholstery-olive'), 'both are there after a reload', again);
  const moved = await p.evaluate(async () => {
    const copy = R.pieces.find((q) => q.copyOf && q.item.type === 'sofa'), id = copy.id, original = await R.discard(piece('sofa')), early = await R.discard(copy);
    await R.store(copy); const away = copy.stored && !copy.object.visible;
    __app.player.level = 1; __app.player.pos.set(3, __app.world.levels[1].floor ?? 2.9, 7); const took = R.take(copy), now = R.selected?.piece; const m = now.object.matrixWorld.clone(); m.elements[12] = 3; m.elements[14] = 7; R.candidate = m; R.valid = true; const ok = await R.confirm();
    const up = R.byId.get(id); const r = { original, early, away, took, ok, level: up.level, count: R.pieces.filter((q) => q.id === id).length, y: up.object.matrixWorld.elements[13], foot: __app.world.furniture.footprints[1].length, cloth: up.object.userData.materialSurfaces.find((s) => s.id === 'textile').choice };
    await R.store(up); r.gone = await R.discard(up); r.left = [!!R.byId.get(id), id in R.state.pieces, id in (R.state.materials ?? {}), !!up.object.parent]; r.said = R.message;
    return r;
  });
  check(!moved.original && !moved.early, 'an original cannot be thrown away, nor a copy that stands out');
  check(moved.away && moved.took && moved.ok && moved.level === 1 && moved.count === 1 && moved.y > 2 && moved.cloth === 'upholstery-olive', 'a copy from Förrådet can be put on the other floor', moved);
  check(moved.gone && moved.left.every((x) => !x), 'thrown away it is gone everywhere', [moved.left, moved.said]);
  const race = await p.evaluate(async () => { // somebody else made a copy with the same number while this one was in hand
    const table = piece('coffeetable'); R.duplicate(table); const id = R.selected.piece.id, write = R.write, theirs = structuredClone(R.state); theirs.revision++; theirs.pieces[id] = { pos: [2, 0, 10], quat: [0, 0, 0, 1], revision: theirs.revision }; let n = 0;
    R.write = async function (moves, extra) { if (n++ === 0) { this.pending = theirs; throw Error('conflict'); } this.state = theirs; return write.call(this, moves, extra); };
    const ok = await put(table, 0, 1.2); R.write = write; R.state = { ...R.state }; R.apply({ ...structuredClone(R.state), revision: R.state.revision });
    return { ok, ids: R.pieces.filter((q) => q.copyOf?.item.type === 'coffeetable').map((q) => q.id.slice(0, 9)), all: R.pieces.filter((q) => q.copyOf?.item.type === 'coffeetable').every((q) => R.byId.get(q.id) === q && q.object.visible) };
  });
  check(race.ok && race.ids.length === 2 && new Set(race.ids).size === 2 && race.all, 'two players who copy at once both keep theirs', race);
  const all = await p.evaluate(async () => { const ok = await R.restoreAll(), c = R.pieces.filter((q) => q.copyOf); return [ok, c.length, c.every((q) => q.stored && !q.object.visible), R.pieces.filter((q) => !q.copyOf).every((q) => !!q.stored === !!q.item.stored)]; });
  check(all[0] && all[1] === 3 && all[2] && all[3], 'restoring everything puts the copies in Förrådet', all);
}
async function kinds(browser) {
  const p = await open(browser, { width: 900, height: 600 }, 'at=3.8,10.0,0,0,0');
  const r = await p.evaluate(async () => {
    const W = __app.world, L = __app.lights, f = W.furniture, meshes = () => { let n = 0; __app.scene.traverse((o) => { if (o.isMesh) n++; }); return n; };
    const state = () => ({ pieces: R.pieces.length, targets: W.furnitureTargets.length, surfaces: [f.surfaces.length, W.cupSurfaces.length, f.rearrangeSurfaces.length], lamps: [W.lamps.length, L.floorLamps.length, L.wash.entries.length, L.screens.length], group: f.object.children.length, things: __app.holdables?.length, meshes: meshes(), segs: W.levels.map((l) => l.segments.length) });
    const start = JSON.stringify(state()), seen = new Set(), out = [];
    for (const source of R.pieces.slice()) {
      const type = source.item.type; if (seen.has(type + (source.item.style ?? '') + !!source.holdable?.pot) || source.copyOf || !source.object.visible) continue; seen.add(type + (source.item.style ?? '') + !!source.holdable?.pot);
      const line = { type }; out.push(line);
      if (!R.copyable(source)) { line.no = true; continue; }
      const at = source.object.getWorldPosition(source.object.position.clone()); __app.player.level = source.level; __app.player.pos.set(at.x, W.levels[source.level].floor ?? 0, at.z);
      const t = performance.now(); try {
        line.made = R.duplicate(source); line.ms = Math.round(performance.now() - t);
        if (!line.made) { line.why = R.message; continue; }
        line.ok = await put(source, 0.05, 0.05); const copy = R.pieces.at(-1); line.shown = copy.copyOf === source && copy.object.visible; if (!line.ok) { line.why = R.message; continue; }
        const size = (o) => { const b = new (source.home.constructor === Object ? Object : window.__THREE?.Box3 ?? class {})(); return b; }; void size;
        const count = (o) => { let n = 0; o.traverse((m) => { if (m.isMesh && m.userData.surface === undefined) n++; }); return n; }; line.parts = [count(source.object), count(copy.object)];
        await R.store(copy); line.away = !copy.object.visible; line.gone = await R.discard(copy); if (!line.gone) line.why = R.message;
      } catch (e) { line.error = e.stack.slice(0, 300); R.saving = false; R.cancel(); }
    }
    return { out, start, end: JSON.stringify(state()) };
  });
  for (const l of r.out) if (!l.no && !(l.made && l.ok && l.shown && l.away && l.gone)) check(false, `${l.type} can be copied`, l);
  check(r.out.filter((l) => l.gone).length > 40, 'kinds copied, placed, put away and thrown away', r.out.filter((l) => l.gone).length);
  check(r.out.filter((l) => l.no).every((l) => ['basketholder', 'xmastree'].includes(l.type)), 'only the one-of-a-kind things cannot', r.out.filter((l) => l.no).map((l) => l.type));
  check(r.start === r.end, 'nothing is left behind', r.start === r.end ? undefined : [r.start, r.end]);
  console.log('parts that differ:', JSON.stringify(r.out.filter((l) => l.parts && l.parts[0] !== l.parts[1]).map((l) => [l.type, ...l.parts])), 'slowest:', JSON.stringify(r.out.filter((l) => l.ms > 60).map((l) => [l.type, l.ms])));
}
async function phone(browser) {
  const p = await open(browser, { width: 844, height: 390 }, 'at=3.8,10.0,0,0,0&touch', { hasTouch: true, isMobile: true, deviceScaleFactor: 2 });
  await p.evaluate(() => { document.getElementById('hud').hidden = false; document.querySelectorAll('[role=dialog]').forEach((d) => { d.hidden = true; }); });
  const many = await p.evaluate(async () => {
    const t = performance.now(); for (let i = 0; i < 12; i++) { const s = piece(['armchair', 'sofa', 'floorlamp', 'painting', 'rug', 'palm'][i % 6]); R.duplicate(s); await put(s, 0.4 + i * 0.1, 0.3); } const ms = Math.round(performance.now() - t);
    const c = R.pieces.filter((q) => q.copyOf); await R.store(c[0]); await R.store(piece('coffeetable')); return { ms, n: c.length };
  });
  check(many.n === 12, 'a dozen copies', many);
  await p.evaluate(() => document.getElementById('rearrange-storage').click());
  await p.waitForFunction(() => document.querySelectorAll('.storage-grid canvas').length >= 8, null, { timeout: 30000 });
  const view = await p.evaluate(() => { const cards = [...document.querySelectorAll('.storage-grid article')], box = (e) => e.getBoundingClientRect(); return { cards: cards.length, out: cards.filter((c) => c.querySelector('i')).length, pictures: document.querySelectorAll('.storage-grid canvas').length, count: document.querySelector('.storage-count').textContent, first: cards[0].innerText, many: cards.filter((c) => / st, /.test(c.innerText)).map((c) => c.innerText.replace(/\n/g, ' · ')).slice(0, 4), fits: cards.every((c) => c.scrollWidth <= c.clientWidth + 1 && [...c.children].every((e) => e.scrollWidth <= e.clientWidth + 1)), small: cards.some((c) => [...c.querySelectorAll('button')].some((b) => box(b).height < 34)) }; });
  check(view.cards > 60 && view.pictures < view.cards && view.fits && !view.small, 'everything in the home is there, pictures as they come into view', view);
  await p.screenshot({ path: `${out}/forradet-telefon.png` });
  await p.evaluate(() => document.querySelector('.storage-toggle').click());
  const hidden = await p.evaluate(() => [document.querySelectorAll('.storage-grid article').length, document.querySelector('.storage-toggle').textContent]);
  check(hidden[0] === 2 && hidden[1] === 'Visa utplacerade', 'what stands out can be hidden', hidden);
  const removed = await p.evaluate(async () => { const b = document.querySelector('.storage-remove'); b.click(); const ask = b.textContent, still = R.pieces.filter((q) => q.copyOf).length; b.click(); await new Promise((f) => setTimeout(f, 300)); return [ask, still, R.pieces.filter((q) => q.copyOf).length, document.querySelectorAll('.storage-grid article').length, document.querySelector('.storage-count').textContent]; });
  check(removed[0].startsWith('Säker') && removed[1] === 12 && removed[2] === 11 && removed[3] === 1, 'a copy is thrown away after a second press', removed);
  const from = await p.evaluate(() => { document.querySelector('.storage-toggle').click(); const card = [...document.querySelectorAll('.storage-grid article')].find((c) => /Soffan/.test(c.innerText)); card.querySelector('.storage-copy').click(); const s = R.selected; const r = [document.getElementById('storage-view').hidden, !!s?.copy, document.getElementById('rearrange-copy').hidden, document.getElementById('rearrange-store').hidden]; return r; });
  check(from[0] && from[1] && from[2] && from[3], 'a copy is made straight from the view', from);
  await p.waitForTimeout(300); await p.screenshot({ path: `${out}/kopia-i-handen-telefon.png` });
}
(async () => {
  fs.mkdirSync(out, { recursive: true });
  const browser = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
  try { for (const [name, run] of Object.entries({ function: functions, kinds, phone })) if (!only || only === name) await run(browser); } catch (e) { check(false, 'the test runs to its end', e.stack.slice(0, 600)); }
  await browser.close(); console.log(failed ? `${failed} FAILED` : 'ALL PASS'); process.exit(failed ? 1 : 0);
})();
