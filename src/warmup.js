import * as THREE from 'three';
import { WARM } from './config.js';

// #3169: prepare the screen programs (including first-focus variants), but only upload geometry
// and textures for the starting view and its shadows. Forcing every layer and disabling the frustum
// uploaded the whole site before the phone could show one frame. Leave hidden textures for first use.
// Desktop mirrors use different tone mapping and need their own programs. The phone mirror reuses
// the screen output path (#1561), so a second compile and draw would repeat the same work.
// #669 (phones, `sliced`): compile `WARM.programs` new programs per frame (slices of the scene's renderables,
//     one `renderer.compile` per `WARM.batch` objects) and draw `WARM.drawObjects` objects (or
//     `WARM.drawVertices` vertices) per frame — the other objects have no active layer for that one render — instead
//     of ~110 programs / the whole scene in ONE frame (the iPhone crash reports: one frame of 4.4-4.7 s, lagMs, in
//     `compiling`, then WebGL context loss). Waiting for compiled programs no longer relies on three's `compileAsync`: its
//     poll reads `properties.get(material).currentProgram.isReady()` in a bare setTimeout, so a material disposed meanwhile
//     threw there ("Script error." in the reports: cross-origin), the promise never settled and the warm-up stayed in
//     `compiling` for ever (reproduced by disposing a scene material while compiling). `whenReady` guards every read and
//     gives up after a timeout. Not measured on a device.
//     (`userData.warmDraw` marks objects that are hidden at the start but drawn in these passes with zero size, #1265: the gulls.)
// #3314 (every device): the compile stages are sliced on desktops too, with the larger `WARM.desktop` budget. A crash
//     report from a weak Windows laptop (Chrome, 1366×768) showed the whole-scene compile as ONE frame of 31 s and the
//     mirror compile as one of 25 s, and the tab died still `compiling`; Chrome's GPU watchdog kills a GPU process that
//     hangs that long. Desktops keep the loading cover while the screen's programs compile (their first normal frame compiled
//     every visible program at once: the report's 31 s `pending` frame); the mirror stage compiles behind play.
// #3386: desktops slice the draw stage too (as one frame it hung for over 37 s on Intel UHD), behind the cover, and
//     compile without waiting between slices.
// #697: phones start immediately and keep the loading cover until all slices finish; main.js then draws the real view.
// #3547: every device waits only for the programs of what is drawn from where one starts (a strong desktop compiled the whole
//     site's ~355 behind the cover, 30-70 s in two crash reports; an iPhone its ~145). `rest`: the others compile behind play afterwards,
//     nearest first, a few at a time, for the screen and the mirrors, with the first-focus variants. iPhones leave them for first use (#3391, memory).
// Headless test browsers skip it (minutes of SwiftShader, nobody looks), `&warm` forces it.
export class WarmUp {
  /** `mirrorTarget()` → the render target mirrors draw into (or null); `log(text)` for `&perf`; `sliced` = phones (#669). */
  constructor({ renderer, scene, camera, mirrorTarget = () => null, prepare = () => {}, compileExtras = null, skip = false, lazyHidden = false, compileActiveOnly = false, rest = false, sliced = false, slicedCompile = true, log = null, onSlowFrame = () => {} }) {
    Object.assign(this, { renderer, scene, camera, mirrorTarget, prepare, compileExtras, lazyHidden, compileActiveOnly, rest, sliced, slicedCompile: sliced || slicedCompile, log, onSlowFrame });
    this.budget = sliced ? { programs: WARM.programs, compileMs: WARM.compileMs } : WARM.desktop; // new programs / ms per frame (#3314)
    this.state = skip ? 'skipped' : 'pending'; // → compiling → draw (→ drawing) → mirror → compiling → mirror-draw (→ drawing) → textures → uploading → done
    // #3391: step() runs after tick(). Let it pick the active layers before collecting the first batch.
    this.wait = compileActiveOnly ? 2 : this.slicedCompile ? 1 : WARM.frames; // compile before the first normal render (#697 phones, #3314 desktops)
    this.textures = null;
    this.job = null;
    this.targets = []; // #1514: render targets whose compile stage has started (null = the screen)
    this.asked = []; // #3595: { objects, resolve } of ready()
    this.late = []; // #1514: renderables added after that start, compiled a few per frame for each of those targets
    this.prepared = new Set(); // #3547: what the screen's compile stage took
    this.lateWaiting = false; // #3547: the last slice behind play is not compiled yet
  }

