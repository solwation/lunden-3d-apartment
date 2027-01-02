import * as THREE from 'three';
import { Reflector } from 'three/addons/objects/Reflector.js';
import { lowMemory, appleTouch } from './lowmemory.js';
import { mistReflector } from './showermoisture.js';
import { MIRROR_VIEW } from './config.js';

// Mirror images (#50): every mirror gets a planar reflector over its glass, but only ONE is ever
// active — the nearest mirror the visitor is looking at, within MIRROR_VIEW.maxDist, on the visitor's level —
// and none while the frame rate is struggling (main.js passes `allowed`). An inactive reflector is
// hidden, so it costs nothing; the mirror's own glints material shows instead.
// All mirrors draw into ONE shared render target (#592): only one reflects at a time, and before that each mirror had
// its own 4× multisampled half-float target (~15 MB), allocated when it first reflected and (since #585) freed again
// when another took over — a new GPU texture + framebuffers every time the active mirror changed. The shared one is
// allocated once (and warmed by main.js's warm-up, `mirrorTarget()`), so turning between mirrors uploads nothing.

// #1561 (phones): a render target makes three pick a second program for every material it draws (no tone mapping,
// linear output), ~200 more programs in the warm-up's mirror stage (headless phone profile: 220 → 416), and the
// iPhone 14 Pro lost its WebGL context in the middle of that stage (crash reports: `compiling …/~4900 mirror`, 300–420
// programs). On every device (#3595; before that only `lowMemory`) the target instead claims three's screen-output path (`isXRRenderTarget` + an sRGB
// texture: the same tone mapping and output encoding as the canvas, three r170 `getProgramParameters` / `setProgram`),
// so the mirror pass reuses the screen's programs; it is 8-bit (tone-mapped sRGB fits; half the memory), and the
// reflector decodes it back to linear and skips its own tone mapping (`SCREEN_OUTPUT_MIRROR`).
// The image differs slightly: tone mapping happens before the glass tint instead of after it (*not measured on a device*).
// #3595: Direct3D needs about a second of processor time for a program, and desktops made each one twice.
const SCREEN_OUTPUT_MIRROR = true;
const RES = 512;

// #3138 (sharp mirrors): three's Reflector maps its texture over the WHOLE screen (the virtual camera has the main
// camera's projection), so a 512² target behind a mirror that fills a third of a 2560 px wide canvas gave the mirror
// ~170 texels across: a blurry avatar. Now the reflector pass renders only the mirror's own rectangle on screen
// (`mirrorRect`: its glass's corners as the virtual camera sees them; its projection is cropped to that, so the pass also culls
// everything outside it) at the canvas's own pixel density, into the corner of the shared target whose side is the
// quality level's cap (QUALITY.mirror, main.js: reallocated only on a level change). A mirror bigger than the cap on
// screen is scaled down uniformly. The reflector's texture matrix is scaled to that corner and its lookup clamped to it
// (a held frame, #592, keeps last frame's corner: a newly visible edge shows the clamped border, never other texels).
const mirrors = [];
let shared = null;
/** The one render target every mirror reflects into. */
export function mirrorTarget() {
  if (!shared && SCREEN_OUTPUT_MIRROR) {
    shared = new THREE.WebGLRenderTarget(RES, RES, { samples: appleTouch ? 0 : 4, type: THREE.UnsignedByteType, colorSpace: THREE.SRGBColorSpace });
    shared.isXRRenderTarget = true; // (three: screen tone mapping / output colour space for this target, and plain RGBA8 storage…)
    shared.texture.internalFormat = 'RGBA8'; // (…for its resolve texture too: an sRGB8 one does not match the RGBA8 MSAA buffer, the blit fails → black)
  }
  shared ??= new THREE.WebGLRenderTarget(RES, RES, { samples: 4, type: THREE.HalfFloatType });
  return shared;
}
// Something drawn only in the mirror (#691: our own avatar, ghosts.js): { before(), after() } around each reflector pass.
let extra = null;
export const setMirrorExtra = (e) => { extra = e; };
/** Every mirror's { r: reflector, level, unit } (tests). */
export const reflectors = () => mirrors;

