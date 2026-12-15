import * as THREE from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { STANDARD as S, KITCHEN as K, LAUNDRY_SINK, INTERACTION_OUTLINE } from './config.js';
import { Batch, std, frame, slabWithHole, sinkBowl, mixer, glassPanel, showerSet, tileWalls, skirting, doorwayTiles, shell, openFront, floorDrain, showerDrainAt, laundryDrainAt } from './interior.js';
import { tileMaterial } from './tilesurface.js';
import { mirrorTarget } from './customizer.js';
import { addReflector } from './reflections.js';

// Peab's standard finish for a visitable flat (#574, STANDARD in config): the fixed kitchen, laundry and wet rooms of the
// floor plan — built where the plan's cabinet and fixture rectangles are, merged into one mesh per material. The kitchen's
// cupboard doors and drawers open (#621, interior.js `openFront`, as L1007's) and are empty; its appliances, the laundry
// and the wet rooms stay static. Smooth white fronts and white appliances (the brochure); the rest generic and neutral.
// L1007's own interior (interior.js) is our choices and stays untouched: this module only borrows its geometry helpers.

const M = {
  front: std(S.front, { roughness: 0.42 }),
  carcass: std(0xf4f4f1, { roughness: 0.6 }),
  counter: std(S.counter, { roughness: 0.5 }),
  handle: std(S.handle, { roughness: 0.35, metalness: 0.6 }),
  appliance: std(S.appliance, { roughness: 0.3 }),
  glass: std(0x111213, { roughness: 0.12 }),
  steel: std(0xc3c7ca, { roughness: 0.32, metalness: 0.35 }),
  chrome: std(0xd7dadc, { roughness: 0.15, metalness: 0.6 }),
  porcelain: std(0xffffff, { roughness: 0.15 }),
  vanity: std(S.vanity, { roughness: 0.45 }),
  mirror: std(0xc6d0d4, { roughness: 0.06, metalness: 0.9 }),
  skirting: std(0xf6f6f3, { roughness: 0.45 }),
  splash: tileMaterial({ tw: 0.2, th: 0.1, nx: 2, ny: 2, bond: true, color: S.splash, vary: 0.02, grout: 0xd3d5d4, ppm: 400, seed: 21 }, 0.6),
  wet: tileMaterial({ tw: S.wetFloor.w, th: S.wetFloor.h, nx: 4, ny: 4, color: S.wetFloor.color, vary: 0.06, mottle: 0.05, grout: 0x75787a, ppm: 400, seed: 23 }, 0.75),
  wetWall: tileMaterial({ tw: S.wetWall.w, th: S.wetWall.h, nx: 3, ny: 3, color: S.wetWall.color, vary: 0.02, grout: 0xcfd1d0, ppm: 300, seed: 25 }, 0.55),
};
for (const k of ['splash', 'wet', 'wetWall']) M[k].userData.skin = true;
// #2151: what reflects the room (roomprobe.js; strengths per class in ROOM_PROBE.k)
for (const [cls, keys] of Object.entries({ chrome: ['chrome'], steel: ['steel'], handle: ['handle'], glass: ['glass'], porcelain: ['porcelain'],
  appliance: ['appliance'], tile: ['splash', 'wetWall'], floorTile: ['wet'] })) for (const k of keys) M[k].userData.roomProbe = cls;
// An opening front is ONE mesh (#621: a draw call each, not one per material — the kitchens have ~30 of them): its parts'
// colours as vertex colours on one material; the handles' metal is shaded down to look like M.handle's (no env map:
// metalness 0.6 shows ~half the colour; `HANDLE_SHADE` *guess*, matched by eye in a screenshot).
const ONE = std(0xffffff, { vertexColors: true, roughness: 0.45 }), HANDLE_SHADE = 0.5, HIDDEN = new THREE.MeshBasicMaterial({ visible: false });
function oneMesh(o) {
  const parts = o.object.children.filter((m) => m.isMesh), tint = new THREE.Color();
  const geos = parts.map((m) => {
    const g = m.geometry.index ? m.geometry.toNonIndexed() : m.geometry;
    for (const n of Object.keys(g.attributes)) if (n !== 'position' && n !== 'normal') g.deleteAttribute(n);
    tint.copy(m.material.color).multiplyScalar(m.material.metalness > 0.3 ? HANDLE_SHADE : 1);
    const c = new Float32Array(g.attributes.position.count * 3);
    for (let i = 0; i < c.length; i += 3) { c[i] = tint.r; c[i + 1] = tint.g; c[i + 2] = tint.b; }
    g.setAttribute('color', new THREE.BufferAttribute(c, 3));
    return g;
  });
  const mesh = new THREE.Mesh(mergeGeometries(geos), ONE);
  mesh.castShadow = parts.some((m) => m.castShadow); mesh.receiveShadow = true; mesh.userData.door = o;
  o.object.remove(...parts);
  o.object.add(mesh);
  o.batchFront = true; // (batchFronts, once the flat is built)
  return o;
}

