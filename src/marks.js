import { discoverCreature } from './bestiaryevents.js';
import { creature } from './bestiarymetadata.js';
import * as THREE from 'three';
import { MARKS as K, BUTTERFLY } from './config.js';
import { TriGrid } from './trigrid.js';
import { magicButterflies, magicScale, foldButterfly, butterflyFold, paintButterfly } from './butterflymodel.js';
import { DETAIL_HIDDEN_LAYER } from './detail.js';

// Marks on surfaces (#96): burn marks from the lightsaber, and the shared decal system the wands (stars,
// butterflies) and the Nerf darts (paint splashes) use. A mark is a small flat quad just off the surface
// the ray hit, along its normal, at a random turn and size. Cheap: one instanced mesh per kind (hidden
// while it has none), canvas textures, one ring buffer of at most K.max marks in all (the oldest goes),
// a per-instance fade attribute, no lights. A mark on something F hides (furniture) hides with it; nothing
// is saved, so a reload clears them. A puff of smoke = one small Points cloud; the wands' butterflies (#97)
// flutter in one more instanced mesh.

const canvas = (n, draw) => {
  const c = document.createElement('canvas'); c.width = c.height = n;
  draw(c.getContext('2d'), n);
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  return t;
};
const blob = (g, x, y, r, inner, outer) => {
  const rg = g.createRadialGradient(x, y, 0, x, y, r);
  rg.addColorStop(0, inner); rg.addColorStop(1, outer);
  g.fillStyle = rg; g.beginPath(); g.arc(x, y, r, 0, Math.PI * 2); g.fill();
};

const TEXTURES = {
  // scorched: a ragged black-brown blot, a darker slash through it
  burn: () => canvas(128, (g, n) => {
    for (let i = 0; i < 14; i++) {
      const a = Math.random() * Math.PI * 2, d = Math.random() * n * 0.18;
      blob(g, n / 2 + Math.cos(a) * d, n / 2 + Math.sin(a) * d, n * (0.14 + Math.random() * 0.16), 'rgba(28,18,12,0.55)', 'rgba(40,26,16,0)');
    }
    g.strokeStyle = 'rgba(8,6,5,0.85)'; g.lineCap = 'round'; g.lineWidth = n * 0.07;
    g.beginPath(); g.moveTo(n * 0.2, n * 0.55); g.quadraticCurveTo(n * 0.5, n * 0.45, n * 0.8, n * 0.5); g.stroke();
  }),
  // the hot edge right after the hit (additive, fades in a second)
  glow: () => canvas(64, (g, n) => {
    const rg = g.createRadialGradient(n / 2, n / 2, 0, n / 2, n / 2, n / 2);
    rg.addColorStop(0, 'rgba(255,120,30,0)'); rg.addColorStop(0.45, 'rgba(255,140,40,0.9)'); rg.addColorStop(0.7, 'rgba(255,80,10,0.4)'); rg.addColorStop(1, 'rgba(255,60,0,0)');
    g.fillStyle = rg; g.fillRect(0, 0, n, n);
  }),
  // white shapes, tinted per mark (instance colour)
  star: () => canvas(64, (g, n) => {
    blob(g, n / 2, n / 2, n / 2, 'rgba(255,255,255,0.5)', 'rgba(255,255,255,0)');
    g.fillStyle = '#fff'; g.beginPath();
    for (let i = 0; i < 10; i++) { const r = (i % 2 ? 0.17 : 0.42) * n, a = (i / 10) * Math.PI * 2 - Math.PI / 2; g.lineTo(n / 2 + Math.cos(a) * r, n / 2 + Math.sin(a) * r); }
    g.fill();
  }),
  butterfly: () => canvas(BUTTERFLY.mark.size, paintButterfly),
  // a bullet hole (#196): a dark centre, a ring of chipped grey dust
  hole: () => canvas(64, (g, n) => {
    blob(g, n / 2, n / 2, n / 2, 'rgba(90,86,80,0.55)', 'rgba(120,115,108,0)');
    for (let i = 0; i < 7; i++) { const a = Math.random() * Math.PI * 2, d = n * (0.12 + Math.random() * 0.14); blob(g, n / 2 + Math.cos(a) * d, n / 2 + Math.sin(a) * d, n * 0.08, 'rgba(70,66,60,0.5)', 'rgba(70,66,60,0)'); }
    blob(g, n / 2, n / 2, n * 0.16, 'rgba(10,9,8,1)', 'rgba(20,18,16,0.9)');
  }),
  splash: () => canvas(64, (g, n) => {
    g.fillStyle = '#fff';
    g.beginPath(); g.arc(n / 2, n / 2, n * 0.2, 0, Math.PI * 2); g.fill();
    for (let i = 0; i < 9; i++) {
      const a = Math.random() * Math.PI * 2, d = n * (0.18 + Math.random() * 0.22), r = n * (0.03 + Math.random() * 0.06);
      g.beginPath(); g.arc(n / 2 + Math.cos(a) * d, n / 2 + Math.sin(a) * d, r, 0, Math.PI * 2); g.fill();
    }
  }),
};