  get done() { return this.state === 'done' || this.state === 'skipped'; }

  // Sliced draws only contain part of the scene: keep them behind the loading/resume cover.
  // #3314: desktops too, but only until the screen's programs are compiled. Their first normal frame compiled every visible
  // program at once (31 s on a weak laptop, `pending` in its crash report); the mirror compile then runs behind play.
  get blocksView() {
    if (this.done) return false;
    if (this.sliced) return true;
    // #3386: the first draw too, now in slices: as one frame it hung a weak laptop's page for over half a minute
    return this.slicedCompile && (this.state === 'pending' || this.state === 'draw' || ((this.state === 'compiling' || this.state === 'drawing') && !this.job?.target));
  }

  /** 0…1 while the view is blocked (#3386), for the loading bar: handing over the programs, waiting for them, the first draw. */
  get progress() {
    const j = this.job, part = j?.n ? j.i / j.n : 0;
    if (this.state === 'compiling') return this.sliced ? part * 0.8 : part * 0.4 + (j?.ready ?? 0) * 0.4;
    return this.state === 'draw' ? 0.8 : this.state === 'drawing' ? 0.8 + part * 0.2 : this.state === 'pending' ? 0 : 1;
  }

  /** What the crash report shows besides `state`: where the sliced stages are (`compiling 12/113`, `drawing 3/20 mirror`). */
  get detail() {
    const j = this.job;
    return j && (this.state === 'compiling' || this.state === 'drawing') ? `${this.state} ${j.i}/${j.n}${j.target ? ' mirror' : ''}` : this.state;
  }

  /** #1514: `object` (and what it holds) joined the scene after a compile stage began — saved drawings come back from
   *  IndexedDB while the screen programs are compiling or later. A stage's object list was taken when it started, so
   *  they would compile at their first draw / first focus instead. Queue them for every target already started;
   *  `lateSlice()` compiles them (with `compileExtras`) within the usual per-frame budget. Before the first stage the
   *  whole-scene compile covers them anyway; nothing to do when the warm-up is skipped. */
  add(object) {
    if (this.state === 'skipped' || !this.targets.length || !object) return;
    object.traverse((o) => { if ((o.isMesh || o.isPoints || o.isLine || o.isSprite) && o.material && !this.late.includes(o)) this.late.push(o); });
  }

  /** #3595: a promise for the programs of `objects` (meshes of the scene, with the materials they will wear), compiled beside play; null = draw at once. */
  ready(objects) {
    const inScene = (o) => { while (o.parent) o = o.parent; return o === this.scene; };
    if (this.state === 'skipped' || !objects.length || !objects.every(inScene)) return null;
    return new Promise((resolve) => this.asked.push({ objects, resolve }));
  }

  /** What ready() was asked for, before anything else that is late. */
  compileAsked() {
    for (const { objects, resolve } of this.asked.splice(0)) {
      const made = new Set(), list = { traverseVisible() {}, traverse: (f) => objects.forEach(f) }, r = this.renderer, prev = r.getRenderTarget();
      try {
        this.prepare(list);
        for (const target of this.targets) { r.setRenderTarget(target); r.compile(list, this.camera, this.scene).forEach((m) => made.add(m)); }
        this.compileShadows(objects).forEach((m) => made.add(m));
      } catch (e) { this.log?.(`warm-up: compile failed: ${e?.message}`); } finally { r.setRenderTarget(prev); }
      this.whenReady(made, WARM.heavy).then(resolve);
    }
  }

