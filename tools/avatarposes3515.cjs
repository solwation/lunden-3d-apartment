// #3515: render both versions through the same game poses. Serve the checkout with Three 0.170.0.
const { launch } = require('./testkit.cjs');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const [url, out] = process.argv.slice(2);

async function measure() {
  const { T, Avatar, scene, camera, renderer } = H;
  const { Ghost } = await import('/src/ghosts.js');
  const { applyRestPose, closedSeatFitLook } = await import('/src/remote-pose.js');
  const { avatarLook, defaultFaceLook } = await import('/src/config.js');
  const { PEOPLE } = await import('/src/avatarhuman.js');
  H.setLooks([]);
  const width = 400, height = 400, dt = 1 / 30;
  const look = { ...avatarLook('x'), ...defaultFaceLook(), height: 178, bodyBuild: 4, gender: 0, facial: 0,
    legs: 0, cut: 0, sleeves: 0, style: 0, skin: 0xe0ae8a, hair: 0x4a3320, top: 0x2f6db5, pants: 0x2c3140, shoes: 0xe8e8e8 };
  const views = {
    car: [[0, .76, .2], [3, .64, 1.4], 1.68],
    bike: [[0, .88, .04], [3, .4, 1.3], 2.12],
    bed: [[0, .91, 0], [3, 1.95, .72], 2.16],
    hug: [[0, .9, 0], [3, .54, 1.05], 2.04],
  };
  const sheet = document.createElement('canvas'), ctx = sheet.getContext('2d');
  sheet.width = width * Object.keys(views).length; sheet.height = height * 2;
  renderer.setPixelRatio(1); renderer.setSize(width, height);
  const rows = [], gl = renderer.getContext(), pixel = new Uint8Array(4);
  // Read back a pixel so the timing includes the draw, not just queueing work on the GPU.
  const draw = () => { renderer.render(scene, camera); gl.readPixels(0, 0, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, pixel); };
  for (const foundry of [false, true]) for (const [i, [pose, [centre, eye, size]]] of Object.entries(views).entries()) {
    PEOPLE.on = foundry;
    Object.assign(camera, { left: -size / 2, right: size / 2, top: size / 2, bottom: -size / 2 });
    camera.updateProjectionMatrix(); camera.position.set(...centre).add(new T.Vector3(...eye)); camera.lookAt(...centre);
    const figures = [];
    for (const sign of pose === 'hug' ? [1, -1] : [1]) {
      const avatar = new Avatar({ ...look, top: sign === 1 ? look.top : 0x996323 });
      avatar.noIdle = true;
      const root = new T.Group(); scene.add(root); root.add(avatar.object);
      const ghost = { root, avatar, bikeYaw: 0 };
      if (pose === 'hug') root.position.z = sign * .42;
      if (pose === 'bike') {
        Ghost.prototype.setBike.call(ghost, true);
        ghost.bikeMesh.rotation.y = Math.PI / 2;
        avatar.object.rotation.y = Math.PI;
      }
      avatar.update(dt, { motionFrame: [0, 0, 0] });
      await avatar.ensurePortrait();
      if (!!avatar.human?.person !== foundry) throw Error('Unexpected model for ' + pose + ', Foundry requested ' + foundry);
      figures.push(ghost);
    }
    const fit = closedSeatFitLook(look);
    const step = () => {
      for (const g of figures) {
        const hands = {};
        if (pose === 'hug') Ghost.prototype.poseHug.call(g, { toward: figures.find(o => o !== g).root.position }, 1, hands);
        g.avatar.update(dt, { hands, motionFrame: [0, 0, 0] });
        if (pose === 'car') applyRestPose(g.avatar, 1, [0, 0], null, null, fit);
        if (pose === 'bed') applyRestPose(g.avatar, 2);
        if (pose === 'bike') Ghost.prototype.poseBike.call(g, dt, 3.5);
      }
    };
    for (let k = 0; k < 30; k++) step();
    draw(); draw();
    ctx.drawImage(renderer.domElement, i * width, Number(foundry) * height);
    const row = { pose, foundry, calls: renderer.info.render.calls, triangles: renderer.info.render.triangles,
      ...(foundry ? { wrist: 0, ankle: 0, kneeHeightGap: 0 } : {}), times: [] };
    for (let k = 0; k < 12; k++) {
      const start = performance.now(); step(); draw();
      row.times.push(+(performance.now() - start).toFixed(2));
      if (foundry) for (const { avatar } of figures) {
        const { follow } = avatar.human;
        for (const [s, side] of [['L', 'left'], ['R', 'right']]) {
          const place = (bone) => bone.getWorldPosition(new T.Vector3()), { bones } = follow, game = avatar.bones;
          row.wrist = Math.max(row.wrist, place(bones[side + 'Hand']).distanceTo(place(game['hand' + s])));
          // The ankle goal accounts for the shared model's sole thickness.
          const sole = place(game['foot' + s]).add(new T.Vector3(0, follow.live.thicker, 0).applyQuaternion(game['foot' + s].getWorldQuaternion(new T.Quaternion())));
          row.ankle = Math.max(row.ankle, place(bones[side + 'Foot']).distanceTo(sole));
          row.kneeHeightGap = Math.max(row.kneeHeightGap, Math.abs(place(bones[side + 'LowerLeg']).y - place(game['knee' + s]).y));
        }
      }
    }
    console.log('measured', pose, foundry, row.triangles);
    const sorted = row.times.toSorted((a, b) => a - b);
    row.medianMs = (sorted[5] + sorted[6]) / 2;
    rows.push(row);
    for (const g of figures) {
      if (g.bikeMesh) Ghost.prototype.setBike.call(g, false);
      g.root.removeFromParent(); g.avatar.dispose();
    }
  }
  return { rows, jpg: sheet.toDataURL('image/jpeg', .94).split(',')[1] };
}

(async () => {
  const browser = await launch();
  try {
    const page = await browser.newPage(), errors = [];
    page.on('console', m => { if (m.type() === 'warning' || m.text().startsWith('measured')) console.log(m.text().slice(0, 180)); });
    page.on('pageerror', e => errors.push(e.message));
    await page.goto(url + '/tools/verify-avatar-head.html');
    await page.waitForFunction(() => window.__ready, null, { timeout: 120000 });
    const { rows, jpg } = await page.evaluate(measure);
    fs.mkdirSync(out, { recursive: true });
    fs.writeFileSync(out + '/poses.jpg', Buffer.from(jpg, 'base64'));
    fs.writeFileSync(out + '/poses.json', JSON.stringify({ chromium: browser.version(), rows }, null, 2) + '\n');
    for (const { pose, foundry, wrist, ankle, kneeHeightGap, medianMs } of rows)
      console.log(pose, foundry, wrist, ankle, kneeHeightGap, medianMs);
    assert.deepEqual(errors, []);
    assert.equal(rows.length, 8);
    assert.ok(rows.every(r => r.calls > 0 && r.triangles > 0 && r.medianMs > 0));
    for (const row of rows.filter(r => r.foundry)) {
      assert.ok(row.wrist < ({ hug: .002, bike: .03 }[row.pose] ?? .08) && row.ankle < .05 && Number.isFinite(row.kneeHeightGap), JSON.stringify(row));
    }
  } finally { await browser.close(); }
})().catch(e => { console.error(e); process.exitCode = 1; });