/** A material whose alpha is multiplied by the per-instance `fade` attribute. */
function fadeMaterial(Mat, opts) {
  const m = new Mat({ transparent: true, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -4, polygonOffsetUnits: -4, ...opts });
  m.onBeforeCompile = (s) => {
    s.vertexShader = 'attribute float fade;\nvarying float vFade;\n' + s.vertexShader.replace('#include <begin_vertex>', '#include <begin_vertex>\nvFade = fade;');
    s.fragmentShader = 'varying float vFade;\n' + s.fragmentShader.replace('#include <color_fragment>', '#include <color_fragment>\ndiffuseColor.a *= vFade;');
  };
  return m;
}

/** Is `o` drawn (itself and every parent visible)? */
const shown = (o) => { for (let p = o; p; p = p.parent) if (!p.visible) return false; return true; };

const Z = new THREE.Vector3(0, 0, 1), m4 = new THREE.Matrix4(), q = new THREE.Quaternion(), qs = new THREE.Quaternion(), sv = new THREE.Vector3();
const zero = new THREE.Matrix4().makeScale(0, 0, 0);

// Same native attribute extrema, without writing a temporary Vector3 and expanding a Box3 for every vertex (#715).
// Keep getters for normalized/interleaved data; Math.min/max preserve empty, NaN, Infinity and signed-zero behavior.
function positionBounds(attribute) {
  let x0 = Infinity, y0 = Infinity, z0 = Infinity, x1 = -Infinity, y1 = -Infinity, z1 = -Infinity;
  for (let i = 0, n = attribute.count; i < n; i++) {
    const x = attribute.getX(i), y = attribute.getY(i), z = attribute.getZ(i);
    x0 = Math.min(x0, x); y0 = Math.min(y0, y); z0 = Math.min(z0, z);
    x1 = Math.max(x1, x); y1 = Math.max(y1, y); z1 = Math.max(z1, z);
  }
  return new THREE.Box3(new THREE.Vector3(x0, y0, z0), new THREE.Vector3(x1, y1, z1));
}

export class Marks {
  /** `surfaces`: roots whose meshes take marks; `cat` (optional): a hit on it is a meow instead. */
  constructor(scene, camera, surfaces = [], cat = null) {
    Object.assign(this, { surfaces, cat, live: [], lastAt: new THREE.Vector3(1e9, 0, 0), lastT: -1, clock: 0 });
    this.ray = new THREE.Raycaster();
    this.ray.layers.enable(DETAIL_HIDDEN_LAYER); // Keep physical hits independent of render-detail culling.
    this.ray.camera = camera; // sprites need it (they are looked through anyway)
    this.kinds = {};
    for (const [kind, k] of Object.entries(K.kinds)) {
      const lit = kind === 'burn' || kind === 'splash' || kind === 'butterfly' || kind === 'hole'; // paint and soot take the light
      const mat = fadeMaterial(lit ? THREE.MeshLambertMaterial : THREE.MeshBasicMaterial, {
        map: TEXTURES[kind](), ...(kind === 'glow' ? { blending: THREE.AdditiveBlending, toneMapped: false } : {}) });
      const mesh = new THREE.InstancedMesh(new THREE.PlaneGeometry(1, 1), mat, K.max);
      const fade = new THREE.InstancedBufferAttribute(new Float32Array(K.max), 1);
      mesh.geometry.setAttribute('fade', fade);
      for (let i = 0; i < K.max; i++) { mesh.setMatrixAt(i, zero); mesh.setColorAt(i, new THREE.Color(1, 1, 1)); }
      mesh.frustumCulled = false;
      mesh.raycast = () => {};
      mesh.visible = false;
      mesh.renderOrder = 2; // after the AO overlays
      scene.add(mesh);
      this.kinds[kind] = { ...k, mesh, fade, free: [...Array(K.max).keys()].reverse() };
    }
    this.smoke = new Smoke(scene);
    this.flutter = new Flutter(scene);
  }