// three's Reflector (r170) with its render target swapped for the shared one: same camera maths and shader, the
// private target it creates is never rendered to (three allocates a target's GPU memory on first use only).
class SharedReflector extends Reflector {
  constructor(geometry, options) {
    super(geometry, { ...options, textureWidth: 1, textureHeight: 1 });
    const own = this.getRenderTarget(), target = mirrorTarget(), render = this.onBeforeRender;
    const u = this.material.uniforms;
    u.tDiffuse.value = target.texture;
    u.uvMax = { value: new THREE.Vector2(1, 1) };
    this.material.fragmentShader = this.material.fragmentShader.replace('uniform vec3 color;', 'uniform vec3 color;\nuniform vec2 uvMax;')
      .replace('vec4 base = texture2DProj( tDiffuse, vUv );', 'vec4 base = texture2D( tDiffuse, clamp( vUv.xy / vUv.w, vec2( 0.0 ), uvMax ) );');
    geometry.computeBoundingBox();
    const b = geometry.boundingBox;
    this.corners = [[b.min.x, b.min.y], [b.max.x, b.min.y], [b.min.x, b.max.y], [b.max.x, b.max.y]].map(([x, y]) => new THREE.Vector3(x, y, 0));
    this.rect = new THREE.Vector4(-1, -1, 1, 1);
    this.getRenderTarget = () => target;
    this.onBeforeRender = function (renderer, scene, camera, ...rest) {
      if (this.hold) return; // this frame keeps the image of the last one (updateReflections' `skip`)
      if (!mirrorRect(this, camera, this.rect, true)) this.rect.set(-1, -1, 1, 1);
      const [x0, y0, x1, y1] = this.rect.toArray(), buf = renderer.getDrawingBufferSize(size);
      const W = target.width, H = target.height, rw = (x1 - x0) / 2 * buf.x, rh = (y1 - y0) / 2 * buf.y;
      const k = Math.min(1, W / rw, H / rh), w = Math.min(W, Math.max(1, Math.ceil(rw * k))), h = Math.min(H, Math.max(1, Math.ceil(rh * k)));
      target.viewport.set(0, 0, w, h); target.scissor.set(0, 0, w, h); target.scissorTest = true;
      crop.set(2 / (x1 - x0), 0, 0, -(x1 + x0) / (x1 - x0), 0, 2 / (y1 - y0), 0, -(y1 + y0) / (y1 - y0), 0, 0, 1, 0, 0, 0, 0, 1);
      saved.copy(camera.projectionMatrix);
      camera.projectionMatrix.premultiply(crop); // three's Reflector copies it into its virtual camera and texture matrix
      const set = renderer.setRenderTarget;
      let drew = false; // (three's Reflector returns early, its texture matrix untouched, when the camera is behind the glass)
      renderer.setRenderTarget = function (t, ...a) { if (t === own) drew = true; return set.call(this, t === own ? target : t, ...a); };
      try { extra?.before(); render.call(this, renderer, scene, camera, ...rest); } finally {
        renderer.setRenderTarget = set; camera.projectionMatrix.copy(saved); extra?.after();
      }
      if (!drew) return;
      u.textureMatrix.value.premultiply(scale.makeScale(w / W, h / H, 1)); // [0, 1] of the crop → the target's used corner
      u.uvMax.value.set((w - 0.5) / W, (h - 0.5) / H);
      this.userData.mirrorPx = [w, h];
    };
    this.dispose = () => this.material.dispose();
  }
}
const size = new THREE.Vector2(), crop = new THREE.Matrix4(), saved = new THREE.Matrix4(), scale = new THREE.Matrix4(), c = new THREE.Vector4();
/** The mirror's glass on screen as NDC [x0, y0, x1, y1] in `out`, clipped to the screen; false if it is off screen or
 * wholly behind the camera, the whole screen when only some corners are (close up: the crop would be ill-defined).
 * `virtual`: as Reflector's virtual camera sees it. That camera is the real one reflected in the glass, its x axis
 * turned round to stay a rotation, so a point ON the glass has the real view's coordinates with x negated. */
