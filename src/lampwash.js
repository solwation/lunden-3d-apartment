import * as THREE from 'three';
import { INTERACTION_MATERIAL_SOURCE } from './interactionoutline.js';
import { LEVELS, LIGHTING } from './config.js';
import { shadeRows } from './lampshade.js';

import { rememberFragmentCompile } from './vertexcompile.js';
export { hasNativeVertexCompile } from './vertexcompile.js';

// The lamps' light wherever the visitor is (#276, #294, #295). The pool of point lights only lights the few lamps that
// matter to the visitor (constant light count), so a lit room you had walked out of went dark around its glowing
// shade. So every lamp (the small ones and the ceiling lamps, every pool-light anchor) ALSO lights everything inside
// the flat in the shaders of the lit materials themselves (onBeforeCompile on every MeshStandard/Lambert/Phong material,
// no extra mesh or draw call): exactly as its pool light would (three's point-light fall-off with the same range,
// Lambert on the surface's own diffuse colour, no specular), summed in linear with the rest of the lighting, and only
// where the lamp sees the point: its visibility polygon in plan (rays to the walls, closed doors and the façade line,
// built once) is one row of a float texture, the distance along each ray. Lamp data (position, range, colour ×
// intensity, how much of it shows, its level) is a small float texture updated when it changes.
// Per lamp this light shows k × (1 − pool) (k = how far on it is, pool = how much of its pool light it has now) and
// the pool light k × pool, so a lit lamp lights its room the same whether the visitor stands next to it, across the
// room, in another room, on the other floor or outside (#294). Only the pool light adds specular glints near it.

const W = LIGHTING.wash;

/** Nearest hit of the ray (ox, oz) + t·(dx, dz) on a segment: { t, i } (i = the segment's index), t ≤ max. */
export function cast(segs, ox, oz, dx, dz, max) { // (also the windows' sky light, windowlight.js #2152)
  let best = { t: max, i: -1 };
  segs.forEach(([ax, az, bx, bz], i) => {
    const ex = bx - ax, ez = bz - az, den = dx * ez - dz * ex;
    if (Math.abs(den) < 1e-12) return;
    const t = ((ax - ox) * ez - (az - oz) * ex) / den;
    const u = ((ax - ox) * dz - (az - oz) * dx) / den;
    if (t > 1e-4 && t < best.t && u >= 0 && u <= 1) best = { t, i };
  });
  return best;
}