// All of a flat's opening fronts drawn as ONE mesh + ONE set of edges (#621; the draw-call budget, docs/development/
// performance.md: ~2 calls per front otherwise, its edges included, ~50 in a kitchen). Each vertex knows its front (`fi`);
// the vertex shader moves it by that front's pivot (`frontM`: the pivot now × its rest pose⁻¹, from the Openable's own
// animation), shadows too. E still finds a front by an undrawn box in its pivot, and the focused one is brightened in the
// shader as interactionoutline.js would (`aimAt`).
const MAX_FRONTS = 40;
const FRONT_HEAD = `attribute float fi;\nuniform mat4 frontM[${MAX_FRONTS}];\nuniform float frontFocus;\nvarying float vFrontFocus;\n`;
function patchFronts(material, uniforms, { normals = false, focus = false } = {}) {
  const before = material.onBeforeCompile;
  material.onBeforeCompile = function (shader, renderer) {
    before.call(this, shader, renderer);
    Object.assign(shader.uniforms, uniforms);
    let v = shader.vertexShader.replace('#include <common>', `#include <common>\n${FRONT_HEAD}`)
      .replace('#include <begin_vertex>', '#include <begin_vertex>\ntransformed = (frontM[int(fi + 0.5)] * vec4(transformed, 1.0)).xyz;\nvFrontFocus = abs(fi - frontFocus) < 0.5 ? 1.0 : 0.0;');
    if (normals) v = v.replace('#include <beginnormal_vertex>', '#include <beginnormal_vertex>\nobjectNormal = mat3(frontM[int(fi + 0.5)]) * objectNormal;');
    shader.vertexShader = v;
    if (focus) shader.fragmentShader = 'varying float vFrontFocus;\n' + shader.fragmentShader.replace('#include <opaque_fragment>',
      `outgoingLight *= mix(1.0, ${INTERACTION_OUTLINE.brightness.toFixed(3)}, vFrontFocus);\n#include <opaque_fragment>`);
  };
  const key = material.customProgramCacheKey.bind(material);
  material.customProgramCacheKey = () => `${key()}|fronts-${MAX_FRONTS}`;
  return material;
}

/** Batch a built flat's opening fronts (`fronts`, Openables from `opening`, all shut) into `group` (#621). */
export function batchFronts(group, fronts) {
  if (!fronts.length) return [];
  if (fronts.length > MAX_FRONTS) throw new Error(`batchFronts: ${fronts.length} fronts > ${MAX_FRONTS}`);
  const mats = Array.from({ length: MAX_FRONTS }, () => new THREE.Matrix4());
  const uniforms = { frontM: { value: mats }, frontFocus: { value: -1 } };
  const rest = [], geos = [], lines = [];
  let lineMat = null, aimed = 0;
  const tag = (g, i) => g.setAttribute('fi', new THREE.BufferAttribute(new Float32Array(g.attributes.position.count).fill(i), 1));
  fronts.forEach((o, i) => {
    const pivot = o.object;
    pivot.updateMatrix();
    rest.push(pivot.matrix.clone().invert());
    const mesh = pivot.children.find((m) => m.isMesh), edge = pivot.children.find((m) => m.isLineSegments);
    geos.push(tag(mesh.geometry.clone().applyMatrix4(pivot.matrix), i));
    if (edge) { lines.push(tag(edge.geometry.clone().applyMatrix4(pivot.matrix), i)); lineMat ??= edge.material; pivot.remove(edge); }
    // what E aims at: the front's box, not drawn (raycasts ignore `visible` on the material)
    mesh.geometry.computeBoundingBox();
    const b = mesh.geometry.boundingBox, pick = new THREE.Mesh(new THREE.BoxGeometry(...b.getSize(new THREE.Vector3()).toArray()), HIDDEN);
    pick.position.copy(b.getCenter(new THREE.Vector3())); pick.userData.door = o;
    pivot.remove(mesh); pivot.add(pick);
    o.aimAt = () => { uniforms.frontFocus.value = i; aimed = performance.now(); }; // (main.js calls it on the focused target)
  });
  const sync = () => {
    if (performance.now() - aimed > 150) uniforms.frontFocus.value = -1;
    fronts.forEach((o, i) => { o.object.updateMatrix(); mats[i].multiplyMatrices(o.object.matrix, rest[i]); });
  };
  const all = new THREE.Mesh(mergeGeometries(geos), patchFronts(ONE.clone(), uniforms, { normals: true, focus: true }));
  all.customDepthMaterial = patchFronts(new THREE.MeshDepthMaterial({ depthPacking: THREE.RGBADepthPacking }), uniforms);
  all.castShadow = all.receiveShadow = true; all.frustumCulled = false; all.onBeforeRender = sync; all.name = 'köksluckorna';
  const out = [all];
  if (lines.length) {
    const lm = lineMat.clone(); lm.onBeforeCompile = lineMat.onBeforeCompile;
    const edges = new THREE.LineSegments(mergeGeometries(lines), patchFronts(lm, uniforms));
    edges.frustumCulled = false; edges.onBeforeRender = sync; edges.raycast = () => {}; edges.name = 'architecture-edges';
    out.push(edges);
  }
  group.add(...out);
  return out;
}

const inside = (r, a, tol = 0.02) => r.x0 >= a.x0 - tol && r.x1 <= a.x1 + tol && r.z0 >= a.z0 - tol && r.z1 <= a.z1 + tol;
const centre = (r) => [(r.x0 + r.x1) / 2, (r.z0 + r.z1) / 2];
const FT = 0.02, GAP = 0.003; // front thickness, the gap round a front

/** A smooth front a0..a1 × y0..y1 (3 mm gaps) with a bar handle: 'top' (drawers), 'v-lo' / 'v-hi' (by that edge). */
function front(F, a0, a1, y0, y1, handle, low = false) {
  F.box(a0 + GAP, a1 - GAP, -FT, 0, y0 + GAP, y1 - GAP, M.front);
  if (!handle) return;
  const L = 0.16, t = 0.01;
  if (handle === 'top') {
    const m = (a0 + a1) / 2, y = y1 - 0.05;
    F.box(m - L / 2, m + L / 2, 0.022, 0.022 + t, y - t / 2, y + t / 2, M.handle);
    for (const s of [-1, 1]) F.box(m + s * 0.064 - 0.004, m + s * 0.064 + 0.004, 0, 0.022, y - 0.004, y + 0.004, M.handle);
  } else {
    const a = handle === 'v-lo' ? a0 + 0.045 : a1 - 0.045, y = low ? y0 + 0.06 + L / 2 : y1 - 0.06 - L / 2;
    F.box(a - t / 2, a + t / 2, 0.022, 0.022 + t, y - L / 2, y + L / 2, M.handle);
    for (const s of [-1, 1]) F.box(a - 0.004, a + 0.004, 0, 0.022, y + s * 0.064 - 0.004, y + s * 0.064 + 0.004, M.handle);
  }
}

