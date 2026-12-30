import * as THREE from 'three';
import { LOW_MEMORY } from './config.js';
// Phones and tablets get a smaller memory footprint (LOW_MEMORY, #585; lighter campus facades, #589): iOS otherwise
// kills the tab after a few steps. iPadOS can report "Macintosh" when requesting desktop pages.
export const appleTouch = typeof navigator !== 'undefined' && (/iPhone|iPad|iPod/i.test(navigator.userAgent)
  || (/Macintosh/.test(navigator.userAgent) && navigator.maxTouchPoints > 1));
// `&lowmem` also forces the phone budget on desktop.
export const lowMemory = typeof navigator !== 'undefined' && (appleTouch || /Mobi|Android/i.test(navigator.userAgent)
  || (typeof location !== 'undefined' && /[?&]lowmem\b/.test(location.search)));

/**
 * Phone only (#628/#1359): cap a static canvas at the existing upload limit immediately, then free
 * its CPU bitmap after upload. Hidden textures otherwise retain large sources until first shown.
 * Desktop is untouched. Use it ONLY for textures
 * that are drawn once and never redrawn (no later `needsUpdate`) and are not cloned/shared after the upload: the canvas
 * shrinks to 1×1, so a second upload would show a blank texture. Returns `tex`.
 */
export function freeCanvasAfterUpload(tex) {
  if (!lowMemory) return tex;
  // #1359: hidden static canvases may not upload for a long time. Keep only the same
  // resolution the phone renderer would upload, rather than retaining their large CPU bitmaps.
  const c = tex.image, limit = LOW_MEMORY.maxTextureSize;
  if (typeof HTMLCanvasElement !== 'undefined' && c instanceof HTMLCanvasElement && Math.max(c.width, c.height) > limit) {
    const scale = limit / Math.max(c.width, c.height), w = Math.max(1, Math.floor(c.width * scale)), h = Math.max(1, Math.floor(c.height * scale));
    const scratch = document.createElement('canvas'); scratch.width = w; scratch.height = h;
    const small = scratch.getContext('2d'), context = c.getContext('2d');
    if (small && context) {
      small.drawImage(c, 0, 0, w, h);
      c.width = w; c.height = h; // preserve the source's identity and normalized atlas UVs
      context.drawImage(scratch, 0, 0);
    }
    scratch.width = scratch.height = 1;
  }
  tex.onUpdate = () => {
    tex.onUpdate = null;
    const c = tex.image;
    if (typeof HTMLCanvasElement !== 'undefined' && c instanceof HTMLCanvasElement) { c.width = 1; c.height = 1; }
  };
  return tex;
}

const GL_RELOAD_KEY = 'lunden.glReloadAt', GL_RELOAD_GAP = 60 * 1000;
// #3390: a restored iPhone tab was rebuilding the same expensive framebuffers on reload.
// Choose the limits before allocating them. The saved graphics settings still belong to the player.
export function recentGraphicsReload() {
  try {
    const at = Number(sessionStorage.getItem(GL_RELOAD_KEY));
    const age = Date.now() - at;
    return at > 0 && age >= 0 && age < 10 * 60 * 1000;
  } catch { return false; }
}
/**
 * Phone only (#628): once a lost WebGL context is restored, three re-uploads every texture from its source, but the canvases
 * freed by `freeCanvasAfterUpload` are 1×1, so curtains, rugs, signs and posters would turn blank. Reload the page instead
 * (`reload()` saves the place and world like "Ladda om"; the page resumes where the visitor was). At most one automatic
 * reload per 60 s (sessionStorage), so a flapping context can never loop; then it logs and calls `onSkip` (the page offers
 * a tap-to-reload notice, #1128: the scene is broken until a reload). Desktops too since #3320: their freed geometry copies
 * (`freeSceneGeometryCopies`) would re-upload as empty buffers; only `&keepgeo` (nothing freed) leaves a desktop as it was.
 */