  /** How many marks there are now (glows included). */
  get count() { return this.live.length; }

  /** Furniture was moved: its cached world-space acceleration data is no longer valid (#465). */
  invalidate(root) { root.traverse((o) => { grids.delete(o); boxes.delete(o); gridBoxes.delete(o); }); }

  /**
   * The first thing on the segment from → to: { point, normal, object } on a surface that takes marks,
   * { cat: true } for the cat, or null (nothing, or something that takes none: glass, a door, a lid …).
   * Overlays (the AO multiply layer, additive glows) and hidden things are looked through.
   * opts (#263): `weapon` ('rifle', 'dart', 'saber', 'wand') — a breakable thing (breaking.js, `this.breaker`) it
   * reaches first is smashed (seen from `eye`, for the points) and { broke: item, point } comes back; `glass` — see-through
   * panes (windows, glazed doors) are passed through unless registered as projectile barriers.
   */
  hit(from, to, { weapon = null, eye = from, glass = false } = {}) {
    const brk = weapon ? this.breaker : null;
    let list = this.cat?.visible && !this.cat.held ? [...this.meshes(), ...catMeshes(this.cat)] : this.meshes(); // (not Miele in your arms, #328)
    if (brk) { const near = brk.meshesNear(from, to); if (near.length) list = [...list, ...near]; }
    const all = this.segment(from, to, list);
    for (const h of all) {
      const o = h.object;
      if (!shown(o)) continue;
      const m = Array.isArray(o.material) ? o.material[h.materialIndex ?? 0] : o.material;
      if (!m || m.blending === THREE.CustomBlending || m.blending === THREE.AdditiveBlending) continue;
      const item = brk?.itemOf(o);
      if (item) { // a glass, a bottle, a cup … (#263): it breaks, or (in the hand, or not in the scene) is looked past
        if (brk.can(item, weapon)) { brk.smash(item, h.point.clone(), eye, weapon); return { broke: item, point: h.point.clone() }; }
        if (!brk.standing(item)) continue;
      }
      if (weapon && m.transparent && o.userData.projectileBarrier) {
        const normal = h.normal.clone();
        if (normal.dot(this.ray.ray.direction) > 0) normal.negate();
        return { blocked: true, point: h.point.clone(), normal, object: o };
      }
      if (glass && m.transparent && !(this.cat && isUnder(o, this.cat.object))) continue;
      if (this.cat && isUnder(o, this.cat.object)) return { cat: true, point: h.point };
      if (o.isInstancedMesh || m.transparent || moving(o)) return null; // glass, plants, doors, lids, things that move
      const normal = h.normal.clone();
      if (normal.dot(this.ray.ray.direction) > 0) normal.negate(); // double-sided: the side we look at
      return { point: h.point.clone(), normal, object: o };
    }
    return null;
  }

  /** Visual-only sight: transparent/hidden overlays never terminate the later solid-surface search.
   * Moving opaque doors and opaque instances still occlude. Weapon/mark behaviour remains in hit(). */
  sightBlocked(from, to, { ignore = null } = {}) {
    const meshes = this.cat?.visible && !this.cat.held ? [...this.meshes(), ...catMeshes(this.cat)] : this.meshes();
    const distance = from.distanceTo(to);
    const opaque = m => m && m.visible !== false && !m.transparent && m.blending !== THREE.CustomBlending && m.blending !== THREE.AdditiveBlending;
    // A visual query needs any opaque blocker, not every physical hit in the world. Filter
    // before lazy spatial work, then stop at the first blocker; marks/weapons keep segment().
    for (const o of meshes) {
      if (!shown(o) || (this.camera && !o.layers.test(this.camera.layers)) || (ignore && isUnder(o, ignore))) continue;
      if (!(Array.isArray(o.material) ? o.material : [o.material]).some(opaque)) continue;
      for (const h of this.segment(from, to, [o])) {
        if (h.distance >= distance - 0.15) continue;
        const m = Array.isArray(o.material) ? o.material[h.materialIndex ?? 0] : o.material;
        if (opaque(m)) return true;
      }
    }
    return false;
  }

