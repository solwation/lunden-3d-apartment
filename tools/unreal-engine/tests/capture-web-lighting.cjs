// #2307: render the web side of the lighting comparison shots (tools/unreal-engine/tests/lighting-shots.json) with the
// shared cameras of unreal/Lunden/Tests/views.json, in one page load (desktop Ultra, frozen clock), like
// tools/unreal-engine/capture-web-views.cjs. Per shot it sets the date and hour, forces the weather and switches the
// lamps: `all` = every lamp on (the web's &lights), `none` = all off, `dusk` = all off and the dusk rule run afresh
// (Lights.updateAuto's first reading), so only the small lamps that follow the dusk are on, as the game would have them.
//   PLAYWRIGHT_MODULE=… [THREE_DIR=node_modules/three] tools/browsertest.sh node tools/unreal-engine/tests/capture-web-lighting.cjs http://localhost:PORT OUT_DIR [shot,…]
// Writes OUT_DIR/web-<shot>.jpg (.png for a lossless shot list) and OUT_DIR/web-capture.json (camera, clock, daylight, overcast, lamps on).
const assert = require('node:assert/strict');
const fs = require('node:fs/promises');
const path = require('node:path');
const {chromium} = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const spec = require('../../../unreal/Lunden/Tests/views.json');
const custom = process.env.LUNDEN_CAPTURE_SHOTS ? require(path.resolve(process.env.LUNDEN_CAPTURE_SHOTS)) : null;
const {shots} = custom || require('./lighting-shots.json');

function url(base, view, shot) {
  const u = new URL(base);
  u.search = new URLSearchParams({shot: '', at: [view.x, view.z, view.yawDeg, view.pitchDeg, view.feetY].join(','), quality: '4', res: 'full',
    cloud: '', time: shot.hour, year: shot.date[0], month: shot.date[1], day: shot.date[2], weather: shot.weather, freeze: ''});
  return u.href;
}

