// #3559: the cats' butterflies, the wand's and the collection's, close up with open and folded wings, and what they cost. Serve the checkout, then:
//   PLAYWRIGHT_MODULE=… tools/browsertest.sh node tools/butterfly3559browser.cjs http://127.0.0.1:8137 OUT.jpg
const { launch } = require('./testkit.cjs');
const fs = require('node:fs');
const [origin, out] = process.argv.slice(2);
(async () => {
  const browser = await launch(), errors = [];
  try {
    const page = await browser.newPage({ viewport: { width: 1500, height: 900 } }); page.on('pageerror', (e) => errors.push(e.message));
    page.on('console', (m) => { if (m.type() === 'error' && !/favicon|404/.test(m.text())) errors.push(m.text().slice(0, 600)); });
    await page.goto(origin + '/tools/butterflyrealism.html'); await page.waitForFunction(() => window.butterfly1925?.ready, null, { timeout: 60000 }).catch((e) => { throw Error(errors.join('\n') || e.message); });
    const r = await page.evaluate(async () => {
      const v = butterfly1925, { T, scene, camera, renderer: R } = v, w = 480, h = 340, c = document.createElement('canvas'), g = c.getContext('2d'), fails = [], cost = {}; let n = 0;
      c.width = 4 * w; c.height = 2 * h; R.setSize(w, h); camera.aspect = w / h; camera.fov = 30; camera.updateProjectionMatrix();
      const draw = () => { scene.updateMatrixWorld(true); R.render(scene, camera); return { ...R.info.render }; };
      const keep = () => { draw(); g.drawImage(R.domElement, (n % 4) * w, Math.floor(n / 4) * h, w, h); n++; };
      const cost1 = (name, o) => { const a = draw(); o.visible = false; const b = draw(); o.visible = true; cost[name] = [a.calls - b.calls, a.triangles - b.triangles]; if (!(a.calls - b.calls)) fails.push(name + ' is not drawn'); };
      const near = (o, d, up = .7, round = 2.4) => { const y = o.rotation.y + round; camera.position.copy(o.position).add(new T.Vector3(Math.sin(y) * d, d * up, Math.cos(y) * d)); camera.lookAt(o.position); };
      const box = (o) => new T.Box3().setFromObject(o, true).getSize(new T.Vector3());
      for (const i of [0, 1]) {
        const b = v.ambient(i, 0).bfMesh, closed = box(b); near(b, .42); keep();
        v.ambient(i, Math.PI / 32); const open = box(b); near(b, .42); keep(); cost1(i ? 'orange' : 'yellow', b);
        if (!(open.y < closed.y * .6)) fails.push(`the wings do not move: ${closed.toArray()} ${open.toArray()}`); // closed: up; open: flat
        if (Math.hypot(open.x, open.z) < .15 || Math.hypot(open.x, open.z) > .24) fails.push('size ' + open.toArray());
      }
      const f = v.magic(1); camera.position.set(0, .95, .7); camera.lookAt(0, .88, 0); keep(); cost1('3 magic', f.mesh); camera.position.set(.05, .9, .45); camera.lookAt(0, .87, .05); keep();
      for (let i = 0; i < 18; i++) f.spawn(v.hit, 0xff7ad0); f.update(.5); if (f.live !== 12) fails.push('pool ' + f.live); f.update(40); if (f.mesh.visible || f.live) fails.push('they stay after their time');
      v.cats.cats.forEach((q) => { q.group.visible = false; q.bfMesh.visible = false; });
      for (const id of ['butterfly:orange', 'butterfly:magic']) {
        const { registry } = await import('/src/bestiary.js'), m = await v.createBestiaryModel(registry.get(id).model), s = new T.Box3().setFromObject(m.object), size = s.getSize(new T.Vector3()).length(), mid = s.getCenter(new T.Vector3());
        m.object.position.sub(mid).add(new T.Vector3(0, 2, 0)); scene.add(m.object); camera.position.set(size * .5, 2 + size * 1.1, size * 1.2); camera.lookAt(0, 2, 0); keep(); scene.remove(m.object); m.dispose();
      }
      return { image: c.toDataURL('image/jpeg', .9).split(',')[1], cost, fails };
    });
    fs.writeFileSync(out, Buffer.from(r.image, 'base64')); console.log(JSON.stringify(r.cost)); errors.push(...r.fails);
  } finally { await browser.close(); }
  console.log(errors.length ? 'FAIL ' + errors.join('\n') : 'OK'); process.exitCode = errors.length ? 1 : 0;
})();