/** A kitchen front that opens (#621), empty: a door hinged opposite its handle with a hollow carcass behind it (`hollow`:
 * the carcass's top, false = none: the caller builds it), or a drawer (`drawer`: its box's depth) sliding out of the solid
 * carcass the caller builds. `ctx` = { group, list } (the level's E targets; nothing in them is kept, #574). */
function opening(ctx, F, a0, a1, y0, y1, handle, { low = false, drawer = 0, hollow = y1, shelf = true } = {}) {
  const build = (P, b0, b1, c0, c1) => front(P, b0, b1, c0, c1, handle, low);
  if (drawer) return oneMesh(openFront(ctx, F, a0, a1, y0, y1, M.front, handle, {}, { mode: 'drawer', depth: drawer, name: 'lådan', build }));
  if (hollow !== false) shell(F, a0, a1, y0, hollow, F.depth, { shelf, inner: M.carcass, outer: M.carcass });
  return oneMesh(openFront(ctx, F, a0, a1, y0, y1, M.front, handle, {}, { mode: 'hinge', name: 'skåpet', build }));
}

/** Opening doors of about `size` across a0..a1, handles paired, each with its hollow carcass. */
function doorRow(ctx, F, a0, a1, y0, y1, size, low = false) {
  const n = Math.max(1, Math.round((a1 - a0) / size)), w = (a1 - a0) / n;
  for (let i = 0; i < n; i++) opening(ctx, F, a0 + i * w, a0 + (i + 1) * w, y0, y1, i % 2 ? 'v-lo' : 'v-hi', { low });
}

/** The pair of doors under the sink: a hollow carcass up to under the bowl (`yIn`), no shelf (L1007's sink unit). */
function sinkDoors(ctx, F, u0, u1, yb, yt, yIn) {
  shell(F, u0, u1, yb, yIn, F.depth, { shelf: false, inner: M.carcass, outer: M.carcass });
  const m = (u0 + u1) / 2;
  opening(ctx, F, u0, m, yb, yt, 'v-hi', { hollow: false });
  opening(ctx, F, m, u1, yb, yt, 'v-lo', { hollow: false });
}

/** Three drawers (20 / 40 / 40 %) down from yt, out of a solid carcass. */
function drawers(ctx, F, u0, u1, yb, yt) {
  F.box(u0, u1, -F.depth, -FT, yb, yt, M.carcass);
  let y = yt;
  for (const dh of [0.2, 0.4, 0.4].map((k) => k * (yt - yb))) { opening(ctx, F, u0, u1, y - dh, y, 'top', { drawer: F.depth - 0.08 }); y -= dh; }
}