  /** Compile queued late objects (#1514): at most `this.budget` new programs / ms per call, for every started
   *  target. Called by `tick()` and, after the warm-up, by the game loop. Returns true when it compiled something.
   *  #3547: a slice waits for the last one, so a frame that needs a program never queues behind the whole site; `idle` = nobody
   *  is playing (the menu is open): the larger budget. */
  lateSlice(idle = false) {
    if (this.asked.length) { this.compileAsked(); this.onSlowFrame(); return true; }
    if (!this.late.length || this.lateWaiting) return false;
    const r = this.renderer, t0 = performance.now(), n0 = r.info.programs?.length ?? 0, made = new Set();
    const budget = this.sliced || idle || !this.done ? this.budget : WARM.behind;
    try {
      while (this.late.length) {
        const batch = this.late.splice(0, WARM.batch).filter((o) => o.parent); // (taken down again meanwhile: nothing to prepare)
        for (const o of batch) this.prepare(o); // their final material keys (#668: the lamp washes patch new materials)
        for (const target of this.targets) if (batch.length) this.compileObjects(batch, target).forEach((m) => made.add(m));
        if ((r.info.programs?.length ?? 0) - n0 >= budget.programs || performance.now() - t0 > budget.compileMs) break;
      }
    } catch (e) { this.log?.(`warm-up: late compile failed: ${e?.message}`); this.late.length = 0; }
    if (this.done && (r.info.programs?.length ?? 0) > n0) { this.lateWaiting = true; this.whenReady(made, WARM.ready).then(() => { this.lateWaiting = false; }); }
    this.onSlowFrame();
    return true;
  }

  /** Call once per frame before the frame's own work; returns true when this frame did a heavy warm-up draw. */
  tick() {
    if (this.state !== 'pending' && this.lateSlice() && this.sliced) return false; // (phones: one compile budget per frame)
    switch (this.state) {
      case 'pending':
        if (--this.wait <= 0) this.startCompile(null, 'draw');
        return false;
      case 'compiling': if (this.slicedCompile) this.compileSlice(); return false;
      case 'draw': return this.startDraw(null, 'mirror');
      case 'drawing': return this.drawSlice();
      case 'mirror': {
        const t = this.mirrorTarget();
        if (!t || t.isXRRenderTarget) { this.state = 'textures'; return false; }
        this.startCompile(t, 'mirror-draw');
        return false;
      }
      case 'mirror-draw': return this.startDraw(this.mirrorTarget(), 'textures');
      case 'textures':
        if (this.rest) this.queueRest();
        if (this.lazyHidden) { this.state = 'done'; this.log?.(`warm-up: hidden textures left for later, ${this.renderer.info.memory.textures} on the GPU`); return false; }
        this.state = 'uploading'; this.uploadTextures(); return false;
      default: return false;
    }
  }

  /** #3547: what the compile stages left out, nearest first, for `lateSlice`. */
  queueRest() {
    const { x, y, z } = this.camera.position, at = new Map();
    const far = (o) => { const e = o.matrixWorld.elements; return Math.hypot(e[12] - x, e[13] - y, e[14] - z); };
    // (with first-focus variants everything goes round once more: what is compiled already costs nothing)
    const rest = this.renderables().filter((o) => (this.compileExtras || !this.prepared.has(o)) && !this.late.includes(o));
    for (const o of rest) at.set(o, far(o));
    this.late.push(...rest.sort((a, b) => at.get(a) - at.get(b)));
    this.prepared.clear();
  }

  /** Explicit preloads only. In particular, the desktop mirror avatar (#1558) can be
   * behind the starting camera. A phone slice only includes individual renderables. */
  withWarmVisible(fn, within = null) {
    const shown = [], unculled = [];
    const show = o => {
      if (!o.userData.warmDraw || o.visible) return;
      o.visible = true;
      shown.push(o);
      o.traverseVisible(child => {
        if (child.frustumCulled) { child.frustumCulled = false; unculled.push(child); }
      });
    };
    try {
      if (within) within.forEach(show);
      else this.scene.traverse(show);
      return fn();
    } finally {
      for (const o of unculled) o.frustumCulled = true;
      for (const o of shown) o.visible = false;
    }
  }

  /** Every mesh / line / points / sprite of the scene (hidden ones too): what there is to compile and draw. */
  renderables() {
    const out = [];
    this.scene.traverse((o) => { if ((o.isMesh || o.isPoints || o.isLine || o.isSprite) && o.material) out.push(o); });
    return out;
  }

