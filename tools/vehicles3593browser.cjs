// #3593: two real apps through a local Worker (node cloudflare/dev.mjs PORT): an e-scooter, a bicycle and the jetpack left by one player stand at
// the same place for the other, are gone from the old place while ridden, have one rider at a time, and a late joiner (a phone) gets the same.
// KINDS=scooter- : that kind only, without the jetpack and the race; KINDS=jetpack : only the jetpack. Nobody stands still long enough to be
// disconnected (GHOSTS.idleMs) except where that is what is checked.
// PLAYWRIGHT_MODULE=… BROWSERTEST_MEM=7G tools/browsertest.sh node tools/vehicles3593browser.cjs GAME WORKER [OUT]
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright'), fs = require('node:fs');
const [game = 'http://localhost:8791', worker = 'http://localhost:8792', out] = process.argv.slice(2);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
let bad = 0; const check = (ok, label, d = '') => { console.log(ok ? 'PASS' : 'FAIL', label, d === '' ? '' : JSON.stringify(d)); if (!ok) bad++; };
(async () => {
  const errors = [], open = async (name, ctx) => {
    const b = await chromium.launch({ executablePath: process.env.CHROME_PATH, args: ['--no-sandbox', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
    const p = await (await b.newContext(ctx)).newPage(); p.setDefaultTimeout(240000); p.on('pageerror', (e) => errors.push(`${name}: ${e.message}`));
    await p.addInitScript((n) => { localStorage.setItem('lunden.name', n); sessionStorage.setItem('lunden.nameSkipped', '1'); }, name);
    await p.goto(`${game}/?shot&quality=1&time=12&month=6&cloud=${encodeURIComponent(worker)}`, { waitUntil: 'commit' });
    await p.waitForFunction(() => window.__app?.renderer && window.__ghosts);
    await p.evaluate(() => { const a = window.__app; a.showOverlay(false); if (a.rest.active) a.standUp();
      window.__awake = true; setInterval(() => { if (window.__awake) window.__ghosts.lastMove = performance.now(); }, 1000);
      window.__at = (id) => { if (id === 'jetpack') { const m = a.jetpack.model; return m.visible ? [...m.position.toArray(), m.rotation.y, 0] : null; }
        const b = a.world.bicycles.find((x) => x.id === id); return !b || b.position.y < -50 || b.ridden ? null : [...b.position.toArray(), b.yaw, b.pitch ?? 0]; };
      window.__ride = (id) => { const pl = a.player, b = a.world.bicycles.find((x) => x.id === id); pl.spawn(b.position.x - 1.2, b.position.z, 0); pl.pos.y = b.position.y; a.step(0); return pl.mountBicycle(b); };
      window.__go = (n = 60) => { const pl = a.player; for (const [y, k] of [[1, n], [0, 90]]) { pl.analog.y = y; for (let i = 0; i < k; i++) pl.update(1 / 30); } }; });
    return { b, p };
  };
  const near = (p, q) => !!p && !!q && p.every((v, i) => Math.abs(i === 3 ? Math.sin((v - q[i]) / 2) : v - q[i]) < 0.02);
  const same = async (x, y, id, want = null) => { let p, q; for (let i = 0; i < 60; i++) { p = await x.evaluate((i) => window.__at(i), id); q = await y.evaluate((i) => window.__at(i), id); if (want === 'taken' ? !q : near(p, q)) break; await sleep(250); } return { rider: p, other: q }; };
  const shot = async (p, name, at) => { if (!out) return; fs.mkdirSync(out, { recursive: true });
    await p.evaluate((at) => { const a = window.__app; a.player.spawn(at[0] + 0.3, at[2] - 2.6, Math.PI); a.step(0); }, at); await sleep(2500);
    for (let i = 0; i < 120; i++) { if (await p.evaluate(() => [...window.__ghosts.others.values()].every((g) => { let f = null; g.avatar.object.traverse((o) => { if (o.name === 'person') f = o; }); return f?.visible; }))) break; await sleep(500); } // (the figures are built in slices)
    const d = await p.evaluate(() => { const a = window.__app; a.player.camera.rotation.x = -0.25; for (let i = 0; i < 4; i++) a.frame(0.016); return a.renderer.domElement.toDataURL('image/jpeg', 0.85); }); fs.writeFileSync(`${out}/${name}.jpg`, Buffer.from(d.split(',')[1], 'base64')); };
  const A = await open('Sarah', { viewport: { width: 640, height: 400 } }), B = await open('Betraktare', { viewport: { width: 960, height: 600 } });
  let C = null; const a = A.p, b = B.p;
  try {
    await b.waitForFunction(() => window.__ghosts.others.size === 1);
    const re = fs.readFileSync(`${__dirname}/../src/config.js`, 'utf8').match(/id: '(\^\(jetpack.*)' };/)?.[1].replaceAll('\\\\', '\\');
    const ids = await b.evaluate(() => window.__app.world.bicycles.map((x) => x.id));
    check(!!re && new Set(ids).size === ids.length && ids.every((i) => new RegExp(re).test(i)), 'every vehicle has an id of its own that the room accepts', { n: ids.length, bad: ids.filter((i) => !re || !new RegExp(re).test(i)) });
    const left = {};
    for (const kind of (process.env.KINDS || 'scooter-,yard-,garage-').split(',').filter((k) => k !== 'jetpack')) {
      let id = null; for (const i of ids.filter((x) => x.startsWith(kind)).slice(0, 8)) if (await a.evaluate((i) => window.__ride(i), i)) { id = i; break; }
      if (!id) { check(false, `a ${kind} vehicle could be mounted`); continue; }
      let s = await same(a, b, id, 'taken'); check(!s.other, `${id}: ridden, gone from its old place for the other`, s);
      await a.evaluate(() => window.__go()); await sleep(600);
      if (kind === 'scooter-') { const r = await b.evaluate((i) => { const b = window.__app.world.bicycles.find((x) => x.id === i); return window.__app.player.mountBicycle(b); }, id); check(!r, 'the other cannot mount it meanwhile'); }
      if (kind === 'scooter-') await b.evaluate((p) => { const pl = window.__app.player; pl.spawn(p[0], p[2], 0); pl.pos.y = p[1]; }, await a.evaluate(() => window.__app.player.pos.toArray())); // (the other stands right there)
      await a.evaluate(() => window.__app.player.dismountBicycle());
      s = await same(a, b, id); check(near(s.rider, s.other), `${id}: left at the same place for the other`, s); left[id] = s.rider;
      if (kind === 'scooter-') {
        const out = await b.evaluate((p) => { const a = window.__app, pl = a.player; pl.spawn(p[0], p[2], 0); pl.pos.y = p[1]; pl.analog.y = 1; for (let i = 0; i < 60; i++) pl.update(1 / 30); pl.analog.y = 0; return Math.hypot(pl.pos.x - p[0], pl.pos.z - p[2]); }, s.rider); check(out > 0.6, 'one it was left on top of can walk away', out); await shot(b, 'left-desktop', s.rider); }
    }
    if (!process.env.KINDS || process.env.KINDS === 'jetpack') {
    const by = Object.values(left)[0] ?? await a.evaluate(() => window.__at('scooter-0'));
    await a.evaluate((p) => { const x = window.__app; x.player.spawn(p[0] + 2, p[2], 0); x.step(0); x.jetpack.putOn(); }, by);
    let s = await same(a, b, 'jetpack', 'taken'); check(!s.other, 'the jetpack: worn, gone from its hook', s);
    await a.evaluate(() => window.__app.jetpack.takeOff()); s = await same(a, b, 'jetpack'); check(near(s.rider, s.other), 'the jetpack: stood down at the same place', s); 
    await a.evaluate(() => window.__app.jetpack.putOn()); await same(a, b, 'jetpack', 'taken'); // left at once after a teleport, before the room has the new state
    const far = await a.evaluate((p) => { const x = window.__app; x.player.spawn(p[0] + 2, p[2], 0); x.player.pos.y = p[1]; x.step(0); x.jetpack.takeOff(); return window.__at('jetpack'); }, Object.values(left).at(-1) ?? by.map((v, i) => v + (i === 2 ? 12 : 0)));
    s = await same(a, b, 'jetpack'); check(!!far && near(s.rider, far) && near(s.rider, s.other), 'the jetpack: left right after a teleport, at the same place', { ...s, connected: await b.evaluate(() => window.__ghosts.connected) }); left.jetpack = s.rider;
    // the other stands still so long that they are disconnected while it is worn: at home there until they move again, then where it was left
    const hook = await b.evaluate(() => { const h = window.__app.jetpack.home; return [h.x, h.y, h.z]; });
    await a.evaluate(() => window.__app.jetpack.putOn()); await same(a, b, 'jetpack', 'taken');
    await b.evaluate(() => { window.__awake = false; window.__ghosts.lastMove = -Infinity; }); await b.waitForFunction(() => !window.__ghosts.connected && window.__at('jetpack'));
    await a.evaluate(() => window.__app.jetpack.takeOff()); await sleep(1500); const idle = await b.evaluate(() => window.__at('jetpack'));
    await b.evaluate(() => { window.__awake = true; }); await b.waitForFunction(() => window.__ghosts.connected); s = await same(a, b, 'jetpack');
    check(near(idle.slice(0, 3), hook) && near(s.rider, s.other), 'the jetpack: one who was disconnected for standing still has it at home, and at the same place when back', { idle, ...s }); left.jetpack = s.rider;
    }
    if (!process.env.KINDS) {
    const compiled = await b.evaluate(async () => { // a garage bicycle never touched here, left beside us by another player: nothing new to compile
      const A = window.__app, i = A.world.bicycles.find((x) => x.id.startsWith('garage-') && x.atSource), p = i.position, n = () => A.renderer.info.programs.length, turn = () => { for (let k = 0; k < 3; k++) A.frame(0.016); };
      A.player.spawn(p.x - 2.5, p.z, -Math.PI / 2); A.player.pos.y = p.y; A.step(0); let was = -1; for (let k = 0; k < 20 && was !== n(); k++) { was = n(); turn(); await new Promise((r) => setTimeout(r, 300)); }
      const m = A.garage?.object ?? i.detachedGroup.parent; was = n(); A.vehicleSync.vehicles.get(i.id).stand({ x: p.x - 1, y: p.y, z: p.z }, i.yaw, 0); turn(); return { before: was, after: n(), drawn: i.detachedGroup.visible && m.visible }; });
    check(compiled.before === compiled.after && compiled.drawn, 'a vehicle left here compiles no shader program', compiled);
    const id = Object.keys(left)[0]; // both at once: the last mount loses
    await Promise.all([a, b].map((p) => p.evaluate((i) => window.__ride(i), id))); let r; for (let i = 0; i < 240; i++) { await sleep(250); r = await Promise.all([a, b].map((p) => p.evaluate(() => window.__app.player.riding?.bike.id ?? null))); if (r.filter(Boolean).length === 1) break; }
    check(r.filter(Boolean).length === 1, 'both mounted it at once: one keeps it', r);
    const winner = r[0] ? a : b, other = r[0] ? b : a;
    await winner.evaluate(() => { window.__go(20); }); const last = await winner.evaluate(() => window.__app.player.pos.toArray());
    await other.waitForFunction((p) => [...window.__ghosts.others.values()].some((g) => g.lastP && Math.hypot(g.lastP[0] - p[0], g.lastP[2] - p[2]) < 0.05), last); // (the room has its place)
    await (r[0] ? A : B).b.close(); // the rider vanishes
    let at; for (let i = 0; i < 60; i++) { at = await other.evaluate((i) => window.__at(i), id); if (at) break; await sleep(250); }
    check(!!at && Math.hypot(at[0] - last[0], at[2] - last[2]) < 0.1, 'the rider vanished: it stands where they were', { at, last }); left[id] = at;
    }
    if (process.env.KINDS) await A.b.close();
    C = await open('Sen', { viewport: { width: 390, height: 844 }, deviceScaleFactor: 1, isMobile: true, hasTouch: true }); await C.p.waitForFunction(() => window.__ghosts.connected); await sleep(1000);
    const has = await C.p.evaluate(() => window.__app.world.bicycles.length);
    for (const [i, p] of Object.entries(left)) { const q = await C.p.evaluate((i) => window.__at(i), i); check(near(p, q), `a late phone has ${i} at the same place`, { p, q, has }); }
    await shot(C.p, 'late-phone', Object.values(left)[0]);
    check(!errors.length, 'no page errors', errors);
  } finally { for (const x of [A, B, C]) await x?.b.close().catch(() => {}); }
  process.exit(bad ? 1 : 0);
})().catch((e) => { console.log(e); process.exit(2); });