function kitchen(B, floor, y0, yC, handled, area, open, taps) {
  const cabs = floor.cabinets.filter((c) => inside(c, area));
  if (!cabs.length) return [];
  const fixtures = floor.fixtures.filter((f) => inside(f, area));
  for (const x of [...cabs, ...fixtures]) handled.add(x);
  const sinkF = fixtures.find((f) => f.kind === 'sink'), hobF = fixtures.find((f) => f.kind === 'hob');
  const eastWall = Math.max(...cabs.map((c) => c.x1)), southWall = Math.max(...cabs.map((c) => c.z1)), depth = 0.6;
  const dirOf = (c) => (Math.abs(c.x1 - c.x0 - depth) < 0.03 && c.x1 > eastWall - 0.02 ? 'w' : 'n');
  const yb = y0 + K.plinth, yt = y0 + K.baseTop, top = yt + K.worktop, yTop = y0 + S.wallCabinets.top;
  const tall = cabs.find((c) => c.label === 'U/M');
  const fridges = cabs.filter((c) => c.label === 'K' || c.label === 'F').sort((a, b) => a.x0 - b.x0);
  const east = cabs.filter((c) => dirOf(c) === 'w').sort((a, b) => a.z0 - b.z0);
  const ret = cabs.filter((c) => dirOf(c) === 'n' && !fridges.includes(c));
  const hobCab = hobF && cabs.find((c) => inside(hobF, c));
  const span = new Map(cabs.map((c) => [c, dirOf(c) === 'w' ? [c.z0, c.z1] : [c.x0, c.x1]]));
  for (const run of [east, ret]) for (let i = 1; i < run.length; i++) { // neighbouring rectangles meet in the middle
    const a = span.get(run[i - 1]), b = span.get(run[i]);
    if (a[1] > b[0]) a[1] = b[0] = (a[1] + b[0]) / 2;
  }
  for (const c of cabs) {
    const F = frame(B, c, dirOf(c)), [u0, u1] = span.get(c);
    if (c === tall) { // the tall unit: a door, the white oven, the white microwave, a door on top (Electrolux, white)
      const yOven = y0 + 0.78, yMicro = yOven + 0.6, yTopDoor = yMicro + 0.46;
      F.box(u0, u1, -F.depth, -FT, y0, yb, M.carcass); F.box(u0, u1, -F.depth, -FT, yOven, yTopDoor, M.carcass);
      opening(open, F, u0, u1, yb, yOven, 'v-hi');
      for (const [a, b, win] of [[yOven, yMicro, 0.3], [yMicro, yTopDoor, 0.2]]) {
        F.box(u0 + GAP, u1 - GAP, -FT, 0, a + GAP, b - GAP, M.appliance);
        F.box(u0 + 0.07, u1 - 0.07, 0, 0.003, b - 0.1 - win, b - 0.1, M.glass);
        F.box(u0 + 0.08, u1 - 0.08, 0.02, 0.032, b - 0.07, b - 0.06, M.handle);
      }
      opening(open, F, u0, u1, yTopDoor, yTop, 'v-hi', { low: true });
      F.box(u0, u1, -0.07, -0.05, y0, yb, M.front);
      continue;
    }
    if (fridges.includes(c)) { // white fridge / freezer with a cabinet over it
      const yF = y0 + K.fridgeHeight, hi = c.label === 'K' ? 'v-hi' : 'v-lo';
      F.box(u0, u1, -F.depth, -FT, y0, yF, M.carcass);
      F.box(u0 + GAP, u1 - GAP, -FT, 0, y0 + 0.01, yF - GAP, M.appliance);
      const a = hi === 'v-hi' ? u1 - 0.05 : u0 + 0.05;
      F.box(a - 0.008, a + 0.008, 0.02, 0.036, y0 + 0.9, y0 + 1.5, M.handle);
      opening(open, F, u0, u1, yF, yTop, 'v-lo', { low: true, shelf: false });
      continue;
    }
    F.box(u0, u1, -0.07, -0.05, y0, yb, M.front); // recessed plinth
    if (c.label === 'DM') { F.box(u0, u1, -F.depth, -FT, yb, yt, M.carcass); front(F, u0, u1, yb, yt, 'top'); continue; } // integrated dishwasher behind a white front
    if (sinkF && inside(sinkF, c)) { sinkDoors(open, F, u0, u1, yb, yt, yt + K.worktop - K.sink.depth - 0.02); continue; }
    if (ret.includes(c)) { // the corner unit: only the part beside the east run is a door, hinged away from the corner
      const vis = Math.min(u1, east[0] ? east[0].x0 : u1);
      opening(open, F, u0, vis, yb, yt, 'v-hi');
      if (vis < u1) { F.box(vis, u1, -F.depth, -FT, yb, yt, M.carcass); F.box(vis, u1, -FT, 0, yb, yt, M.carcass); }
      continue;
    }
    drawers(open, F, u0, u1, yb, yt);
  }
  // worktop along the long run and in front of the corner unit, the sink in it, the hob
  const runZ0 = tall ? tall.z1 : Math.min(...east.map((c) => c.z0));
  const eFront = east.length ? Math.min(...east.map((c) => c.x0)) : eastWall - depth;
  const sinkC = sinkF && centre(sinkF), sinkX = sinkF && Math.min(sinkC[0], eastWall - K.sink.d / 2 - 0.08);
  const hole = sinkF && { x0: sinkX - K.sink.d / 2 + 0.02, x1: sinkX + K.sink.d / 2 - 0.02, z0: sinkC[1] - K.sink.w / 2 + 0.02, z1: sinkC[1] + K.sink.w / 2 - 0.02 };
  if (hole) slabWithHole(B, eFront - 0.02, eastWall, runZ0, southWall, yt, top, hole, M.counter);
  else B.box(eFront - 0.02, eastWall, runZ0, southWall, yt, top, M.counter);
  const retX0 = ret.length ? Math.min(...ret.map((c) => c.x0)) : eFront, retFront = ret.length ? Math.min(...ret.map((c) => c.z0)) : southWall - depth;
  if (retX0 < eFront) B.box(retX0, eFront - 0.02, retFront - 0.02, southWall, yt, top, M.counter);
  if (sinkF) {
    const basin = sinkBowl(B, hole, top, K.sink.depth, M.steel, 'x1');
    taps.push({ ...mixer(B, eastWall - 0.06, sinkC[1], top, [-1, 0], M.chrome), basin, name: 'köksblandaren' });
  }
  const hob = hobCab ? [hobCab.z0, hobCab.z1] : null;
  if (hob) { const hz = (hob[0] + hob[1]) / 2, hx0 = eFront + 0.04; B.box(hx0, hx0 + K.hob.d, hz - K.hob.w / 2, hz + K.hob.w / 2, top, top + K.hob.t, M.glass); }
  // wall cabinets (+ a hood over the hob, the boxing above it) and the splashback between them and the worktop
  const W = S.wallCabinets, wd = W.depth, yW = y0 + W.bottom, yHood = y0 + W.hood, wallX = eastWall - wd, visEnd = southWall - wd;
  const EW = frame(B, { x0: wallX, x1: eastWall, z0: runZ0, z1: southWall }, 'w');
  const spans = hob ? [[runZ0, hob[0]], [hob[1], visEnd]] : [[runZ0, visEnd]];
  for (const [a, b] of spans) if (b - a > 0.2) doorRow(open, EW, a, b, yW, yTop, 0.5, true);
  if (visEnd < southWall) EW.box(visEnd, southWall, -wd, -FT, yW, yTop, M.carcass);
  if (hob) {
    EW.box(hob[0] + 0.01, hob[1] - 0.01, -wd + 0.02, 0, yHood, yHood + 0.08, M.steel);           // the hood
    EW.box(hob[0], hob[1], -wd, -FT, yHood + 0.08, yTop, M.carcass); front(EW, hob[0], hob[1], yHood + 0.08, yTop, null);
    EW.box(hob[0], hob[1], -wd, 0, yTop, yC, M.carcass);                                           // boxing to the ceiling
  }
  const fridgeX1 = fridges.length ? Math.max(...fridges.map((c) => c.x1)) : retX0;
  if (fridgeX1 < wallX) { const RW = frame(B, { x0: fridgeX1, x1: wallX, z0: southWall - wd, z1: southWall }, 'n'); doorRow(open, RW, fridgeX1, wallX, yW, yTop, 0.5, true); }
  const o = [0, top, 0];
  B.box(eastWall - 0.006, eastWall, runZ0, southWall, top, yW, M.splash, o);
  if (hob) B.box(eastWall - 0.006, eastWall, hob[0], hob[1], yW, yHood, M.splash, o);
  B.box(retX0, eastWall, southWall - 0.006, southWall, top, yW, M.splash, o);
  return cabs.map((c) => (fridges.includes(c) ? { ...c, z0: c.z0 - 0.04 } : c));
}

