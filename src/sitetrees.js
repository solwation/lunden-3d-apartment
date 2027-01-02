import * as THREE from 'three';
import { SITE_TREES as T } from './config.js';
import { dressOf as wears, leafLight, seasons } from './realism-foundry-3d/tree.js';
import { growTree } from './treegrow.js';
import { lodCamera, onLodUpdate } from './lod.js';
import { lowMemory } from './lowmemory.js';
import { patchSiteWind } from './sitewind.js';
import { rememberFragmentCompile } from './vertexcompile.js';
import { wholeBoxOccluded } from './occlusion.js';

// The site's broadleaf trees (#3585: maple, linden, oak, birch, cherry and young maple; #3586: weeping birch and willow) and its shrubs
// (#3586: hazel, dogwood and barberry), grown by Realism Foundry 3D. Here is only what
// the home decides: where each stands and how big it is (surroundings.js trees(), southbackdrop.js), what the month dresses it in, its
// wind, and how much of it is drawn at which distance. One grown tree per species is turned and scaled for every place.
//
//  * A worker (src/treeworker.js) grows them while the rest of the house is built, so they cost the page no time of its own; a browser
//    without module workers grows them here, a job per task. `bones` resolves when the limbs are known (the squirrels climb them),
//    `ready` when every level of the month is drawn.
//  * Three levels: `light` near, `far`, and `distant`, each dithered into the next (the same pattern as src/lod.js). Near trees are two
//    meshes per species (wood, leaves), the others one: wood and leaves together, the wood at uv -1 drawn in its vertex colours.
//  * `sort` runs when the camera has moved or turned: every mesh holds the trees of its level that are in view and not behind a house,
//    first, then the near ones that only cast a shadow into the view (`onBeforeRender` / `onBeforeShadow` choose how many are drawn).
//  * The leaves' picture is pale: each tree's own colour (its species, the month and a little chance) is the instance colour.

const LEVELS = ['light', 'far', 'distant'], TWO = new Set(['light']);
const off = typeof location !== 'undefined' && /[?&]nolod\b/.test(location.search);
const Z = lowMemory ? T.zones.phone : T.zones, FAR = 1e6;

/** What the trees of a species wear in a month: one of Foundry's seasons, and its flowers in the months of SITE_TREES.flowers. */
export const dressOf = (species, month) => (T.flowers[species]?.includes(month) ? 'blossom' : T.months[month]);
const isShrub = (species) => species in T.shrubs;

const c0 = new THREE.Color(), c1 = new THREE.Color(), hsl = {};
/** One tree's leaf colour in a month (`r`: its own four numbers 0…1): the species' colour, deeper in summer, each tree a little its own. */
export function leafColour(species, month, r, out = new THREE.Color()) {
  const dress = dressOf(species, month), J = T.colour.jitter;
  const s = wears(species, dress);
  c0.set(s.colour(species)); if (s.towards) c0.lerp(c1.set(s.towards), 0.5).lerp(c1.set(seasons.summer.colour(species)), T.green[month] ?? 0);
  c0.getHSL(hsl);
  const deep = T.deep[month] ?? 0, [turn, full, dark] = T.colour.deep;
  if (dress === 'bare' || dress === 'blossom') return out.setHSL(hsl.h, hsl.s, hsl.l * (1 + (r.r3 - 0.5) * J.light));
  const hue = hsl.h + (hsl.h > 0.15 && hsl.h < 0.45 ? turn * deep : 0) + // (a purple barberry does not turn bluer)
    (r.r1 - 0.5) * 2 * (dress === 'autumn' ? J.autumn : J.hue);
  return out.setHSL(dress === 'autumn' ? Math.max(hue, Math.min(J.red, hsl.h)) : hue, hsl.s * (1 + (full - 1) * deep), hsl.l * (1 + (dark - 1) * deep) * (1 + (r.r3 - 0.5) * 2 * J.light));
}

const VERT = `
varying vec2 vTreeFade;
varying float vTreeWood;
uniform vec3 uTreeEye;
uniform vec4 uTreeZone;`;
const FRAG = `
varying vec2 vTreeFade;
varying float vTreeWood;
uniform float uTreeBare;
float treeBayer(vec2 p) {
  ivec2 q = ivec2(mod(floor(p), 4.0)); int i = q.y * 4 + q.x;
  int v = i == 0 ? 0 : i == 1 ? 8 : i == 2 ? 2 : i == 3 ? 10 : i == 4 ? 12 : i == 5 ? 4 : i == 6 ? 14 : i == 7 ? 6 : i == 8 ? 3 : i == 9 ? 11 : i == 10 ? 1 : i == 11 ? 9 : i == 12 ? 15 : i == 13 ? 7 : i == 14 ? 13 : 5;
  return (float(v) + 0.5) / 16.0;
}`;
/** The site's shader steps on a tree's material, colour or shadow: wind, the fade between levels (`zone`: in from, to, out from, to), the plain
 *  wood of a one-mesh tree, and bare twigs that thin out with the distance. `solid`: a mesh of wood only. */