async function capture(page, shot, view, out) {
  const {state, image} = await page.evaluate(async ({view, shot, eyeHeight, facade, lossless}) => {
    const {camera, player, day, lights, visitLights, patio, weather, renderer, scene, step, frame} = window.__app;
    player.spawn(view.x, view.z, view.yawDeg * Math.PI / 180);
    player.pos.y = view.feetY;
    camera.position.y = player.eyeY = view.feetY + eyeHeight;
    camera.rotation.x = view.pitchDeg * Math.PI / 180;
    [day.year, day.month, day.date] = shot.date;
    day.hour = shot.hour;
    day.paused = true;
    weather.force = shot.weather;
    const all = shot.lamps === 'all';
    lights.forced = all;
    lights.setAll(all);
    if (shot.omitRoomLight) {
      const room = [...lights.rooms.values()].find(r => r.name === shot.omitRoomLight.room && r.level === shot.omitRoomLight.level);
      if (!room?.on || room.lamps.length !== 1) throw Error(shot.name + ': expected one switched room emitter');
      room.toggle();
    }
    visitLights.setAll(all);
    if (shot.lamps === 'dusk') lights.dark = undefined; // the next updateAuto is a first reading: the dusk lamps at once
    if (shot.coverings) { // #2751: blinds and curtains at a position 0 (open) ... 1 (drawn), the room's dim at once
      const {blinds} = window.__app.world;
      for (const [id, t] of Object.entries(shot.coverings)) {
        const b = [...blinds.list, ...blinds.curtains].find((x) => x.id === id);
        if (!b) throw Error(shot.name + ': no covering ' + id);
        b.set(t);
      }
      blinds.started = false;
    }
    step(0);
    step(0);
    // A teleport changes the four point-light slots. At dt=0 the old slots hold their fade; one render frame
    // can leave a newly selected lamp at only 4% brightness. Settle just the light pool at the frozen pose.
    const {LIGHTING, HUS_L} = await import('/src/config.js');
    const dir = camera.getWorldDirection(camera.position.clone());
    const level = player.aloft ? -1 : Math.max(0, player.level);
    for (let i = 0; i < 2; i++) lights.update(level, player.pos, LIGHTING.poolFade, dir);
    let facadeState;
    if (facade) {
      // The entrance and gallery glows use elapsed wall time even with the simulation clock frozen.
      const {world, power} = window.__app;
      const night = 1 - day.daylight, amount = night > HUS_L.doorLamp.on ? 1 : 0;
      if (!power.on) throw Error('Facade reference requires normal power');
      const names = ['doorLampWash', 'doorLampPools', 'loggiaLampWash', 'loggiaLampPools'];
      const masks = names.map(name => scene.getObjectByName(name));
      const deadline = performance.now() + 10000;
      do {
        world.windowLights.update(day.hour, night, power.on);
        if (masks.every(m => m && Math.abs(m.material.opacity - amount * m.userData.peak) < 1e-6)) break;
        if (performance.now() > deadline) throw Error('Facade glow did not reach its web target');
        await new Promise(resolve => setTimeout(resolve, 80));
      } while (true);
      const windows = world.object.children.find(group => group.userData.siteNeighborOpenings).userData.windows;
      const schedule = {};
      windows.habits.forEach(({house}, i) => {
        if (!house) return;
        const counts = schedule[house] ??= {on: 0, total: 0};
        const rgb = windows.object.instanceColor;
        counts.total++;
        if (Math.max(rgb.getX(i), rgb.getY(i), rgb.getZ(i)) > 0) counts.on++;
      });
      facadeState = {wallLight: Object.fromEntries(masks.map(m => [m.name, m.material.opacity])),
        husLEmission: scene.getObjectByName('neighborLitGlass').material.emissiveIntensity, schedule};
    }
    const {settlePatioStrings, settlePatioParasol} = await import('/tools/unreal-engine/capture-patio.mjs');
    const parasol = settlePatioParasol(patio, day);
    renderer.shadowMap.needsUpdate = true;
    frame(1 / 60);
    settlePatioStrings(patio, shot.lamps, day.daylight);
    // On the first dusk frame the automatic small lamps can enter the pool *after* lights.update.
    // Settle the slots at the final pose before rendering their measured contribution.
    if (facade || patio.strings) {
      for (let i = 0; i < 3; i++) lights.update(level, player.pos, LIGHTING.poolFade, dir);
    }
    // Compare both skies at the initial tile phase, independent of the time needed to load each renderer.
    if (shot.camera === 'start') {
      const offset = day.uniforms.cloudShadowA.value;
      offset.x = offset.y = 0;
    }
    const state = {facade: facadeState, eye: camera.position.toArray(), yaw: camera.rotation.y * 180 / Math.PI, pitch: camera.rotation.x * 180 / Math.PI,
      day: [day.year, day.month, day.date, day.hour, day.paused], daylight: day.daylight, overcast: day.overcast, weather: weather.force,
      sky: {procedural: day.uniforms.uSkyCl.value.toArray(), deck: Object.values(day.uniforms.cloudShadowA.value),
        zenith: day.uniforms.uZenith.value.toArray(), horizon: day.uniforms.uHorizon.value.toArray()},
      patioGlow: patio.strings?.glow ?? null, parasol,
      pool: lights.slots.filter(slot => slot.lamp).map(({lamp, f}) => ({position: lamp.pos.toArray(), level: lamp.level, share: f})),
      dark: lights.dark ?? null, smallLampsOn: lights.floorLamps.filter((f) => f.room.on).map((f) => f.name), forced: lights.forced,
      moon: {illum: day.moon.illum, elong: day.moon.elong, dir: day.moonDir.toArray()}, sun: day.sunDir.toArray()};
    if (shot.coverings) state.coverings = {dim: day.dim, covers: Object.fromEntries([...window.__app.world.blinds.list,
      ...window.__app.world.blinds.curtains].map((b) => [b.id, b.cover]))};
    if (shot.camera === 'living-room' || shot.camera === 'upper-floor') {
      state.curtains = window.__app.world.blinds.curtains.map(c => ({
        id: c.spec.materialId, lit: lights.roomLit(c.level, c.room), emission: c.mat.emissive.toArray(),
      }));
    }
    // #3095. Isolate a pane or pool without switching off other fixtures or changing the clock.
    const windows = shot.windowRoutine && window.__app.world.object.children.find(g => g.userData.siteNeighborOpenings).userData.windows;
    const surface = shot.hideSurface && scene.getObjectByName(shot.hideSurface);
    if (shot.hideSurface && !surface?.visible) throw Error('Expected visible surface ' + shot.hideSurface);
    if (windows) {
      const colours = windows.object.instanceColor.array;
      state.panes = windows.habits.flatMap((h, i) => h.key === shot.windowRoutine ? [{i, rgb: [...colours.slice(i*3, i*3+3)]}] : []);
      if (!state.panes.length || shot.hidePane >= state.panes.length) throw Error('Missing pane for ' + shot.windowRoutine);
    }
    try {
      if (shot.hidePane != null) {
        const attr = windows.object.instanceColor;
        state.panes.forEach(({i}, j) => { if (shot.hidePane === -1 || shot.hidePane === j) attr.setXYZ(i, 0, 0, 0); });
        attr.needsUpdate = true;
      }
      if (surface) surface.visible = false;
      // Isolate the site's power cut after settling the normal lighting reference.
      if (facade && shot.power === 0) window.__app.world.windowLights.update(day.hour, 1 - day.daylight, false);
      renderer.render(scene, camera);
      return {state, image: renderer.domElement.toDataURL(lossless ? 'image/png' : 'image/jpeg', 0.92).split(',')[1]};
    } finally {
      if (facade && shot.power === 0) window.__app.world.windowLights.update(day.hour, 1 - day.daylight, true);
      if (surface) surface.visible = true;
      if (shot.hidePane != null) {
        const attr = windows.object.instanceColor;
        for (const {i, rgb} of state.panes) attr.setXYZ(i, ...rgb);
        attr.needsUpdate = true;
      }
    }
  }, {view, shot, eyeHeight: spec.standingEyeHeightM, facade: !!custom?.settleFacade, lossless: !!custom?.lossless});
  const near = (a, b) => assert.ok(Math.abs(a - b) < 1e-5, `${shot.name}: ${a} != ${b}`);
  near(state.eye[0], view.x); near(state.eye[2], view.z); near(state.yaw, view.yawDeg); near(state.pitch, view.pitchDeg);
  if (shot.camera === 'start') {
    assert.equal(state.sky.procedural[0], 1, 'desktop cloud field must be active');
    assert.deepEqual(state.sky.deck.slice(0, 2), [0, 0], 'cloud phase must match the native capture');
  }
  assert.deepEqual(state.day, [...shot.date, shot.hour, true]);
  assert.ok(state.pool.every(slot => slot.share >= 0.999), shot.name + ': lamp pool still fading');
  await fs.writeFile(path.join(out, `web-${shot.name}.${custom?.lossless ? 'png' : 'jpg'}`), Buffer.from(image, 'base64'));
  console.log(shot.name, JSON.stringify(state));
  return {name: shot.name, ...state};
}