/** A galley kitchen (#573, L1201): a column of tall units against one wall (K, F, a tall cupboard, U/M) facing the
 * base run across the floor (hob, sink, dishwasher) against the opposite wall — `tallDir` / `baseDir` = which way each
 * faces ('e' / 'w'). Same fronts and appliances as `kitchen`; wall cabinets over the base run, a hood over the hob. */
function galley(B, floor, y0, yC, handled, area, { tallDir = 'e', baseDir = 'w' } = {}, open, taps) {
  const cabs = floor.cabinets.filter((c) => inside(c, area));
  if (!cabs.length) return [];
  const fixtures = floor.fixtures.filter((f) => inside(f, area));
  for (const x of [...cabs, ...fixtures]) handled.add(x);
  const sinkF = fixtures.find((f) => f.kind === 'sink'), hobF = fixtures.find((f) => f.kind === 'hob');
  const yb = y0 + K.plinth, yt = y0 + K.baseTop, top = yt + K.worktop, yTop = y0 + S.wallCabinets.top;
  const um = cabs.find((c) => c.label === 'U/M'), isTall = (c) => ['U/M', 'K', 'F'].includes(c.label) || (um && Math.abs(c.x0 - um.x0) < 0.03 && Math.abs(c.x1 - um.x1) < 0.03);
  const tall = cabs.filter(isTall).sort((a, b) => a.z0 - b.z0), base = cabs.filter((c) => !isTall(c)).sort((a, b) => a.z0 - b.z0);
  for (const c of tall) {
    const F = frame(B, c, tallDir), [u0, u1] = [c.z0, c.z1];
    F.box(u0, u1, -F.depth, -FT, y0, yb, M.carcass);
    F.box(u0, u1, -0.07, -0.05, y0, yb, M.front);
    if (c.label === 'U/M') {
      const yOven = y0 + 0.78, yMicro = yOven + 0.6, yTopDoor = yMicro + 0.46;
      F.box(u0, u1, -F.depth, -FT, yOven, yTopDoor, M.carcass);
      opening(open, F, u0, u1, yb, yOven, 'v-hi');
      for (const [a, b, win] of [[yOven, yMicro, 0.3], [yMicro, yTopDoor, 0.2]]) {
        F.box(u0 + GAP, u1 - GAP, -FT, 0, a + GAP, b - GAP, M.appliance);
        F.box(u0 + 0.07, u1 - 0.07, 0, 0.003, b - 0.1 - win, b - 0.1, M.glass);
        F.box(u0 + 0.08, u1 - 0.08, 0.02, 0.032, b - 0.07, b - 0.06, M.handle);
      }
      opening(open, F, u0, u1, yTopDoor, yTop, 'v-hi', { low: true });
    } else if (c.label === 'K' || c.label === 'F') {
      const yF = y0 + K.fridgeHeight;
      F.box(u0, u1, -F.depth, -FT, yb, yF, M.carcass);
      F.box(u0 + GAP, u1 - GAP, -FT, 0, y0 + 0.01, yF - GAP, M.appliance);
      F.box(u1 - 0.058, u1 - 0.042, 0.02, 0.036, y0 + 0.9, y0 + 1.5, M.handle);
      opening(open, F, u0, u1, yF, yTop, 'v-lo', { low: true, shelf: false });
    } else { // a tall cupboard: two doors over two
      const m = (u0 + u1) / 2, yS = y0 + 1.6;
      for (const [a, b] of [[u0, m], [m, u1]]) { const h = a === u0 ? 'v-hi' : 'v-lo'; opening(open, F, a, b, yb, yS, h); opening(open, F, a, b, yS, yTop, h, { low: true }); }
    }
  }
  for (const c of base) {
    const F = frame(B, c, baseDir), [u0, u1] = [c.z0, c.z1];
    F.box(u0, u1, -0.07, -0.05, y0, yb, M.front);
    if (c.label === 'DM') { F.box(u0, u1, -F.depth, -FT, yb, yt, M.carcass); front(F, u0, u1, yb, yt, 'top'); continue; }
    if (sinkF && inside(sinkF, c, 0.05)) { sinkDoors(open, F, u0, u1, yb, yt, top - K.sink.depth - 0.02); continue; }
    if (hobF && inside(hobF, c, 0.05)) { drawers(open, F, u0, u1, yb, yt); continue; }
    doorRow(open, F, u0, u1, yb, yt, 0.5);
  }
  if (!base.length) return tall;
  const z0 = base[0].z0, z1 = base.at(-1).z1, x0 = Math.min(...base.map((c) => c.x0)), x1 = Math.max(...base.map((c) => c.x1));
  const back = baseDir === 'w' ? x1 : x0, front0 = baseDir === 'w' ? x0 - 0.02 : x1 + 0.02, out = baseDir === 'w' ? -1 : 1;
  const sinkC = sinkF && centre(sinkF), sx = sinkF && back + out * (K.sink.d / 2 + 0.08);
  const hole = sinkF && { x0: sx - K.sink.d / 2 + 0.02, x1: sx + K.sink.d / 2 - 0.02, z0: sinkC[1] - K.sink.w / 2 + 0.02, z1: sinkC[1] + K.sink.w / 2 - 0.02 };
  const [wx0, wx1] = [Math.min(back, front0), Math.max(back, front0)];
  if (hole) slabWithHole(B, wx0, wx1, z0, z1, yt, top, hole, M.counter); else B.box(wx0, wx1, z0, z1, yt, top, M.counter);
  if (sinkF) {
    const basin = sinkBowl(B, hole, top, K.sink.depth, M.steel, baseDir === 'w' ? 'x1' : 'x0');
    taps.push({ ...mixer(B, back + out * 0.06, sinkC[1], top, [out, 0], M.chrome), basin, name: 'köksblandaren' });
  }
  const hobCab = hobF && base.find((c) => inside(hobF, c, 0.05)), hob = hobCab ? [hobCab.z0, hobCab.z1] : null;
  if (hob) { const hz = (hob[0] + hob[1]) / 2, hc = front0 - out * (0.06 + K.hob.d / 2); B.box(hc - K.hob.d / 2, hc + K.hob.d / 2, hz - K.hob.w / 2, hz + K.hob.w / 2, top, top + K.hob.t, M.glass); }
  const Wc = S.wallCabinets, wd = Wc.depth, yW = y0 + Wc.bottom, yHood = y0 + Wc.hood;
  const EW = frame(B, baseDir === 'w' ? { x0: back - wd, x1: back, z0, z1 } : { x0: back, x1: back + wd, z0, z1 }, baseDir);
  const spans = hob ? [[z0, hob[0]], [hob[1], z1]] : [[z0, z1]];
  for (const [a, b] of spans) if (b - a > 0.2) doorRow(open, EW, a, b, yW, yTop, 0.5, true);
  if (hob) {
    EW.box(hob[0] + 0.01, hob[1] - 0.01, -wd + 0.02, 0, yHood, yHood + 0.08, M.steel);
    EW.box(hob[0], hob[1], -wd, -FT, yHood + 0.08, yTop, M.carcass); front(EW, hob[0], hob[1], yHood + 0.08, yTop, null);
    EW.box(hob[0], hob[1], -wd, 0, yTop, yC, M.carcass);
  }
  const t = 0.006, [sx0, sx1] = baseDir === 'w' ? [back - t, back] : [back, back + t], o = [0, top, 0];
  B.box(sx0, sx1, z0, z1, top, yW, M.splash, o);
  if (hob) B.box(sx0, sx1, hob[0], hob[1], yW, yHood, M.splash, o);
  return [...tall, ...base];
}