function treeShader(material, { zone, bare, solid = false }) {
  patchSiteWind(material, 'tree');
  const before = material.onBeforeCompile, key = material.customProgramCacheKey;
  const patched = function (shader, renderer) {
    before.call(this, shader, renderer);
    Object.assign(shader.uniforms, { uTreeEye: lodCamera, uTreeZone: zone, uTreeBare: bare });
    shader.vertexShader = shader.vertexShader.replace('#include <common>', `#include <common>${VERT}`)
      .replace('#include <uv_vertex>', `#include <uv_vertex>\n${solid ? 'vTreeWood = 1.0;' : 'vTreeWood = step(uv.x, -0.5);'}
        { float d = distance((modelMatrix * vec4(instanceMatrix[3].xyz, 1.0)).xyz, uTreeEye);
          vTreeFade = clamp(vec2(d - uTreeZone.x, d - uTreeZone.z) / max(vec2(uTreeZone.y - uTreeZone.x, uTreeZone.w - uTreeZone.z), vec2(0.001)), 0.0, 1.0); }`)
      .replace('#include <color_vertex>', solid ? '#include <color_vertex>' : '#include <color_vertex>\n#ifdef USE_INSTANCING_COLOR\nif (vTreeWood > 0.5) vColor.xyz = color.xyz;\n#endif');
    shader.fragmentShader = shader.fragmentShader.replace('#include <common>', `#include <common>${FRAG}`)
      .replace('#include <clipping_planes_fragment>', '#include <clipping_planes_fragment>\n{ float t = treeBayer(gl_FragCoord.xy); if (t >= vTreeFade.x || t < vTreeFade.y) discard; }');
    if (!solid) shader.fragmentShader = shader.fragmentShader
      .replace('#include <map_fragment>', '#ifdef USE_MAP\nif (vTreeWood < 0.5) diffuseColor *= texture2D(map, vMapUv);\n#endif')
      .replace('#include <alphatest_fragment>', `if (uTreeBare > 0.5) { if (vTreeWood < 0.5 && diffuseColor.a < 0.06 + 0.88 * fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(0.06711056, 0.00583715))))) discard; }
        else {\n#include <alphatest_fragment>\n}`)
      .replace('leafTint = diffuseColor.rgb*', 'leafTint = (1.0 - vTreeWood)*diffuseColor.rgb*');
  };
  material.onBeforeCompile = patched;
  material.customProgramCacheKey = function () { return `${key.call(this)}|site-tree-v1${solid ? '-wood' : ''}`; };
  rememberFragmentCompile(patched, before); // (only the wind moves vertices, bounded by patchSiteWind)
  return material;
}

const picture = (pixels, width, height, colour, repeat) => {
  const t = new THREE.DataTexture(pixels, width, height);
  t.magFilter = THREE.LinearFilter; t.minFilter = THREE.LinearMipmapLinearFilter; t.generateMipmaps = true; t.anisotropy = lowMemory ? 2 : 4;
  if (colour) t.colorSpace = THREE.SRGBColorSpace;
  if (repeat) t.wrapS = t.wrapT = THREE.RepeatWrapping;
  if (lowMemory) t.onUpdate = () => { t.image = { width, height, data: null }; }; // (a phone keeps the pixels on the GPU only)
  t.needsUpdate = true;
  return t;
};
const geometryOf = ({ index, ...attributes }) => {
  const g = new THREE.BufferGeometry();
  for (const [name, array] of Object.entries(attributes)) g.setAttribute(name, new THREE.BufferAttribute(array, { uv: 2, tangent: 4 }[name] ?? 3));
  return g.setIndex(new THREE.BufferAttribute(index, 1));
};

const _m = new THREE.Matrix4(), _v = new THREE.Vector3(), _sphere = new THREE.Sphere(), _shade = new THREE.Frustum(), _box = new THREE.Box3();