export function reloadOnContextRestore(canvas, reload, onSkip) {
  if (!lowMemory && KEEP_GEO) return; // #3320: desktops free their geometry copies too, so they need the reload as well
  let lost = false;
  canvas.addEventListener('webglcontextlost', (e) => { lost = true; e.preventDefault(); }); // lets the browser restore it
  canvas.addEventListener('webglcontextrestored', () => {
    if (!lost) return;
    let last = 0;
    try { last = Number(sessionStorage.getItem(GL_RELOAD_KEY)) || 0; } catch { /* blocked */ }
    if (Date.now() - last < GL_RELOAD_GAP) {
      // The freed normals/uv re-upload as empty buffers, so most meshes stop drawing while the position-only
      // architecture edges remain: walls look like see-through wireframes (#1128). Offer a manual reload instead.
      console.warn('WebGL context restored again within 60 s: no second reload (#628)');
      onSkip?.();
      return;
    }
    try { sessionStorage.setItem(GL_RELOAD_KEY, String(Date.now())); } catch { /* blocked: no guard, but a reload still beats blank textures */ }
    reload();
  });
}

/** `&keepgeo` keeps the CPU copies (A/B comparison of #628 step 4; desktops since #3320). */
const KEEP_GEO = typeof location !== 'undefined' && /[?&]keepgeo\b/.test(location.search);
const GEO_FREE = ['normal', 'uv', 'uv1', 'color', 'plantWind'];
const noop = () => {};
let canaryOn = false;
const reported = new WeakSet();
/** Report once per attribute through console.error (src/crashlog.js keeps only console.error lines, #1691). */
function reportFreed(attr, what) {
  if (reported.has(attr)) return;
  reported.add(attr);
  console.error(`freeGeometryAfterUpload: a freed vertex attribute was ${what} (#628/#1691)`, `attribute=${attr.cpuFreedName || attr.name || '?'}`, `geometry=${attr.cpuFreedLabel || '?'}`);
}
/**
 * Once: a copy of an attribute whose array was freed would upload an empty buffer, and marking one for upload makes three
 * throw "Resizing buffer attributes is not supported" in render (froze phones in #1560, #1595, #1688). Both are bugs to
 * fix at the maker, but the second must never crash: the `needsUpdate` setter reports it once and does NOT raise
 * `version`, so the GPU keeps its stale (still valid) buffer instead of three throwing (#1691).
 */
function canary() {
  if (canaryOn) return;
  canaryOn = true;
  const copy = THREE.BufferAttribute.prototype.copy;
  THREE.BufferAttribute.prototype.copy = function (source) {
    if (source.cpuFreed) reportFreed(source, 'cloned');
    return copy.call(this, source);
  };
  const d = Object.getOwnPropertyDescriptor(THREE.BufferAttribute.prototype, 'needsUpdate');
  if (d?.set) Object.defineProperty(THREE.BufferAttribute.prototype, 'needsUpdate', { ...d, set(v) {
    if (v === true && this.cpuFreed) { reportFreed(this, 'marked for upload'); return; }
    d.set.call(this, v);
  } });
}
/**
 * Free a geometry's CPU copies once they are on the GPU (#628 step 4). three keeps every vertex attribute array for as
 * long as the geometry lives (the phone profile held ~138 MB; the desktop one ~150 MB of normals / colours / uv after a
 * walk, #3320: freed on desktops too, without the phone's normal packing). Only the attributes the
 * shader reads and the CPU never does are released (`names`: normals, uv, vertex colours, plant-wind data); `position`
 * and `index` stay because raycasts, TriGrid, DetailCuller bounds and the architecture edges read them. After the upload
 * (three's `onUploadCallback`, fired once when the GL buffer is created) the array becomes an empty typed array of the
 * same kind: `count`/`itemSize` stay, so a raycast's uv/normal interpolation reads NaN instead of throwing. Use it ONLY
 * for geometry that is built once, not deformed (cloth, curtains, bedding recompute normals), not read back and not cloned
 * AFTER it has been drawn: a clone of a freed attribute would upload an empty buffer (`cloneOfFreedAttribute` warns).
 * Returns `geo`.
 */
export function freeGeometryAfterUpload(geo, names = GEO_FREE) {
  if (KEEP_GEO || !geo?.attributes || geo.attributes.bedCare || geo.userData.keepCpu) return geo;
  if (Object.values(geo.attributes).some((a) => usageOf(a) !== 35044)) return geo; // a dynamic attribute: the geometry is rewritten while playing
  canary();
  for (const n of names) {
    const own = geo.attributes[n], a = own?.data?.packedColor ? own.data : own; // (#3404: a packed colour's array lives on its own buffer)
    if (!a || a.isInterleavedBufferAttribute || !a.array?.length) continue;
    a.onUpload(() => {
      a.array = new a.array.constructor(0); a.cpuFreed = true; a.onUploadCallback = noop;
      a.cpuFreedName = n; a.cpuFreedLabel = geo.name || geo.userData.freeLabel || geo.uuid; // #1691: names for the canary's report
    });
  }
  return geo;
}

