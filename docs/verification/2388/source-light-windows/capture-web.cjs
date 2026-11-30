// #2307: render the web side of the lighting comparison shots (tools/unreal-engine/tests/lighting-shots.json) with the
// shared cameras of unreal/Lunden/Tests/views.json, in one page load (desktop Ultra, frozen clock), like
// tools/unreal-engine/capture-web-views.cjs. Per shot it sets the date and hour, forces the weather and switches the
// lamps: `all` = every lamp on (the web's &lights), `none` = all off, `dusk` = all off and the dusk rule run afresh
// (Lights.updateAuto's first reading), so only the small lamps that follow the dusk are on, as the game would have them.
//   PLAYWRIGHT_MODULE=… [THREE_DIR=node_modules/three] tools/browsertest.sh node tools/unreal-engine/tests/capture-web-lighting.cjs http://localhost:PORT OUT_DIR [shot,…]
// Writes OUT_DIR/web-<shot>.jpg and OUT_DIR/web-capture.json (camera, clock, daylight, overcast, lamps on).
const assert = require('node:assert/strict');
const fs = require('node:fs/promises');
const path = require('node:path');
const {chromium} = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const spec = {...require('/home/olw/wt/lunden-2388-glass/unreal/Lunden/Tests/views.json'), viewport: {width:640, height:360}};
const custom = process.env.LUNDEN_CAPTURE_SHOTS ? require(path.resolve(process.env.LUNDEN_CAPTURE_SHOTS)) : null;
const {shots} = custom || require('./lighting-shots.json');

function url(base, view, shot) {
  const u = new URL(base);
  u.search = new URLSearchParams({shot: '', at: [view.x, view.z, view.yawDeg, view.pitchDeg, view.feetY].join(','), quality: '4', res: 'full',
    cloud: '', time: shot.hour, year: shot.date[0], month: shot.date[1], day: shot.date[2], weather: shot.weather, freeze: ''});
  return u.href;
}