  /** `renderer.compile` for `objects` (null = the whole scene) with `target` bound (the program variant depends on it); returns the materials. */
  compileObjects(objects, target) {
    const r = this.renderer, prev = r.getRenderTarget(), made = target ? null : this.compileShadows(objects ?? this.renderables());
    r.setRenderTarget(target);
    try {
      // (a stand-in for the scene that holds just these objects: the lights and fog still come from the real scene)
      const visit=f=>objects?objects.forEach(f):this.scene.traverse(f);
      const input=this.compileExtras&&(this.done||!this.rest)?{traverseVisible() {},traverse:f=>visit(o=>{
        f(o);
        // First-focus materials use the same real lighting/fog and this exact object's program.
        // Returned materials join the existing readiness wait and sliced compile budget.
        for(const extra of this.compileExtras(o))f(extra);
      })}:objects?{traverseVisible() {},traverse:visit}:this.scene;
      const all = r.compile(input, this.camera, this.scene);
      made?.forEach((m) => all.add(m));
      return all;
    } finally { r.setRenderTarget(prev); }
  }

  /** #3595: `renderer.compile` knows nothing of the shadow pass, whose programs then held up the first picture with them in it (the trees': 5 s). Here they are
   *  compiled for the casters in `objects`, as three r170's getDepthMaterial makes them; one stand-in material for each kind. Returns the materials. */
  compileShadows(objects) {
    const r = this.renderer, items = [];
    if (!r.shadowMap?.enabled) return new Set();
    this.depths ??= new Map();
    for (const o of objects) for (const m of o.castShadow && o.isMesh ? [o.material].flat() : []) {
      if (!m) continue;
      const own = o.customDepthMaterial, g = o.geometry;
      const key = [own?.customProgramCacheKey() ?? '', m.shadowSide ?? m.side, m.map?.channel, m.alphaMap?.channel, m.alphaTest > 0, !!m.displacementMap,
        o.isInstancedMesh ? 1 + !!o.instanceColor : 0, o.isSkinnedMesh, o.isBatchedMesh, Object.keys(g?.morphAttributes ?? {}), g?.morphAttributes?.position?.length].join();
      if (this.depths.has(key)) continue;
      const d = own ?? new THREE.MeshDepthMaterial({ depthPacking: THREE.RGBADepthPacking });
      d.side = m.shadowSide ?? { [THREE.FrontSide]: THREE.BackSide, [THREE.BackSide]: THREE.FrontSide, [THREE.DoubleSide]: THREE.DoubleSide }[m.side];
      d.map = m.map; d.alphaMap = m.alphaMap; d.alphaTest = m.alphaTest; d.displacementMap = m.displacementMap;
      this.depths.set(key, d); // (kept: the program lives as long as a material uses it)
      items.push(Object.create(o, { material: { value: d } }));
    }
    if (!items.length) return new Set();
    const prev = r.getRenderTarget();
    r.setRenderTarget(this.depthTarget ??= new THREE.WebGLRenderTarget(1, 1)); // (not the screen: no tone mapping or colour space; and no fog, which is part of a program's key)
    try { return r.compile({ traverseVisible() {}, traverse: (f) => items.forEach(f) }, this.camera, this.clear ??= Object.create(this.scene, { fog: { value: null } })); } finally { r.setRenderTarget(prev); }
  }

  /** Resolves when every program of `materials` is ready, after `maxMs`, or when one cannot be read (a disposed material,
   *  a lost context): never rejects, never waits for ever (three's compileAsync does, see #669 above). */
  whenReady(materials, maxMs, onLeft = null, stallMs = Infinity) { // (`stallMs`, #3386: also when no further program got ready for that long)
    const r = this.renderer, left = new Set(materials), end = performance.now() + maxMs;
    let count = left.size, moved = performance.now();
    return new Promise((resolve) => {
      const check = () => {
        try {
          for (const m of left) { const p = r.properties.get(m).currentProgram; if (!p || p.isReady()) left.delete(m); }
        } catch { left.clear(); }
        onLeft?.(left.size);
        if (left.size !== count) { count = left.size; moved = performance.now(); }
        if (!left.size || performance.now() > end || performance.now() - moved > stallMs) { if (left.size) this.log?.(`warm-up: ${left.size} materials not reported ready`); return resolve(); }
        setTimeout(check, 10);
      };
      if (!left.size) resolve(); else setTimeout(check, 10);
    });
  }