  /** The meshes under the surface roots (collected once; visibility is checked per hit). */
  meshes() {
    if (!this.list) {
      this.list = [];
      for (const r of this.surfaces) r.traverse((o) => { if (o.isMesh && !Object.hasOwn(o, 'raycast')) this.list.push(o); }); // not the ones that opted out
    }
    return this.list;
  }

  /**
   * Every hit on the segment from → to among `meshes`, nearest first: { distance, point, normal (world),
   * object, materialIndex }. Big static meshes go through a TriGrid (trigrid.js), the rest through three.
   */
  segment(from, to, meshes) {
    const dir = sv.subVectors(to, from), far = dir.length(), out = [];
    if (far < 1e-4) return out;
    this.ray.set(from, dir.normalize());
    this.ray.far = far;
    segBox.setFromPoints([from, to]);
    for (const o of meshes) {
      if (!dynamic(o) && !o.isInstancedMesh && !o.isSkinnedMesh && triCount(o) >= 200) {
        // Reject distant scenery before building its triangle/cell index (#715). Use private position bounds:
        // authored geometry.boundingBox can intentionally be narrower than the physical triangles.
        let bounds = gridBoxes.get(o);
        if (!bounds) {
          o.updateWorldMatrix(true, false);
          bounds = positionBounds(o.geometry.attributes.position).applyMatrix4(o.matrixWorld);
          // TriGrid stores world coordinates as float32; include that rounding at segment boundaries.
          const padding = 8 * 2 ** -23 * Math.max(1, ...bounds.min.toArray().map(Math.abs), ...bounds.max.toArray().map(Math.abs));
          bounds.expandByScalar(padding);
          gridBoxes.set(o, bounds);
        }
        if (!bounds.intersectsBox(segBox) || !this.ray.ray.intersectsBox(bounds)) continue; // #1851: a diagonal sight ray must actually enter the padded box
        let g = grids.get(o);
        if (!g) grids.set(o, (g = new TriGrid(o)));
        g.hits(this.ray.ray, far, segBox, o.material.side, out);
        continue;
      }
      if (!dynamic(o)) { // a cheap box test first (static: its world box once)
        let b = boxes.get(o);
        if (!b) boxes.set(o, (b = new THREE.Box3().setFromObject(o)));
        if (!b.intersectsBox(segBox)) continue;
      }
      for (const h of this.ray.intersectObject(o, false)) {
        if (!h.face) continue;
        out.push({ distance: h.distance, point: h.point, normal: h.face.normal.clone().transformDirection(o.matrixWorld), object: o, materialIndex: h.face.materialIndex });
      }
    }
    return out.sort((x, y) => x.distance - y.distance);
  }

  /** Does a quad of size s at p (turned `a` about n) lie flat on `obj`? (No overhang at an edge or corner.) */
  fits(obj, p, n, s, a) {
    q.setFromUnitVectors(Z, n).multiply(qs.setFromAxisAngle(Z, a));
    for (const [u, v] of [[-1, -1], [1, -1], [1, 1], [-1, 1]]) {
      const c = new THREE.Vector3(u * s * 0.4, v * s * 0.4, 0).applyQuaternion(q).add(p).addScaledVector(n, 0.02);
      const h = this.segment(c, c.clone().addScaledVector(n, -0.04), [obj])[0];
      if (!h || Math.abs(h.distance - 0.02) > 0.008) return false;
    }
    return true;
  }