export class SiteTrees {
  constructor({ grow = null } = {}) {
    this.group = new THREE.Group(); this.group.name = 'site-trees';
    this.trees = []; this.species = new Map(); this.month = 0; this.want = 0; this.queue = new Map(); this.id = 0;
    this.occluders = () => []; this.sun = null; // (the light whose shadows the near trees cast)
    this.seen = new THREE.Vector3(Infinity, 0, 0); this.dir = new THREE.Vector3(); this.eye = null;
    this.grow = grow ?? ((job) => this.#ask(job));
    this.bones = new Promise((done) => { this.boned = done; }); this.ready = new Promise((done) => { this.dressed = done; });
  }

  /** One tree: { x, y, z, species, height, r (its crown's reach), yaw, lean, leanTo, r1…r4 } (world metres, radians). */
  add(t) {
    const F = T.forms[t.species], sy = t.height / F.height, [low, high] = T.squeeze;
    const sx = Math.min(THREE.MathUtils.clamp(t.r / (T.reach[t.species] * F.height), sy * low, sy * high), (t.room ?? Infinity) / (T.edge[t.species] * F.height));
    const q = new THREE.Quaternion().setFromAxisAngle(_v.set(Math.sin(t.leanTo), 0, -Math.cos(t.leanTo)), t.lean).multiply(new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(0, 1, 0), t.yaw));
    const matrix = new THREE.Matrix4().compose(new THREE.Vector3(t.x, t.y - T.sink * t.height, t.z), q, new THREE.Vector3(sx, sy, sx));
    const tree = { ...t, r: T.reach[t.species] * F.height * sx, edge: T.edge[t.species] * F.height * sx, matrix };
    this.trees.push(tree);
    (this.species.get(t.species) ?? this.species.set(t.species, { trees: [], levels: {}, pictures: {} }).get(t.species)).trees.push(tree);
    return tree;
  }

  /** Everything is placed: grow the limbs at once, and let the frames sort the trees. */
  start() {
    if (this.started) return this;
    this.started = true;
    Promise.all([...this.species.keys()].filter((species) => !isShrub(species)).map((species) => this.grow({ species, form: T.forms[species], bones: true }).then(({ skeleton, crown }) => Object.assign(this.species.get(species), { skeleton, crown }))))
      .then(() => this.boned(this), (e) => { console.warn('trees: no limbs', e); this.boned(this); });
    onLodUpdate((cam, view) => this.update(cam, view));
    return this;
  }

