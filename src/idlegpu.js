import * as THREE from 'three';
import { lowMemory } from './lowmemory.js';
import { IDLE_GPU } from './config.js';

/**
 * Phones only (#3418): give back the graphics memory of what has not been drawn for a while. three keeps every buffer and
 * texture on the GPU from its first draw until the page closes, so a flight over the yard still carried the whole flat. An
 * iPhone lost its WebGL context there; that memory is the reason is a suspicion, not shown.
 *
 * - Vertex data that still has its CPU array (positions, which rays and culling read, and the figures' own attributes) is
 *   parked: the GL buffer keeps its name, so vertex arrays stay valid, but holds 0 bytes. Normals, colours and uv freed by
 *   `freeGeometryAfterUpload` (#628) have nothing to come back from and stay.
 * - Textures with an intact source (a picture, a canvas not freed by `freeCanvasAfterUpload`) are disposed; three uploads
 *   them again at their next use.
 *
 * Both come back in the draw that needs them. The hook is the flag three reads on an attribute / texture right before using
 * it (`isGLBufferAttribute` in WebGLAttributes.update, `isVideoTexture` in setTexture2D; r170), in the view, the mirrors and the shadow pass
 * alike. Our own culling reads the first flag too, so it only counts while three itself draws (`drawing`).
 */
export class IdleGpu {
  /** `bufferBytes`: countBufferBytes' counter (it knows the bound buffer). Make it before anything wraps `renderer.render`. */
  constructor(renderer, bufferBytes, { now = () => performance.now(), config = IDLE_GPU, on = lowMemory } = {}) {
    Object.assign(this, { renderer, bufferBytes, now, config, on, gl: renderer.getContext(), drawing: 0, time: now(), swept: now() });
    this.attributes = new Map(); this.textures = new Map(); // → { used, … }
    this.stats = { parked: 0, restored: 0, restoredBytes: 0, textures: 0 };
    if (!on) return;
    const render = renderer.render;
    renderer.render = (...args) => { this.drawing++; this.time = this.now(); try { return render.apply(renderer, args); } finally { this.drawing--; } };
  }

  /** Once, when the scene is built and before its first draw; later objects are left as they are. */
  watch(root) {
    if (!this.on) return;
    const users = new Map(); // image → its source; a canvas painted anew for several textures cannot be uploaded again
    root.traverse((o) => {
      for (const a of Object.values(o.geometry?.attributes ?? {})) this.watchAttribute(a);
      for (const m of Array.isArray(o.material) ? o.material : o.material ? [o.material] : []) for (const k in m) {
        const t = m[k];
        if (!t?.isTexture) continue;
        const seen = users.get(t.image);
        users.set(t.image, seen === undefined || seen === t.source ? t.source : null);
        this.watchTexture(t);
      }
    });
    for (const t of this.textures.keys()) if (users.get(t.image) === null) this.textures.get(t).shared = true;
  }

  watchAttribute(a) {
    if (this.attributes.has(a) || a.isInterleavedBufferAttribute || a.isGLBufferAttribute || a.usage !== THREE.StaticDrawUsage
      || a.onUploadCallback !== THREE.BufferAttribute.prototype.onUploadCallback || !(a.array?.byteLength >= this.config.minBytes)) return;
    const r = { used: this.time, buffer: null, parked: false };
    this.attributes.set(a, r);
    a.onUpload(() => { r.buffer = this.bufferBytes.bound(this.gl.ARRAY_BUFFER); r.parked = false; r.used = this.time; });
    Object.defineProperty(a, 'isGLBufferAttribute', { configurable: true, get: () => {
      if (this.drawing) { r.used = this.time; if (r.parked) this.restore(a, r); }
      return undefined;
    } });
  }

  watchTexture(t) {
    if (this.textures.has(t) || t.constructor.name === 'VideoTexture' || t.isVideoTexture || t.isRenderTargetTexture || t.isCubeTexture || t.isDataTexture
      || t.isCompressedTexture || t.isDataArrayTexture || t.isData3DTexture) return;
    const r = { used: this.time, shared: false };
    this.textures.set(t, r);
    Object.defineProperty(t, 'isVideoTexture', { configurable: true, get: () => { if (this.drawing) r.used = this.time; return undefined; } });
  }

  restore(a, r) {
    const { gl } = this;
    gl.bindBuffer(gl.ARRAY_BUFFER, r.buffer);
    gl.bufferData(gl.ARRAY_BUFFER, a.array, a.usage);
    r.parked = false; this.stats.restored++; this.stats.restoredBytes += a.array.byteLength;
  }

  /** After a frame. Looks through the list every `sweepMs`. */
  update() {
    const now = this.now(), C = this.config;
    if (!this.on || now - this.swept < C.sweepMs) return;
    const paused = now - this.swept > C.sweepMs * 4; // the page was hidden or stalled: nothing drew, which says nothing about use
    this.swept = now;
    if (paused) { for (const m of [this.attributes, this.textures]) for (const r of m.values()) r.used = Math.max(r.used, now - C.sweepMs); return; }
    const { gl } = this;
    if (gl.isContextLost()) return;
    for (const [a, r] of this.attributes) {
      if (r.parked || !r.buffer || now - r.used < C.bufferMs || !a.array.byteLength) continue;
      if (!gl.isBuffer(r.buffer)) { r.buffer = null; continue; } // its geometry was disposed
      gl.bindBuffer(gl.ARRAY_BUFFER, r.buffer);
      gl.bufferData(gl.ARRAY_BUFFER, 0, a.usage);
      r.parked = true; this.stats.parked++;
    }
    for (const [t, r] of this.textures) {
      if (r.shared || now - r.used < C.textureMs || !this.renderer.properties.has(t) || !intact(t)) continue;
      t.dispose(); this.stats.textures++;
    }
  }
}

/** The source can be uploaded once more: not a canvas that is freed, or will be, after its one upload. */
function intact(t) {
  const c = t.image;
  return !t.onUpdate && !!c && c.width > 1 && c.height > 1 && c.complete !== false
    && ((typeof HTMLCanvasElement !== 'undefined' && c instanceof HTMLCanvasElement) || (typeof HTMLImageElement !== 'undefined' && c instanceof HTMLImageElement));
}