/** White washer / dryer (TT / TM rectangles) with their round doors, facing `dir` ('e' / 'w'). */
function machines(B, cabs, y0, dir) {
  for (const c of cabs) {
    const F = frame(B, c, dir), m = (F.u0 + F.u1) / 2;
    F.box(m - 0.3, m + 0.3, -F.depth + 0.02, 0, y0 + 0.01, y0 + 0.85, M.appliance);
    const [dx, dz] = F.at(m, 0.012);
    B.add(new THREE.TorusGeometry(0.17, 0.022, 10, 32).rotateY(Math.PI / 2).translate(dx, y0 + 0.42, dz), M.chrome);
    B.add(new THREE.CylinderGeometry(0.15, 0.15, 0.016, 32).rotateZ(Math.PI / 2).translate(dx, y0 + 0.42, dz), M.glass);
    F.box(m - 0.27, m + 0.27, 0, 0.004, y0 + 0.74, y0 + 0.82, M.steel);
  }
}

function laundry(B, floor, room, y0, handled, taps) {
  const cabs = floor.cabinets.filter((c) => (c.label === 'TT' || c.label === 'TM') && inside(c, room));
  if (!cabs.length) return [];
  const sinkF = floor.fixtures.find((f) => f.kind === 'sink' && inside(f, room));
  const all = [...cabs, sinkF].filter(Boolean);
  for (const x of all) handled.add(x);
  const run = { x0: Math.min(...all.map((c) => c.x0)), x1: Math.max(...all.map((c) => c.x1)), z0: Math.min(...all.map((c) => c.z0)), z1: Math.max(...all.map((c) => c.z1)) };
  const yt = y0 + 0.88;
  machines(B, cabs, y0, 'e');
  const s = sinkF && (() => { const [sx, sz] = centre(sinkF), { w, d } = LAUNDRY_SINK; return { x0: sx - d / 2, x1: sx + d / 2, z0: sz - w / 2, z1: sz + w / 2 }; })();
  if (s) slabWithHole(B, run.x0, run.x1 + 0.02, run.z0, run.z1, yt, yt + 0.03, s, M.counter);
  else B.box(run.x0, run.x1 + 0.02, run.z0, run.z1, yt, yt + 0.03, M.counter);
  if (sinkF) {
    const F = frame(B, { ...run, z0: sinkF.z0, z1: run.z1 }, 'e');
    F.box(F.u0, F.u1, -F.depth, -FT, y0, yt, M.carcass);
    front(F, F.u0, F.u1, y0 + 0.1, yt, 'v-lo');
    const basin = sinkBowl(B, s, yt + 0.03, LAUNDRY_SINK.depth, M.steel, 'x0');
    taps.push({ ...mixer(B, run.x0 + 0.06, centre(sinkF)[1], yt + 0.03, [1, 0], M.chrome, { h: 0.28, r: 0.08 }), basin, name: 'blandaren' });
  }
  floorDrain(B, ...laundryDrainAt(run, room, 'e'), y0 + 0.004, M.steel, M.glass); // #1072
  return [run];
}