  /**
   * A mark of `kind` at a hit from hit(): { point, normal, object }. opts: color (hex), size, force (skip
   * the spacing rule). Returns false if it was too close to the last one or would hang over an edge.
   */
  add(kind, { point, normal, object }, { color = 0xffffff, size, force = false } = {}) {
    const k = this.kinds[kind];
    if (!force && (this.clock - this.lastT < K.every || point.distanceTo(this.lastAt) < K.gap)) return false;
    let s = (size ?? k.size) * (0.75 + Math.random() * 0.5);
    const a = Math.random() * Math.PI * 2;
    if (!this.fits(object, point, normal, s, a)) { s *= 0.5; if (!this.fits(object, point, normal, s, a)) return false; }
    if (this.live.length >= K.max) this.remove(this.live[0]);
    const slot = k.free.pop();
    q.setFromUnitVectors(Z, normal).multiply(qs.setFromAxisAngle(Z, a));
    m4.compose(point.clone().addScaledVector(normal, 0.002), q, new THREE.Vector3(s, s, 1));
    k.mesh.setMatrixAt(slot, m4);
    k.mesh.setColorAt(slot, new THREE.Color(color));
    k.mesh.instanceMatrix.needsUpdate = true;
    k.mesh.instanceColor.needsUpdate = true;
    this.live.push({ kind, slot, age: 0, life: k.life, object, at: point.clone() });
    if (kind !== 'glow') { this.lastAt.copy(point); this.lastT = this.clock; }
    return true;
  }

  /** The lightsaber's mark: soot, a glow round it that cools, a puff of smoke. */
  burn(hit) {
    if (!this.add('burn', hit)) return false;
    this.add('glow', hit, { force: true });
    this.smoke.puff(hit.point, hit.normal);
    return true;
  }

  remove(l) {
    if (!l) return;
    const k = this.kinds[l.kind];
    k.mesh.setMatrixAt(l.slot, zero);
    k.mesh.instanceMatrix.needsUpdate = true;
    k.fade.setX(l.slot, 0);
    k.fade.needsUpdate = true;
    k.free.push(l.slot);
    this.live.splice(this.live.indexOf(l), 1);
  }

  clear() { while (this.live.length) this.remove(this.live[0]); }

  /** Remove the marks (and butterflies) on anything under `root` — it is about to move away (the target, #179). */
  dropUnder(root) {
    for (const l of this.live.filter((x) => isUnder(x.object, root))) this.remove(l);
    for (const b of this.flutter.b) if (b.object && isUnder(b.object, root)) b.age = b.life;
  }

  update(dt) {
    this.clock += dt;
    for (const l of [...this.live]) {
      l.age += dt;
      if (l.age >= l.life) { this.remove(l); continue; }
      const k = this.kinds[l.kind];
      let f = l.kind === 'glow' ? 1 - l.age / l.life : Math.min(1, (l.life - l.age) / K.fade);
      if (l.kind === 'star') f *= 0.7 + 0.3 * Math.sin(this.clock * 5 + l.slot * 1.7); // they twinkle
      k.fade.setX(l.slot, shown(l.object) ? f : 0); // on furniture F hid: hidden with it
    }
    for (const k of Object.values(this.kinds)) {
      k.mesh.visible = k.free.length < K.max;
      if (k.mesh.visible) k.fade.needsUpdate = true;
    }
    this.smoke.update(dt);
    this.flutter.update(dt);
  }

  /**
   * A wand's magic at a hit (#97): stars of the wand's colours scattered round it on the same surface (each
   * found by a ray from `eye`), and 2–3 butterflies fluttering there for a while. Returns how many stars.
   */
  magic(hit, eye) {
    const M = K.magic, pick = () => M.colors[Math.floor(Math.random() * M.colors.length)];
    const t1 = new THREE.Vector3().crossVectors(hit.normal, Math.abs(hit.normal.y) > 0.9 ? X : Y).normalize();
    const t2 = new THREE.Vector3().crossVectors(hit.normal, t1);
    let n = 0;
    for (let i = 0; i < M.stars; i++) {
      const a = Math.random() * Math.PI * 2, r = i ? M.spread * Math.sqrt(Math.random()) : 0;
      const target = hit.point.clone().addScaledVector(t1, Math.cos(a) * r).addScaledVector(t2, Math.sin(a) * r);
      const end = target.clone().addScaledVector(target.clone().sub(eye).normalize(), 0.05);
      const h = i ? this.hit(eye, end) : hit;
      if (h && !h.cat && h.normal.dot(hit.normal) > 0.95 && this.add('star', h, { color: pick(), force: true })) n++;
    }
    for (let i = 0, k = 2 + Math.floor(Math.random() * 2); i < k; i++) this.flutter.spawn(hit, pick());
    discoverCreature('butterfly:magic', 'find');
    return n;
  }
}