  /** The month changed: grow its clothes and put them on when every species has them. The trees keep the old ones until then. */
  async setMonth(month) {
    if (month === this.want || !(month >= 1 && month <= 12)) return;
    this.want = month; this.start();
    const fresh = [], need = [];
    for (const detail of [...LEVELS].reverse()) for (const [species, s] of this.species) {
      if (LEVELS.indexOf(detail) > LEVELS.indexOf(T.shrubs[species]?.last ?? detail)) continue;
      const season = dressOf(species, month), had = s.levels[detail];
      if (had?.season !== season) need.push([species, detail, season]);
    }
    need.sort((a, b) => (isShrub(a[0]) && a[1] === 'light') - (isShrub(b[0]) && b[1] === 'light'));
    const first = !this.month, jobs = need.map(async ([species, detail, season]) => {
      const s = this.species.get(species), size = detail === 'light' ? 'near' : 'far', flowers = season === 'blossom', twigs = `twigs ${size} ${flowers}`, two = TWO.has(detail) && !isShrub(species), bark = two ? 'bark' : null;
      const pictures = { twigs: !s.pictures[twigs], bark: !!bark && !s.pictures[bark] };
      s.pictures[twigs] ??= {}; if (bark) s.pictures[bark] ??= {}; // (asked for once: the far levels share theirs)
      const made = await this.grow({ species, form: T.forms[species], detail, season, one: !two, pictures });
      if (made.twigs) s.pictures[twigs].map = picture(made.twigs.pixels, made.twigs.size, made.twigs.size, true);
      if (made.bark) Object.assign(s.pictures[bark], { map: picture(made.bark.colour, made.bark.width, made.bark.height, true, true), normalMap: picture(made.bark.normal, made.bark.width, made.bark.height, false, true) });
      const level = { species, detail, season, made, twigs: s.pictures[twigs], bark: bark && s.pictures[bark] };
      if (first && this.want === month) { this.#dress(level, month); this.#tint(species, month); this.#zones(); this.sort(); } // (at the start the far trees do not wait for the near ones' leaves)
      else fresh.push(level);
    });
    // (the shrubs' near leaves are the last to grow, and the start does not wait for them)
    if (first) Promise.all(jobs.filter((_, i) => !(isShrub(need[i][0]) && need[i][1] === 'light'))).then(() => this.dressed(this), () => {});
    try { await Promise.all(jobs); } catch (e) { console.warn('trees: could not grow', e); if (this.want === month) this.want = this.month; this.dressed(this); return; }
    if (this.want !== month) return; // (the calendar moved on meanwhile)
    for (const level of fresh) this.#dress(level, month);
    this.month = month;
    for (const [species, s] of this.species) { this.#tint(species, month); for (const level of Object.values(s.levels)) this.#cover(level, month); }
    this.#zones(); this.sort(); this.#rest(); this.dressed(this);
  }

  /** A level's geometry in its month's clothes, on meshes that stay. */
  #dress({ species, detail, season, made, twigs, bark }, month) {
    const s = this.species.get(species), n = s.trees.length, level = s.levels[detail] ??= { zone: { value: new THREE.Vector4(0, 0, FAR, FAR) }, bare: { value: 0 }, meshes: [] };
    level.season = season; level.bare.value = season === 'bare' ? 1 : 0; level.leafStart = made.leafStart ?? 0;
    const parts = made.wood ? { wood: made.wood, leaves: made.leaves } : { tree: made.mesh };
    for (const [part, arrays] of Object.entries(parts)) {
      let mesh = level.meshes.find((m) => m.userData.part === part);
      const geometry = geometryOf(arrays), solid = part === 'wood';
      if (!mesh) {
        const material = solid ? new THREE.MeshStandardMaterial({ vertexColors: true, roughness: /birch/i.test(species) ? 0.78 : 0.95, map: bark.map, normalMap: bark.normalMap, side: THREE.DoubleSide, shadowSide: THREE.DoubleSide })
          : leafLight(new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.85, map: twigs.map, side: THREE.DoubleSide, shadowSide: THREE.DoubleSide, alphaTest: 0.36 }));
        material.name = `tree-${part}-${detail}`;
        const depth = new THREE.MeshDepthMaterial({ depthPacking: THREE.RGBADepthPacking, side: THREE.DoubleSide, ...(solid ? {} : { map: twigs.map, alphaTest: 0.36 }) });
        mesh = new THREE.InstancedMesh(geometry, treeShader(material, { ...level, solid }), n);
        mesh.customDepthMaterial = treeShader(depth, { ...level, solid });
        mesh.name = `tree-${part} ${species} ${detail}`; mesh.userData.part = part; mesh.userData.ownShadows = true; mesh.castShadow = true; mesh.frustumCulled = false; mesh.count = 0; mesh.visible = false;
        mesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
        if (!solid) { mesh.instanceColor = new THREE.InstancedBufferAttribute(new Float32Array(n * 3), 3); mesh.instanceColor.setUsage(THREE.DynamicDrawUsage); }
        mesh.raycast = () => {};
        mesh.onBeforeRender = (r, scene, camera) => { mesh.count = camera === this.eye ? level.inView : level.held; };
        mesh.onBeforeShadow = () => { mesh.count = level.held; };
        level.meshes.push(mesh); this.group.add(mesh); this.onBuilt?.(mesh);
      } else {
        mesh.geometry.dispose(); mesh.geometry = geometry;
        if (!solid && twigs.map && mesh.material.map !== twigs.map) { mesh.material.map = mesh.customDepthMaterial.map = twigs.map; }
      }
    }
    this.#cover(level, month);
  }

  /** How much of the foliage is out or still on: the cards are shuffled, so any first share covers the whole crown. */
  #cover(level, month) {
    const share = level.season === 'bare' ? 1 : T.cover[month] ?? 1;
    for (const mesh of level.meshes) if (mesh.userData.part !== 'wood') { const n = mesh.geometry.index.count, a = level.leafStart; mesh.geometry.setDrawRange(0, a + Math.round((n - a) * share / 6) * 6); }
  }

  #tint(species, month) { for (const t of this.species.get(species).trees) t.colour = leafColour(species, month, t, t.colour); }

  /** Where the levels of each species take over from each other; one that is not grown yet leaves its place to the next. */
  #zones() {
    for (const [species, s] of this.species) {
      const k = T.shrubs[species]?.near ?? 1; // (a small shrub needs its near leaves only close by)
      const have = LEVELS.filter((d) => s.levels[d]);
      have.forEach((d, i) => {
        const [a, b] = i && !off ? Z[d] : [-2, -1], [c, e] = have[i + 1] && !off ? Z[have[i + 1]] : [FAR, FAR + 1];
        if (off && i) s.levels[d].zone.value.set(FAR, FAR + 1, FAR, FAR + 1); else s.levels[d].zone.value.set(i ? a * k : a, i ? b * k : b, c < FAR ? c * k : c, e < FAR ? e * k : e);
      });
    }
  }

  /** Every frame (src/lod.js updateInstanceLods): sort when the view has changed enough. */
  update(cam, view) {
    this.view = view; this.eye = view.camera ?? this.eye;
    if (!this.trees.length || (cam.distanceToSquared(this.seen) < T.step * T.step && view.dir.dot(this.dir) > Math.cos(T.turn * Math.PI / 180) && view.camera?.fov === this.fov)) return;
    this.sort();
  }

  sort() {
    const view = this.view; if (!view) return;
    const cam = lodCamera.value, walls = this.occluders(cam); this.seen.copy(cam); this.dir.copy(view.dir); this.fov = view.camera?.fov;
    const sun = this.sun, shade = sun ? _shade.setFromProjectionMatrix(_m.multiplyMatrices(sun.shadow.camera.projectionMatrix, sun.shadow.camera.matrixWorldInverse)) : null;
    for (const s of this.species.values()) {
      const levels = LEVELS.map((d) => s.levels[d]).filter(Boolean); if (!levels.length) continue;
      for (const l of levels) { l.list = []; l.only = []; }
      for (const t of s.trees) {
        const d = Math.hypot(t.x - cam.x, t.y - cam.y, t.z - cam.z), R = Math.max(t.height / 2, t.edge) + 0.5;
        let seen = view.frustum.intersectsSphere(_sphere.set(_v.set(t.x, t.y + t.height / 2, t.z), R + T.step + d * 0.06));
        if (seen && walls.length && d > R + 1) { _box.min.set(t.x - t.edge - 0.5, t.y, t.z - t.edge - 0.5); _box.max.set(t.x + t.edge + 0.5, t.y + t.height + 0.5, t.z + t.edge + 0.5); seen = !wholeBoxOccluded(cam, _box, walls, T.occlude); }
        if (!seen && !(d < T.shade[+lowMemory] + R && (!shade || shade.intersectsSphere(_sphere.set(_v, R + 3))))) continue; // (out of view: kept only where its shadow may fall into it)
        for (const l of levels) { const z = l.zone.value; if (d > z.x - T.step - 1 && d < z.w + T.step + 1) (seen ? l.list : l.only).push(t); }
      }
      for (const l of levels) {
        const all = [...l.list, ...l.only]; l.inView = l.list.length; l.held = all.length;
        for (const mesh of l.meshes) {
          mesh.visible = all.length > 0; mesh.count = all.length; if (!all.length) continue;
          all.forEach((t, i) => { t.matrix.toArray(mesh.instanceMatrix.array, i * 16); if (mesh.instanceColor) t.colour?.toArray(mesh.instanceColor.array, i * 3); });
          for (const a of [mesh.instanceMatrix, mesh.instanceColor]) if (a) { a.clearUpdateRanges(); a.addUpdateRange(0, all.length * a.itemSize); a.needsUpdate = true; }
        }
      }
    }
  }

  /** A job for the worker, or for this thread when there is none. */
  #ask(job) {
    if (this.worker === undefined) {
      this.worker = null;
      try {
        const url = new URL('./treeworker.js', import.meta.url); url.search = new URL(import.meta.url).search; // (the published version's stamp)
        this.worker = new Worker(url, { type: 'module' });
        this.worker.onmessage = ({ data: { id, made, error } }) => { const q = this.queue.get(id); this.queue.delete(id); if (error) q?.fail(new Error(error)); else q?.done(made); };
        this.worker.onerror = (e) => { e.preventDefault?.(); const left = [...this.queue.values()]; this.queue.clear(); this.worker?.terminate(); this.worker = null; for (const q of left) this.#here(q.job).then(q.done, q.fail); };
      } catch { this.worker = null; }
    }
    if (!this.worker) return this.#here(job);
    return new Promise((done, fail) => { const id = ++this.id; this.queue.set(id, { job, done, fail }); this.worker.postMessage({ ...job, id }); });
  }
  #here(job) { return this.turn_ = (this.turn_ ?? Promise.resolve()).then(() => new Promise((go) => setTimeout(go, 0))).then(() => growTree(job)); }
  /** Nothing more to grow until the month changes: let the worker and its pictures go. */
  #rest() { if (this.worker && !this.queue.size) { this.worker.terminate(); this.worker = undefined; } }

  /** For tests and measurements. */
  state() { return { month: this.month, trees: this.trees.length, levels: [...this.species].flatMap(([n, s]) => Object.entries(s.levels).map(([d, l]) => [n, d, l.season, l.inView, l.held])) }; }
}