const pickMat = new THREE.MeshBasicMaterial({ visible: false });
/** An invisible E target over a bathroom mirror (#1110: the avatar editor), among the level's targets (`open`). */
function mirrorPick(open, x0, x1, z0, z1, y0, y1, level) {
  if (!open) return;
  const pick = new THREE.Mesh(new THREE.BoxGeometry(x1 - x0, y1 - y0, z1 - z0), pickMat);
  pick.position.set((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2);
  pick.userData.noArchitectureEdges = true;
  open.group.add(pick);
  open.list.push(mirrorTarget(pick, 'spegeln', level));
}

/** #3110: the mirror image over a visited flat's bathroom mirror, the same shared reflector as L1007's (reflections.js: one
 * active mirror at a time, none drawn while it is not the one looked at). The glass's face lies in the plane x = `x` and
 * faces +x (`s` 1, a west wall) or -x (`s` -1, an east wall); `z0`…`z1` × `y0`…`y1` its glass. `unit`: picked by the
 * flat's group and current level. */
function mirrorImage(open, x, s, z0, z1, y0, y1, level) {
  const holder = new THREE.Group();
  holder.position.set(x, (y0 + y1) / 2, (z0 + z1) / 2);
  holder.rotation.y = s * Math.PI / 2; // local +z → world +x / -x
  open.group.add(holder);
  addReflector(holder, new THREE.PlaneGeometry(z1 - z0, y1 - y0), { level, unit: open.group, name: 'besök-badrum' });
}

/** A wet room laid out from its plan (#573): the vanity on whichever wall its sink touches, the shower's glass on its
 * open sides and a slide-bar shower set on the wall across from the opening, washer / dryer where drawn. */
function wetRoom(B, floor, room, y0, handled, open, taps) {
  const rects = [], near = (a, b) => Math.abs(a - b) < 0.1;
  const sinkF = floor.fixtures.find((f) => f.kind === 'sink' && inside(f, room));
  const shower = floor.fixtures.find((f) => f.kind === 'shower' && inside(f, room));
  const cabs = floor.cabinets.filter((c) => (c.label === 'TT' || c.label === 'TM') && inside(c, room));
  for (const c of cabs) handled.add(c);
  if (cabs.length) { machines(B, cabs, y0, near(cabs[0].x0, room.x0) ? 'e' : 'w'); rects.push(...cabs); }
  if (sinkF) {
    handled.add(sinkF);
    const east = near(sinkF.x1, room.x1), [, cz] = centre(sinkF), w = Math.min(0.6, sinkF.z1 - sinkF.z0 + 0.1), d = Math.min(0.45, sinkF.x1 - sinkF.x0 + 0.05);
    const wx = east ? room.x1 - 0.005 : room.x0 + 0.005, s = east ? -1 : 1, fx = wx + s * d;
    const r = { x0: Math.min(wx, fx), x1: Math.max(wx, fx), z0: cz - w / 2, z1: cz + w / 2 };
    B.box(r.x0, r.x1, r.z0, r.z1, y0 + 0.4, y0 + 0.76, M.vanity);
    B.box(r.x0 - 0.005, r.x1 + 0.005, r.z0, r.z1, y0 + 0.76, y0 + 0.86, M.porcelain);
    taps.push({ ...mixer(B, wx + s * 0.06, cz, y0 + 0.86, [s, 0], M.chrome, { h: 0.14, r: 0.05, tube: 0.009 }), name: 'blandaren' });
    B.box(Math.min(wx, wx + s * 0.007), Math.max(wx, wx + s * 0.007), cz - w / 2 + 0.05, cz + w / 2 - 0.05, y0 + 1.15, y0 + 1.95, M.mirror);
    mirrorImage(open, wx + s * 0.007, s, cz - w / 2 + 0.05, cz + w / 2 - 0.05, y0 + 1.15, y0 + 1.95, room.level);
    mirrorPick(open, Math.min(wx, wx + s * 0.02), Math.max(wx, wx + s * 0.02), cz - w / 2 + 0.05, cz + w / 2 - 0.05, y0 + 1.15, y0 + 1.95, room.level);
    rects.push(r);
  }
  if (shower) {
    handled.add(shower);
    const q = shower, on = { x0: near(q.x0, room.x0), x1: near(q.x1, room.x1), z0: near(q.z0, room.z0), z1: near(q.z1, room.z1) };
    if (!on.x0) glassPanel(B, [q.x0, q.z0], [q.x0, q.z1], y0);
    if (!on.x1) glassPanel(B, [q.x1, q.z0], [q.x1, q.z1], y0);
    if (!on.z0) glassPanel(B, [q.x0, q.z0], [q.x1, q.z0], y0);
    if (!on.z1) glassPanel(B, [q.x0, q.z1], [q.x1, q.z1], y0);
    // the slide bar on the wall across from an open side (else the first wall it has)
    const side = (on.x1 && !on.x0) ? 'x1' : (on.x0 && !on.x1) ? 'x0' : (on.z0 && !on.z1) ? 'z0' : 'z1';
    const along = side[0] === 'x', wall = q[side], s = side.endsWith('0') ? 1 : -1, c = along ? (q.z0 + q.z1) / 2 : (q.x0 + q.x1) / 2;
    const at = (o, u = 0) => (along ? [wall + s * o, c + u] : [c + u, wall + s * o]);
    const bar = new THREE.CylinderGeometry(0.011, 0.011, 0.8, 12); { const [x, z] = at(0.05); bar.translate(x, y0 + 1.55, z); } B.add(bar, M.chrome);
    { const [x, z] = at(0.07); B.add(new THREE.CylinderGeometry(0.03, 0.03, 0.26, 16).rotateX(along ? Math.PI / 2 : 0).rotateZ(along ? 0 : Math.PI / 2).translate(x, y0 + 1.0, z), M.chrome); }
    const [x, z] = at(0.16), [mx, mz] = at(0.10);
    B.add(new THREE.CylinderGeometry(0.055, 0.05, 0.02, 24).translate(x, y0 + 1.85, z), M.chrome);
    taps.push({ pos: [x, y0 + 1.84, z], dir: [0, -1, 0], r: 0.05, basin: y0 + 0.005, pick: [mx, y0 + 1.0, mz], shower: true, name: 'duschen' });
    B.box(q.x0, q.x1, q.z0, q.z1, y0 + 0.001, y0 + 0.005, M.wet);
    floorDrain(B, ...showerDrainAt(q), y0 + 0.005, M.steel, M.glass); // #1072
  } else if (cabs.length) { // no shower: the drain in front of the machines (#1072)
    const run = { x0: Math.min(...cabs.map((c) => c.x0)), x1: Math.max(...cabs.map((c) => c.x1)), z0: Math.min(...cabs.map((c) => c.z0)), z1: Math.max(...cabs.map((c) => c.z1)) };
    floorDrain(B, ...laundryDrainAt(run, room, near(cabs[0].x0, room.x0) ? 'e' : 'w'), y0 + 0.004, M.steel, M.glass);
  }
  return rects;
}

function bathroom(B, floor, room, y0, handled, open, taps) {
  if (room.generic) return wetRoom(B, floor, room, y0, handled, open, taps);
  const rects = [];
  const sinkF = floor.fixtures.find((f) => f.kind === 'sink' && inside(f, room));
  const shower = floor.fixtures.find((f) => f.kind === 'shower' && inside(f, room));
  const up = room.level === 1;
  if (sinkF) { // a white wall-hung vanity with a porcelain top, a mixer, a plain mirror over it
    handled.add(sinkF);
    const [, cz] = centre(sinkF), w = up ? 0.5 : 0.6, d = up ? 0.36 : 0.45, x0 = room.x0 + 0.005;
    const r = { x0, x1: x0 + d, z0: cz - w / 2, z1: cz + w / 2 };
    B.box(r.x0, r.x1 - FT, r.z0, r.z1, y0 + 0.4, y0 + 0.76, M.vanity);
    B.box(r.x1 - FT, r.x1, r.z0 + GAP, r.z1 - GAP, y0 + 0.4 + GAP, y0 + 0.76 - GAP, M.vanity);
    B.box(r.x0, r.x1 + 0.01, r.z0, r.z1, y0 + 0.76, y0 + 0.86, M.porcelain);
    B.box(r.x0 + 0.12, r.x1 - 0.05, cz - w / 2 + 0.06, cz + w / 2 - 0.06, y0 + 0.86, y0 + 0.862, M.chrome); // the bowl's rim
    taps.push({ ...mixer(B, r.x0 + 0.06, cz, y0 + 0.86, [1, 0], M.chrome, { h: 0.14, r: 0.05, tube: 0.009 }), name: 'blandaren' });
    B.box(room.x0 + 0.005, room.x0 + 0.012, cz - w / 2 + 0.05, cz + w / 2 - 0.05, y0 + 1.15, y0 + 1.95, M.mirror);
    mirrorImage(open, room.x0 + 0.012, 1, cz - w / 2 + 0.05, cz + w / 2 - 0.05, y0 + 1.15, y0 + 1.95, room.level);
    mirrorPick(open, room.x0 + 0.005, room.x0 + 0.025, cz - w / 2 + 0.05, cz + w / 2 - 0.05, y0 + 1.15, y0 + 1.95, room.level);
    rects.push(r);
  }
  if (shower) {
    handled.add(shower);
    const s = shower;
    if (up) glassPanel(B, [s.x0, s.z1], [s.x0 + 0.78, s.z1], y0);
    else { const zOpen = Math.abs(s.z0 - room.z0) < 0.05 ? s.z1 : s.z0; glassPanel(B, [s.x0, zOpen], [s.x1, zOpen], y0); glassPanel(B, [s.x1, s.z0], [s.x1, s.z1], y0); }
    taps.push(...showerSet(B, room.x0, (s.z0 + s.z1) / 2, y0, false));
    B.box(s.x0, s.x1, s.z0, s.z1, y0 + 0.001, y0 + 0.005, M.wet);
    floorDrain(B, ...showerDrainAt(s), y0 + 0.005, M.steel, M.glass); // #1072
  }
  return rects;
}

/** The fixed interior of one level of a standard flat, into `group` (plan coordinates). Returns collision rectangles.
 * `fit` (a flat with a plan of its own, #573): { level, area, layout: 'galley' + tallDir / baseDir, tiled } — the
 * kitchen's level and rectangle, its layout, the wet rooms; default the shared sheet's (L1004: the corner kitchen).
 * `opens`: the level's E targets (kitchen fronts, #621). `taps`: outlets and controls in plan coordinates. */
export function buildStandardInterior(group, floor, li, y0, yC, wallBoxes, handled, doorways = [], fit = null, opens = [], floorHole = null, taps = []) {
  const B = new Batch(), rects = [], f = fit ?? { level: K.level, area: K.area, tiled: S.tiled }, open = { group, list: opens };
  if (li === f.level) rects.push(...(f.layout === 'galley' ? galley(B, floor, y0, yC, handled, f.area, f, open, taps) : kitchen(B, floor, y0, yC, handled, f.area, open, taps)));
  const tiled = f.tiled.filter((r) => r.level === li).map((r) => ({ ...r, floor: 'wet', generic: !!fit }));
  for (const room of tiled) {
    B.box(room.x0, room.x1, room.z0, room.z1, y0 + 0.001, y0 + 0.004, M.wet);
    if (room.wallTile) { tileWalls(B, room, wallBoxes, y0, room.wallTile, M.wetWall); rects.push(...bathroom(B, floor, room, y0, handled, open, taps)); }
    else rects.push(...laundry(B, floor, room, y0, handled, taps));
  }
  doorwayTiles(B, tiled, doorways, y0, { wet: M.wet });
  skirting(B, [...wallBoxes, ...floor.windows], li, floor.size, y0, tiled, M.skirting, floorHole); // (none over the stair opening, #1135)
  group.add(...B.meshes());
  return rects;
}
