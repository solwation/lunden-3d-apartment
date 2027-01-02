// #3598. node tools/pasture3598browser.cjs ORIGIN OUT
const assert = require('node:assert/strict');
const fs = require('node:fs'), path = require('node:path');
const [origin, out] = process.argv.slice(2);
const three = path.join(__dirname, '../node_modules/three/');
(async () => {
  fs.mkdirSync(out, { recursive: true });
  const browser = await require('./testkit.cjs').launch();
  try {
    const page = await browser.newPage({ viewport: { width: 960, height: 600 } }), errors = [];
    page.on('pageerror', e => errors.push(e.message));
    page.setDefaultTimeout(180000);
    await page.route('https://cdn.jsdelivr.net/npm/three@*/**', r => r.fulfill({ path: three + new URL(r.request().url()).pathname.split(/three@[^/]+\//)[1] }));
    await page.route('**/src/bootstrap.js*', r => r.fulfill({ contentType: 'text/javascript', body: '// Only the paddock.' }));
    await page.goto(origin);
    const result = await page.evaluate(async () => {
      const T = await import('three'), { Paddock } = await import('/src/paddock.js');
      const { centre } = await import('/src/paddockgeo.js'), { PADDOCK: P } = await import('/src/config.js');
      document.body.replaceChildren();
      document.body.style.margin = '0';
      const scene = new T.Scene(), camera = new T.PerspectiveCamera(54, 1.6, .1, 500);
      camera.position.set(centre.x, 1.7, centre.z + 60);
      scene.background = new T.Color(0xa6cde8);
      const sun = new T.DirectionalLight(0xfff0d7, 2.2);
      sun.position.set(-20, 45, 28);
      scene.add(sun, new T.HemisphereLight(0xfffaff, 0x859666, 1.65));
      const ground = new T.Mesh(new T.PlaneGeometry(440, 440).rotateX(-Math.PI / 2), new T.MeshStandardMaterial({ color: 0x66833c }));
      ground.position.set(centre.x, -.005, centre.z);
      scene.add(ground);
      const p = new Paddock({ scene, camera, ground: () => 0 });
      const { map } = p.gm;
      const stats = () => {
        let n = 0, lo = 0, hi = 0;
        map.bytes.forEach((v, k) => {
          if (!p.inside(map.x0 + (k % map.width + .5) * map.cell, map.z0 + (Math.floor(k / map.width) + .5) * map.cell)) return;
          n++; if (v / 255 < .3) lo++; if (v / 255 > .8) hi++;
        });
        return { lo: lo / n, hi: hi / n };
      };
      const start = stats();
      const animal = p.ponies[0], e = P.grass.reach * animal.scale;
      const [x, z] = p.waypoints.filter(([x, z]) => p.grassAt(x + e, z) > .99)
        .sort((a, b) => Math.hypot(a[0] - centre.x, a[1] - centre.z) - Math.hypot(b[0] - centre.x, b[1] - centre.z))[0];
      Object.assign(animal, { x, z, yaw: Math.PI / 2, state: 'graze', left: 100, goal: null, target: null });
      const before = p.grassAt(x + e, z);
      p.snowy = false;
      for (let i = 0; i < 180; i++) p.stepPony(animal, 0, 1 / 30);
      const after = p.grassAt(x + e, z);
      p.saveGrass();
      const saved = map.bytes.slice();
      map.load(new Uint8Array(saved.length).fill(255));
      const restored = p.loadGrass() && saved.every((b, i) => map.bytes[i] === b);
      p.uploadGrass();
      p.write(1 / 30);
      p.mesh.visible = p.grass.visible = true;
      const renderer = new T.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true });
      renderer.setSize(960, 600);
      document.body.appendChild(renderer.domElement);
      camera.position.set(animal.x + 1.4, 1.25, animal.z + 4.1);
      camera.lookAt(animal.x + .25, .6, animal.z);
      renderer.render(scene, camera);
      const triangles = p.grass.geometry.attributes.position.count * p.grass.count / 3;
      const now = map.bytes.reduce((a, b) => a + b, 0);
      p.gm.real -= 18 * 60e3;
      p.growGrass(1);
      const grew = map.bytes.reduce((a, b) => a + b, 0) > now;
      p.gm.real -= 72 * 3600e3;
      p.growGrass(1);
      const tall = map.bytes.every(v => v === 255);
      p.snowy = true;
      p.update(0);
      const hidden = !p.grass.visible;
      p.snowy = false;
      p.update(0);
      return { start, before, after, restored, triangles, grew, tall, hidden, visible: p.grass.visible };
    });
    console.log(result);
    await page.screenshot({ path: path.join(out, 'bete.png') });
    assert.ok(result.before > .9 && result.after < .4);
    assert.ok(result.start.lo > .05 && result.start.hi > .4);
    assert.ok(result.restored && result.grew && result.tall && result.hidden && result.visible);
    assert.ok(result.triangles > 2000 && result.triangles < 50000);
    const patrol = await page.evaluate(async () => {
      const { ponyPatrol } = await import('/tools/unreal-engine/export-paddock-ponies.js');
      const { grass } = ponyPatrol();
      const mask = grass.tufts.filter((_, i) => i % 6 === 5);
      return { count: grass.count, length: mask.length, min: Math.min(...mask), max: Math.max(...mask) };
    });
    console.log(patrol);
    assert.equal(patrol.count, patrol.length);
    assert.ok(patrol.min >= 0 && patrol.min < .3 && patrol.max === 1);
    assert.deepEqual(errors, []);
  } finally { await browser.close(); }
})().catch(e => { console.error(e); process.exitCode = 1; });