/** An attribute's usage; a packed colour (#3404) keeps it on its buffer. Other interleaved attributes have none, as before. */
const usageOf = (a) => (a.data?.packedColor ? a.data.usage : a.usage);

const handled = new WeakSet();
/**
 * Phones (#628 step 4) and desktops (#3320, without packing): hook `freeGeometryAfterUpload` on every mesh geometry under `root`, so each one gives its
 * normals / uv / vertex colours / plant-wind data back once it is on the GPU (also later, for things hidden until first
 * shown). Skipped: skinned meshes and morph targets (they are re-read), geometries with a dynamic attribute or a
 * `bedCare` attribute (rewritten while playing) and anything flagged `geometry.userData.keepCpu` (makers that rewrite or
 * read their arrays after the build: watering, fruit, the drawing sheet's hit.uv). Call it once the scene is built, before
 * the first draw (`renderer`: normals are only packed while it holds no geometry yet). Returns the number of geometries hooked.
 */
export function freeSceneGeometryCopies(root, renderer) {
  if (KEEP_GEO) return 0;
  const pack = lowMemory && (!renderer || renderer.info.memory.geometries === 0); // (phones only: desktops keep float normals, #3320) // nothing uploaded yet: replacing a normal attribute would leak its GL buffer otherwise
  let n = 0;
  root.traverse((o) => {
    const g = o.geometry;
    if (!o.isMesh || o.isSkinnedMesh || !g || handled.has(g) || (g.morphAttributes && Object.keys(g.morphAttributes).length)) return;
    handled.add(g);
    if (!g.userData.freeLabel) { let p = o; while (p && !p.name) p = p.parent; g.userData.freeLabel = p?.name ? (p === o ? p.name : `${p.name}>${o.type}`) : o.type; } // #1691: a geometry has no name of its own
    if (pack) packNormals(g);
    freeGeometryAfterUpload(g);
    n++;
  });
  return n;
}

const packed = new WeakMap();
/**
 * Phone only: the normals as normalized signed bytes (4 per vertex, 4-byte aligned) instead of 3 floats: 12 → 4 bytes on the
 * GPU. Normalize each direction first (#1875): e.g. r170 LatheGeometry can emit nonunit end normals. Zero normals stay zero.
 * The axis-aligned normals of boxes and planes are exact (±127/127); each unit component is off by < 0.4 %. MUST run before the
 * geometry's first upload (the old GL buffer of an uploaded attribute would leak) — `freeSceneGeometryCopies` runs before the
 * first draw. Skipped for dynamic attributes (their normals are rewritten as floats) and `keepCpu`. Shared attributes stay shared.
 */
function packNormals(geo) {
  const a = geo.attributes.normal;
  if (!a || geo.userData.keepCpu || a.isInterleavedBufferAttribute || a.itemSize !== 3 || !(a.array instanceof Float32Array) || a.usage !== 35044
    || Object.values(geo.attributes).some((x) => x.usage !== 35044)) return;
  let q = packed.get(a);
  if (!q) {
    const out = new Int8Array(a.count * 4);
    for (let i = 0, n = a.count; i < n; i++) {
      const x = a.array[i * 3], y = a.array[i * 3 + 1], z = a.array[i * 3 + 2];
      const lengthSq = x * x + y * y + z * z, scale = lengthSq > 0 ? 127 / Math.sqrt(lengthSq) : 0;
      out[i * 4] = Math.round(x * scale); out[i * 4 + 1] = Math.round(y * scale); out[i * 4 + 2] = Math.round(z * scale);
    }
    q = new THREE.BufferAttribute(out, 4, true);
    packed.set(a, q);
  }
  geo.setAttribute('normal', q);
}

const packedData = new WeakMap(); // source attribute → its packed copy (null = left alone), so shared attributes stay shared
/**
 * Phone only (#3404): the other data only the shader reads, in fewer bytes per vertex. Same rules as `packNormals`: before the
 * first upload, never dynamic, `keepCpu` or `bedCare` geometry. Every size stays a multiple of 4 bytes.
 * - vertex colours 12 → 8: normalized 16-bit, padded with stride 4 but still three components (a four-component colour would
 *   switch on vertex alpha and double the shader programs). Left alone outside 0…1.
 * - uv / uv1 8 → 4: half floats, only within ±1, where the error (2⁻¹²) is an eighth of a texel in the phones' 512 px textures.
 * - plantWind 16 → 8: half floats.
 * Call it after `DetailCuller.buildProxies`, which merges the plain float arrays. A packed attribute keeps its source's version,
 * which the proxies compare.
 */