async function capture(page, shot, view, out) {
  const {state, image, glasses, atlas} = await page.evaluate(async ({view, shot, eyeHeight, facade}) => {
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
    if (patio.strings) { patio.strings.forced = all; patio.setStringLights(patio.strings, all); }
    if (shot.lamps === 'dusk') lights.dark = undefined; // the next updateAuto is a first reading: the dusk lamps at once
    step(0);
    step(0);
    // A teleport changes the four point-light slots. At dt=0 the old slots hold their fade; one render frame
    // can leave a newly selected lamp at only 4% brightness. Settle just the light pool at the frozen pose.
    const {LIGHTING, HUS_L, COLORS} = await import('/src/config.js');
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
    renderer.shadowMap.needsUpdate = true;
    frame(1 / 60);
    // On the first dusk frame the automatic small lamps can enter the pool *after* lights.update.
    // Settle the slots at the final pose before rendering their measured contribution.
    if (facade) {
      for (let i = 0; i < 3; i++) lights.update(level, player.pos, LIGHTING.poolFade, dir);
    }
    // Compare both skies at the initial tile phase, independent of the time needed to load each renderer.
    if (shot.camera === 'start') {
      const offset = day.uniforms.cloudShadowA.value;
      offset.x = offset.y = 0;
    }
    renderer.render(scene, camera);
    const state = {profile: {verticalFov: camera.fov, target: [renderer.domElement.width, renderer.domElement.height], quality: window.__app.quality ?? null}, facade: facadeState, eye: camera.position.toArray(), yaw: camera.rotation.y * 180 / Math.PI, pitch: camera.rotation.x * 180 / Math.PI,
      day: [day.year, day.month, day.date, day.hour, day.paused], daylight: day.daylight, overcast: day.overcast, weather: weather.force,
      sky: {procedural: day.uniforms.uSkyCl.value.toArray(), deck: Object.values(day.uniforms.cloudShadowA.value),
        zenith: day.uniforms.uZenith.value.toArray(), horizon: day.uniforms.uHorizon.value.toArray()},
      pool: lights.slots.filter(slot => slot.lamp).map(({lamp, f}) => ({position: lamp.pos.toArray(), level: lamp.level, share: f})),
      dark: lights.dark ?? null, smallLampsOn: lights.floorLamps.filter((f) => f.room.on).map((f) => f.name), forced: lights.forced,
      moon: {illum: day.moon.illum, elong: day.moon.elong, dir: day.moonDir.toArray()}, sun: day.sunDir.toArray()};
    if (shot.camera === 'living-room' || shot.camera === 'upper-floor') {
      state.curtains = window.__app.world.blinds.curtains.map(c => ({
        id: c.spec.materialId, lit: lights.roomLit(c.level, c.room), emission: c.mat.emissive.toArray(),
      }));
    }
    const image = renderer.domElement.toDataURL('image/jpeg', 0.92).split(',')[1];
    const {DstColorFactor, EquirectangularReflectionMapping, HalfFloatType, LinearSRGBColorSpace, Matrix3, NoToneMapping, PMREMGenerator, Raycaster, Vector2, WebGLRenderTarget} = await import('three');
    const isGlass = material => material?.isMeshPhysicalMaterial && material.userData.roomProbe === 'window' &&
      material.color.getHex() === COLORS.glass && material.roughness === 0.02 &&
      material.opacity === 0.1 && material.metalness === 0 && !material.depthWrite && material.transparent;
    const meshes = [];
    const materials = new Set();
    scene.traverseVisible(object => {
      if (!object.isMesh) return;
      const matches = [].concat(object.material).filter(isGlass);
      if (!matches.length) return;
      meshes.push(object);
      for (const material of matches) materials.add(material);
    });
    const ray = new Raycaster();
    const regions = {door: [237, 254], lower: [334, 220], upper: [212, 54]};
    const samples = {};
    const positions = [];
    for (const [region, [x, y]] of Object.entries(regions)) {
      let hits = 0;
      for (let sy = y - 2; sy <= y + 2; sy++) {
        for (let sx = x - 2; sx <= x + 2; sx++) {
          ray.setFromCamera(new Vector2((sx + 0.5) / 320 - 1, 1 - (sy + 0.5) / 180), camera);
          const hit = ray.intersectObjects(meshes, false).find(hit => isGlass(Array.isArray(hit.object.material) ?
            hit.object.material[hit.face.materialIndex] : hit.object.material));
          if (hit) {
            hits++;
            const normal = hit.face.normal.clone().applyNormalMatrix(new Matrix3().getNormalMatrix(hit.object.matrixWorld));
            positions.push({region,x:sx,y:sy,normal:normal.toArray(),direction:ray.ray.direction.toArray(),
              point:hit.point.toArray(),mesh:hit.object.name});
          }
        }
      }
      if (hits !== 25) throw Error(region + ': expected 25 source glass hits, got ' + hits);
      samples[region] = hits;
    }
    const png = () => renderer.domElement.toDataURL('image/png').split(',')[1];
    renderer.render(scene, camera);
    const glasses = {original: png()};
    try {
      for (const [name, opacity] of [['zero', 0], ['one', 1]]) {
        for (const material of materials) material.opacity = opacity;
        renderer.render(scene, camera);
        glasses[name] = png();
      }
    } finally {
      for (const material of materials) material.opacity = 0.1;
    }
    renderer.render(scene, camera);
    glasses.restored = png();
    if (materials.size !== 1) throw Error('Expected one source window material');
    const [glass] = materials;
    const intensity = glass.envMapIntensity;
    const env = glass.envMap;
    if (!env || env.mapping !== EquirectangularReflectionMapping || intensity <= 0) {
      throw Error('Expected the live material to use its painted equirectangular environment');
    }
    try {
      glass.opacity = 1;
      glass.envMapIntensity = 0;
      renderer.render(scene, camera);
      glasses.noEnvironment = png();
    } finally {
      glass.envMapIntensity = intensity;
      glass.opacity = 0.1;
    }
    renderer.render(scene, camera);
    glasses.afterEnvironment = png();
    const raw = new WebGLRenderTarget(640, 360, {type: HalfFloatType});
    raw.texture.colorSpace = LinearSRGBColorSpace;
    const previousTarget = renderer.getRenderTarget(), previousTone = renderer.toneMapping;
    const lightsNow = [];
    scene.traverseVisible(node => { if (node.isLight && node.intensity > 0) lightsNow.push([node,node.intensity]); });
    const baseToneExposure = renderer.toneMappingExposure;
    const fog = scene.fog;
    const originalCamera = camera.layers.mask;
    const originalBackground = scene.background;
    const originalAuto = renderer.shadowMap.autoUpdate;
    const originalMasks = new Map([...meshes, ...lightsNow.map(([light]) => light)].map(node => [node,node.layers.mask]));
    const overlays = [];
    scene.traverseVisible(node => {
      if (node.isMesh && [].concat(node.material).some(mat => mat?.blendSrc === DstColorFactor)) overlays.push(node);
    });
    if (originalCamera & (1 << 30)) throw Error('Layer 30 is already active');
    scene.traverse(node => { if (node.layers.isEnabled(30)) throw Error('Layer 30 is already used'); });
    const measurements = [];
    const configure = name => {
      camera.layers.mask = originalCamera;
      for (const [node, mask] of originalMasks) node.layers.mask = mask;
      for (const node of overlays) {
        node.visible = name !== 'noMultiply' && (name !== 'noWallAO' || node.name !== 'wall-ao');
      }
      scene.background = originalBackground;
      if (name === 'isolated' || name === 'isolatedNoFog') {
        camera.layers.set(30);
        for (const node of originalMasks.keys()) node.layers.enable(30);
        scene.background = null;
      }
      scene.fog = name === 'isolatedNoFog' ? null : fog;
    };
    try {
      renderer.shadowMap.autoUpdate = false;
      glass.opacity = 1;
      for (const mode of ['normal', 'noWallAO', 'noMultiply', 'isolated']) {
        configure(mode);
        for (const [light, original] of lightsNow) light.intensity = original;
        glass.envMapIntensity = intensity;
        renderer.setRenderTarget(null);
        renderer.toneMapping = previousTone;
        renderer.render(scene, camera);
        glasses[mode] = png();
        renderer.toneMapping = NoToneMapping;
        const lightSamples = [];
      renderer.toneMapping = NoToneMapping;
      for (const [name, environmentEnabled, lightsEnabled] of [
        ['all',true,true],['scenelights',false,true],['painted',true,false],['dark',false,false]
      ]) {
        for (const [light, original] of lightsNow) light.intensity = lightsEnabled ? original : 0;
        glass.envMapIntensity = environmentEnabled ? intensity : 0;
        renderer.setRenderTarget(raw);
        renderer.render(scene, camera);
        const bits = new Uint16Array(640 * 360 * 4);
        renderer.readRenderTargetPixels(raw, 0, 0, 640, 360, bits);
        const gl = renderer.getContext();
        if (gl.getError() !== gl.NO_ERROR || gl.isContextLost()) throw Error('Raw glass GPU readback failed: ' + name);
        lightSamples.push({name,rgba16f:positions.map(({x,y}) => Array.from(bits.subarray(
          4*((359-y)*640+x),4*((359-y)*640+x)+4)))});
      }
        measurements.push({mode, samples:lightSamples});
      }
    } finally {
      configure('normal');
      renderer.shadowMap.autoUpdate = originalAuto;
      for (const [light, original] of lightsNow) light.intensity = original;
      glass.envMapIntensity = intensity;
      glass.opacity = 0.1;
      renderer.toneMapping = previousTone;
      renderer.setRenderTarget(previousTarget);
      raw.dispose();
    }
    renderer.render(scene, camera);
    glasses.afterLinear = png();
    state.rawGlass = {source:'RGBA16F linear sRGB, alpha 1', positions, measurements,
      fog: fog && {type:fog.constructor.name,near:fog.near,far:fog.far,color:fog.color.toArray()}, edges:overlays.length, overlayTypes:overlays.map(node => node.name || node.geometry.type),
      baseToneExposure, lights:lightsNow.map(([light, amount]) => ({type:light.type,name:light.name,amount,
        rgb:light.color.toArray(),position:light.position.toArray(),
        ground:light.groundColor?.toArray() ?? null})),
      material: {base:glass.color.toArray(),roughness:glass.roughness,ior:glass.ior,metalness:glass.metalness,
        specularIntensity:glass.specularIntensity,clearcoat:glass.clearcoat,sheen:glass.sheen,
        rotation:glass.envMapRotation.toArray(),intensity}};
    const generator = new PMREMGenerator(renderer);
    let atlas;
    try {
      const target = generator.fromEquirectangular(env);
      try {
        if (target.texture.type !== HalfFloatType) throw Error('Expected half-float CubeUV texture');
        const width = target.width, height = target.height;
        const samples = new Uint16Array(width * height * 4);
        renderer.readRenderTargetPixels(target, 0, 0, width, height, samples);
        const gl = renderer.getContext();
        if (gl.getError() !== gl.NO_ERROR || gl.isContextLost() || !samples.some(value => value !== 0)) {
          throw Error('Painted environment GPU readback failed');
        }
        const bytes = new Uint8Array(samples.buffer);
        let serialized = '';
        for (let offset = 0; offset < bytes.length; offset += 8192)
          serialized += String.fromCharCode(...bytes.subarray(offset, offset + 8192));
        atlas = btoa(serialized);
        state.paintedEnvironment = {width, height, intensity, bytes: bytes.length,
          source: [env.image.width, env.image.height], mapping: env.mapping, readback: 'RGBA16F bottom-left'};
      } finally { target.dispose(); }
    } finally { generator.dispose(); }
    state.glassProbe = {meshes: meshes.length, materials: materials.size, samples,
      restored: [...materials].every(material => material.opacity === 0.1)};
    return {state, image, glasses, atlas};
  }, {view, shot, eyeHeight: spec.standingEyeHeightM, facade: !!custom?.settleFacade});
  const near = (a, b) => assert.ok(Math.abs(a - b) < 1e-5, `${shot.name}: ${a} != ${b}`);
  near(state.eye[0], view.x); near(state.eye[2], view.z); near(state.yaw, view.yawDeg); near(state.pitch, view.pitchDeg);
  if (shot.camera === 'start') {
    assert.equal(state.sky.procedural[0], 1, 'desktop cloud field must be active');
    assert.deepEqual(state.sky.deck.slice(0, 2), [0, 0], 'cloud phase must match the native capture');
  }
  assert.deepEqual(state.day, [...shot.date, shot.hour, true]);
  assert.deepEqual(state.profile.target, [640, 360]);
  near(state.profile.verticalFov, 72);
  near(state.eye[1], view.feetY + 1.62);
  assert.ok(state.pool.every(slot => slot.share >= 0.999), shot.name + ': lamp pool still fading');
  await fs.writeFile(path.join(out, `web-${shot.name}.jpg`), Buffer.from(image, 'base64'));
  for (const [mode, bytes] of Object.entries(glasses))
    await fs.writeFile(path.join(out, 'web-glass-' + mode + '.png'), Buffer.from(bytes, 'base64'));
  await fs.writeFile(path.join(out, 'painted-environment.rgba16f'), Buffer.from(atlas, 'base64'));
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
    for (const shot of wanted) rows.push(await capture(page, shot, views[shot.camera], out));
    await fs.writeFile(path.join(out, 'web-capture.json'), JSON.stringify({viewport: spec.viewport, shots: rows}, null, 2) + '\n');
    assert.deepEqual(errors, []);
  } finally { await browser.close(); }
}
main().catch((err) => { console.error(err); process.exitCode = 1; });