const X = new THREE.Vector3(1, 0, 0), Y = new THREE.Vector3(0, 1, 0);
const BACK = new THREE.Quaternion().setFromEuler(new THREE.Euler(Math.PI / 2, Math.PI, 0)); // Foundry's butterfly (head +z, back +y) turned to head +y, back +z

/** Butterflies that flutter round a spot for a while (#97): Foundry's (#3559), all in one instanced mesh. */
class Flutter {
  constructor(scene) {
    const F = K.magic.flutter;
    this.mesh = magicButterflies(fadeMaterial(THREE.MeshBasicMaterial, { side: THREE.DoubleSide, polygonOffset: false, depthWrite: true, forceSinglePass: true }), F.n);
    this.wings = Object.assign(new THREE.Mesh(this.mesh.geometry, this.mesh.material), { userData: this.mesh.userData }); // what setMorphAt reads
    this.scale = magicScale(F.size);
    this.fade = new THREE.InstancedBufferAttribute(new Float32Array(F.n), 1);
    this.mesh.geometry.setAttribute('fade', this.fade);
    for (let i = 0; i < F.n; i++) { this.mesh.setMatrixAt(i, zero); this.mesh.setColorAt(i, new THREE.Color(1, 1, 1)); this.mesh.setMorphAt(i, this.wings); }
    Object.assign(this.mesh, { frustumCulled: false, visible: false, raycast: () => {} });
    scene.add(this.mesh);
    this.b = [...Array(F.n)].map(() => ({ age: 1e9, life: 0 }));
    this.next = 0;
  }

  get live() { return this.b.filter((b) => b.age < b.life).length; }

  spawn(hit, color) {
    const i = this.next++ % this.b.length, b = this.b[i];
    const t1 = new THREE.Vector3().crossVectors(hit.normal, Math.abs(hit.normal.y) > 0.9 ? X : Y).normalize();
    Object.assign(b, { age: 0, life: K.magic.flutter.life * (0.8 + Math.random() * 0.4), at: hit.point.clone(), n: hit.normal.clone(), t1,
      t2: new THREE.Vector3().crossVectors(hit.normal, t1), r: 0.08 + Math.random() * 0.12, w: (Math.random() < 0.5 ? -1 : 1) * (0.8 + Math.random()),
      ph: Math.random() * 6.3, object: hit.object });
    this.mesh.setColorAt(i, new THREE.Color(color));
    this.mesh.instanceColor.needsUpdate = true;
    this.mesh.visible = true;
  }

  update(dt) {
    if (!this.mesh.visible) return;
    const s = this.scale, p = new THREE.Vector3(), sc = new THREE.Vector3();
    let any = false;
    this.b.forEach((b, i) => {
      b.age += dt;
      if (b.age >= b.life) { this.mesh.setMatrixAt(i, zero); this.fade.setX(i, 0); return; }
      any = true;
      const a = b.ph + b.age * b.w; // circling the spot, bobbing off the surface
      p.copy(b.at).addScaledVector(b.t1, Math.cos(a) * b.r).addScaledVector(b.t2, Math.sin(a) * b.r * 0.7)
        .addScaledVector(b.n, 0.06 + 0.04 * Math.sin(b.age * 2.3 + b.ph));
      q.setFromUnitVectors(Z, b.n).multiply(qs.setFromAxisAngle(Z, a + (b.w > 0 ? Math.PI : 0))).multiply(BACK);
      sc.set(s, s, s);
      this.mesh.setMorphAt(i, foldButterfly(this.wings, butterflyFold(b.age + (b.ph + Math.PI / 2) / BUTTERFLY.fold.hz)));
      this.mesh.setMatrixAt(i, m4.compose(p, q, sc));
      this.fade.setX(i, shown(b.object) ? Math.min(1, b.age * 3, (b.life - b.age) / K.fade) : 0);
    });
    this.mesh.instanceMatrix.needsUpdate = this.fade.needsUpdate = this.mesh.morphTexture.needsUpdate = true;
    this.mesh.visible = any;
  }
}