  startCompile(target, next) {
    const t = performance.now(), r = this.renderer;
    this.prepare(); // (#668: the lamp washes' patch of materials made since, now rather than 120 frames later; in sliced mode also before each stage)
    this.state = 'compiling';
    if (!this.targets.includes(target)) this.targets.push(target); // (#1514: objects added from now on are queued for it)
    const finish = () => { this.job = null; this.state = next; this.log?.(`warm-up: programs${target ? ' (mirror)' : ''} ${Math.round(performance.now() - t)} ms, ${r.info.programs.length} in all`); };
    if (this.slicedCompile) {
      const items = this.compileActiveOnly ? this.activeRenderables(true) : this.renderables();
      if (!target) items.forEach((o) => this.prepared.add(o));
      this.job = { target, items, i: 0, n: items.length, waiting: false, finish, materials: new Set() };
      return;
    }
    try {
      this.whenReady(this.compileObjects(null, target), WARM.timeout).then(finish);
    } catch (e) { this.log?.(`warm-up: compile failed: ${e?.message}`); finish(); }
    this.onSlowFrame();
  }

  /** Sliced compile (phones, and desktops with a larger budget since #3314): one slice per frame, the next one when the last one's programs are ready (or after WARM.ready). */
  compileSlice() {
    const j = this.job;
    if (!j || j.waiting) return;
    const r = this.renderer, t0 = performance.now(), n0 = r.info.programs?.length ?? 0, slice = new Set();
    try {
      while (j.i < j.items.length) {
        const batch = j.items.slice(j.i, j.i += WARM.batch);
        this.compileObjects(batch, j.target).forEach((m) => slice.add(m));
        if ((r.info.programs?.length ?? 0) - n0 >= this.budget.programs || performance.now() - t0 > this.budget.compileMs) break;
      }
    } catch (e) { this.log?.(`warm-up: compile failed: ${e?.message}`); j.i = j.items.length; }
    this.onSlowFrame();
    const last = j.i >= j.items.length;
    if (!this.sliced) slice.forEach((m) => j.materials.add(m));
    if (!this.sliced && !j.target) { // #3386: behind the cover (the mirror's programs compile behind play and keep the pauses) desktops hand over the next slice at once, so the driver compiles in parallel, and wait for all programs at the end: a draw with unready ones blocks the page
      if (last) { j.waiting = true; this.whenReady(j.materials, WARM.desktop.timeout, (left) => { j.ready = 1 - left / j.materials.size; }, WARM.desktop.stall).then(() => { j.waiting = false; j.finish(); }); }
      return;
    }
    j.waiting = true;
    const all = last && !this.sliced; // (desktops: every mirror program before its first draw, #3386)
    this.whenReady(all ? j.materials : slice, all ? WARM.desktop.timeout : last ? WARM.timeout : WARM.ready, null, all ? WARM.desktop.stall : Infinity).then(() => { j.waiting = false; if (last) j.finish(); });
  }

  // #3391: Apple touch devices compile this same set, including first-focus variants. Offscreen
  // objects on active layers still matter for shadows and turns. Recheck visibility at draw time.
  activeRenderables(compiling = false) {
    const items = [];
    // The game has already selected the active detail layers. Keep hidden parents out of the
    // slice count as well. A shadow caster outside the view may still be in the light's frustum.
    for (const o of this.renderables()) {
      if ((!o.visible && !o.userData.warmDraw) || !o.layers.test(this.camera.layers)) continue;
      let parent = o.parent;
      // The hidden avatar can enter a mirror on the first turn. Compile its parts on phones too,
      // but keep the extra geometry upload for desktops (#1558).
      while (parent && (parent.visible || ((compiling || !this.sliced) && parent.userData.warmDraw))) parent = parent.parent;
      if (!parent) items.push(o);
    }
    return items;
  }

