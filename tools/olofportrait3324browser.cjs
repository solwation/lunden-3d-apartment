// #3324. Run under tools/browsertest.sh with the local origin as the first argument.
const assert = require('node:assert/strict');
const kit = require('./testkit.cjs');

(async () => {
  const browser = await kit.launch();
  try {
    for (const tier of ['desktop', 'phone']) {
      const page = await browser.newPage();
      const portraits = [], errors = [];
      page.on('request', req => { if (req.url().includes('olof-portrait-')) portraits.push(new URL(req.url()).pathname); });
      page.on('pageerror', err => errors.push(err.message));
      await page.goto(process.argv[2] + '/tools/verify-avatar-head.html' + (tier === 'phone' ? '?lowmem' : ''));
      await page.waitForFunction(() => window.__ready);
      await page.evaluate(async () => {
        const { sessionStartLook } = await import('/src/olofname.js');
        const winter = sessionStartLook('Olof W', null, 'Olof W', 1);
        const sameLook = { ...winter };
        delete sameLook.olofPortrait;
        H.setLooks([sameLook, winter, sessionStartLook('Olofsson', null, 'Olofsson', 7)]);
      });
      assert.deepEqual(portraits, [], 'hidden figures load no portrait');
      await page.evaluate(() => H.draw('front'));
      await page.waitForFunction(() => H.avatars.every(a => a.portrait), null, {timeout:90000});
      const result = await page.evaluate(async () => {
        const { updatePortrait } = await import('/src/olofportrait.js');
        const [other, a, b] = H.avatars;
        const { face, root, lids, eyes, bodyIndex, originalIndex } = a.portrait;
        const u = a.material.userData.u;
        u.uBlink.value = 1;
        u.uGaze.value.set(.003, .001);
        u.uMouth.value = .8;
        updatePortrait(a);
        H.draw('front');
        const expression = lids.visible && eyes[0].rotation.y !== 0 &&
          face.morphTargetInfluences[face.morphTargetDictionary.speech] === .8 &&
          b.portrait.face.morphTargetInfluences[face.morphTargetDictionary.speech] !== .8;
        const direction = new H.T.Vector3(0, 0, -1);
        const origin = root.getWorldPosition(new H.T.Vector3());
        origin.z += 1;
        const ray = new H.T.Raycaster(origin, direction);
        const hits = () => ray.intersectObject(a.mesh, false).map(h => h.face.a);
        const visibleHits = hits();
        const ordinaryIntact = () => other.portrait.face !== face && other.mesh.geometry.index === other.portrait.bodyIndex &&
          other.mesh.geometry.attributes.position === a.mesh.geometry.attributes.position;
        const before = ordinaryIntact();
        a.setSuit(true);
        const headContact = visibleHits.some(i => a.mesh.geometry.attributes.rifleSkull.getX(i)) &&
          JSON.stringify(visibleHits) === JSON.stringify(hits());
        const hidden = ordinaryIntact() && !root.visible && a.mesh.geometry.index === originalIndex;
        a.setSuit(false);
        return { headContact, expression, hidden, restored: root.visible && a.mesh.geometry.index === bodyIndex,
          shared: face.geometry === b.portrait.face.geometry, ordinary: before && ordinaryIntact(), glasses: b.look.glasses };
      });
      assert.deepEqual(result, { headContact: true, expression: true, hidden: true, restored: true, shared: true, ordinary: true, glasses: 4 });
      assert.deepEqual(portraits, ['/models/olof-portrait-' + tier + '.glb']);
      assert.deepEqual(errors, []);
      console.log(tier, result);
      await page.close();
    }
  } finally { await browser.close(); }
})().catch(err => { console.error(err); process.exitCode = 1; });