function mirrorRect(r, camera, out, virtual = false) {
  let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity, behind = 0;
  for (const p of r.corners) {
    c.set(p.x, p.y, p.z, 1).applyMatrix4(r.matrixWorld).applyMatrix4(camera.matrixWorldInverse);
    if (virtual) c.x = -c.x;
    c.applyMatrix4(camera.projectionMatrix);
    if (c.w < camera.near) { behind++; continue; }
    const x = c.x / c.w, y = c.y / c.w;
    x0 = Math.min(x0, x); x1 = Math.max(x1, x); y0 = Math.min(y0, y); y1 = Math.max(y1, y);
  }
  if (behind === r.corners.length) return false;
  if (behind) { out.set(-1, -1, 1, 1); return true; }
  x0 = Math.max(x0, -1); y0 = Math.max(y0, -1); x1 = Math.min(x1, 1); y1 = Math.min(y1, 1);
  if (x1 - x0 < 1e-3 || y1 - y0 < 1e-3) return false;
  out.set(x0, y0, x1, y1);
  return true;
}

/** Put a reflector over a mirror. `geometry` lies in the parent's local frame facing +z. */
export function addReflector(parent, geometry, { level = 0, unit = null, offset = 0.0015, color = 0xc6ccd0, name = '', dim = 1, mist = false } = {}) {
  const r = new SharedReflector(geometry, { color, clipBias: 0.003 });
  if (SCREEN_OUTPUT_MIRROR) { // #1561: the image is already tone-mapped and sRGB-encoded: decode it, tint, encode once
    const m = r.material;
    m.toneMapped = false;
    m.fragmentShader = m.fragmentShader.replace(/vec4 base = (texture2D\( tDiffuse, .* \));/, 'vec4 base = sRGBTransferEOTF( $1 );');
  }
  if (dim !== 1) { // a lit mirror's image (#339): scaled down after the overlay tint (the overlay cannot dim highlights)
    const m = r.material;
    m.uniforms.dim = { value: dim };
    m.fragmentShader = m.fragmentShader.replace('uniform vec3 color;', 'uniform vec3 color;\nuniform float dim;')
      .replace('gl_FragColor = vec4( blendOverlay( base.rgb, color ), 1.0 );', 'gl_FragColor = vec4( blendOverlay( base.rgb, color ) * dim, 1.0 );');
  }
  if (mist) mistReflector(r.material); // #2189: a bathroom mirror that fogs over after a shower
  r.position.z = offset;
  r.visible = false;
  parent.add(r);
  r.userData.made = { level, unit, offset, color, name, dim, mist };
  mirrors.push({ r, level, unit, name });
  return r;
}
/** A copy of a mirror that is thrown away (#3545). */
export function dropReflector(r) { const i = mirrors.findIndex((m) => m.r === r); if (i !== -1) mirrors.splice(i, 1); }

const shownParents = (o) => { for (let q = o; q; q = q.parent) if (!q.visible) return false; return true; };
const p = new THREE.Vector3(), n = new THREE.Vector3(), toCam = new THREE.Vector3(), fwd = new THREE.Vector3(), seen = new THREE.Vector4();

let lastActive = null;
/** Pick the one mirror to reflect this frame (or none). `skip`: if it is the same mirror as last frame, show last
 * frame's image instead of drawing the room again (#592: the quality level's cadence, and never in the same frame as a
 * shadow-map redraw); a mirror that has just become active always draws. `unit` is the visited flat's group, null elsewhere (#3110). */
export function updateReflections(camera, level, allowed, skip = false, unit = null) {
  let best = null, bestScore = Infinity;
  if (allowed) {
    camera.updateMatrixWorld(); // (its inverse for mirrorRect: the loop moved it this frame)
    camera.getWorldDirection(fwd);
    for (const m of mirrors) {
      if (m.unit !== unit || m.level !== level || !shownParents(m.r.parent)) continue; // e.g. the hall mirror hidden by F
      m.r.getWorldPosition(p);
      n.set(0, 0, 1).transformDirection(m.r.matrixWorld);
      toCam.subVectors(camera.position, p);
      const dist = toCam.length();
      if (dist > MIRROR_VIEW.maxDist || toCam.dot(n) <= 0) continue; // too far, or behind the glass
      if (!mirrorRect(m.r, camera, seen)) continue;                  // not in view (#3138: any part of the glass on screen)
      const facing = Math.max(0.05, -fwd.dot(toCam.normalize()));    // 1 = looking straight at it
      const score = dist * (2 - facing);
      if (score < bestScore) { bestScore = score; best = m; }
    }
  }
  for (const m of mirrors) m.r.visible = m === best;
  if (best) best.r.hold = skip && best === lastActive;
  lastActive = best;
  return best !== null;
}