export function packSceneShaderData(root, renderer) {
  if (!lowMemory || KEEP_GEO || (renderer && renderer.info.memory.geometries !== 0)) return;
  root.traverse((o) => { if (o.isMesh && !o.isSkinnedMesh && o.geometry && !Object.keys(o.geometry.morphAttributes ?? {}).length) packShaderData(o.geometry); });
}
function packShaderData(geo) {
  if (geo.userData.keepCpu || geo.attributes.bedCare || Object.values(geo.attributes).some((x) => usageOf(x) !== 35044)) return;
  for (const [name, make] of [['color', packColor], ['uv', packUnitHalf], ['uv1', packUnitHalf], ['plantWind', packHalf]]) {
    const a = geo.attributes[name];
    if (!a || a.isInterleavedBufferAttribute || a.isInstancedBufferAttribute || !(a.array instanceof Float32Array)) continue;
    if (!packedData.has(a)) packedData.set(a, make(a));
    const q = packedData.get(a);
    if (!q) continue;
    (q.data ?? q).version = a.version;
    geo.setAttribute(name, q);
    freeGeometryAfterUpload(geo, [name]);
  }
}
function packColor(a) {
  if (a.itemSize !== 3 || a.array.some((v) => !(v >= 0 && v <= 1))) return null;
  const out = new Uint16Array(a.count * 4);
  for (let i = 0, n = a.count; i < n; i++) for (let k = 0; k < 3; k++) out[i * 4 + k] = Math.round(a.array[i * 3 + k] * 65535);
  const data = new THREE.InterleavedBuffer(out, 4);
  data.packedColor = true;
  return new THREE.InterleavedBufferAttribute(data, 3, 0, true);
}
function packHalf(a) {
  if (a.itemSize % 2) return null;
  // toHalfFloat cuts the 13 mantissa bits a half lacks: add half a step first, so it rounds to the nearest (0 and 1 stay exact)
  const rounded = Float32Array.from(a.array), bits = new Uint32Array(rounded.buffer);
  for (let i = 0; i < bits.length; i++) bits[i] += 0x1000;
  return new THREE.Float16BufferAttribute(Uint16Array.from(rounded, THREE.DataUtils.toHalfFloat), a.itemSize);
}
function packUnitHalf(a) { return a.array.some((v) => !(Math.abs(v) <= 1)) ? null : packHalf(a); }

/**
 * Live size of the WebGL buffers (vertices, indices, instances) in bytes, for the crash report (#3404): three has no such
 * number and `gpuMB` counted textures only, while a walk through the flat and the yard fills more than 100 MB of buffers on
 * a phone. Wraps this one context's calls; call it before the first upload. Returns a function giving the current sum.
 */
export function countBufferBytes(gl) {
  const size = new WeakMap(), bound = new Map(), { bindBuffer, bufferData, deleteBuffer, bindVertexArray } = gl;
  let live = 0;
  gl.bindBuffer = (target, buffer) => { bound.set(target, buffer); return bindBuffer.call(gl, target, buffer); };
  // (the index binding belongs to the vertex array: unknown after a switch until it is bound again, as three always does)
  gl.bindVertexArray = (vao) => { bound.delete(gl.ELEMENT_ARRAY_BUFFER); return bindVertexArray.call(gl, vao); };
  gl.bufferData = (target, data, ...rest) => {
    const buffer = bound.get(target);
    if (buffer) {
      const n = typeof data === 'number' ? data : data?.byteLength ?? 0;
      live += n - (size.get(buffer) ?? 0); size.set(buffer, n);
    }
    return bufferData.call(gl, target, data, ...rest);
  };
  gl.deleteBuffer = (buffer) => {
    if (buffer) { live -= size.get(buffer) ?? 0; size.delete(buffer); }
    return deleteBuffer.call(gl, buffer);
  };
  return Object.assign(() => live, { bound: (target) => bound.get(target) ?? null }); // (#3418: idlegpu.js learns an attribute's buffer from `bound`)
}