async function main() {
  const [base = 'http://localhost:8846', out = '.', names] = process.argv.slice(2);
  const wanted = names ? shots.filter((s) => names.split(',').includes(s.name)) : shots;
  const views = Object.fromEntries([...spec.views, ...(custom?.views ?? [])].map((v) => [v.id, v]));
  await fs.mkdir(out, {recursive: true});
  const browser = await chromium.launch({executablePath: process.env.CHROME_PATH || undefined,
    args: process.platform === 'win32' ? ['--use-angle=d3d11'] : ['--no-sandbox', '--use-angle=swiftshader', '--enable-unsafe-swiftshader']});
  try {
    const ctx = await browser.newContext({viewport: spec.viewport, deviceScaleFactor: 1});
    if (process.env.THREE_DIR) { // serve three.js from a local copy (same version as the import map)
      const prefix = 'https://cdn.jsdelivr.net/npm/three@0.170.0/';
      await ctx.route(prefix + '**', (route) => route.fulfill({contentType: 'text/javascript',
        path: path.join(process.env.THREE_DIR, route.request().url().slice(prefix.length))}));
    }
    const page = await ctx.newPage();
    const errors = [];
    page.on('pageerror', (err) => { errors.push(err.message); console.error(err.message); });
    await page.goto(url(base, views[wanted[0].camera], wanted[0]), {waitUntil: 'commit'});
    await page.waitForFunction(() => {
      const error = document.querySelector('[data-startup-error]');
      if (error && !error.hidden && error.textContent) throw new Error(error.textContent);
      return !!window.__app?.renderer;
    }, null, {polling: 500, timeout: 600000});
    await page.evaluate(() => window.__app.renderer.setAnimationLoop(null));
    await page.waitForLoadState('load', {timeout: 120000});
    const rows = [];
    for (const shot of wanted) {
      const [width, height] = shot.viewport ?? [spec.viewport.width, spec.viewport.height];
      if (page.viewportSize().width !== width || page.viewportSize().height !== height) {
        await page.setViewportSize({width, height});
        await page.evaluate(() => window.dispatchEvent(new Event('resize')));
      }
      rows.push(await capture(page, shot, views[shot.camera], out));
    }
    await fs.writeFile(path.join(out, 'web-capture.json'), JSON.stringify({viewport: spec.viewport, shots: rows}, null, 2) + '\n');
    assert.deepEqual(errors, []);
  } finally { await browser.close(); }
}
main().catch((err) => { console.error(err); process.exitCode = 1; });