const grids = new WeakMap(), boxes = new WeakMap(), gridBoxes = new WeakMap(), segBox = new THREE.Box3();
const triCount = (o) => (o.geometry.index ? o.geometry.index.count : o.geometry.attributes.position.count) / 3;
/** Things that move or toggle (doors, lids, the parasol …) — E targets other than seats, beds and the Nerf target. */
const moving = (o) => !!o.userData.door && o.userData.door.kind !== 'rest' && o.userData.door.kind !== 'target';
/** Anything that can change place: never cache its shape (the target takes marks but rises and sinks, #179). */
const dynamic = (o) => moving(o) || o.userData.door?.kind === 'target';
const catMeshes = (cat) => { const l = []; cat.object.traverse((o) => { if (o.isMesh) l.push(o); }); return l; };
const isUnder = (o, root) => { for (let p = o; p; p = p.parent) if (p === root) return true; return false; };

/** A few soft grey puffs that rise and thin out (one Points cloud, per-point alpha). */
class Smoke {
  constructor(scene) {
    const n = K.smoke.n;
    this.geo = new THREE.BufferGeometry();
    this.geo.setAttribute('position', new THREE.BufferAttribute(new Float32Array(n * 3), 3));
    this.geo.setAttribute('color', new THREE.BufferAttribute(new Float32Array(n * 4), 4));
    const map = canvas(32, (g, s) => blob(g, s / 2, s / 2, s / 2, 'rgba(255,255,255,0.8)', 'rgba(255,255,255,0)'));
    this.pts = new THREE.Points(this.geo, new THREE.PointsMaterial({ size: 0.14, map, vertexColors: true, transparent: true, depthWrite: false }));
    this.pts.frustumCulled = false;
    this.pts.raycast = () => {};
    this.pts.visible = false;
    scene.add(this.pts);
    this.p = [...Array(n)].map(() => ({ pos: new THREE.Vector3(), v: new THREE.Vector3(), life: 0 }));
    this.next = 0;
  }

  puff(at, normal) {
    for (let i = 0; i < 8; i++) {
      const p = this.p[this.next++ % this.p.length];
      p.pos.copy(at).addScaledVector(normal, 0.02);
      p.v.copy(normal).multiplyScalar(0.06 + Math.random() * 0.05).add(new THREE.Vector3((Math.random() - 0.5) * 0.08, K.smoke.rise * (0.6 + Math.random() * 0.6), (Math.random() - 0.5) * 0.08));
      p.life = K.smoke.life * (0.6 + Math.random() * 0.4);
    }
    this.pts.visible = true;
  }

  get live() { return this.p.filter((p) => p.life > 0).length; }

  update(dt) {
    if (!this.pts.visible) return;
    const pos = this.geo.attributes.position, col = this.geo.attributes.color;
    let any = false;
    this.p.forEach((p, i) => {
      if (p.life > 0) { p.life -= dt; p.pos.addScaledVector(p.v, dt); p.v.multiplyScalar(1 - dt * 0.8); any = true; }
      const a = Math.max(0, Math.min(1, p.life / K.smoke.life)) * 0.5;
      pos.setXYZ(i, p.pos.x, p.pos.y, p.pos.z);
      col.setXYZW(i, 0.45, 0.43, 0.42, a);
    });
    pos.needsUpdate = col.needsUpdate = true;
    this.pts.visible = any;
  }
}

creature({id:'butterfly:magic',modelVersion:3,no:62,name:'Magisk fjäril',family:'insects',level:2,model:{kind:'magicButterfly'},info:{size:'Liten magisk vinge',weight:'Ingen verklig vikt',where:'Vid trollstavens träff',when:'En kort stund efter magi',likes:'Stjärnstoft'},facts:['En magisk fjärilsform som trollstaven skapar.','Stjärnor, hjärtan och rök är effekter och får inga djurposter.']});
export { TEXTURES };