/** The GLSL added to a lit material: declarations (after <common>) and the light (after <lights_fragment_end>). */
function chunks(n, boxes, sfx, spare) {
  const head = /* glsl */ `
    uniform highp sampler2D uLampData${sfx}; // per lamp (x): row 0 x y z range, row 1 colour × intensity and how much shows, row 2 ray origin x z, level, the y between its levels, rows 3-4 the shade (axis + inner cos; outer cos, leak, up, boost; boost 0 = bare)
    uniform highp sampler2D uLampVis${sfx};  // per lamp (row): the distance along each of LW_RAYS rays to what stops it
    #define LW_COUNT${sfx} ${n}
    ${spare ? `uniform int uLampCount${sfx}; // how many of them there are: room is kept for copies (#3545)` : ''}
    #define LW_RAYS${sfx} ${W.rays}.0
    vec3 lampWash${sfx}(vec3 viewPos, vec3 viewNormal) {
      mat3 rt = transpose(mat3(viewMatrix));
      vec3 p = rt * (viewPos - viewMatrix[3].xyz), nw = rt * viewNormal;
      vec3 sum = vec3(0.0);
      if (!(${boxes.map((box) => `(p.x > ${box.x0.toFixed(3)} && p.x < ${box.x1.toFixed(3)} && p.z > ${box.z0.toFixed(3)} && p.z < ${box.z1.toFixed(3)} && p.y > ${box.y0.toFixed(3)} && p.y < ${box.y1.toFixed(3)})`).join(' || ')})) return sum;
      for (int i = 0; i < LW_COUNT${sfx}; i++) {
        ${spare ? `if (i >= uLampCount${sfx}) break;` : ''}
        vec4 b = texelFetch(uLampData${sfx}, ivec2(i, 1), 0);
        if (b.w < 0.002) continue;
        vec4 c = texelFetch(uLampData${sfx}, ivec2(i, 2), 0);
        if (abs(c.z - (p.y > c.w ? 1.0 : 0.0)) > 0.5) continue;
        vec4 a = texelFetch(uLampData${sfx}, ivec2(i, 0), 0);
        vec3 d = a.xyz - p;
        float r2 = dot(d, d);
        if (r2 > a.w * a.w) continue;
        float r = sqrt(r2), cosT = dot(nw, d / r);
        if (cosT <= 0.0) continue;
        // inside the lamp's visibility polygon? (the distance along the ray towards this point, between two rays)
        vec2 o = p.xz - c.xy;
        float t = fract(atan(o.y, o.x) / 6.2831853 + 1.0) * LW_RAYS${sfx};
        float t0 = min(floor(t), LW_RAYS${sfx} - 1.0);
        int r0 = int(t0), r1 = int(mod(t0 + 1.0, LW_RAYS${sfx}));
        float reach = mix(texelFetch(uLampVis${sfx}, ivec2(r0, i), 0).r, texelFetch(uLampVis${sfx}, ivec2(r1, i), 0).r, t - t0);
        if (length(o) > reach + 0.05) continue;
        float q = clamp(1.0 - pow(r / a.w, 4.0), 0.0, 1.0);
        // a shaded lamp (#2191, lampshade.js shadeGain): a lobe along its axis, a weaker one the other way, a leak between
        vec4 s4 = texelFetch(uLampData${sfx}, ivec2(i, 4), 0);
        float shape = 1.0;
        if (s4.w > 0.0) {
          vec4 s3 = texelFetch(uLampData${sfx}, ivec2(i, 3), 0);
          float cA = dot(s3.xyz, -d / r);
          shape = s4.w * max(max(s4.y, smoothstep(s4.x, s3.w, cA)), s4.z * smoothstep(s4.x, s3.w, -cA));
        }
        sum += b.rgb * (b.w * shape * cosT * q * q / max(r2, 0.01));
      }
      return sum;
    }`;
  const body = /* glsl */ `
    reflectedLight.directDiffuse += lampWash${sfx}(-vViewPosition, normal) * BRDF_Lambert(material.diffuseColor);`;
  return { head, body };
}

/**
 * Set up the lamps' light for `entries` ([{ owner, lamp, k }]: lamp = a pool-light anchor { pos, color, intensity, range,
 * level }, k = how strong it is, 1 = like its pool light). Returns a LampWashes: entries[i]'s on-ness and pool share
 * are set with set(i, k, pool) and commit() (Lights.update), patch(scene) adds the light to the scene's materials.
 */
export function buildLampWashes(scene, world, entries, opts = {}) {
  const used = entries.filter((e) => e.k);
  const spare = opts.spare ?? 0, n = Math.max(1, used.length + spare), RAYS = W.rays, sfx = opts.suffix ?? '';
  const { x: SX, z: SZ } = world?.size ?? {}, [zN, zS] = W.facade;
  const levelOf = (d) => (d.object.position.y > LEVELS[0].floor + 1.6 ? 1 : 0);
  const vis = new Float32Array(n * RAYS), data = new Float32Array(n * 5 * 4);
  const split = LEVELS[1].floor - 0.1; // (L1007's: where its two levels meet)
  const bake = (e, i) => {
    const { lamp, k } = e, level = lamp.level;
    const segs = lamp.segs ?? [...world.levels[level].wallSegments, // (a lamp of a flat of its own brings its walls, in world coordinates, closed doors and its outer faces included, #620)
      // closed doors stop it; a wardrobe's sliding fronts do not (#297): they end short of the ceiling, so a lamp
      // lights the wall and ceiling above the wardrobe (a front stopping its rays left a dark, jagged box there)
      ...world.doors.filter((d) => d.kind !== 'wardrobe' && levelOf(d) === level).map((d) => d.segment()),
      [0, 0, SX, 0], [SX, 0, SX, SZ], [SX, SZ, 0, SZ], [0, SZ, 0, 0]];         // the outer faces: out through a window to its glass
    // a lamp on a window board stands in the window's niche: its rays start just inside the room
    const ox = lamp.pos.x, oz = lamp.segs ? lamp.pos.z : Math.min(Math.max(lamp.pos.z, zN + 0.05), zS - 0.05);
    for (let r = 0; r < RAYS; r++) {
      const a = (r / RAYS) * Math.PI * 2;
      vis[i * RAYS + r] = cast(segs, ox, oz, Math.cos(a), Math.sin(a), lamp.range).t;
    }
    const c = new THREE.Color(lamp.color).multiplyScalar(k * lamp.intensity); // what the pool light uploads (colour × intensity)
    data.set([lamp.pos.x, lamp.pos.y, lamp.pos.z, lamp.range], (0 * n + i) * 4);
    data.set([c.r, c.g, c.b, 0], (1 * n + i) * 4);
    data.set([ox, oz, level, lamp.split ?? split], (2 * n + i) * 4);
    const shade = shadeRows(lamp); // (rows 3 and 4: the shade's axis and lobes, #2191; a row is n lamps long, so the two are n texels apart, #3535)
    data.set(shade.slice(0, 4), (3 * n + i) * 4);
    data.set(shade.slice(4), (4 * n + i) * 4);
  };
  used.forEach(bake);
  const tex = (arr, w, h, format) => {
    const t = new THREE.DataTexture(arr, w, h, format, THREE.FloatType);
    t.minFilter = t.magFilter = THREE.NearestFilter;
    t.needsUpdate = true;
    return t;
  };
  const top = LEVELS[1].floor + LEVELS[1].ceiling;
  const box = opts.boxes ?? [{ x0: -0.05, x1: SX + 0.05, z0: -0.05, z1: SZ + 0.05, y0: LEVELS[0].floor - 0.1, y1: top + 0.1 }];
  const wash = new LampWashes(used, n, data, tex(data, n, 5, THREE.RGBAFormat), tex(vis, RAYS, n, THREE.RedFormat), chunks(n, box, sfx, spare), sfx);
  if (scene) (wash.all = scene.userData.lampWashes ??= []).push(wash); // #3547: one order for every material
  if (spare) wash.uniforms[`uLampCount${sfx}`] = { value: used.length };
  wash.relocate = (lamps) => {
    used.forEach((e, i) => { if (lamps.has(e.lamp)) { bake(e, i); wash.set(i, wash.k[i], wash.pool[i]); } });
    wash.uniforms[`uLampData${sfx}`].value.needsUpdate = true;
    wash.uniforms[`uLampVis${sfx}`].value.needsUpdate = true;
  };
  /** Lamps that came later (#3545); false when there is no room. */
  wash.add = (more) => {
    if (used.length + more.length > n || !spare) return false;
    for (const e of more) { used.push(e); wash.k.push(0); wash.pool.push(0); bake(e, used.length - 1); }
    wash.uniforms[`uLampCount${sfx}`].value = used.length;
    wash.relocate(new Set());
    return true;
  };
  /** Forget lamps (#3545): the last ones take their places. */
  wash.drop = (lamps) => {
    for (let i = used.length - 1; i >= 0; i--) if (lamps.has(used[i].lamp)) { used.splice(i, 1); wash.k.splice(i, 1); wash.pool.splice(i, 1); }
    used.forEach((e, i) => { bake(e, i); wash.set(i, wash.k[i], wash.pool[i]); });
    if (spare) wash.uniforms[`uLampCount${sfx}`].value = used.length;
    wash.relocate(new Set());
  };
  return wash;
}

/** The lamps' light: per entry k (how far on) and pool (how much its pool light shows), the textures the shaders read. */
class LampWashes {
  constructor(entries, n, data, dataTex, visTex, glsl, sfx = '') {
    Object.assign(this, { entries, n, data, glsl, sfx, patched: new WeakSet(), dirty: false });
    this.uniforms = { [`uLampData${sfx}`]: { value: dataTex }, [`uLampVis${sfx}`]: { value: visTex } };
    this.k = entries.map(() => 0);
    this.pool = entries.map(() => 0);
  }

  /** How far lamp i is on and how much of it its pool light shows (the shaders show k × (1 − pool)). */
  set(i, k, pool) {
    this.k[i] = k; this.pool[i] = pool;
    const w = k * (1 - pool), at = (this.n + i) * 4 + 3;
    if (Math.abs(this.data[at] - w) > 1e-4 || (w === 0) !== (this.data[at] === 0)) { this.data[at] = w; this.dirty = true; }
  }

  /** Entry i's lamp changed colour (#409): its colour × intensity again, as built. */
  recolor(i) {
    const { lamp, k } = this.entries[i], c = new THREE.Color(lamp.color).multiplyScalar(k * lamp.intensity), at = (this.n + i) * 4;
    this.data[at] = c.r; this.data[at + 1] = c.g; this.data[at + 2] = c.b;
    this.dirty = true;
  }

  /** After a frame's set() calls: upload what changed. */
  commit() {
    if (!this.dirty) return;
    this.dirty = false;
    this.uniforms[`uLampData${this.sfx}`].value.needsUpdate = true;
  }

  /** What lamp i shows through the shaders now (tests). */
  shown(i) { return this.data[(this.n + i) * 4 + 3]; }

  /** Give every lit material under `root` the lamps' light (once per material; a compiled one is recompiled). The scene's
   *  other washes come along, always in the same order: in two orders the same shader was compiled twice (#3547). */
  patch(root) { for (const wash of this.all ?? [this]) wash.patchOwn(root); }

  patchOwn(root) {
    const { head, body } = this.glsl, uniforms = this.uniforms, sfx = this.sfx;
    root.traverse((o) => {
      if (!o.material) return;
      for (const visibleMaterial of [o.material].flat()) {
        // Temporary focus materials already delegate to this source shader. Patch the
        // source even when it was first created during focus, never the wrapper (#548).
        const m = visibleMaterial?.[INTERACTION_MATERIAL_SOURCE] ?? visibleMaterial;
        if (!m || this.patched.has(m) || !(m.isMeshStandardMaterial || m.isMeshLambertMaterial || m.isMeshPhongMaterial)) continue;
        this.patched.add(m);
        const before = m.onBeforeCompile, key = m.customProgramCacheKey;
        m.onBeforeCompile = function (shader, renderer) {
          before.call(this, shader, renderer);
          Object.assign(shader.uniforms, uniforms);
          // a material can inherit an already washed callback (viewlod.js's car clones wrap it in their dither fade,
          // #2090): this wash goes into the shader once, never as a second, redefined copy
          if (shader.fragmentShader.includes(`vec3 lampWash${sfx}(vec3`)) return;
          shader.fragmentShader = shader.fragmentShader
            .replace('#include <common>', `#include <common>\n${head}`)
            .replace('#include <lights_fragment_end>', `#include <lights_fragment_end>\n${body}`);
        };
        rememberFragmentCompile(m.onBeforeCompile, before);
        const base = key === THREE.Material.prototype.customProgramCacheKey ? () => before.toString() : key; // (the default keys on onBeforeCompile's source: now ours)
        m.customProgramCacheKey = function () { return `${base.call(this)}|lampwash${sfx}`; };
        m.needsUpdate = true;
      }
    });
  }
}
