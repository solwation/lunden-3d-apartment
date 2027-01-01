// #3561: the cloth colours and patterns of Konfigurera. node tools/colours3561browser.cjs http://localhost:8137 OUT
// Every choice can be put on a rug, a curtain, a sofa, bedlinen, a towel and the lamp shade; what is saved is there after a reload;
// the list stands under its headings and fits a phone.
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const path = require('path'), fs = require('fs'), three = path.join(__dirname, '../node_modules/three/');
const [game = 'http://localhost:8137', out = '/tmp/colours3561'] = process.argv.slice(2);
let failed = 0;
const check = (ok, msg, extra) => { console.log(`${ok ? 'PASS' : 'FAIL'} ${msg}${extra === undefined ? '' : ` — ${JSON.stringify(extra)}`}`); if (!ok) failed++; };
async function open(browser, size, extra = {}) {
  const ctx = await browser.newContext({ viewport: size, serviceWorkers: 'block', ...extra }), p = await ctx.newPage();
  p.on('pageerror', (e) => check(false, 'no page error', e.stack.slice(0, 400)));
  if (fs.existsSync(three)) await ctx.route('https://cdn.jsdelivr.net/npm/three@*/**', (r) => r.fulfill({ path: three + new URL(r.request().url()).pathname.split(/three@[^/]+\//)[1] }));
  p.start = async () => {
    await p.goto(`${game}/?test=lazy&shot&freeze&month=6&day=15&time=14&mess=0&weather=clear&curtains=0.6&at=3.8,10.0,0,0,0`, { waitUntil: 'commit' });
    await p.waitForFunction(() => window.__app?.rearrange?.pieces.length > 50, null, { timeout: 200000 });
    await p.evaluate(() => { const R = window.R = __app.rearrange; clearInterval(R.timer); R.url = null; R.unlocked = true; document.getElementById('arm').hidden = true; document.getElementById('player-skip')?.click(); R.enable(true); });
  };
  await p.start(); return p;
}
(async () => {
  fs.mkdirSync(out, { recursive: true });
  const browser = await chromium.launch({ args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
  const p = await open(browser, { width: 1100, height: 760 });
  const tried = await p.evaluate(async () => {
    const M = await import('./src/materialcatalog.js'), rows = [];
    const look = (m) => { // what the cloth's picture holds: its colours, or the plain colour
      const c = m.map?.image; if (!c?.getContext || !c.width) return m.color.getHexString();
      const d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data, seen = new Set(); for (let i = 0; i < d.length; i += 4 * 37) seen.add((d[i] >> 5) * 64 + (d[i + 1] >> 5) * 8 + (d[i + 2] >> 5)); return [...seen].sort().join();
    };
    for (const [what, p] of [['rug', R.materialPieces.find((q) => q.item.type === 'rug')], ['curtain', R.materialPieces.find((q) => q.item.type === 'curtain')], ['sofa', R.byId.get(R.pieces.find((q) => q.item.type === 'sofa').id)],
      ['linen', R.pieces.find((q) => q.item.type === 'daybed')], ['towel', R.pieces.find((q) => q.item.type === 'towelhooks')], ['lamp', R.pieces.find((q) => ['tubelamp','dani'].includes(q.item.type))]]) {
      const s = p?.object.userData.materialSurfaces?.find((q) => q.category !== 'lugg'); if (!s) { rows.push([what, 'missing']); continue; }
      const list = M.materialChoices(s.category ?? 'matta', p.id).filter((c) => c.id !== 'original' && !c.image), bad = [], looks = new Set();
      for (const c of list) {
        if (!M.validMaterialChoice(p.id, s.id, c.id)) bad.push(`${c.id} refused`);
        s.apply(c.id); if (s.choice !== c.id) bad.push(`${c.id} not on`);
      }
      s.apply('original'); rows.push([what, list.length, bad]);
    }
    return rows;
  });
  check(tried.every((r) => r[1] >= 45 && !r[2].length), 'every choice can be put on every kind of cloth', tried);
  const lace = await p.evaluate(async () => { const M = await import('./src/materialcatalog.js'); const C = __app.world.blinds.curtains.find((c) => c.spec.lace); return M.materialChoices('gardin', C.spec.materialId).filter((c) => c.pattern).length; });
  check(lace === 0, 'lace is only dyed');
  const saved = await p.evaluate(async () => {
    const say = []; for (const [type, surface, id] of [['rug', 'textile', 'rug-rainbow'], ['sofa', 'textile', 'upholstery-petrol']]) { const q = R.pieces.find((x) => x.item.type === type); say.push(R.beginConfig(q), R.configure(surface, id), await R.confirmConfig()); } return say;
  });
  await p.start();
  const kept = await p.evaluate(() => ['rug', 'sofa'].map((t) => R.pieces.find((x) => x.item.type === t).object.userData.materialSurfaces.find((s) => s.id === 'textile').choice));
  check(saved.every(Boolean) && kept.join() === 'rug-rainbow,upholstery-petrol', 'saved and there after a reload', [saved, kept]);
  const view = async (page, file) => {
    await page.evaluate(() => { const q = R.pieces.find((x) => x.item.type === 'sofa'); __app.showConfigure(true, q); __app.configureView.draw(); });
    await page.waitForTimeout(1500);
    const r = await page.evaluate(() => { const v = document.getElementById('configure-view'), b = [...v.querySelectorAll('.configure-swatches button')]; return { open: !v.hidden, heads: [...v.querySelectorAll('.configure-materials h3')].map((h) => h.textContent), n: b.length, cut: b.filter((x) => x.scrollWidth > x.clientWidth + 1).map((x) => x.textContent), wide: v.scrollWidth > innerWidth }; });
    await page.evaluate(() => document.querySelector('.configure-materials').scrollIntoView()); await page.waitForTimeout(500); await page.screenshot({ path: `${out}/${file}.png`, timeout: 300000 }); return r;
  };
  const wide = await view(p, 'farger-dator'); check(wide.open && wide.heads.join() === 'Neutrala,Färger,Mönster' && !wide.cut.length && !wide.wide, 'three headings, every name fits', wide);
  for (const [i, [type, id, name]] of [['sofa', 'upholstery-navydots'], ['rug', 'rug-zigzag'], ['rug', 'rug-rainbow'], ['daybed', 'upholstery-gingham'], ['armchair', 'upholstery-sun'], ['armchair', 'upholstery-coralstripe']].entries()) {
    await p.evaluate(([type, id]) => { const q = R.pieces.find((x) => x.item.type === type), V = __app.configureView; __app.showConfigure(false); __app.showConfigure(true, q); for (const s of q.object.userData.materialSurfaces.filter((s) => s.category !== 'lugg' && (type === 'daybed' || s.id === 'textile'))) R.configure(s.id, id); V.touched(); V.draw(); }, [type, id]);
    await p.locator('#configure-view canvas').screenshot({ path: `${out}/prov-${i}.png`, timeout: 300000 });
  }
  const phone = await open(browser, { width: 844, height: 390 }, { isMobile: true, hasTouch: true });
  const small = await view(phone, 'farger-telefon'); check(small.open && !small.cut.length && !small.wide, 'also on a phone', small);
  await browser.close(); console.log(failed ? `${failed} FAILED` : 'ALL PASS'); process.exit(failed ? 1 : 0);
})();