/** The one set of the site, filled by surroundings.js and southbackdrop.js. */
export const siteTrees = new SiteTrees();

/**
 * One tree's limbs in the world, for animals that climb: { stem: { pts, r }, limbs: [{ pts, r, fine }] }, each from where it starts to its tip (`fine`: so
 * thin that only its leaves are drawn). `tree`:
 * what `add` returned. The limbs are followed along their thickest branch. Null until `bones`.
 */
export function treeLimbs(tree, trees = siteTrees) {
  const s = trees.species.get(tree.species); if (!s?.skeleton) return null;
  const chains = s.chains ??= limbChains(s.skeleton), k = Math.hypot(tree.matrix.elements[0], tree.matrix.elements[1], tree.matrix.elements[2]);
  const put = ({ pts, r, fine }) => ({ fine, pts: pts.map((p) => { _v.set(...p).applyMatrix4(tree.matrix); return { x: _v.x, y: _v.y, z: _v.z }; }), r: r.map((v) => v * k) });
  return { stem: put(chains.stem), limbs: chains.limbs.map(put) };
}
/** The course Foundry draws a limb along (tree-parts.js woodSteps): its points smoothed twice. `own`: a limb, whose first piece keeps its direction. */
const soften = (pts, own) => {
  const out = pts.map((p, i) => (i && i < pts.length - 1 && !(own && i === 1) ? p.map((v, k) => v * 0.5 + (pts[i - 1][k] + pts[i + 1][k]) * 0.25) : p));
  for (let i = out.length - 2; i > 1; i--) out[i] = out[i].map((v, k) => v * 0.5 + (out[i - 1][k] + out[i + 1][k]) * 0.25);
  return out;
};
/** A tree's trunk and its main limbs as chains of points, from Foundry's list of limb pieces ({ from, to, r0, r1, trunk }): the
 *  `most` stoutest and longest, each at least `least` m long and ended where it is `tip` m thin (as far as the near level draws wood; of the thinner limbs of a
 *  slender tree only leaves are drawn). */