  /** Draw the initial view into `target` (null = the screen), in slices (phones, and desktops since #3386). */
  startDraw(target, next) {
    this.prepare();
    if (!this.slicedCompile) { this.drawView(target); this.state = next; return true; }
    const items = this.activeRenderables(), ranges = [];
    let a = 0, verts = 0;
    for (let k = 0; k < items.length; k++) {
      const v = items[k].geometry?.attributes?.position?.count ?? 0;
      if (k > a && (k - a >= WARM.drawObjects || verts + v > WARM.drawVertices)) { ranges.push([a, k]); a = k; verts = 0; }
      verts += v;
    }
    if (items.length > a) ranges.push([a, items.length]);
    this.job = { target, next, items, ranges, i: 0, n: ranges.length, t: performance.now() };
    this.state = 'drawing';
    return this.drawSlice();
  }

  drawSlice() {
    const j = this.job, range = j?.ranges[j.i++];
    if (range) this.drawRange(j.target, j.items, range[0], range[1]);
    if (!j || j.i >= j.ranges.length) {
      this.renderer.shadowMap.needsUpdate = true; // the real view's shadows next
      this.log?.(`warm-up: first view${j?.target ? ' (mirror)' : ''} in ${j?.n ?? 0} slices, ${Math.round(performance.now() - (j?.t ?? 0))} ms`);
      this.state = j?.next ?? 'textures'; this.job = null;
    }
    return !!range;
  }

  /** Only the current slice participates in the colour and shadow passes. Leave both frusta intact. */
  drawRange(target, items, a, b) {
    const masks = items.map(o => o.layers.mask);
    for (let k = 0; k < items.length; k++) if (k < a || k >= b) items[k].layers.mask = 0;
    try {
      this.drawView(target, this.sliced ? items.slice(a, b) : null); // (desktops: show every preload; the masks keep it to this slice)
    } finally {
      items.forEach((o, k) => { o.layers.mask = masks[k]; });
    }
  }

  drawView(target, within = null) {
    const { renderer: r, scene, camera } = this, prev = r.getRenderTarget();
    try {
      r.shadowMap.needsUpdate = !target;
      r.setRenderTarget(target);
      this.withWarmVisible(() => r.render(scene, camera), within);
    } finally {
      r.setRenderTarget(prev);
      r.shadowMap.needsUpdate = true; // redraw complete shadows before showing the scene
    }
    this.onSlowFrame();
  }

  /** Every texture any material in the scene uses (hidden objects too), minus render targets' own. */
  collectTextures() {
    const found = new Set();
    const add = (v) => { if (v?.isTexture && !v.isRenderTargetTexture) found.add(v); };
    this.scene.traverse((o) => {
      for (const m of [o.material].flat()) {
        if (!m) continue;
        for (const v of Object.values(m)) add(v);
        if (m.uniforms) for (const u of Object.values(m.uniforms)) [u?.value].flat().forEach(add);
      }
    });
    return [...found];
  }

  uploadTextures() {
    const t0 = performance.now(), list = this.collectTextures(), r = this.renderer;
    let i = 0;
    // (with a timeout: a device that never has an idle moment would otherwise never get there; Safari has no idle callback)
    const idle = window.requestIdleCallback ? (f) => requestIdleCallback(f, { timeout: 500 }) : (f) => setTimeout(() => f({ timeRemaining: () => WARM.sliceMs }), 30);
    const slice = (deadline) => {
      const end = performance.now() + Math.min(WARM.sliceMs, deadline.timeRemaining());
      do { const tex = list[i++]; if (tex?.image && tex.image.complete !== false) r.initTexture(tex); } while (i < list.length && performance.now() < end);
      if (i < list.length) idle(slice);
      else { this.state = 'done'; this.log?.(`warm-up: ${list.length} textures checked in ${Math.round(performance.now() - t0)} ms, ${r.info.memory.textures} on the GPU`); }
    };
    idle(slice);
  }
}
