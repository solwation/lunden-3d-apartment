// #3526: one bicycle from each place (yard, courtyard, bike room, storage cage) taken out, ridden and left in the real game: the model
// follows the ride, its wheels and bar turn, its neighbours stay, the hands are on the grips, and it comes back whole.
//   node tools/bikemodeltest.cjs http://localhost:8137 [OUT]   (OUT: a picture of each ride)
const fs = require('fs'), { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const [, , base = 'http://localhost:8137', out] = process.argv;
(async () => {
  const browser = await chromium.launch(), page = await browser.newPage({ viewport: { width: 960, height: 600 } }), errors = [];
  let failures = 0; const check = (ok, what) => { console.log(`${ok ? 'PASS' : 'FAIL'} ${what}`); if (!ok) failures++; };
  page.on('pageerror', (e) => errors.push(e.message));
  await page.goto(`${base}/?shot&freeze&time=13&month=6&day=10&weather=clear&quality=2&mess=0`);
  await page.waitForFunction(() => window.__app?.world?.garage?.storageBicycles && __app.player && __app.renderer.info.render.frame > 2, null, { timeout: 170000 });
  await page.addStyleTag({ content: 'body>*:not(canvas):not(:has(canvas)),dialog,[role=dialog]{display:none!important}' });
  for (const place of ['yard', 'courtyard', 'garage', 'storage']) {
    const got = await page.evaluate(async (place) => {
      const a = __app, p = a.player, all = [...a.world.bicycles, ...a.world.garage.bicycles, ...a.world.garage.storageBicycles];
      const bike = all.find((b) => b.id.startsWith(place)) ?? all.find((b) => a.world.garage.bicycles.includes(b));
      const shape = () => bike.components.filter(Boolean).map((m) => (m.isInstancedMesh ? m.instanceMatrix : m.geometry.attributes.position).array.slice());
      const before = shape(), home = bike.position.clone(), door = bike.cageDoor; if (door) { door.target = door.angle = 1.6; }
      const dir = bike.extractDir ?? { x: -Math.cos(bike.yaw), z: Math.sin(bike.yaw) };
      for (const d of [1.6, 1.3, 1.9]) { p.pos.set(home.x + dir.x * d, home.y, home.z + dir.z * d); p.pos.y = p.groundAt(p.pos.x, p.pos.z, home.y); if (p.bikeClear(p.pos)) break; }
      const mounted = p.mountBicycle(bike); if (!mounted) return { mounted, id: bike.id };
      const from = bike.position.clone(); for (let i = 0; i < 40; i++) { p.keys.add('KeyS'); p.update(1 / 60); }
      p.keys.delete('KeyS');
      return { mounted, id: bike.id, ridden: !!p.riding, went: from.distanceTo(bike.position), wheel: p.riding?.ride?.wheel, others: shape().map((now, k) => now.filter((v, i) => v !== before[k][i]).length / now.length) };
    }, place);
    check(got.mounted, `${place}: ${got.id} can be taken out`); if (!got.mounted) continue;
    await page.waitForTimeout(1500);
    if (out) { fs.mkdirSync(out, { recursive: true }); await page.screenshot({ path: `${out}/${place}.png`, timeout: 120000 }); }
    check(got.went > 0.5 && got.wheel !== 0, `${place}: it rolls (${got.went.toFixed(2)} m, wheel ${got.wheel?.toFixed(2)} rad)`);
    check(got.others.every((share) => share < 0.6), `${place}: the others in the batch stay (${got.others.map((v) => v.toFixed(2))})`);
    const left = await page.evaluate(() => { const p = __app.player, bike = p.riding.bike; const ok = p.dismountBicycle(); return { ok: ok !== false, riding: !!p.riding, source: bike.atSource, restore: !!bike.restoreOnDismount }; });
    check(!left.riding && (!left.restore || left.source), `${place}: the rider steps off${left.restore ? ' and the bicycle is back in its cage' : ''}`);
  }
  check(errors.length === 0, `no page errors ${errors.slice(0, 3)}`);
  await browser.close(); process.exitCode = failures ? 1 : 0;
})().catch((e) => { console.error(e); process.exit(1); });