export function limbChains(skeleton, { most = 9, least = 0.6, tip = 0.024 } = {}) {
  const key = (p) => p.map((v) => v.toFixed(5)).join(), from = new Map();
  for (const b of skeleton) (from.get(key(b.from)) ?? from.set(key(b.from), []).get(key(b.from))).push(b);
  const trunk = skeleton.filter((b) => b.trunk && b.r1 > tip), stem = { pts: [trunk[0].from, ...trunk.map((b) => b.to)], r: [trunk[0].r0, ...trunk.map((b) => b.r1)] };
  const on = new Set(stem.pts.map(key)), limbs = [];
  const follow = (first, end) => { // along its thickest branch, to where it is `end` m thin
    const pts = [first.from, first.to], r = [first.r0, first.r1];
    for (let b = first; b.r1 >= end;) { b = (from.get(key(b.to)) ?? []).sort((m, n) => n.r1 - m.r1)[0]; if (!b) break; pts.push(b.to); r.push(b.r1); }
    return { pts, r, long: pts.reduce((n, p, i) => n + (i ? Math.hypot(...p.map((v, k) => v - pts[i - 1][k])) : 0), 0) };
  };
  for (const first of skeleton) {
    if (first.trunk || !on.has(key(first.from))) continue;
    let limb = first.r0 < tip ? null : follow(first, tip), fine = !limb || limb.long < least; if (fine) limb = follow(first, 0);
    const { pts, r, long } = limb; if (long < least) continue;
    const line = soften(pts, true); r[0] *= 1.25; // (a limb swells where it joins, as it is drawn)
    line.splice(1, 0, line[0].map((v, k) => v + (line[1][k] - v) * 0.45)); r.splice(1, 0, first.r0 * 1.12);
    limbs.push({ pts: line, r, long, fine });
  }
  limbs.sort((a, b) => a.fine - b.fine || b.r[0] * b.long - a.r[0] * a.long);
  return { stem: { pts: soften(stem.pts, false), r: stem.r }, limbs: limbs.slice(0, most).sort((a, b) => a.pts[0][1] - b.pts[0][1]) };
}
