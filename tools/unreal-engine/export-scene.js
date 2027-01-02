// Page side of the Unreal export (#2245): builds the real web world with src/world.js `buildWorld(plan)` (the same
// scene builder the game uses, but without main.js's static merge, detail culling, phone LOD proxies or renderer),
// picks the objects of each export zone, gives every exported node a stable id and metadata (glTF node `extras`),
// and writes one GLB per zone with three's GLTFExporter plus the measurement data (measurements.json).
// Loaded by tools/unreal-engine/export.html under tools/unreal-engine/export-world.mjs (Playwright); never by the game.
//
// Determinism: the caller fixes Date and seeds Math.random before any module loads; this module builds and collects
// synchronously (nothing loaded later can slip in), walks the scene in its child order, and writes no time stamps.
import { evenGlaze } from './even-glaze.js';
import { curtainProfiles, curtainRows } from './export-curtains.js';
import { mergedInstances } from './export-instances.js';
import { applianceTargets, coldTargets, dishwasherTargets, keyCabinetTargets, storageTargets, storageMotion, switchMotion, powerMeasurement } from './export-interaction-motion.js';
import { COVERINGS_ZONE, windowCoveringParts, windowCoveringPoses } from './export-window-coverings.js';
import { rugPoolProfile, rugPoolRow } from './export-rug-pool.js';
import { RUG_PILE_ZONE, TALL_CHOICE, loadPrints, rugPileZone } from './export-rug-pile.js';
import { displayPoolProfile, displayPoolRows } from './export-display-pools.js';
import { indoorHaloRows } from './export-indoor-halos.js';
import { parasolRows } from './export-parasols.js';
import { garageExposureContract, garageLightingMaterials } from './export-garage-lighting.js';
import { architectureShadow, copyArchitectureShadow, applyShadowExtras } from './export-shadow-policy.js';
import * as THREE from 'three';
import { GLTFExporter } from 'three/addons/exporters/GLTFExporter.js';
import * as C from '../../src/config.js';
import { christmasCoverage } from '../../src/christmas.js';
import { FurnitureGroups } from '../../src/furnituregroups.js';
import { beersOut, cushionsOut, snowmanOut, Patio, parasolProfiles } from '../../src/patio.js';
import { buildWorld } from '../../src/world.js';
import { showerStream, showerSprayMaterial } from '../../src/shower-stream.js';
import { buildStringLights, updateStringLights, updateParasols } from '../../src/patio.js';
import { groundY, renderedTerrainY, treeFeet, southTreeFeet, aoTrees } from '../../src/surroundings.js';
import { riverPath, riverAt, waterYAt } from '../../src/riverbridge.js';
import { gridGround } from '../../src/elevation.js';
import { leafAtlas, leafMaterial, windLeafMaterial } from '../../src/foliage.js';
import { skyGradientPalette, sourceAmbientContract } from '../../src/daycycle.js';
import { sourceAmbientMaterial, recordSourceAmbientVariant } from './export-source-ambient.js';
import { crownSeeds, registeredTrees } from '../../src/seasons.js';
import { siteTrees } from '../../src/sitetrees.js';
import { exportTrees, isTreeBark, treeLeafKey, treeLook } from './export-trees.js'; // #3585
import { shelterData } from '../../src/snowground.js';
import { weatherBoxes } from '../../src/greet.js';
import { roadFrameAt } from '../../src/streetwear.js';
import { bakeLitterDensity, litterRoads, leafShare } from '../../src/leaflitter.js';
import { samples as roadSamples } from '../../src/roads.js';
import { gravelData } from '../../src/gravelsurface.js';
import { renderAlbedoMean } from '../../src/rendersurface.js';
import { livingWallLight } from './export-living-wall.js';
import { livingWallCeilingAO, livingWestWallCeilingAO } from './export-living-wall-ao.js';
import { surfaceAO } from './export-surface-ao.js';
import { stairLampProfiles } from './export-stair-light.js';
import { stairRise, stairRiser, N_TREADS } from '../../src/stairs.js';
import { detailTexture } from '../../src/stairdaylight.js';
import { hedgeTexture, hedgeProfile } from './hedge-texture.js';
import { husLLayout } from '../../src/exterior.js';
import { pocketable, restPose } from '../../src/holdable.js';
import { inventoryIcon, INVENTORY_KEYS } from '../../src/inventoryhud.js';
import { MATERIAL_VERSION, RUG_MATERIAL_IDS, materialChoices, validMaterialChoice } from '../../src/materialcatalog.js';
import { MATERIAL_LIBRARY } from '../../src/config.js';
import { shadowRects } from '../../src/contactshadow.js';
import { exportFlashlight, FLASHLIGHT_ID, flashlightRow } from './export-flashlight.js';
import { exportVacuum, messRows, VACUUM_ID } from './export-mess.js';
import { exportNerf, NERF_IDS } from './export-nerf.js';
import { exportHomeThings } from './export-home-things.js';
import { exportMailbox, binocularsRow, MAILBOX_ID, BINOCULARS_ID } from './export-mailbox.js';
import { exportBow, BOW_BOX_ID, BOW_ID, BOW_ARROW_ID } from './export-bow.js';
import { exportSecretaryThings, secretaryTargets } from './export-secretary.js';
import { basketWalk } from './export-basket-walk.js';
import { exportStoredLife } from './export-stored-life.js';
import { handMeshes, handPose } from './export-hand.js';
import { exportSillPots, exportWateringCan, WATERING_CAN_ID, wateringRandom, wateringRows, wateringSoil } from './export-watering.js';
import { fallDamage } from '../../src/falldamage.js';
import { showcaseRows } from './export-showcase.js';
import { CAMPUS_OBJECTS, addFootballNets, campusData, campusCollision } from './export-campus.js';
import { parkedVehicles, recordParkedPart, parkedCollision, parkedMaterial } from './export-parked-vehicles.js';
import { riverBedGeometry, riverGeometry, riverMaterialData } from './export-river.js';
import { facadeLightingData } from './export-facade-lighting.js';
import { windowDaylight } from './export-window-light.js';
import { blindLight } from './export-blind-light.js';
import { patioGlassData } from './export-patio-glass.js';
import { isInnerShade, kitchenReflection, silviaBackFaces, silviaReflection, silviaSource } from './export-silvia.js';
import { changelogNoteMeasurements } from './export-changelog-note.js';
import { reliefOf } from './export-relief.js';
import { webToUnrealRounded, webYawToUnrealYaw, webPitchToUnrealPitch, webRotationYToUnrealYaw, roundCm } from './coordinates.mjs';

export const FORMAT_VERSION = 1;
const LIFT_SEAM = 0.005; // m between the lift doors' leaves (#3096)
const SHOWER_ZONE = 'l1007-showers';
const TAP_LEVER_ZONE = 'l1007-tap-levers';
const TAP_WATER_ZONE = 'l1007-tap-water';
const VISIT_TAP_ZONE = 'hus-l-visit-taps';

/** Export zones (plan metres; `y` absolute). An exported object (an atom: a mesh, a door, a piece of furniture …) belongs
 *  to the first zone whose box holds the centre of its world bounding box and whose `from` accepts the builder it comes
 *  from (`sourceGroup`; no `from` = any part of buildWorld, never the extra builders). A `split` zone also takes the
 *  triangles of the web's merged meshes (one mesh spans all of Hus L, all of Hus A/B/C or the whole terrain): such a mesh
 *  is cut by triangle, each triangle to the first split zone that holds its world centroid (#2279), so every triangle is
 *  in at most one zone. `skip` (#2280) keeps objects out of a zone that other issues own (see SITE_SKIP). Only `exported`
 *  zones are written; the others are the planned list (docs/development/unreal.md). */
export function zoneTable(W, D, patio, husL = husLLayout(W)) {
  return [
    { id: 'l1007', what: 'L1007 interior, Entréplan + Övre plan (pilot, #2246)', status: 'exported',
      box: { x0: 0, x1: W, z0: 0, z1: D, y0: -0.6, y1: C.UNIT_TOP + 0.05 }, collision: true },
    { id: 'l1007-uteplats', what: 'L1007 patio: paving, fences, hedge, patio furniture (pilot, #2246)', status: 'exported',
      box: { x0: 0, x1: W, z0: D, z1: patio.z1 + 0.3, y0: -1, y1: 4 } },
    { id: 'fixture', what: 'axis/position test fixture: corner and START markers, north and east arrows (phase B position test)', status: 'exported' },
    // #2279: the buildings round L1007. Boxes are generous guards round each builder's content; `from` does the sorting.
    // The export report lists anything of these builders that no zone took (it must stay empty).
    { id: 'l1007-entre', what: 'street and entrance in front of L1007 incl. START, pavement, terrain and the kitchen window café set (#2279, #3412)',
      status: 'exported', split: true, from: ['surroundings', 'surroundings-site', 'basket-court'],
      box: { x0: 0, x1: W, z0: C.OUTDOOR.z0, z1: 0, y0: -4, y1: 8 } },
    { id: 'hus-l', what: 'Hus L: façades, loftgång, roofs and terraces, the neighbours\' patios, the portik, the stairwell/lift core, visitable flats L1004/L1201 (#2279)',
      status: 'exported', split: true, from: ['exterior', 'visit', 'core-l', 'portik'],
      box: { x0: husL.xw - 4, x1: husL.xe + 2, z0: -4, z1: D + 6, y0: C.GARAGE.floor - 1.5, y1: 16 } },
    { id: 'kvarteret', what: 'Hus A/B/C (façades, loggias, roofs), their stairwells, lifts and entrance shells, the garage and förråd under the courtyard (#2279)',
      status: 'exported', split: true, from: ['surroundings', 'garage', 'core-abc'],
      box: { x0: -73, x1: 15, z0: 0, z1: 60, y0: C.GARAGE.floor - 2, y1: 22 } },
    // #2280: the ground round Kv. Lunden. `gard` is the courtyard on the garage box (C.SITE.terrain.box, with the green
    // between the Å-husen); `omgivning` is the rest of the drawn terrain (SITE.backgroundGround) with the streets,
    // pavements, parked cars, the Höje å valley, its paths, bridges and the water surface. Both cut the merged terrain,
    // asphalt and paving like #2279's zones; SITE_SKIP leaves out vegetation, the backdrop houses, the campus and later parts.
    { id: 'gard', what: 'the courtyard on the garage box: its terrain, walks, pergolas, sandboxes, playground, boule court, benches and beds (#2280)',
      status: 'exported', split: true, from: ['world', 'surroundings-site'], skip: SITE_SKIP,
      box: { x0: -71, x1: 14, z0: 12.1, z1: 53, y0: -4, y1: 8 } },
    { id: 'omgivning', what: 'terrain, streets, pavements, parked cars, street furniture, the Höje å valley with its paths, bridges and water surface (#2280)',
      status: 'exported', split: true, from: ['world', 'surroundings', 'surroundings-site', 'basket-court'], skip: SITE_SKIP,
      box: { x0: C.SITE.backgroundGround.x0, x1: C.SITE.backgroundGround.x1, z0: C.SITE.backgroundGround.z0, z1: C.SITE.backgroundGround.z1, y0: -30, y1: 40 } },
    // #2281: the vegetation #2280's zones leave out (SITE_SKIP): the site's trees (trunks and crown lobes, one node per
    // instance), the understory and pavement shrubs, the courtyard plantings and pergola vines, the river bank's growth,
    // the entrance boxwood and the hedges. `only` keeps every other object out; not split (instances and plantings are
    // whole objects). Listed last so every earlier zone's GLB and ids stay byte-identical. Hus L's patio hedges and the
    // entrance plants stay in `hus-l`, L1007's own patio hedge in `l1007-uteplats` (their zones took them first).
    { id: 'vegetation', what: 'trees, shrubs, courtyard plantings and vines, river bank growth, entrance boxwood and hedges of the site (#2281)',
      status: 'exported', from: ['world', 'surroundings', 'surroundings-site'], only: VEGETATION,
      box: { x0: C.SITE.backgroundGround.x0, x1: C.SITE.backgroundGround.x1, z0: C.SITE.backgroundGround.z0, z1: C.SITE.backgroundGround.z1, y0: -30, y1: 60 } },
    // #2323: the backdrop houses round the quarter, which SITE_SKIP leaves out of #2280's ground zones: the west, north,
    // east (the campus with its façades and windows, src/campusfacades.js) and south backdrops, the edge's houses and
    // land beyond the terrain (src/edgebackdrop.js), HepCat, the clock tower and Nordic Wellness. Built by the web's own
    // builders (src/sitebackdrop.js, src/southbackdrop.js, src/edgebackdrop.js, src/surroundings.js); `only` keeps their
    // trees, the web's far LOD stand-ins and separately exported football site out. The east access batches
    // include the yards and parking surfaces. Not split:
    // each backdrop mesh is one node. Listed last so every earlier zone's GLB and ids stay byte-identical. The box is a
    // guard round the edge backdrop's land (the furthest content), not a cut.
    { id: 'fond', what: 'the backdrop houses and land round the quarter: west, north, east (campus), south and edge backdrops, HepCat, the clock tower, Nordic Wellness (#2323)',
      status: 'exported', from: ['world', 'surroundings', 'surroundings-site'], only: BACKDROP,
      box: { x0: -3000, x1: 3000, z0: -3000, z1: 3000, y0: -100, y1: 300 } },
    // #2603: schoolyard paving and parking already ship in fond, and parked cars in omgivning.
    { id: 'campus', what: 'the static football site, its obstacles and the schoolyard approach (#2603)',
      status: 'exported', from: ['world'], only: CAMPUS_OBJECTS, box: {
        x0: C.SITE.backgroundGround.x0, x1: C.SITE.backgroundGround.x1,
        z0: C.SITE.backgroundGround.z0, z1: C.SITE.backgroundGround.z1, y0: -30, y1: 40 } },
  ];
}

/** Builders whose objects only split zones with a matching `from` may take (main.js adds them; the l1007 zones never). */
const EXTRA_GROUPS = new Set(['garage', 'core-l', 'core-abc', 'basket-court']);
// The three ABORG pieces are the only apartment furniture in front of the kitchen window.
// Do not admit the whole world group to the entrance or split the merged site meshes differently.
const entranceCafe = (z, atom) => z.id === 'l1007-entre' && ['aborgtable', 'aborgchair'].includes(atom?.movable?.item.type);
const accepts = (z, group, atom) => entranceCafe(z, atom) || (z.from ? z.from.includes(group) : !EXTRA_GROUPS.has(group)) && !(z.skip && atom && z.skip.test(atom))
  && !(z.only && !(atom && z.only.test(atom))); // #2281: a zone with `only` takes nothing else
/** `source` of the buildings' static geometry (#2279): the builder module, as no single data row describes a merged mesh. */
const GROUP_SOURCE = { exterior: 'src/exterior.js', visit: 'src/world.js (visitFlatParts)', 'core-l': 'src/core.js', 'core-abc': 'src/corehouse.js',
  garage: 'src/garage.js', 'basket-court': 'src/basket.js Hoop.courtMesh', surroundings: 'src/surroundings.js', 'surroundings-site': 'src/surroundings.js' };
/** The surroundings' ground and backdrop (terrain, streets, paving, trees, the campus and fields beyond): not Kv. Lunden's
 *  buildings, so never Hus A/B/C's zone (#2280's planned zones take them). */
const SITE_NAME = /^(site-terrain|site-asphalt|site-paving|ground-ao|street-|tree-|east-|west-|north-|edge-|south-)/;
/** #2280: what the ground zones leave to others, by the name of the object or one of its parents: vegetation (#2281:
 *  trees, shrubs, the pergola vines, hedges, shore growth; also any leaf-material mesh), the backdrop houses and the land
 *  beyond the terrain (west/north/east/south/edge, HepCat, the clock tower, Nordic Wellness), the east campus car parks,
 *  school yards and the football site (later), the boule balls (a game, later), the web's distance stand-ins (`… far`),
 *  the autumn's fallen leaves (src/street.js, instanced circles) and L1007's own furniture outdoors (G11, #2289). */
const SITE_SKIP_NAME = /^(tree-|south-|east-|west-|north-|edge-|hepcat-|tower-clock|nordic-wellness|football|school-|east-lot-cars|courtyard-shrubs|park-shore-growth|front-boxwood|boule-balls)|hedge| far$/;
const SITE_SKIP = { test({ object: o, kind }) {
  if (kind === 'furniture') return true;
  if (o.isInstancedMesh && o.geometry?.type === 'CircleGeometry') return true; // fallen leaves
  for (let q = o; q; q = q.parent) if (SITE_SKIP_NAME.test(q.name ?? '')) return true;
  const ms = o.material ? (Array.isArray(o.material) ? o.material : [o.material]) : [];
  return ms.some((m) => m === leafMaterial() || m === windLeafMaterial().material);
}, toString: () => `${SITE_SKIP_NAME}, a leaf material (src/foliage.js), fallen leaves or furniture` };
/** #2281: the vegetation part of what SITE_SKIP leaves out, by the name of the object or one of its parents (the site's
 *  `tree-crowns|trunks|birches <cell>` batches, the courtyard plantings, the river bank's growth, the entrance boxwood,
 *  hedges) or a leaf material (src/foliage.js: pergola vines, perennials); never the web's `… far` LOD stand-ins, the
 *  backdrop's woodland beyond the terrain, fallen leaves or furniture. */
const VEGETATION_NAME = /^(tree-crowns|tree-trunks|tree-birches|courtyard-shrubs|park-shore-growth|front-boxwood)|hedge/;
const LEAF_VARIANTS = new Map([['foliage-leaves-wind', 'perennial'], ['foliage-leaves-lod', 'crown'], ['foliage-leaves', 'still']]);
const BACKDROP_NAME = /^(south-|east-|west-|north-|edge-|hepcat-|school-|football)| far$/;
// #3199, #3585: the southern woodland's trees stand among the site's (src/southbackdrop.js); the zone's box keeps those on the drawn terrain.
const VEGETATION = { test({ object: o, kind }) {
  if (kind === 'furniture') return false;
  if (o.isInstancedMesh && o.geometry?.type === 'CircleGeometry') return false; // fallen leaves
  let named = false;
  for (let q = o; q; q = q.parent) { const n = q.name ?? ''; if (BACKDROP_NAME.test(n)) return false; if (VEGETATION_NAME.test(n)) named = true; }
  if (named) return true;
  const ms = o.material ? (Array.isArray(o.material) ? o.material : [o.material]) : [];
  return ms.some((m) => m === leafMaterial() || m === windLeafMaterial().material);
}, toString: () => `${VEGETATION_NAME} or a leaf material (src/foliage.js), not ${BACKDROP_NAME}, fallen leaves or furniture` };
/** #2323: the backdrop houses and land (by the name of the object or one of its parents), never their trees (instanced
 *  trunks and crowns, a leaf material), the web's far LOD stand-ins (`… far`, `…-far`, src/sitebackdrop.js BatchLod),
 *  separately named school/football/car objects, fallen leaves or furniture. */
const BACKDROP_HOUSES_NAME = /^(west-|north-|east-|south-|edge-|hepcat-|tower-clock|nordic-wellness)/;
const BACKDROP_LEAVE_NAME = /^(east-lot-cars|school-|football|tree-)|-(trunks|crowns)$|[ -]far$/;
const BACKDROP = { test({ object: o, kind }) {
  if (kind === 'furniture') return false;
  if (o.isInstancedMesh && o.geometry?.type === 'CircleGeometry') return false; // fallen leaves
  let named = false;
  for (let q = o; q; q = q.parent) { const n = q.name ?? ''; if (BACKDROP_LEAVE_NAME.test(n)) return false; if (BACKDROP_HOUSES_NAME.test(n)) named = true; }
  if (!named) return false;
  const ms = o.material ? (Array.isArray(o.material) ? o.material : [o.material]) : [];
  return !ms.some((m) => m === leafMaterial() || m === windLeafMaterial().material);
}, toString: () => `${BACKDROP_HOUSES_NAME}, not ${BACKDROP_LEAVE_NAME}, a leaf material (src/foliage.js), fallen leaves or furniture` };
/** #2280: the walkable ground among the exported nodes (by the web mesh's name; also unnamed level plates, see the
 *  ground block in exportWorld): build_site.py gives these complex collision in its derived level; the water surface,
 *  kerbs, street furniture and cars stay without. */
const GROUND_NAME = /^(site-terrain|site-asphalt|site-paving|street-asphalt-patches|street-cobbled-corner|park-paths|bridges-asphalt|park-timber-bridge|bus-stop-platform)/;

/** Cuts a mesh by zone (#2279). Triangles that cross one of the vertical `cuts` planes ({axis: 'x'|'z', at}, world
 *  metres: the split zones' box sides) are clipped there into convex pieces, attributes interpolated, so a long street
 *  strip or a terrain triangle is divided at a zone's edge instead of going whole to where its centroid lies. Each
 *  (piece of a) triangle then goes to `zoneFor(world centroid)` (or none). Returns one geometry per zone in the mesh's
 *  local space with position / normal / uv / colour and the material groups, and the triangle counts. */
function splitMesh(mesh, zoneFor, cuts) {
  const g = mesh.geometry, pos = g.getAttribute('position'), idx = g.index;
  const n = Math.floor((idx ? idx.count : pos.count) / 3);
  const vi = (t, k) => (idx ? idx.getX(t * 3 + k) : t * 3 + k);
  const multi = Array.isArray(mesh.material) && g.groups.length;
  const groups = multi ? g.groups : [{ start: 0, count: n * 3, materialIndex: 0 }];
  const names = ['position', 'normal', 'uv', 'color', 'riverFlow', 'riverShore', 'bedMud', 'roadFrame'].filter((k) => g.getAttribute(k));
  const attrs = names.map((k) => g.getAttribute(k)), sizes = attrs.map((at) => at.itemSize);
  const m = mesh.matrixWorld, w = new THREE.Vector3();
  // a vertex: { v: original index or -1, a: [attribute arrays] (cut vertices), p: world position }
  const vert = (v) => ({ v, a: null, p: w.fromBufferAttribute(pos, v).applyMatrix4(m).clone() });
  const comp = (x, i) => (x.a ? x.a[i] : Array.from({ length: sizes[i] }, (_, q) => attrs[i].getComponent(x.v, q)));
  const lerp = (x, y, t) => ({ v: -1, p: x.p.clone().lerp(y.p, t), a: attrs.map((_, i) => { const A = comp(x, i), B = comp(y, i); return A.map((u, q) => u + (B[q] - u) * t); }) });
  const clip = (poly, axis, at) => { // → [below, above] (convex polygons; empty when on one side)
    const lo = [], hi = [];
    for (let i = 0; i < poly.length; i++) {
      const A = poly[i], B = poly[(i + 1) % poly.length], da = A.p[axis] - at, db = B.p[axis] - at;
      if (da <= 0) lo.push(A); if (da >= 0) hi.push(A);
      if ((da < 0 && db > 0) || (da > 0 && db < 0)) { const X = lerp(A, B, da / (da - db)); lo.push(X); hi.push(X); }
    }
    return [lo.length >= 3 ? lo : null, hi.length >= 3 ? hi : null];
  };
  const per = new Map();
  let total = 0, taken = 0, cutTris = 0;
  const c = new THREE.Vector3();
  for (const gr of groups) {
    for (let t = Math.floor(gr.start / 3), end = Math.min(n, Math.floor((gr.start + gr.count) / 3)); t < end; t++) {
      total++;
      let polys = [[vert(vi(t, 0)), vert(vi(t, 1)), vert(vi(t, 2))]];
      for (const { axis, at } of cuts) {
        const next = [];
        for (const P of polys) {
          const vs = P.map((x) => x.p[axis]);
          if (Math.min(...vs) < at - 1e-6 && Math.max(...vs) > at + 1e-6) next.push(...clip(P, axis, at).filter(Boolean)); else next.push(P);
        }
        polys = next;
      }
      if (polys.length > 1) cutTris++;
      let any = false;
      for (const P of polys) {
        c.set(0, 0, 0); for (const x of P) c.add(x.p); c.multiplyScalar(1 / P.length);
        const z = zoneFor(c);
        if (!z) continue;
        any = true;
        if (!per.has(z)) per.set(z, { remap: new Map(), verts: [], index: [], mats: [] });
        const e = per.get(z), id = (x) => {
          if (x.v < 0) { e.verts.push(x); return e.verts.length - 1; }
          if (!e.remap.has(x.v)) { e.remap.set(x.v, e.verts.length); e.verts.push(x); }
          return e.remap.get(x.v);
        };
        const ids = P.map(id);
        for (let k = 1; k + 1 < ids.length; k++) { e.index.push(ids[0], ids[k], ids[k + 1]); e.mats.push(gr.materialIndex); }
      }
      if (any) taken++;
    }
  }
  const pieces = [];
  for (const [zone, e] of per) {
    const out = new THREE.BufferGeometry();
    names.forEach((k, i) => {
      const size = sizes[i], arr = new Float32Array(e.verts.length * size);
      e.verts.forEach((x, j) => { const A = comp(x, i); for (let q = 0; q < size; q++) arr[j * size + q] = A[q]; });
      const at = new THREE.BufferAttribute(arr, size);
      if (k === 'normal') for (let j = 0; j < at.count; j++) { w.fromBufferAttribute(at, j); if (w.lengthSq() > 0) { w.normalize(); at.setXYZ(j, w.x, w.y, w.z); } }
      out.setAttribute(k, at);
    });
    out.setIndex(new THREE.BufferAttribute(Uint32Array.from(e.index), 1));
    if (multi) { // the material groups, in the original triangle order
      let start = 0;
      for (let i = 1; i <= e.mats.length; i++) if (i === e.mats.length || e.mats[i] !== e.mats[start]) { out.addGroup(start * 3, (i - start) * 3, e.mats[start]); start = i; }
    }
    pieces.push({ zone, geometry: out, triangles: e.index.length / 3 });
  }
  return { pieces, total, taken, dropped: total - taken, cut: cutTris };
}

/** Measurement rays through the buildings (#2279; test rays chosen for the check, not game data): the exporter casts
 *  each one against the exported nodes of its zone, writes the first hit (point and node) into measurements.json
 *  `buildings`, and tools/unreal-engine/tests/test_exterior.py traces the same ray in Unreal against that zone's
 *  actors. `expect: 'clear'` = an intentional passage that must stay open; `expect: 'glass'` = intentional glazing. */
export function buildingProbes(W, husL = husLLayout(W)) {
  const out = [], blk = (n) => C.SITE.blocks.find((b) => b.name === n);
  const add = (house, zone, id, what, from, to, expect = 'hit') => out.push({ house, zone, id, what, from, to, expect });
  // Hus L (exterior.js, core.js; the row from husL.xw to husL.xe, street façade z 0, courtyard façade z = L1007's depth)
  const x = -27, P = C.PORTIK, K = C.CORE, ys = C.LEVELS[1].floor + 0.4; // (ys: storey 2's spandrel, below the sills)
  add('L', 'hus-l', 'husl_street_facade', 'street (north) façade, storey 2', [x, ys, -12], [x, ys, 6]);
  add('L', 'hus-l', 'husl_court_facade', 'courtyard (south) façade, storey 2', [x, ys, 24], [x, ys, 6]);
  add('L', 'hus-l', 'husl_west_gable', 'west gable', [husL.xw - 15, ys, 6], [husL.xw + 5, ys, 6]);
  add('L', 'hus-l', 'husl_east_gable', 'east gable', [husL.xe + 15, ys, 6], [husL.xe - 5, ys, 6]);
  add('L', 'hus-l', 'husl_roof', 'roof over the row', [x, 30, 6], [x, 0.5, 6]);
  add('L', 'hus-l', 'husl_core_wall', 'stairwell: west inner wall from the landing (core.js)', [(K.x0 + K.x1) / 2, 1.6, (K.south[0] + K.south[1]) / 2], [K.x0 - 1.5, 1.6, (K.south[0] + K.south[1]) / 2]);
  add('L', 'hus-l', 'husl_portik_passage', 'the portik: the open through-passage under Hus L', [(P.west + P.room.wallWest) / 2, 1.2, -3], [(P.west + P.room.wallWest) / 2, 1.2, 15], 'clear');
  // Hus A / B / C (surroundings.js, corehouse.js): SITE.blocks outlines, storeys from `base`
  for (const [h, core] of [['A', C.CORE_A], ['B', C.CORE_B], ['C', C.CORE_C]]) {
    const b = blk(`Hus ${h}`), y = b.base + C.SITE.storey + 0.4, top = b.base + b.storeys * C.SITE.storey;
    const xn = b.x0 + (h === 'B' ? 0.75 : 0.75) * (b.x1 - b.x0), zq = b.z0 + 0.7 * (b.z1 - b.z0), cx = (b.x0 + b.x1) / 2, cz = (b.z0 + b.z1) / 2;
    add(h, 'kvarteret', `hus${h.toLowerCase()}_north_facade`, 'north façade, storey 2 above the base', [xn, y, b.z0 - 8], [xn, y, b.z0 + 3]);
    add(h, 'kvarteret', `hus${h.toLowerCase()}_east_facade`, 'east façade', [b.x1 + 8, y, zq], [b.x1 - 3, y, zq]);
    add(h, 'kvarteret', `hus${h.toLowerCase()}_west_facade`, 'west façade', [b.x0 - 8, y, zq], [b.x0 + 3, y, zq]);
    add(h, 'kvarteret', `hus${h.toLowerCase()}_south_facade`, 'south façade', [xn, y, b.z1 + 10], [xn, y, b.z1 - 3]);
    add(h, 'kvarteret', `hus${h.toLowerCase()}_roof`, 'roof', [cx, top + 15, cz], [cx, top - 4, cz]);
    const bx = (core.band.x0 + core.band.x1) / 2, bz = (core.band.z0 + core.band.z1) / 2;
    add(h, 'kvarteret', `hus${h.toLowerCase()}_core`, 'stairwell: down through the band at storey 2 (corehouse.js)', [bx, core.stops[2] + 1.5, bz], [bx, core.stops[2] - 1.5, bz]);
    // the entrance's fixed glazing (the core's wall hole with `glass`), from the courtyard through the recess
    const gw = core.walls.find((w) => (w.holes ?? []).some((q) => q.glass)), gh = gw.holes.find((q) => q.glass);
    const ga = (gh.a[0] + gh.a[1]) / 2, gy = core.stops[gw.s[0]] + 1.2, gt = (gw.t[0] + gw.t[1]) / 2;
    const glass = gw.ax === 'z' ? [[ga, gy, b.z0 - 6], [ga, gy, gt + 1]] : [[b.x1 + 6, gy, ga], [gt - 1, gy, ga]];
    add(h, 'kvarteret', `hus${h.toLowerCase()}_entrance_glass`, 'the glazed entrance in its recess', ...glass, 'glass');
  }
  // the garage under the courtyard (garage.js): floor, deck soffit and the park-side wall from inside. #3298: the wall
  // ray runs at x −32, between the column and Trapphus B's door (x −33.88 … −33.45) and stall 23 (x −31.03 …): the
  // parked cars are exported since #2374 with floor-to-ceiling collision boxes, and at x −30 stall 23's car stood on
  // the line (tests/building-probes.test.mjs keeps every ray clear of the garage's parked cars and racks)
  const g = [-30, C.GARAGE.floor + 1.5, 22], gw = -32;
  add('garage', 'kvarteret', 'garage_floor', 'garage floor', g, [g[0], C.GARAGE.floor - 1, g[2]]);
  add('garage', 'kvarteret', 'garage_soffit', 'underside of the courtyard deck', g, [g[0], 1, g[2]]);
  add('garage', 'kvarteret', 'garage_wall', 'the box\'s park-side wall from inside', [gw, g[1], g[2]], [gw, g[1], 40]);
  add('garage', 'kvarteret', 'garage_west_wall', 'west wall towards Karpvägen from inside', [-60, g[1], 30], [-75, g[1], 30]);
  return out;
}

/** #2280: ground control points and the walking route (web metres; test points chosen for the check, not game data).
 *  The exporter measures each point on the exported walkable ground (GROUND_NAME nodes of the ground zones, first hit
 *  from above) and writes `ground` into measurements.json; tools/unreal-engine/tests/test_site.py traces the same
 *  points in Unreal and walks the route.
 *  - `elevation` points lie where the web's terrain is data/elevation.json itself (src/surroundings.js elevationWeight 1:
 *    away from the block, the river valley, the edges and the far buildings' pads), on grid vertices of the terrain mesh,
 *    so the drawn ground there is the elevation grid (src/elevation.js gridGround) less the web's 1 cm (terrainSurface).
 *  - `terrain` points lie where the web deliberately departs from the elevation data: the courtyard on the garage box
 *    (C.SITE.terrain.ref: the courtyard is model y 0) and the carved Höje å valley (C.SITE.river). Their reference is
 *    the web's drawn terrain; the elevation value is recorded beside it. */
export function groundProbes() {
  const elevation = [[-150, -250], [-218, -60], [98, -200], [250, -150], [200, -250], [-254, 0], [274, -40], [58, -260], [-182, -300], [-102, -90]]
    .map(([x, z]) => ({ id: `elevation_${tag('x', x)}_${tag('z', z)}`, what: 'open ground on the elevation grid', x, z, reference: 'elevation' }));
  const terrain = [
    ['courtyard_centre', 'courtyard between the pergolas (garage box)', -20, 22],
    ['courtyard_east', 'courtyard east part, before Hus A', 0, 20],
    ['courtyard_west', 'courtyard west part, by Hus C', -55, 40],
    ['river_shore_path', 'Höje å: the shore path east of the road bridge', 36, 110],
    ['river_bank', 'Höje å: the bank above the water', 38, 116],
    ['river_path_west', 'Höje å: the shore path west of the bridges', 6.57, 111.81],
    ['river_bed', 'Höje å: the river bed under the water surface', 1.16, 125.14],
  ].map(([id, what, x, z]) => ({ id, what, x, z, reference: 'terrain' }));
  // START → the street → up the ramp onto the courtyard (SITE.terrain.ramp, landing) → back down → Sankt Lars väg south
  // to the park level → the shore path down into the Höje å valley (SITE.riverPark path 44447963), east of the bridges.
  // #3120: on the courtyard the route passes south of the pergola (COURTYARD.pergolas[0], on the walk from the portik): its
  // table and benches are solid (courtyard.js solid(), exported as outdoor rest blockers) right across the straight line.
  const route = [['START', 2.875, -12], ['street east', 10, -6], ['east leg', 16, 4], ['ramp foot', 12.5, 9], ['ramp', 12.5, 11.6],
    ['ramp top', 12.5, 24], ['landing', 12.5, 26], ['courtyard edge', 8, 26], ['courtyard east', 0, 20],
    ['south of the pergola', -15, 18.6], ['courtyard', -20, 22], ['back south of the pergola', -15, 18.6],
    ['back to courtyard east', 0, 20], ['back to courtyard edge', 8, 26], ['back to landing', 12.5, 26], ['down the ramp', 12.5, 12], ['east leg again', 16, 6],
    ['Sankt Lars väg', 22, 30], ['park level', 20, 60], ['before the bridge', 20, 90], ['across the road', 35, 93],
    ['shore path top', 48, 95], ['shore path', 44, 101], ['shore path lower', 40, 104], ['river valley', 36, 110], ['by the water', 38, 116]]
    .map(([label, x, z]) => ({ label, x, z }));
  return { points: [...elevation, ...terrain], route };
}

// --- small helpers -------------------------------------------------------------------------------------------------
const cm = (v) => Math.round(v * 100);
const tag = (axis, v) => `${axis}${cm(v) < 0 ? 'm' : ''}${Math.abs(cm(v))}`;
const slug = (s) => String(s ?? '').normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase()
  .replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '').slice(0, 32);
const r4 = (v) => Math.round(v * 1e4) / 1e4 + 0;
const hex = (c) => (c ? '#' + c.getHexString() : null);
const levelOf = (y) => (y < C.LEVELS[1].floor - 0.05 ? 0 : 1);
const inBox = (b, p) => p.x >= b.x0 && p.x <= b.x1 && p.z >= b.z0 && p.z <= b.z1 && p.y >= b.y0 && p.y <= b.y1;

// --- furnishing textures (#2289) -------------------------------------------------------------------------------------
// Furniture, appliances and lamps (and the curtain/blind cloth, and every unlit sign or label, #2400) keep the web's
// base-colour texture in the GLB, so Interchange imports each picture, rug, cushion, fabric and sign with its image. Building and ground surfaces keep their
// plain keys: #2282 rebuilds those looks in Unreal from material-map.json. The texture's id joins the material key
// (`<key>_t<10 hex>`): one key per look and image. Images load after the synchronous collection, so the driver waits
// for them (`settleImages`) before the GLBs are written; the collected geometry is unaffected.
/** The object kinds whose textured materials travel with their image. */
export const FURNISH_KINDS = new Set(['furniture', 'interactive', 'light']);
const REPO_URL = new URL('../../', import.meta.url).href;
/** A repository path for an image URL (the light profile's `textures/light/x.jpg` is the same picture as `textures/x.jpg`). */
const repoPath = (url) => { const u = String(url ?? ''); const p = u.startsWith(REPO_URL) ? decodeURIComponent(u.slice(REPO_URL.length)) : u; return p.replace(/^textures\/light\//, 'textures/'); };
const imageLoads = new Set(), canvasSources = new WeakMap();
if (typeof HTMLImageElement !== 'undefined' && typeof CanvasRenderingContext2D !== 'undefined') {
  // every image the web loads (to wait for it) and which images were drawn into which canvas (a picture's provenance:
  // the matted "Till mamma" print is a canvas painted from textures/teckning-till-mamma.jpg); export page only
  const d = Object.getOwnPropertyDescriptor(HTMLImageElement.prototype, 'src');
  Object.defineProperty(HTMLImageElement.prototype, 'src', { configurable: true, enumerable: d.enumerable, get: d.get,
    set(v) { imageLoads.add(this); d.set.call(this, v); } });
  const draw = CanvasRenderingContext2D.prototype.drawImage;
  CanvasRenderingContext2D.prototype.drawImage = function (img, ...rest) {
    const from = img instanceof HTMLImageElement ? [repoPath(img.currentSrc || img.src)] : [...(canvasSources.get(img) ?? [])];
    if (from.length && this.canvas) { const s = canvasSources.get(this.canvas) ?? new Set(); from.forEach((x) => s.add(x)); canvasSources.set(this.canvas, s); }
    return draw.call(this, img, ...rest);
  };
}
/** Waits until every image the page started loading has loaded or failed (and their onload painters have run). */
export async function settleImages(limitMs = 60000) {
  const t0 = Date.now();
  for (;;) {
    const pending = [...imageLoads].filter((i) => !i.complete);
    if (!pending.length) {
      await new Promise((r) => setTimeout(r, 50)); // onload handlers (canvas painters) run after `complete`
      if (![...imageLoads].some((i) => !i.complete)) return;
      continue;
    }
    if (Date.now() - t0 > limitMs) throw new Error(`images still loading after ${limitMs} ms: ${pending.map((i) => repoPath(i.src)).join(', ')}`);
    await new Promise((r) => setTimeout(r, 50));
  }
}
/** cyrb53: a fast, stable 53-bit string hash, as 14 hex digits. */
function hash53(str) {
  let h1 = 0xdeadbeef, h2 = 0x41c6ce57;
  for (let i = 0; i < str.length; i++) { const c = str.charCodeAt(i); h1 = Math.imul(h1 ^ c, 2654435761); h2 = Math.imul(h2 ^ c, 1597334677); }
  h1 = Math.imul(h1 ^ (h1 >>> 16), 2246822507) ^ Math.imul(h2 ^ (h2 >>> 13), 3266489909);
  h2 = Math.imul(h2 ^ (h2 >>> 16), 2246822507) ^ Math.imul(h1 ^ (h1 >>> 13), 3266489909);
  return (4294967296 * (2097151 & h2) + (h1 >>> 0)).toString(16).padStart(14, '0');
}
/** One furnishing texture per image identity and sampling (repeat, offset, rotation, wrap, flipY): an image file by
 *  its path, a canvas by its pixels at collection time, a data texture by its bytes. Returns the table entry or null. */
function furnishingTexture(map, table, byMap) {
  if (!map?.image) return null;
  if (byMap.has(map)) return byMap.get(map);
  const img = map.image;
  let kind, ident, file = null;
  if (typeof HTMLImageElement !== 'undefined' && img instanceof HTMLImageElement) { kind = 'image'; file = repoPath(img.src); ident = file; }
  else if (typeof HTMLCanvasElement !== 'undefined' && img instanceof HTMLCanvasElement) { kind = 'canvas'; ident = `canvas ${img.width}x${img.height} ${hash53(img.toDataURL())}`; }
  else if (img.data && img.width && img.height) { kind = 'data'; ident = `data ${img.width}x${img.height} ${hash53(Array.from(img.data, (v) => String.fromCharCode(v & 255)).join(''))}`; }
  else { byMap.set(map, null); return null; }
  const sampling = [map.flipY, map.wrapS, map.wrapT, map.offset.x, map.offset.y, map.repeat.x, map.repeat.y, map.rotation].map((v) => (typeof v === 'number' ? r4(v) : v)).join(' ');
  const id = 't' + hash53(`${ident} | ${sampling}`).slice(-10);
  let e = table.get(id);
  if (!e) {
    const out = map.clone(); // same image and sampling; GLTFExporter flips it for glTF and writes KHR_texture_transform
    const base = file ? file.split('/').pop().replace(/\.[a-z0-9]+$/i, '') : kind;
    out.name = `T_${slug(base).replace(/-/g, '_')}_${id}`; out.userData = {};
    e = { id, kind, file, map, out, name: out.name, keys: new Set(), nodes: new Set(), meshes: new Map() };
    table.set(id, e);
  }
  byMap.set(map, e);
  return e;
}

/** Objects that only exist for the web renderer's look (overlays, fake shadows/AO, edge lines, glows): not geometry. */
function webOnly(o) {
  if (['wall-ao', 'contact-shadows', 'architecture-edges'].includes(o.name)) return 'overlay name';
  if (o.isLine || o.isLineSegments || o.isPoints || o.isSprite || o.isLight || o.isCamera) return 'not a mesh';
  if (o.isMesh) {
    const ms = Array.isArray(o.material) ? o.material : [o.material];
    if (ms.every((m) => !m || m.visible === false || m.colorWrite === false)) return 'invisible material';
    if (ms.every((m) => m.blending !== THREE.NormalBlending)) return 'additive/custom blending (glow, halo, multiply)';
    if (ms.every((m) => m.transparent && m.opacity < 0.02)) return 'fully transparent';
  }
  return null;
}

/** A stable, readable material key from what the material looks like (no web material has a name). The same look
 *  always gives the same key, so Unreal maps keys to hand-made materials (Content/Lunden/Materials/). */
function materialInfo(m) {
  const type = m.isMeshPhysicalMaterial ? 'phys' : m.isMeshStandardMaterial ? 'std' : m.isMeshLambertMaterial ? 'lam'
    : m.isMeshPhongMaterial ? 'pho' : m.isMeshBasicMaterial ? 'bas' : 'mat';
  // #2362: renderMaterial (src/rendersurface.js) divides its colour by the grain map's linear mean; the export drops the
  // faint grain, so the factor carries the mean back (else the white render clamps to 1, brighter than on the web)
  const mapMean = m.map?.name === 'render-albedo' ? renderAlbedoMean() : null;
  const color = mapMean ? m.color.clone().multiplyScalar(mapMean).getHexString() : m.color ? m.color.getHexString() : 'ffffff';
  // #3448: The Windows material uses a scalar for the tree's felt and ribbon.
  // Keep the mean of the linear green channel when dropping their RGBA8 roughness map.
  let rough = m.roughness ?? 1;
  if (m.userData?.exportMeanRoughness) {
    const { data, width, height } = m.roughnessMap.image;
    if (m.roughnessMap.colorSpace || !(data instanceof Uint8Array) || !data.length || data.length !== width * height * 4)
      throw Error('Expected linear RGBA8 roughness for ' + m.name);
    let sum = 0;
    for (let i = 1; i < data.length; i += 4) sum += data[i];
    rough *= sum / (255 * width * height);
  }
  const metal = m.metalness ?? 0;
  const transparent = !!m.transparent && (m.opacity ?? 1) < 1;
  const emissive = m.emissive && (m.emissive.r + m.emissive.g + m.emissive.b) > 0 && (m.emissiveIntensity ?? 1) > 0;
  const textured = !!(m.map || m.normalMap || m.roughnessMap || m.bumpMap || m.alphaMap);
  let key = `${type}_${color}_r${Math.round(rough * 100)}_m${Math.round(metal * 100)}`;
  if (transparent) key += `_a${Math.round(m.opacity * 100)}`;
  if (emissive) key += `_e${m.emissive.getHexString()}`;
  if (m.vertexColors) key += '_vc';
  if (textured) key += '_tex';
  if (m.side === THREE.DoubleSide) key += '_ds';
  if (m.userData?.posterCeiling) key += '_posterceiling'; // #2855: the top bunk's base looks like white wood but takes drawings
  return { key, info: { type, color: '#' + color, roughness: r4(rough), metalness: r4(metal), opacity: transparent ? r4(m.opacity) : 1,
    emissive: emissive ? hex(m.emissive) : null,
    // #2460: source intensity in both the descriptor and GLB; import converts to the locked native exposure
    ...(emissive ? { emissiveIntensity: r4(m.emissiveIntensity ?? 1) } : {}), ...(mapMean ? { mapMean: true } : {}), vertexColors: !!m.vertexColors, textured, doubleSided: m.side === THREE.DoubleSide,
    hint: m.userData?.roomProbe ?? (m.userData?.skin ? 'tile' : null),
    map: m.map?.name || null, // #2308: the colour map's name (e.g. src/grass.js's 'shared-grass-detail' on the lawns)
    // #2318: the web's own surface class (its weather layers tag it: src/wetsurface.js 'brick', 'roof', 'render' …,
    // src/wetground.js 'asphalt', 'paving' …, src/snowground.js's ground class), so test_materials.py finds the brick, roof,
    // asphalt and paving keys from the export
    surface: m.userData?.wetSurface ?? m.userData?.wetGround ?? m.userData?.snowGround
      // #2442: sheltered portik paving has no weather tag, but keeps the same source paving packed map.
      ?? (m.roughnessMap?.name === 'paving-height-roughness' ? 'paving' : null) } };
}

/** A plain float geometry with position / normal / uv / colour and the index (no custom or quantised attributes). */
function plainGeometry(g, keepColor, keepUv1 = false) {
  const out = new THREE.BufferGeometry();
  const floatCopy = (a, n) => {
    const arr = new Float32Array(a.count * n);
    for (let i = 0; i < a.count; i++) for (let k = 0; k < n; k++) arr[i * n + k] = a.getComponent(i, k);
    return new THREE.BufferAttribute(arr, n);
  };
  const p = g.getAttribute('position');
  if (!p || p.count === 0) return null;
  out.setAttribute('position', floatCopy(p, 3));
  if (g.getAttribute('normal')) out.setAttribute('normal', floatCopy(g.getAttribute('normal'), 3));
  const uv = g.getAttribute('uv'), dayK = g.getAttribute('dayK');
  if (dayK) {
    // #2452: these untextured bakes reserve UV0.u for the source's per-vertex window reach.
    if (uv || !keepColor || dayK.itemSize !== 1 || dayK.count !== p.count) throw Error('Invalid stair daylight geometry');
    const packed = new Float32Array(p.count * 2);
    for (let i = 0; i < p.count; i++) {
      const reach = dayK.getX(i);
      if (!(reach >= 0 && reach <= 1.5)) throw Error('Invalid stair daylight reach');
      packed[i * 2] = reach;
    }
    out.setAttribute('uv', new THREE.BufferAttribute(packed, 2));
  } else if (uv) {
    out.setAttribute('uv', floatCopy(uv, 2));
  }
  if (keepUv1) out.setAttribute('uv1', floatCopy(g.getAttribute('uv1'), 2)); // #2860
  // #2868, #2571: the road's lane frame (src/streetwear.js: metres across the centre line, half width) as TEXCOORD_1; the zebra
  // has no map, so it gets an empty TEXCOORD_0 before it
  const frame = g.getAttribute('roadFrame');
  if (frame) {
    if (keepUv1) throw Error('A road mesh has no room for a second pattern channel');
    if (!uv) out.setAttribute('uv', new THREE.BufferAttribute(new Float32Array(p.count * 2), 2));
    out.setAttribute('uv1', floatCopy(frame, 2));
  }
  if (keepColor && g.getAttribute('color')) out.setAttribute('color', floatCopy(g.getAttribute('color'), Math.min(3, g.getAttribute('color').itemSize)));
  if (g.index) out.setIndex(new THREE.BufferAttribute(Uint32Array.from(g.index.array.slice(0, g.index.count)), 1));
  if (!out.getAttribute('normal')) out.computeVertexNormals();
  for (const gr of g.groups) out.addGroup(gr.start, gr.count, gr.materialIndex);
  return out;
}

export const DEFAULT_ZONES = ['l1007', 'l1007-uteplats', 'fixture', 'l1007-entre', 'hus-l', 'kvarteret', 'gard', 'omgivning', 'vegetation', 'fond', 'campus', 'paddock', 'utegym'];

/** Convert GLB bytes without a whole-buffer array of one-character strings. */
function glbBase64(buffer) {
  const bytes = new Uint8Array(buffer), parts = [];
  const chunkSize = 24 * 1024; // a multiple of 3 keeps padding at the end of the file
  for (let start = 0; start < bytes.length; start += chunkSize) {
    parts.push(btoa(String.fromCharCode(...bytes.subarray(start, start + chunkSize))));
  }
  return parts.join('');
}

/** Builds the world and returns { glbs: {name: base64}, measurements, report }. `zones`: ids to export. */

/** Furniture ids come from the model's box centre. A piece whose model was replaced on the same spot keeps the id Unreal
 * already uses for it: web id (rearrange.js) → node id. */
const STABLE_FURNITURE_IDS = { 'f-xmastree-0-0.82-8.45-0-0': 'furn_xmastree_l0_x82_z846' }; // #3444

/** #3533: a spotlight bar's spots for stair_lamp.py, in metres on Unreal's axes (plan x, plan z, height). `inner`/`outer` = the cosines
 * between which a beam fades, the web's own. */
function spotBeams(spots) {
  const axes = (v) => [r4(v.x), r4(v.z), r4(v.y)];
  const { inner, outer } = spots[0].shade;
  return { inner, outer, spots: spots.map((s) => ({ origin: axes(s.pos), axis: axes(s.axis) })) };
}

export async function exportWorld({ zones: wanted = DEFAULT_ZONES, commit = null, furnitureOnly = false } = {}) {
  const plan = await fetch(new URL('../../data/plan.json', import.meta.url)).then((r) => r.json());
  const planCopy = JSON.parse(JSON.stringify(plan)); // buildWorld applies CABINET_FIXES to the plan it gets
  // ---- the synchronous part: build, then collect everything before any await ----
  const includeVisits = wanted.includes('hus-l');
  const world = buildWorld(plan, { batchVisitFronts: !includeVisits, stillToys: true });
  const W = planCopy.floors[0].size.x, D = planCopy.floors[0].size.z, patio = planCopy.floors[0].site.patio;
  const ZONES = zoneTable(W, D, patio);
  let lightsInfo = { lamps: [], group: null, error: null };
  try { // the ceiling lamps, pendants and switches (main.js builds them from the world's rooms)
    const { Lights } = await import('../../src/lights.js');
    const group = new THREE.Group();
    const L = new Lights(group, world, { quality: { register() {} }, lowMemory: true }); // (no quality tiers in the export)
    const stairLight = stairLampProfiles(world, L);
    const lamps = [];
    for (const R of L.rooms.values()) for (const l of R.lamps) {
      // #3533: the spotlight bar is one light just below the ceiling in Unreal (four point lights against it would burn it out).
      // Its `beams` say where each spot sits and points, and stair_lamp.py's light function gives the light their cones (#3095).
      if (l.beam) continue;
      if (l.bounce) { lamps.push({ poolLamp: l, room: R.name, level: R.level, pos: l.pos.clone().setY(l.pos.y + l.bounce - 0.3), stairVisibility: stairLight.profiles.get(l),
        beams: spotBeams(R.lamps.filter((b) => b.beam && b.pos.distanceTo(l.pos) < 1)),
        intensity: C.LIGHTING.pendant.intensity, distance: l.range, color: '#' + l.color.toString(16).padStart(6, '0') }); continue; }
      lamps.push({ poolLamp: l, room: R.name, level: R.level, pos: l.pos.clone(),
      stairVisibility: stairLight.profiles.get(l), intensity: l.intensity ?? null, distance: l.range ?? null, color: typeof l.color === 'number' ? '#' + l.color.toString(16).padStart(6, '0') : null });
    }
    // #2285: the room switches (their room decides which lamps they switch, src/lights.js Switch / Room)
    const switches = L.switches.map((s) => ({ object: s.object, room: s.room.name, level: s.room.level, control: s }));
    const floorRooms = new Map(L.floorLamps.filter(f => f.room.lamps[0]).map(f => [f.spec, L.lampRoom(f.room.lamps[0])]));
    const rugPool = wanted.includes('l1007') ? rugPoolProfile(L) : null;
    const displayPools = wanted.includes('l1007') ? displayPoolProfile(L) : null;
    lightsInfo = { lamps, group, switches, stairLight, floorRooms, rugPool, displayPools, halos: L.halos,
      silvia: silviaSource(L.copper, group), kitchenCopper: silviaSource(L.copper, group, 'kopparlamporna'),
      exportedPoolLamps: new Map(), exportedFloorRooms: new Map(), error: null };
  } catch (e) { lightsInfo.error = String(e?.message ?? e); }
  // #2279: the garage under the courtyard and the four stairwells/lifts (Hus L's and Hus A/B/C's), which main.js builds
  // next to the world. Loaded after the world and the lights so their modules cannot shift the seeded random sequence
  // the l1007 zones were built with. Keep the parked near models; detached rideable copies and far LODs start hidden.
  const extra = { objects: [], group: new Map(), error: null };
  try {
    const [{ Garage }, { Core }, { CoreHouse }] = await Promise.all([import('../../src/garage.js'), import('../../src/core.js'), import('../../src/corehouse.js')]);
    const garage = new Garage();
    const core = new Core();
    Object.assign(extra, { garage, core }); // #2300: the footstep sensor and the outdoor sprint need them (export-player.js)
    extra.lifts = [['l', core.lift]]; // #2285: the lifts' button panels (src/liftpanel.js targets)
    extra.coreDoors = core.doors.map((t, i) => ['l', t, `src/core.js Core.doors[${i}]`, false, core, `L${i}`]); // #2314: the stairwell doors that open
    for (const spec of [C.CORE_A, C.CORE_B, C.CORE_C]) {
      const house = new CoreHouse(spec), letter = spec.house.slice(-1).toLowerCase();
      core.attach(house); extra.lifts.push([letter, house.lift]);
      house.doors.forEach((t, i) => extra.coreDoors.push([letter, t, `src/corehouse.js CoreHouse(${spec.house}).doors[${i}]`, i > 0, house, `${letter.toUpperCase()}${i}`]));
    }
    extra.objects.push(garage.object, garage.door.object, garage.parkObject, core.object); // (not garage.blackout: a web-only mask)
    for (const o of [garage.object, garage.door.object, garage.parkObject]) extra.group.set(o, 'garage');
    extra.group.set(core.own, 'core-l');
    for (const p of core.parts) { extra.group.set(p.object, 'core-abc'); if (p.exterior) extra.group.set(p.exterior, 'core-abc'); }
    // #2435: an unlit label's colour with the power on, and the share of it a power cut leaves (`cut`), as the web changes
    // them at run time. Hus A/B/C dim their flats' number signs and door leaves to POWER.emergency (corehouse.js setPower;
    // Hus L's core.js and the floor numbers keep theirs). The garage's signs, floor markings and plans follow their area's
    // tubes (garage.js setLevel): the motion sensors light them while the player is there and a power cut leaves them at
    // the off level. The export writes those labels at the lit level (the area is built dark, setLevel(a, 0), #2404).
    extra.labelPower = new Map();
    for (const p of core.parts) for (const m of [p.mats.sign, p.mats.leaf]) if (m) extra.labelPower.set(m, C.POWER.emergency);
    // #2597: a lift's button plates dim to LIFT_PANEL.darkPlate and its car lamp to 0x2a2a28 (liftpanel.js mains, core.js Lift.mains)
    for (const [, lift] of extra.lifts) {
      if (!lift) continue;
      for (const pl of lift.panel.plates) extra.labelPower.set(pl.mat, C.LIFT_PANEL.darkPlate);
      // #3096: the two leaves touch; the web's seam is an edge line drawn over them (architectureEdges), which is not
      // exported. A real gap (LIFT_SEAM, *guess*) shows it in Unreal; each leaf keeps its centre, so ids and travel stay.
      for (const m of [...lift.carDoors, ...lift.landing.flat()]) {
        const { width } = m.geometry.parameters;
        m.geometry.scale((width - LIFT_SEAM) / width, 1, 1);
      }
      extra.labelPower.set(lift.lamp, r4(new THREE.Color(0x2a2a28).r / new THREE.Color(0xfffcf0).r)); // (linear, as three stores colours)
    }
    for (const a of Object.values(garage.areas)) {
      const k = a.level, probe = a.mats.signs;
      garage.setLevel(a, 1); const on = probe.color.r;
      garage.setLevel(a, 0); const off = probe.color.r;
      garage.setLevel(a, k);
      for (const m of [a.mats.signs, ...a.mats.floors, a.mats.plans]) if (m?.map) { m.color.setScalar(on); extra.labelPower.set(m, off / on); }
    }
    extra.garageBake = garageLightingMaterials(garage);

  } catch (e) { extra.error = String(e?.stack ?? e); }
  // #2310: the fruit bowl on the coffee table (src/fruit.js) and Tilly's basketball in its wall holder (src/basket.js),
  // which main.js builds next to the world: the same classes with main.js's arguments, so they stand where the game puts
  // them (nothing placed by hand). Built last, after every earlier builder, so the seeded random sequence of the other
  // zones stays the same. Not given main.js's bullet marks or hoop (the ball only keeps them for play; the hoop outside
  // is not exported). The bowl, each fruit, the basketball holder and the ball use separate nodes while retaining
  // their web home transforms.
  const loose = { root: new THREE.Group(), of: new Map(), carryables: [], holdables: [], error: null };
  try {
    const [{ FruitBowl }, { Basketball }] = await Promise.all([import('../../src/fruit.js'), import('../../src/basket.js')]);
    const camera = new THREE.PerspectiveCamera();
    const bowl = new FruitBowl(loose.root, camera);
    const ball = new Basketball(loose.root, camera, { marks: null, hoop: {}, world });
    const holder = ball.holderMovable();
    loose.ball = ball; // (#3217: its isWalkable is sampled for measurements.interaction.basketWalk)
    loose.carryables.push(bowl.carryable, ball);
    loose.holdables.push(ball);
    loose.of.set(bowl.group, { type: 'fruitbowl', name: 'fruktskålen', webId: null, source: 'src/config.js#FRUIT' });
    loose.of.set(holder.object, { type: holder.item.type, name: holder.name, webId: holder.id, source: 'src/config.js#BASKET.ball' });
    loose.of.set(ball.model, { type: 'basketball', name: ball.name, webId: null, source: 'src/config.js#BASKET.ball' });
    const site = planCopy.floors[0].site;
    if (site.fences?.length) {
      const strings = buildStringLights(site.fences, site.patio ? (site.patio.x0 + site.patio.x1) / 2 : W / 2);
      updateStringLights(strings, 1, 0, 1); // the export's clear daytime reference, power on
      loose.root.add(strings.object);
      loose.of.set(strings.object, { type: 'patiostringlights', name: 'ljusslingan', webId: null, source: 'src/config.js#PATIO.stringLights' });
      lightsInfo.patioStrings = strings.lamps;
      lightsInfo.patioBulb = strings.mat;
    }
    // #2429: the TV remote on the coffee table (src/remote.js, #101), a Holdable main.js builds next to the world: the
    // same class at its home pose. Only the object; pointing it at a TV belongs to the TV group (#2354). No TV finder.
    const { Remote } = await import('../../src/remote.js');
    const remote = new Remote(loose.root, camera, () => null);
    loose.carryables.push(remote);
    loose.holdables.push(remote);
    loose.of.set(remote.model, { type: 'remote', name: remote.name, webId: null, source: 'src/config.js#REMOTE' });
    // #2595: the book on the RANDERS tray table by the armchair (src/book.js, #140), the same way: main.js builds it next
    // to the world, so it was missing. A stub panel stands in for #book-panel; reading it is not exported. Built (and
    // written below) on its own seeded random, so its three.js UUIDs leave the scene's sequence (the tap splash) as it was.
    const { Book } = await import('../../src/book.js');
    const stub = { addEventListener() {} }, sceneRandom = Math.random;
    let book;
    Math.random = wateringRandom(2595);
    try { book = new Book(loose.root, camera, { querySelector: () => stub }, () => {}); } finally { Math.random = sceneRandom; }
    loose.ownRandom = new Map([[book.model, 2596]]);
    loose.carryables.push(book);
    loose.holdables.push(book);
    loose.of.set(book.model, { type: 'book', name: book.name, webId: null, source: 'src/config.js#BOOK' });
    for (const fruit of bowl.fruit) {
      loose.holdables.push(fruit);
      loose.of.set(fruit.model, { id: `furn_fruit_${fruit.slot}`, type: fruit.kind, name: fruit.name,
        webId: null, source: `src/config.js#FRUIT.pieces[${fruit.slot}]` });
    }
    // #2445: the snowman on the lawn beyond the patio hedge (src/patio.js Patio, which main.js builds next to the world):
    // the same class, so it stands where the game stands it. Its season window is set with the others below. It stands
    // just south of the patio zone's box (PATIO.snowman, z 18.4), but belongs to the patio module and is seen from the
    // patio, so `zone` places it in l1007-uteplats rather than the courtyard zone (which takes no furniture).
    const patio = new Patio();
    loose.root.add(patio.object);
    loose.of.set(patio.object, { type: 'snowman', name: 'snögubben', webId: null, source: 'src/config.js#PATIO.snowman', zone: 'l1007-uteplats' });
    loose.snowman = patio.object;
  } catch (e) { loose.error = String(e?.stack ?? e); }
  if (wanted.includes('l1007')) {
    const can = await exportWateringCan();
    loose.root.add(can.object);
    loose.holdables.push(can.holdable);
    loose.of.set(can.object, { id: WATERING_CAN_ID, type: 'watering-can', name: can.holdable.name,
      webId: null, source: 'src/wateringmodels.js#wateringCan' });
    const { flashlight, profile } = await exportFlashlight();
    loose.root.add(flashlight.model);
    loose.holdables.push(flashlight);
    loose.of.set(flashlight.model, { id: FLASHLIGHT_ID, type: 'flashlight', name: flashlight.name,
      webId: null, source: 'src/config.js#TOYS.flashlight' });
    loose.flashlight = { flashlight, profile };
    // #3040: the screwdriver beside it on the fuse box (src/scooters.js Screwdriver): with it in the hand E at a scooter's hatch tunes
    const { exportScrewdriver, SCREWDRIVER_ID } = await import('./export-scooters.js');
    const screwdriver = exportScrewdriver();
    loose.root.add(screwdriver.model);
    loose.holdables.push(screwdriver);
    loose.ownRandom ??= new Map();
    loose.ownRandom.set(screwdriver.model, 3040);
    loose.of.set(screwdriver.model, { id: SCREWDRIVER_ID, type: 'screwdriver', name: screwdriver.name, webId: null,
      source: 'src/scooters.js#Screwdriver; src/config.js#SCOOTER.screwdriver' });
    // #2900: the stick vacuum in its dock under the stair (src/vacuum.js; a carry thing, sucking up mess is BP_LundenMess's)
    const vacuum = await exportVacuum();
    loose.root.add(vacuum.model);
    loose.holdables.push(vacuum);
    loose.ownRandom ??= new Map();
    loose.ownRandom.set(vacuum.model, 2900);
    loose.of.set(vacuum.model, { id: VACUUM_ID, type: 'vacuum', name: vacuum.name, webId: null, source: 'src/vacuum.js#buildVacuumModel; src/config.js#CLEANING.vacuum' });
    // #2714: the Nerf pegboard and its three blasters in Sovrum 2 (src/toys.js; built on their own seeded random)
    const nerf = await exportNerf();
    loose.root.add(nerf.board);
    loose.of.set(nerf.board, { type: 'nerfboard', name: 'nerfväggen', webId: null, source: 'src/toys.js#nerfBoard; src/config.js#TOYS.nerf' });
    loose.ownRandom ??= new Map();
    loose.ownRandom.set(nerf.board, 2714);
    nerf.blasters.forEach((blaster, i) => loose.ownRandom.set(blaster.model, 2715 + i));
    nerf.blasters.forEach((blaster, i) => {
      loose.root.add(blaster.model);
      loose.holdables.push(blaster);
      loose.of.set(blaster.model, { id: NERF_IDS[i], type: 'nerf-blaster', name: blaster.name, webId: null,
        source: `src/toys.js#Blaster; src/config.js#TOYS.nerf (${blaster.i})` });
    });
    // #2615, #2814: what the kitchen's storage holds on the web (src/stores.js, LIFE_FOOD / LIFE_TOOLS stock): the bread
    // and bun bags in the pantry, three plates in their wall cabinet, three drinking glasses in the glass cabinet, the
    // knives and the cheese slicer in the utensil drawer, the food in the fridge, the freezer and its drawers. The same
    // Life, stores and restock as main.js, on a scene of its own; each model then moves to the loose root at its slot's
    // world pose and everything the stores hung on the world (anchors, pick boxes) is taken off again. `world.lifeStores`
    // keeps every slot for interaction.carry.stores.
    const { things: stored, stores: lifeStores, laundry, hall } = await exportStoredLife(world);
    loose.hall = hall; // #2899: the hall's jacket and shoes (export-stored-life.js exportHallCare)
    world.lifeStores = lifeStores;
    loose.stored = stored; // (#2642: the egg carton's id and slot for export-hob.js)
    loose.laundry = laundry; // #2891: the laundry basket (a fixed thing here) and the machines for export-laundry.js
    loose.root.attach(laundry.basket);
    loose.of.set(laundry.basket, { id: 'furn_life_laundry_basket', type: 'laundry-basket', name: 'tvättkorgen', webId: null, source: laundry.source });
    for (const s of stored) {
      loose.root.attach(s.holdable.model);
      loose.holdables.push(s.holdable);
      loose.of.set(s.holdable.model, { id: s.id, type: s.type, name: s.holdable.name, webId: null, source: s.source });
    }
    loose.ownRandom ??= new Map();
    for (const [i, s] of stored.entries()) loose.ownRandom.set(s.holdable.model, 2615 + i);
    // #2857, #2861, #2862, #2907: the wands, the air fryer, the dishcloth and the cold food main.js builds next to the world
    const late = [], last = []; // #3063: the wands' carry rows go last; #3348: Pingping's after every other carry row
    for (const t of await exportHomeThings(world)) {
      t.object.updateWorldMatrix(true, true);
      loose.root.attach(t.object); // (#2847: a beer's model hangs in its shelf, at the fridge's pose)
      if (t.holdable) (t.last ? last : t.late ? late : loose.holdables).push(t.holdable); // #2847: taken, put down and back like the remote
      loose.ownRandom.set(t.object, t.seed);
      loose.of.set(t.object, { id: t.id, type: t.type, name: t.name, webId: null, source: t.source });
    }
    // #2897: the yellow letterbox's hatch and the binoculars in it (src/mailbox.js; loose things of the l1007 zone, as the snowman)
    const mailbox = await exportMailbox(new THREE.PerspectiveCamera());
    loose.root.add(mailbox.root);
    loose.of.set(mailbox.group, { id: MAILBOX_ID, type: 'mailbox-hatch', name: mailbox.lid.name, webId: null, source: 'src/mailbox.js#buildMailbox; src/config.js#MAILBOX', zone: 'l1007' });
    loose.holdables.push(mailbox.binoculars);
    loose.holdables.push(...late);
    loose.of.set(mailbox.binoculars.model, { id: BINOCULARS_ID, type: 'binoculars', name: mailbox.binoculars.name, webId: null, source: 'src/binoculars.js#Binoculars; src/config.js#BINOCULARS', zone: 'l1007' });
    loose.mailbox = mailbox;
    // #3065: the bow's cushion box by Hus C's NW stair, its lid, the quiver, the bow (its carry row after the wands') and a spare arrow
    const bow = await exportBow(world, new THREE.PerspectiveCamera());
    if (bow) {
      loose.root.add(bow.root);
      loose.of.set(bow.box, { id: BOW_BOX_ID, type: 'bow-box', name: 'dynboxen', webId: null, source: bow.source, zone: 'l1007' });
      loose.of.set(bow.arrow, { id: BOW_ARROW_ID, type: 'bow-arrow', name: 'pilen', webId: null, source: 'src/bow.js#arrowGeometry; src/config.js#BOW', zone: 'l1007' });
      loose.of.set(bow.bow.model, { id: BOW_ID, type: 'bow', name: bow.bow.name, webId: null, source: bow.source, zone: 'l1007' });
      loose.holdables.push(bow.bow);
      loose.bow = bow;
    }
    // #3285: the trinkets in the secretary's drawers, each kept in a riding slot of its drawer (their carry rows after the bow's)
    const secretary = await exportSecretaryThings(world, new THREE.PerspectiveCamera());
    world.lifeStores.push(...secretary.stores);
    loose.secretary = secretary.drawer; // #2837 (interaction.secretary)
    for (const [i, t] of secretary.things.entries()) {
      loose.root.attach(t.object);
      loose.holdables.push(t.holdable);
      loose.ownRandom.set(t.object, 32850 + i);
      loose.of.set(t.object, { id: t.id, type: t.type, name: t.name, webId: null, source: t.source });
    }
    loose.holdables.push(...last); // #3348
  }
  // #2893: the window boards' pots, one node per pot instead of the web's merged meshes, so each can be watered
  if (wanted.includes('l1007') && world.sillPlants?.userData.pots) {
    loose.sillPots = await exportSillPots(world.sillPlants);
    world.sillPlants.visible = false;
    loose.ownRandom ??= new Map();
    for (const [i, s] of loose.sillPots.entries()) {
      loose.root.add(s.object);
      loose.ownRandom.set(s.object, 28930 + i);
      loose.of.set(s.object, { id: s.nodeId, type: 'sill-pot', name: 'blomkrukan', webId: null, source: 'src/sillplants.js#buildSillPlants' });
    }
  }
  // #2908: the kitchen towel on the oven's handle bar (src/handwash.js kitchenTowel, which main.js hangs on the oven's door):
  // a child of the door, so it is a part of the door's node and swings open with it. Built on its own seed.
  if (wanted.includes('l1007')) {
    const oven = world.lids.find((l) => l.kind === 'appliance' && l.name === 'ugnen' && l.rack);
    if (!oven?.handle) throw Error('Missing L1007 oven handle for the kitchen towel');
    const sceneRandom = Math.random;
    Math.random = wateringRandom(2908);
    try {
      const { HandWash } = await import('../../src/handwash.js');
      const t = new HandWash({ hand: null, held: () => null, bump: () => {} }).kitchenTowel(oven);
      t.object.traverse((m) => { if (m.isMesh) m.userData.kitchenTowel = true; });
      loose.kitchenTowel = { door: oven.door, object: t.object };
    } finally { Math.random = sceneRandom; }
  }
  // main.js adds Hoop outside buildWorld. Keep the static court paint at the same world transform,
  // including its clearance above the car park. The scoring volumes and the hoop stay in the game.
  const { Hoop } = await import('../../src/basket.js');
  const hoop = new Hoop();
  const courtLines = hoop.courtMesh;
  courtLines.name = 'basket-court-lines';
  const scene = new THREE.Group();
  scene.attach(courtLines);
  extra.group.set(courtLines, 'basket-court');
  scene.add(world.object);
  if (lightsInfo.group) scene.add(lightsInfo.group);
  for (const o of extra.objects) scene.add(o);
  scene.add(loose.root);
  const looseRoots = new Set([...world.looseItems, loose.kitchenTowel?.object]);
  const belongs = o => {
    for (; o; o = o.parent) if (looseRoots.has(o)) return true;
    return false;
  };
  // #2809, #3103: export the fixed contents hidden by the web's closed cabinet fronts.
  // Contents attached to a moving pivot belong to the drawer instead and stay with it.
  if (wanted.includes('l1007')) {
    const fixedContents = new Map();
    for (const kind of ['pantry', 'platesLife', 'glasses']) {
      const cabinet = world.lids.find((lid) => lid.stock === kind);
      if (!cabinet?.contents?.children.length) throw Error(`Missing fixed kitchen contents for ${kind}`);
      fixedContents.set(cabinet.contents, `kitchen-stock-${kind}`);
    }
    const cabinetFronts = [...world.lids, ...world.doors, ...world.furnitureTargets];
    const interior = ZONES.find(zone => zone.id === 'l1007').box;
    const bounds = new THREE.Box3(), centre = new THREE.Vector3();
    for (const [index, front] of cabinetFronts.entries()) {
      const { contents } = front;
      if (!contents?.children.length || !contents.parent || contents.parent === front.object || fixedContents.has(contents)) continue;
      contents.updateWorldMatrix(true, true);
      if (!inBox(interior, bounds.setFromObject(contents).getCenter(centre))) continue;
      fixedContents.set(contents, `cabinet-stock-${index + 1}`);
    }
    let stockSeed = 2809;
    for (const [contents, name] of fixedContents) {
      contents.visible = true;
      for (const [index, mesh] of contents.children.entries()) {
        mesh.name = `${name}-${index + 1}`;
        loose.ownRandom.set(mesh, stockSeed++);
      }
      // #3409: remember whether a loose cabinet owned these meshes before detaching them.
      for (let parent = contents.parent; parent; parent = parent.parent) {
        if (looseRoots.has(parent)) { looseRoots.add(contents); break; }
      }
      scene.attach(contents);
    }
  }
  // #3585: every tree of the site, in place of the web's batches (they hold only what a camera sees)
  siteTrees.group.parent?.add(await exportTrees());
  siteTrees.group.removeFromParent();
  const visitLights = includeVisits ? await exportVisitLights(world) : null;
  const visitStorage = new Map((includeVisits ? world.units : []).map(unit => [unit, storageTargets(unit.lids)]));
  scene.updateMatrixWorld(true);
  if (!extra.garage) throw Error(extra.error || "Garage missing from parked vehicle export");
  const parked = parkedVehicles(world, extra.garage);
  // which builder each object comes from (zoneTable `from`)
  const groupOf = new Map(extra.group);
  for (const c of world.object.children) {
    if (c.userData?.entryLeaves) groupOf.set(c, 'exterior');
    else if (c.userData?.siteNeighborOpenings) groupOf.set(c, 'surroundings');
    else if (/^lägenhet /.test(c.name ?? '')) groupOf.set(c, 'visit');
  }
  const portik = world.doors.find((d) => d.name === 'dörren till lilla rummet');
  if (portik) groupOf.set(portik.object, 'portik');
  const sourceGroup = (o) => {
    let ground = false;
    for (; o; o = o.parent) {
      if (SITE_NAME.test(o.name ?? '')) ground = true;
      const g = groupOf.get(o);
      if (g) return g === 'surroundings' && ground ? 'surroundings-site' : g;
    }
    return 'world';
  };

  // what each special object is
  const doorOf = new Map(); // object → { kind, owner }
  const coffee = wanted.includes('l1007') ? world.lids.find((lid) => lid.kind === 'coffee') : null;
  world.doors.forEach((d, i) => doorOf.set(d.object, { kind: 'door', owner: d, index: i }));
  for (const l of world.lids ?? []) if (l?.object && !doorOf.has(l.object)) doorOf.set(l.object, { kind: l.name === 'fönstret' ? 'window' : 'interactive', owner: l });
  for (const targets of visitStorage.values()) for (const owner of targets) doorOf.set(owner.object, { kind: 'interactive', owner });
  // #3387: the visited flats' toilets (their lids, with the flush in unit.lids) are one node each, as L1007's, not loose parts
  for (const unit of visitStorage.keys()) for (const l of unit.lids) if (l?.object && l.kind === 'lid' && l.flush && !doorOf.has(l.object)) doorOf.set(l.object, { kind: 'interactive', owner: l });
  const furnitureOf = new Map();
  for (const m of world.furniture.movable ?? []) if (!furnitureOf.has(m.object)) furnitureOf.set(m.object, m);
  for (const m of world.furniture.movable ?? []) if (m.item.stored) { m.object.visible = true; delete m.object.userData.seasonHidden; } // #3543: waits in Förrådet; the saved layout's `stored` row puts it away
  const furnitureRoots = new Set(world.furniture.object.children);
  const furnitureIndex = (item) => C.FURNITURE.indexOf(item);
  const lampOf = new Map();
  for (const l of world.lamps ?? []) if (l?.object) lampOf.set(l.object, l);
  const visitFixtures = new Set(visitLights ? [...visitLights.fixtures.values(), ...visitLights.switches.map(s => s.object)] : []);
  const lightGroupKids = new Set([...lightsInfo.group?.children ?? [], ...visitFixtures]);
  const planWalls = planCopy.floors.flatMap((f, li) => f.walls.map((w, i) => {
    const xs = w.outer.map((p) => p[0]), zs = w.outer.map((p) => p[1]);
    return { li, i, x0: Math.min(...xs), x1: Math.max(...xs), z0: Math.min(...zs), z1: Math.max(...zs) };
  }));

  // ---- walk the scene into atoms: the units that are exported as one node each ----
  const atoms = [], skipped = {};
  const skip = (why) => { skipped[why] = (skipped[why] ?? 0) + 1; };
  const box = new THREE.Box3(), centre = new THREE.Vector3(), hiddenProbe = new THREE.Matrix4();
  const visibleBox = (o) => { // world box of the visible, exported meshes under o
    const b = new THREE.Box3(); // (#2908: without the kitchen towel on the oven door, so the door keeps its id, zone and level)
    o.traverseVisible((m) => { if (m.isMesh && !webOnly(m) && !m.userData.kitchenTowel) { if (!m.geometry.boundingBox) m.geometry.computeBoundingBox();
      if (m.isInstancedMesh) { if (!m.boundingBox) m.computeBoundingBox(); b.union(m.boundingBox.clone().applyMatrix4(m.matrixWorld)); }
      else b.union(m.geometry.boundingBox.clone().applyMatrix4(m.matrixWorld)); } });
    return b;
  };
  const visit = (o, ctx) => {
    if (o.name === 'courtyard-pergola-bulbs' || o.name === 'courtyard-pergola-bulbs far')
      return skip('pergola bulbs are exported with their lighting and distance variants');
    if (o.name === 'entrance-plants-far') return skip('distance stand-in of the entrance plants (web LOD; the near plants are exported)');
    if (!o.visible) return skip('hidden');
    const why = webOnly(o);
    if (why) return o.isMesh || o.isLine || o.isPoints ? skip(why) : undefined;
    const d = doorOf.get(o);
    if (d) return atoms.push({ object: o, kind: d.kind, door: d });
    if (furnitureRoots.has(o)) return atoms.push({ object: o, kind: 'furniture', movable: furnitureOf.get(o) });
    if (loose.of.has(o)) { // #2310: a loose object is one node; one inside it (the ball in its holder) is its own node
      atoms.push({ object: o, kind: 'furniture', loose: loose.of.get(o) });
      for (const c of o.children) if (loose.of.has(c)) visit(c, ctx);
      return;
    }
    if (lampOf.has(o)) return atoms.push({ object: o, kind: 'light', lamp: lampOf.get(o) });
    if (lightGroupKids.has(o)) return atoms.push({ object: o, kind: 'light', fixture: true });
    if (o.isInstancedMesh) { // an instance scaled to zero is the web's way of hiding it (its matrix has no rotation: NaN in glTF)
      for (let i = 0; i < o.count; i++) {
        if (Math.abs((o.getMatrixAt(i, hiddenProbe), hiddenProbe).determinant()) < 1e-12) { skip('zero-scale instance (hidden)'); continue; }
        atoms.push({ object: o, kind: ctx.kind ?? null, instance: i });
      }
      return;
    }
    if (o.isMesh) return atoms.push({ object: o, kind: ctx.kind ?? null });
    for (const c of o.children) visit(c, ctx);
  };
  const campus = wanted.includes('campus') ? campusData(world.football) : null;
  visit(scene, {});

  // ---- zone, kind, id and source for each atom ----
  const im = new THREE.Matrix4();
  const worldMatrix = (a) => (a.instance === undefined ? a.object.matrixWorld.clone()
    : (a.object.getMatrixAt(a.instance, im), a.object.matrixWorld.clone().multiply(im)));
  const exportedZones = ZONES.filter((z) => z.status === 'exported' && z.box), splitZones = exportedZones.filter((z) => z.split);
  const byZone = new Map(exportedZones.filter((z) => wanted.includes(z.id)).map((z) => [z.id, []]));
  const holds = (outer, b) => b.min.x >= outer.x0 && b.max.x <= outer.x1 && b.min.y >= outer.y0 && b.max.y <= outer.y1 && b.min.z >= outer.z0 && b.max.z <= outer.z1;
  const meets = (z, b) => b.max.x >= z.x0 && b.min.x <= z.x1 && b.max.y >= z.y0 && b.min.y <= z.y1 && b.max.z >= z.z0 && b.min.z <= z.z1;
  const overlaps = (z, b) => b.max.x > z.x0 && b.min.x < z.x1 && b.max.y > z.y0 && b.min.y < z.y1 && b.max.z > z.z0 && b.min.z < z.z1;
  const split = { atoms: 0, pieces: 0, triangles: 0, dropped: 0, cut: 0, meshes: [] }, unassigned = {};
  const place = (a, zone, b) => {
    a.zone = zone.id; a.box = b.clone(); a.centre = b.getCenter(new THREE.Vector3()); a.level = levelOf(b.min.y + 0.05);
    byZone.get(zone.id)?.push(a); // (a zone not asked for: classified, not written)
  };
  for (const a of atoms) {
    if (a.instance !== undefined) {
      const g = a.object.geometry; if (!g.boundingBox) g.computeBoundingBox();
      box.copy(g.boundingBox).applyMatrix4(worldMatrix(a));
    } else box.copy(visibleBox(a.object));
    if (box.isEmpty()) { skip('empty'); continue; }
    box.getCenter(centre);
    if (parked.meshes.has(a.object)) {
      const part = parked.meshes.get(a.object);
      place(a, exportedZones.find(z => z.id === part.zone), box);
      continue;
    }
    const group = sourceGroup(a.object);
    const zone = a.loose?.zone ? exportedZones.find((z) => z.id === a.loose.zone) // #2445: a loose object's own zone
      : exportedZones.find((z) => accepts(z, group, a) && inBox(z.box, centre));
    const cuttable = a.instance === undefined && a.object.isMesh && !a.object.isInstancedMesh
      && !a.object.children.some((c) => c.visible && c.isMesh) && a.kind == null;
    // a merged mesh is cut when it reaches past its zone's box, or (#2280: the ground zones' boxes hold the others') into
    // an earlier split zone that also takes it; a mesh in no zone is cut when it touches one
    const crosses = (z) => accepts(z, group, a) && (z === zone ? !holds(z.box, box)
      : !zone ? meets(z.box, box) : exportedZones.indexOf(z) < exportedZones.indexOf(zone) && overlaps(z.box, box));
    if ((!zone || zone.split) && cuttable && splitZones.some(crosses)) {
      // a merged mesh across zone boxes: one piece per zone, triangle by triangle (#2279)
      const mine = splitZones.filter((z) => accepts(z, group, a));
      const zoneFor = (p) => mine.find((z) => inBox(z.box, p))?.id ?? null;
      const cuts = mine.flatMap((z) => [['x', z.box.x0], ['x', z.box.x1], ['z', z.box.z0], ['z', z.box.z1]])
        .filter(([axis, at]) => at > box.min[axis] && at < box.max[axis]).map(([axis, at]) => ({ axis, at }));
      const r = splitMesh(a.object, zoneFor, cuts);
      split.atoms++; split.triangles += r.total; split.dropped += r.dropped; split.cut += r.cut;
      split.meshes.push({ name: a.object.name || null, group, triangles: r.total, cut: r.cut, pieces: Object.fromEntries(r.pieces.map((p) => [p.zone, p.triangles])) });
      for (const pc of r.pieces) {
        const m = new THREE.Mesh(pc.geometry, a.object.material);
        copyArchitectureShadow(a.object, m);
        m.name = a.object.name; m.matrixAutoUpdate = false; m.matrix.copy(a.object.matrixWorld); m.matrixWorld.copy(a.object.matrixWorld);
        pc.geometry.computeBoundingBox();
        const piece = { object: m, kind: null, splitFrom: a.object, group };
        split.pieces++;
        place(piece, ZONES.find((z) => z.id === pc.zone), pc.geometry.boundingBox.clone().applyMatrix4(m.matrixWorld));
      }
      if (r.dropped) { const u = (unassigned[group] ??= { atoms: 0, triangles: 0 }); u.triangles += r.dropped; }
      continue;
    }
    if (!zone) {
      const u = (unassigned[group] ??= { atoms: 0, triangles: 0 }); u.atoms++;
      continue;
    }
    a.group = group;
    place(a, zone, box);
  }
  const ids = new Set();
  const unique = (id) => { let u = id, n = 2; while (ids.has(u)) u = `${id}_${n++}`; ids.add(u); return u; };
  const pos = (p) => `${tag('x', p.x)}_${tag('z', p.z)}`;
  const identifyStructure = (a) => {
    const c = a.centre, lv = `l${a.level}`;
    // walls are the plan's wall polygons, extruded floor → ceiling (src/world.js levelParts)
    const b = a.box, pw = planWalls.find((w) => w.li === a.level && Math.abs(w.x0 - b.min.x) < 0.003 && Math.abs(w.x1 - b.max.x) < 0.003
      && Math.abs(w.z0 - b.min.z) < 0.003 && Math.abs(w.z1 - b.max.z) < 0.003 && b.max.y - b.min.y > 2);
    a.kind = pw ? 'wall' : 'structure';
    a.name = a.object.name || null;
    a.source = a.zone === 'campus' ? 'src/footballmodel.js' : pw ? `data/plan.json#/floors/${pw.li}/walls/${pw.i}` : ZONES.find((z) => z.id === a.zone)?.split ? (GROUP_SOURCE[a.group] ?? null) : null;
    if (a.name === 'school-swing-seats') a.source = 'src/outdoorseats.js';
    a.id = unique(`${pw ? 'wall' : 'mesh'}_${slug(a.name) ? slug(a.name) + '_' : ''}${lv}_${pos(c)}_${tag('y', c.y)}`);
  };
  for (const list of byZone.values()) for (const a of list) {
    const c = a.centre, lv = `l${a.level}`;
    if (parked.meshes.has(a.object)) {
      const source = parked.meshes.get(a.object);
      if (source.rackBody) {
        a.kind = 'structure'; a.name = 'parked bicycle rack';
        a.source = source.zone === 'gard' ? 'src/courtyard.js' : 'src/garage.js parked vehicles';
        a.id = unique('parked_' + source.rackBody.replaceAll('-', '_') + '_rack');
        continue;
      }
      const first = source.instances.get(a.instance)[0].vehicle;
      a.kind = 'structure'; a.name = first.area + ' parked ' + (first.id.includes('-car-') ? 'car' : 'bicycle');
      a.source = ({street:'src/streetlife.js',yard:'src/streetlife.js',eastlot:'src/eastlot.js',garage:'src/garage.js parked vehicles',
        storage:'src/garage.js parked bicycles',courtyard:'src/courtyard.js'})[first.area];
      a.id = unique('parked_' + first.id.replaceAll('-', '_'));
      recordParkedPart(parked, a, worldMatrix(a)); continue;
    }
    if (a.kind === 'door') {
      const d = a.door.owner;
      const h = d.hinge ? { x: d.hinge[0], z: d.hinge[1] } : c;
      const pi = d.hinge ? planCopy.floors[a.level]?.doors.findIndex((p) => Math.hypot(p.hinge[0] - d.hinge[0], p.hinge[1] - d.hinge[1]) < 0.02) : -1;
      a.id = unique(`door_${lv}_${pos(h)}`);
      a.source = pi >= 0 ? `data/plan.json#/floors/${a.level}/doors/${pi}` : `world.doors[${a.door.index}]`;
      a.name = d.name ?? (d.kind === 'sliding' ? 'skjutdörren' : 'dörren');
    } else if (a.kind === 'window') {
      const p = new THREE.Vector3().setFromMatrixPosition(a.object.matrixWorld);
      const wi = planCopy.floors[a.level]?.windows.findIndex((w) => p.x >= w.x0 - 0.05 && p.x <= w.x1 + 0.05 && p.z >= w.z0 - 0.3 && p.z <= w.z1 + 0.3);
      a.id = unique(`window_${lv}_${pos(p)}`);
      a.source = wi >= 0 ? `data/plan.json#/floors/${a.level}/windows/${wi}` : null;
      a.name = 'fönstret';
    } else if (a.kind === 'interactive') {
      a.name = a.door.owner.name ?? null;
      a.id = unique(`int_${slug(a.name) || 'openable'}_${lv}_${pos(c)}`);
      a.source = null;
    } else if (a.kind === 'furniture' && a.loose) { // #2310: the fruit bowl, the basketball holder and the ball (#2429: the TV remote)
      Object.assign(a, { name: a.loose.name, webId: a.loose.webId, source: a.loose.source });
      a.id = unique(a.loose.id ?? `furn_${slug(a.loose.type)}_${lv}_${pos(c)}`);
    } else if (a.kind === 'furniture') {
      const m = a.movable, item = m?.item;
      const fi = item ? furnitureIndex(item) : -1;
      a.name = m?.name ?? null; a.webId = m?.id ?? null;
      a.id = unique(STABLE_FURNITURE_IDS[m?.id] ?? `furn_${slug(item?.type ?? a.name) || 'item'}_${lv}_${pos(c)}`);
      a.source = fi >= 0 ? `src/config.js#FURNITURE[${fi}]` : null;
    } else if (a.kind === 'light') {
      a.name = a.lamp?.name ?? a.object.name ?? null;
      a.id = unique(`light_${slug(a.name) || (a.fixture ? 'fixture' : 'lamp')}_${lv}_${pos(c)}`);
      a.source = visitFixtures.has(a.object) ? 'src/visitlights.js' : a.fixture ? 'src/lights.js (ceiling fixture)' : 'world.lamps';
    } else {
      identifyStructure(a);
    }
  }

  // Coverage refreshes geometry bounds, so assign historical node IDs before checking furniture support.
  const tree = world.furniture.movable.find((p) => p.item.type === 'xmastree');
  const seasons = new Map();
  // #2387: the patio's decorative cushions are out in src/patio.js cushionsOut's months (the parasol's) and in the
  // cushion box otherwise. Its rain-cloud condition needs live weather, which the date window cannot carry (#2331).
  const cushionWindow = patioCushionWindow();
  for (const piece of world.furniture.movable) {
    if (piece.item.type !== 'veronasofa') continue;
    piece.object.traverse((o) => { if (o.isMesh && o.userData.cushion) seasons.set(o, cushionWindow); });
  }
  // #2406: the slat table's two pints stand in src/patio.js beersOut's months and clock hours. The web's scene hides the
  // group until Patio.update shows it, so it is shown here, after the furniture IDs and boxes have been set (the table
  // keeps its id). Every node of it carries the window, since a part's `parent` names the table, not the group.
  const beerWindow = patioBeerWindow(), beerParts = new Map(), beerGlasses = [];
  for (const piece of world.furniture.movable) piece.object.traverse((o) => {
    if (!o.userData.patioBeers) return;
    o.visible = true;
    o.traverse((d) => { seasons.set(d, beerWindow); beerParts.set(d, null); });
    beerGlasses.push(...o.children);
  });
  // #2445: the snowman stands on the lawn in src/patio.js snowmanOut's months (December to February, across the new year).
  const snowmanWindow = patioSnowmanWindow();
  if (loose.snowman) seasons.set(loose.snowman, snowmanWindow);
  if (tree) {
    const { from, to } = C.XMAS_TREE.season;
    seasons.set(tree.object, { what: 'christmas', from, to });
    // The installed Seasons component understands inclusive windows. A leap year supplies all possible month/day keys.
    const adjacentDay = ([month, day], shift) => {
      const date = new Date(Date.UTC(2000, month - 1, day + shift));
      return [date.getUTCMonth() + 1, date.getUTCDate()];
    };
    const outside = { what: 'outsideChristmas', from: adjacentDay(to, 1), to: adjacentDay(from, -1) };
    const groups = new FurnitureGroups(world, () => loose.carryables);
    const covered = christmasCoverage(groups, tree);
    for (const piece of covered.pieces) seasons.set(piece.object, outside);
    for (const handle of covered.loose) seasons.set(handle.model, outside);
  }

  const { dayOfYear, sunDirection } = await import('../../src/daycycle.js');
  const referenceDate = new Date(); // export-world.mjs pins the clock
  const month = referenceDate.getUTCMonth() + 1;
  const doy = dayOfYear(referenceDate.getUTCFullYear(), month, referenceDate.getUTCDate());
  const hour = Number(new Intl.DateTimeFormat('sv-SE', { hour: '2-digit', hourCycle: 'h23', timeZone: 'Europe/Stockholm' }).format(referenceDate));
  updateParasols({ month, sunDir: sunDirection(hour, doy), overcast: 0 }, 0, true);
  world.object.updateMatrixWorld(true); // apply the canopy after the furniture IDs have been assigned

  // ---- build the export scenes ----
  const materials = new Map(), matCache = new Map(), furnishCache = new Map(), parquetCache = new Map(), geoCache = new Map(), materialTable = {};
  const reliefs = { shared: new Map(), mixed: new Set() }; // #3096: a key's relief, and the keys whose looks disagree on it
  const textures = new Map(), textureOfMap = new Map(); // #2289: furnishing textures by id, and by web texture
  // #2318: every web material one key collapses (`looks`: surface class, colour-map name, and `mapIndex`, the colour map's
  // first-use order in this export, since canvas maps have no name: an untagged material drawing the same canvas as a tagged
  // one shows the same picture) and, for a key with more than one look, the nodes showing each, so a rule can pick a look by
  // mesh (the asphalt and the hall tiles share std_ffffff_r100_m0_tex)
  const looks = new Map(), mapIndex = new Map(); let lookAtom = null;
  const noteLook = (m, key) => {
    if (m.map && !mapIndex.has(m.map)) mapIndex.set(m.map, mapIndex.size);
    const info = materialInfo(m).info, look = JSON.stringify({ surface: info.surface, map: info.map, mapIndex: m.map ? mapIndex.get(m.map) : null });
    const byLook = looks.get(key) ?? looks.set(key, new Map()).get(key);
    const nodes = byLook.get(look) ?? byLook.set(look, new Set()).get(look);
    if (lookAtom) nodes.add(lookAtom);
    // #2783: which of the key's nodes wear the thin snow cap (src/snowcap.js); the key itself does not tell
    const caps = snowCaps.get(key) ?? snowCaps.set(key, { on: new Set(), off: new Set() }).get(key);
    caps[m.userData?.snowCap ? 'on' : 'off'].add(lookAtom ?? '');
  };
  const snowCaps = new Map();
  // `furnish` (#2289): a furniture/appliance/lamp/curtain mesh keeps its base-colour image (FURNISH_KINDS)
  const curtains = wanted.includes('l1007') ? curtainProfiles(world.blinds) : new Map();
  const addRelief = (em, key, m) => {
    const relief = reliefOf(m);
    reliefs.shared.set(key, relief?.id ?? null);
    if (relief) { em.normalMap = relief.texture; em.normalScale.set(relief.scale, relief.scale); }
  };
  const exportMaterial = (m, furnish = false, bark = null, garageSource = null, l1007Parquet = false) => {
    const cache = l1007Parquet ? parquetCache : furnish ? furnishCache : matCache;
    if (cache.has(m)) { noteLook(m, cache.get(m).name); return cache.get(m); }
    if (m.roughnessMap?.channel === 1) { // #3457: a glazed mug (even-glaze.js)
      const sceneRandom = Math.random; // (as below: the extra material's UUID)
      let ware;
      Math.random = () => 0.5;
      try { ware = evenGlaze(m); } finally { Math.random = sceneRandom; }
      if (ware) {
        const glazed = exportMaterial(ware, furnish);
        cache.set(m, glazed); noteLook(m, glazed.name);
        return glazed;
      }
    }
    // #2582/#2936: a screen Unreal draws itself is exported as its unlit glass. The untextured glow showed as a bright edge behind it.
    if (m.userData.exportPlain != null) {
      const sceneRandom = Math.random; // (the extra material's UUID must not advance the seeded export sequence)
      let glass;
      Math.random = () => 0.5;
      try { glass = new THREE.MeshStandardMaterial({ color: m.userData.exportPlain, roughness: m.roughness }); } finally { Math.random = sceneRandom; }
      const plain = exportMaterial(glass, furnish);
      cache.set(m, plain); noteLook(m, plain.name);
      return plain;
    }
    let garageBake = extra.garageBake?.get(m);
    if (!garageBake && garageSource && extra.garageBake?.has(garageSource)) {
      // parkedMaterial clones a spoke's alpha texture or folds an instance tint into the factor.
      // Keep that tint and mask, but apply the original garage material's real on/off endpoint.
      const profile = extra.garageBake.get(garageSource);
      const previous = garageSource.color.toArray();
      garageBake = { ...profile, colour: m.color.toArray().map((v, i) => {
        if (!(previous[i] > 0)) throw Error('Cannot normalise a zero garage instance colour');
        return v * profile.colour[i] / previous[i];
      }) };
    }
    const source = garageBake ? m.clone() : m;
    if (garageBake) source.color.fromArray(garageBake.colour);
    const { key: base, info } = materialInfo(source);
    // The rail and sign need distinct keys; the hedge tints already identify them.
    // In particular the pilot ground builder loads the original patio-hedge material path.
    const hedge = m.name === 'patio-hedge' || m.name === 'boxwood';
    const standardParquet = m.map?.name === 'standard-parquet';
    const directMap = standardParquet || l1007Parquet || m.map?.name === 'site-slatted-rail' || m.map?.name === 'site-house-letters' || m.map?.name === 'parked-bicycle-spokes'
      || m.map?.name === 'garage-cage-mesh' // #2399: the storage cages' wire mesh
      || m.map?.name === 'site-opening-soldiers' // #2425: the A/B/C windows' soldier courses (openingTexture)
      || m.map?.name === 'worktop-stone' // #2813: the kitchen's and the laundry's stone worktop (interior.js M.counter)
      || m.map?.name === 'solar-cell-colour' // #2362: the roof panels' cell grid (solarsurface.js)
      || isTreeBark(m) // #3585: the trees' bark (export-trees.js)
      || m.map?.name === 'courtyard-wood-grain'; // #3044: the courtyard timber's grain (courtyard.js woodGrain): benches, swing, slide
    // #2400: an unlit web material (MeshBasicMaterial) with a colour map is a sign, label or pictogram whose image is its whole
    // look (the flats' number signs and name plates in Hus A, B, C and L, the garage's sign plates, exit pictograms and floor
    // markings, the stairwells' floor numbers): it keeps that image like a furnishing texture, one key per canvas, since each
    // house paints its own atlas under the same plain key
    const label = !!(m.isMeshBasicMaterial && m.map);
    // #2362: a lit sign or panel whose picture is its whole look (userData.exportMap in src/) travels like a label
    const tex = (furnish || label || m.userData.exportMap) && !hedge && !directMap ? furnishingTexture(m.map, textures, textureOfMap) : null;
    // #2424/#2435: every Basic material stays unlit, including plain colours and vertex colours without a map.
    // Interchange receives KHR_materials_unlit; the importer retains display gain and the source power-cut share.
    const unlit = !!garageBake || !!m.isMeshBasicMaterial;
    const powerCut = unlit ? r4(garageBake?.powerCut ?? extra.labelPower?.get(m) ?? 1) : null;
    const bulb = m === lightsInfo.patioBulb;
    const mapSuffix = l1007Parquet ? 'l1007_ek_chalk' : directMap ? m.map.name.replaceAll('-', '_') : null;
    const carTrim = ['car-trim-surface', 'cycle-trim-surface'].includes(m.roughnessMap?.name) && m.roughnessMap === m.metalnessMap; // (#3526: and the bicycles' fittings)
    // Keep the packed car trim map distinct from otherwise identical untextured material factors.
    const trimSuffix = carTrim ? m.roughnessMap.name.replaceAll('-', '_') : null;
    const river = m.userData.riverSurface;
    const riverSuffix = river && (river.flow ? 'river_flow' : 'river_edge');
    const originalSuffix = bulb ? 'patio_string_bulb' : riverSuffix || mapSuffix || bark || trimSuffix || LEAF_VARIANTS.get(m.name) || treeLeafKey(m) || tex?.id;
    const suffix = [originalSuffix, garageBake ? `garage_baked_p${Math.round(powerCut * 1000000)}` : null].filter(Boolean).join('_');
    const key = suffix ? `${base}_${suffix}` : base;
    // #2460: bind a FloorLamp's actual shade, including its exported texture suffix.
    // A material key alone is shared by other objects; the runtime also scopes it to this lamp's node.
    lightsInfo.materialKeys ??= new Map();
    if (!lightsInfo.materialKeys.has(m)) lightsInfo.materialKeys.set(m, new Set());
    lightsInfo.materialKeys.get(m).add(key);
    let em = materials.get(key);
    if (!em) {
      // The new material's UUID must not advance the seeded export sequence before the tap-water canvas is loaded.
      const sceneRandom = Math.random;
      if (l1007Parquet) Math.random = wateringRandom(2487);
      try {
        em = bulb ? new THREE.MeshBasicMaterial({ name: key, color: m.color }) : unlit ? new THREE.MeshBasicMaterial({ name: key, color: new THREE.Color(info.color),
          transparent: info.opacity < 1, opacity: info.opacity, side: info.doubleSided ? THREE.DoubleSide : THREE.FrontSide, vertexColors: info.vertexColors }) : new THREE.MeshStandardMaterial({ name: key, color: new THREE.Color(info.color), roughness: info.roughness, metalness: info.metalness,
          transparent: info.opacity < 1, opacity: info.opacity, side: info.doubleSided ? THREE.DoubleSide : THREE.FrontSide, vertexColors: info.vertexColors });
      } finally {
        if (l1007Parquet) Math.random = sceneRandom;
      }
      if (info.emissive) {
        em.emissive = new THREE.Color(info.emissive);
        // #2460: keep the actual source radiance in the GLB too. Its hash then changes when only the
        // intensity changes; the importer converts these source units to the locked native exposure.
        em.emissiveIntensity = info.emissiveIntensity;
      }
      if (hedge) em.map = hedgeTexture(m);
      else if (directMap) { em.map = m.map; em.alphaTest = m.alphaTest; }
      else if (bark) {
        // Original trunk maps from foliage.js/barksurface.js. glTF reads roughness from G and metalness from B (zero).
        em.map = m.map;
        em.roughnessMap = em.metalnessMap = m.roughnessMap;
      } else if (tex) {
        em.map = tex.out; em.userData.texture = tex.id;
        em.alphaTest = m.alphaTest; // #3096: a cut-out picture (Pingping's face) keeps its holes; without this they came out black
      }
      // #3096: the relief follows wherever the key stays on Interchange's own glTF material (a hand-made one draws its own)
      if (!unlit && !hedge && !curtains.get(m) && (furnish || directMap || bark || tex)) addRelief(em, key, m);
      // The source already stores roughness in G and metalness in B, sampled at each trim part's constant UV.
      if (carTrim) em.roughnessMap = em.metalnessMap = m.roughnessMap;
      // #2581: a glow with a picture of its own (Långlampan's bulbs behind the weave); without it the shade glows evenly
      if (m.userData.exportGlow) {
        if (!m.emissiveMap?.image) throw new Error(`${key}: exportGlow without an emissive picture`);
        em.emissiveMap = m.emissiveMap;
      }
      // #2605/#2487: the grayscale canvas already supplies glTF's green roughness channel. The zero metalness
      // ignores blue, so reusing the same map also avoids GLTFExporter's new texture/UUID for a channel merge.
      if (standardParquet || l1007Parquet) em.roughnessMap = em.metalnessMap = m.roughnessMap;
      const curtain = curtains.get(m);
      if (curtain) {
        em.emissiveMap = em.map; // same sRGB texels, sampler, UV channel and transform
        em.emissive.fromArray(curtain.daylight); // daylight fallback for an imported mesh without a running controller
        // #3522: lace is see-through by its picture's alpha alone (opacity 1, which `describe` counts as solid)
        em.transparent = !!m.transparent;
      }
      materials.set(key, em); materialTable[key] = { ...info, sourceAmbient: sourceAmbientMaterial(source), ...(tex ? { texture: tex.id } : {}),
        ...(hedge ? { hedgeClump: hedgeProfile(m) } : {}),
        ...(unlit ? { unlit: true, powerCut } : {}),
        // #3096: the import writes the cut-out's threshold on an unlit sign (Interchange leaves it at 0, which cuts nothing).
        // A sign that the web blends has a threshold only to skip empty texels; as a hard edge it would fatten the letters,
        // so its edge is drawn nearer the middle (0.3, assumption, judged by eye on the gym's lettering).
        ...(label && !garageBake && m.alphaTest > 0 ? { alphaCutoff: m.transparent ? Math.max(0.3, m.alphaTest) : m.alphaTest } : {}),
        ...(garageBake ? { garageBake: true, garageAlphaCutoff: m.alphaTest } : {}) };
    } else if (info.emissive && materialTable[key].emissiveIntensity !== info.emissiveIntensity) {
      throw new Error(`${key}: emissive intensities ${materialTable[key].emissiveIntensity} and ${info.emissiveIntensity} share one key`);
    } else if (unlit && materialTable[key].powerCut !== powerCut) {
      throw new Error(`${key}: unlit labels with power-cut shares ${materialTable[key].powerCut} and ${powerCut} share one key`);
    }
    if (reliefs.shared.has(key) && (reliefOf(m)?.id ?? null) !== reliefs.shared.get(key)) { // looks that share a key share its material: smooth wins
      reliefs.mixed.add(key); em.normalMap = null;
    }
    recordSourceAmbientVariant(materialTable[key], source);
    if (tex) tex.keys.add(key);
    cache.set(m, em);
    noteLook(m, key);
    return em;
  };
  // #2860: meshes that carry an upholstery surface's own material keep the web's pattern channel (uv1 → TEXCOORD_1)
  const upholsteryMeshes = new WeakSet();
  const exportGeometry = (mesh, keepColor) => {
    const uv1 = upholsteryMeshes.has(mesh) && !!mesh.geometry.getAttribute('uv1');
    const k = mesh.geometry.uuid + (keepColor ? ':c' : '') + (uv1 ? ':uv1' : '');
    if (!geoCache.has(k)) geoCache.set(k, plainGeometry(mesh.geometry, keepColor, uv1));
    return geoCache.get(k);
  };
  // a curtain or blind cloth (src/curtains.js, src/blinds.js tag the cloth with the openable it belongs to) is a textile
  // #2521: each stairwell material's wear-band floors (src/stairdaylight.js), one set per house; the mesh carries its
  // set as TEXCOORD_0.v = index + 1 (UV0.u is the daylight reach, #2452)
  const stairFloorSets = [];
  const stairFloorSet = (floors) => {
    const set = floors.map((y) => Math.round(y * 1e4) / 1e4), key = JSON.stringify(set);
    const i = stairFloorSets.findIndex((f) => JSON.stringify(f) === key);
    return i < 0 ? stairFloorSets.push(set) - 1 : i;
  };
  const meshNode = (mesh, furnish = false, material = mesh.material) => {
    const ms = Array.isArray(material) ? material : [material];
    let g = exportGeometry(mesh, ms.some((m) => m.vertexColors));
    if (!g) return null;
    const stairFloors = ms.length === 1 ? ms[0].userData?.stairFloors : null;
    if (stairFloors) {
      const uv = g.getAttribute('uv');
      if (!mesh.geometry.getAttribute('dayK') || !uv || !stairFloors.length || stairFloors.length > 6) throw Error('Invalid stair detail mesh');
      const set = stairFloorSet(stairFloors) + 1;
      g = g.clone();
      for (let i = 0; i < g.getAttribute('uv').count; i++) g.getAttribute('uv').setY(i, set);
    }
    if (ms.length === 1 && isInnerShade(mesh.name, ms[0])) g = silviaBackFaces(g);
    if (mesh.material.userData?.riverSurface) g = riverGeometry(mesh, g.clone(), mesh.material.userData.riverSurface);
    else if (mesh.geometry.getAttribute('bedMud')) g = riverBedGeometry(mesh, g); // #2441: the terrain's river-bed mud
    const cloth = furnish || !!mesh.userData?.door;
    const trunk = mesh.geometry.userData.bark; // trunkGeometry marks both detailed species and the plain far LOD
    const originals = Array.isArray(mesh.material) ? mesh.material : [mesh.material];
    const em = ms.map((m, i) => exportMaterial(m, cloth, trunk === 'bark' || trunk === 'birch' ? trunk : null, originals[i],
      !!(mesh.userData.l1007Parquet && m.map))); // #3096: the risers beside the treads' parquet have no map
    const n = new THREE.Mesh(g, Array.isArray(mesh.material) ? em : em[0]);
    if (architectureShadow(mesh)) architectureShadows.add(n);
    if (!mesh.castShadow) noShadow.add(n); // #2426: written as extras.castShadow once the node's extras are final
    return n;
  };
  const storage = [...storageTargets(world.lids, world.furnitureTargets), ...coldTargets(world.lids), ...applianceTargets(world.lids), ...dishwasherTargets(world.lids), ...keyCabinetTargets(world.lids), ...(wanted.includes('l1007') ? secretaryTargets(world) : []), ...(loose.mailbox ? storageTargets([loose.mailbox.lid]) : []), ...(loose.bow ? storageTargets([loose.bow.lid]) : [])], interactionNodes = new Map(); // #2814: the fridge's and freezer's doors and drawers; #2640: the microwave's door; #2872: the oven's
  // #2814: a drawer that holds the life sim's things (the utensil drawer) is used by its front only, so its things stay
  // reachable while it is open (the web's ray reaches them first; a whole-drawer box would cover them)
  for (const st of world.lifeStores ?? []) {
    const t = st.front && storage.find((x) => x.object === st.front.object && x.mode === 'drawer' && st.slots.some((k) => k.rides));
    if (t && !t.frontDepth) t.frontDepth = 0.03;
  }
  // #2642: the pan's drawer under the hob likewise, so the pan in the open drawer stays reachable
  const panDrawerTarget = world.panDrawer && storage.find((x) => x.object === world.panDrawer.object && x.mode === 'drawer');
  if (panDrawerTarget && !panDrawerTarget.frontDepth) panDrawerTarget.frontDepth = 0.03;
  // #2341: the toaster's drawer too
  const toasterDrawerTarget = world.toasterDrawer && storage.find((x) => x.object === world.toasterDrawer.object && x.mode === 'drawer');
  if (toasterDrawerTarget && !toasterDrawerTarget.frontDepth) toasterDrawerTarget.frontDepth = 0.03;
  for (const targets of visitStorage.values()) for (const target of targets) interactionNodes.set(target.object, null);
  for (const control of visitLights?.switches ?? []) interactionNodes.set(control.rocker, null);
  for (const target of storage) interactionNodes.set(target.object, null);
  for (const { control } of lightsInfo.switches ?? []) interactionNodes.set(control.rocker, null);
  if (loose.hall) interactionNodes.set(loose.hall.body, null); // #2899: the jacket's body, turned upright on a hook
  const coverings = wanted.includes('l1007') ? [...world.blinds.list, ...world.blinds.curtains] : [];
  for (const covering of coverings) for (const part of windowCoveringParts(covering)) interactionNodes.set(part, null);
  const fuseCabinet = wanted.includes('l1007') ? world.lids.find((lid) => lid.fuse) : null;
  if (fuseCabinet) interactionNodes.set(fuseCabinet.fuse.leds, null);
  const apartmentIds = new Set(['l1007', 'hus-l'].flatMap(zone => (byZone.get(zone) ?? []).map(a => a.id)));
  // #2874: the egg carton's six eggs and its lid (src/eggmodels.js marks them): Unreal hides the eggs taken and opens the lid
  const cartonParts = [];
  loose.stored?.find((s) => s.type === 'eggCarton')?.holdable.model.traverse((o) => {
    if (o.userData.cartonEgg !== undefined || o.userData.cartonLid) { cartonParts.push(o); interactionNodes.set(o, null); }
  });
  const noteInteractionNode = (o, id, atomId) => {
    if (!apartmentIds.has(atomId)) return;
    if (interactionNodes.has(o)) interactionNodes.set(o, id);
    if (fuseCabinet && o.material === fuseCabinet.fuse.leds) interactionNodes.set(o.material, id);
  };
  const stats = {};
  // #2426: the web mesh casts no sun shadow (three's castShadow false, its default). Unreal casts from every imported
  // component unless told otherwise: preserve source evidence, with a separate explicit architecture exception (#2438).
  const noShadow = new WeakSet(), architectureShadows = new WeakSet();
  // #2432: a crown lobe's or vine's season seeds (src/seasons.js r1…r4) by node id, for measurements.json vegetation.seeds
  const parasols = parasolProfiles(), parasolNodes = new Map(parasols.map(p => [p.canopy, null]));
  const lobeSeeds = new Map(), perennialColors = new Map();
  const perennialColor = new THREE.Color();
  lightsInfo.materialNodes = new Map();
  const wateringSoilIds = new Map(), wateringLeafIds = new Map();
  const kitchenTowelIds = []; // #2908: the kitchen towel's mesh nodes (parts of the oven door's node)
  const bedCareNodeIds = new Map(); // #2652: web mesh -> exported node id, for the duvets src/bedcare.js rumples
  const noteMaterialNode = (mesh, id) => {
    if (!mesh.isMesh) return;
    for (const material of Array.isArray(mesh.material) ? mesh.material : [mesh.material]) {
      if (!lightsInfo.materialNodes.has(material)) lightsInfo.materialNodes.set(material, new Set());
      lightsInfo.materialNodes.get(material).add(id);
    }
  };
  const noteSeed = (id, mesh, i) => { const sd = (/^tree-crowns /.test(mesh.name) && mesh.userData.seeds || crownSeeds(mesh))?.[i]; if (sd) lobeSeeds.set(id, [sd.r1, sd.r2, sd.r3, sd.r4].map((v) => r4(v ?? 0))); };
  // #3409: use the web's actual ownership, before GLTF flattens it. Some loose things
  // are children of something fixed (the room signs, the oven towel).
  const boxes = [], storedNodes = new Set();
  // Export-only replacements for the things main.js creates after buildWorld. Keep
  // the outdoor set dressing, the tray parented to the oven and the late holdables
  // (main.js adds the beer cans and fries after populating world.looseItems).
  const kept = new Set(['mailbox-hatch', 'snowman', 'beer', 'oventray', 'fries']);
  const looseParts = new Set(), looseNodes = new Set();
  const subtree = (o, atomId, counter, keys, furnish) => { // o's visible exported content, local transforms kept
    const n = o.isMesh && !o.isInstancedMesh ? meshNode(o, furnish) : new THREE.Group();
    if (!n) return null;
    if (o.isMesh && !o.isInstancedMesh) (Array.isArray(n.material) ? n.material : [n.material]).forEach((m) => keys.add(m.name));
    // #2406: the pints come after the table's own parts, so those keep the part ids they had before the pints were exported
    const kids = o.children.some((c) => beerParts.has(c)) ? [...o.children.filter((c) => !beerParts.has(c)), ...o.children.filter((c) => beerParts.has(c))] : o.children;
    for (const kid of kids) {
      const c = kid.isInstancedMesh && kid.userData.exportMerged ? mergedInstances(kid) : kid; // #3444
      if (!c.visible || webOnly(c) || loose.of.has(c)) continue; // (#2310: the ball is its own node, not part of its holder)
      if (c.isInstancedMesh && beerParts.has(c)) continue; // #2406: a beer's rising bubbles animate on the web only
      if (c.isInstancedMesh) {
        for (let i = 0; i < c.count; i++) {
          const node = meshNode(c, furnish); if (!node) continue;
          c.getMatrixAt(i, im); node.matrix.copy(c.matrix).multiply(im); node.matrix.decompose(node.position, node.quaternion, node.scale);
          node.name = `${atomId}__${counter.n++}`; node.userData = { id: node.name, kind: 'part', parent: atomId };
          noteMaterialNode(c, node.name);
          noteSeed(node.name, c, i);
          if (c.material === lightsInfo.patioBulb) node.userData.patioStringBulb = true;
          (Array.isArray(node.material) ? node.material : [node.material]).forEach((m) => keys.add(m.name));
          n.add(node);
        }
        continue;
      }
      const s = subtree(c, atomId, counter, keys, furnish);
      if (!s) continue;
      s.position.copy(c.position); s.quaternion.copy(c.quaternion); s.scale.copy(c.scale);
      s.name = `${atomId}__${counter.n++}`; s.userData = { id: s.name, kind: 'part', parent: atomId };
      if (furnitureOnly && looseRoots.has(c)) looseParts.add(s.name);
      noteMaterialNode(c, s.name);
      noteInteractionNode(c, s.name, atomId);
      if (c.isMesh && wateringSoil(c.material)) wateringSoilIds.set(c, s.name);
      if (c.isMesh && c.userData.wateringLeaf) wateringLeafIds.set(c, s.name); // #2893
      if (c.isMesh && c.userData.kitchenTowel) kitchenTowelIds.push(s.name); // #2908
      if (c.isMesh && c.geometry.getAttribute('bedCare')) bedCareNodeIds.set(c, s.name);
      const season = seasons.get(c); // #2387: a seasonal part inside an all-year piece (the sofa's cushions)
      if (season) s.userData.seasonal = season;
      if (beerParts.has(c)) beerParts.set(c, s.name);
      if (parasolNodes.has(c)) parasolNodes.set(c, s.name);
      n.add(s);
    }
    return n;
  };
  const roots = {};
  const buildRoot = (zoneId, list) => {
    const root = new THREE.Group(); root.name = zoneId;
    root.userData = { id: zoneId, kind: 'zone', zone: zoneId, formatVersion: FORMAT_VERSION };
    let tris = 0;
    for (const a of list) {
      const keys = new Set(), counter = { n: 1 };
      let node;
      const furnish = FURNISH_KINDS.has(a.kind);
      lookAtom = a.id;
      if (a.instance !== undefined || parked.meshes.has(a.object)) {
        const garageInstance = a.instance !== undefined && extra.garageBake?.has(a.object.material);
        const material = parked.meshes.has(a.object) || garageInstance ? parkedMaterial(a.object, a.instance) : a.object.material;
        node = meshNode(a.object, furnish, material);
        node && (Array.isArray(node.material) ? node.material : [node.material]).forEach((m) => keys.add(m.name));
      }
      else if (a.id === WATERING_CAN_ID || a.id === FLASHLIGHT_ID || loose.ownRandom?.has(a.object)) {
        // New loose props cannot perturb the existing seeded geometry (e.g. the tap splash; #2595: the book).
        const sceneRandom = Math.random;
        Math.random = wateringRandom(loose.ownRandom?.get(a.object) ?? (a.id === WATERING_CAN_ID ? 2343 : 2357));
        try { node = subtree(a.object, a.id, counter, keys, furnish); }
        finally { Math.random = sceneRandom; }
      } else node = subtree(a.object, a.id, counter, keys, furnish);
      if (!node) continue;
      worldMatrix(a).decompose(node.position, node.quaternion, node.scale);
      node.name = a.id;
      if (furnitureOnly && (belongs(a.object) || (a.loose && !kept.has(a.loose.type)))) looseNodes.add(node.name);
      if (furnitureOnly && (furnitureRoots.has(a.object) || a.id === BOW_BOX_ID)) {
        // src/furniture.js: the same local rectangles produce the wall segments and low platforms.
        // Leave the world rotation to the imported actor, so rearranging it moves its blockers too.
        // The separate bow box is already at ground level by Hus C.
        const { footprint, standTop, floorRugLift } = a.object.userData;
        const base = a.id === BOW_BOX_ID ? 0 : C.LEVELS[a.level].floor + (floorRugLift ?? 0) - node.position.y;
        if (a.movable?.item.stored) storedNodes.add(node.name);
        for (const { x0, x1, z0, z1, solid } of footprint ?? []) {
          const height = solid || standTop === undefined ? 2 : standTop;
          boxes.push({ root: node.name, center: [x0 + x1, z0 + z1, 2 * base + height].map(v => r4(v * 50)),
            half: [x1 - x0, z1 - z0, height].map(v => r4(v * 50)), yaw: 0 });
        }
      }
      noteMaterialNode(a.object, node.name);
      noteInteractionNode(a.object, node.name, a.id);
      node.userData = { id: a.id, kind: a.kind, zone: zoneId, level: a.level, source: a.source ?? null, name: a.name ?? null,
        webId: a.webId ?? null, materialKeys: [...keys].sort() };
      if (a.object.geometry?.getAttribute('dayK')) {
        if (!node.isMesh || !((zoneId === 'hus-l' && a.source === 'src/core.js')
          || (zoneId === 'kvarteret' && a.source === 'src/corehouse.js'))
          || keys.size !== 1 || !keys.has('bas_ffffff_r100_m0_vc_ds')) throw Error('Unexpected stair daylight node: ' + a.id);
        node.userData.stairDaylight = true;
      }
      const season = seasons.get(a.object);
      if (season) node.userData.seasonal = season;
      if (a.instance !== undefined) {
        noteSeed(a.id, a.object, a.instance);
        if (zoneId === 'vegetation' && a.object.name === 'courtyard-shrubs') {
          a.object.getColorAt(a.instance, perennialColor);
          perennialColors.set(a.id, perennialColor.toArray());
        }
      }
      node.traverse((m) => { // #2289: which nodes and meshes show each furnishing texture
        if (!m.isMesh) return;
        for (const mat of Array.isArray(m.material) ? m.material : [m.material]) {
          const e = mat.userData.texture && textures.get(mat.userData.texture);
          if (e) { e.nodes.add(a.id); if (!e.meshes.has(m.name)) e.meshes.set(m.name, m); }
        }
      });
      node.traverse((m) => { if (m.isMesh) tris += (m.geometry.index ? m.geometry.index.count : m.geometry.getAttribute('position').count) / 3; });
      root.add(node);
      stats[a.kind] = (stats[a.kind] ?? 0) + 1;
    }
    root.traverse((o) => applyShadowExtras(o, noShadow.has(o), architectureShadows.has(o)));
    const zone = ZONES.find((z) => z.id === zoneId);
    lookAtom = null;
    tris += parkedCollision(root, parked, zoneId);
    if (zoneId === 'campus') tris += campusCollision(root, campus);
    if (zone.collision) tris += addCollision(root, world, zoneId, W, D, unique);
    return { root, triangles: Math.round(tris) };
  };
  // #2860: L1007's surfaces, and the patio's (Verona's cushions, the decorative cushions, the parasol, the fleece throw)
  const upholstery = wanted.includes('l1007')
    ? upholsteryOwners(['l1007', 'l1007-uteplats'].filter(z => byZone.has(z)).map(z => [z, byZone.get(z)]), upholsteryMeshes) : null;
  for (const [zoneId, list] of byZone) if (zoneId !== 'campus') roots[zoneId] = buildRoot(zoneId, list);
  if (furnitureOnly && loose.error) throw Error(loose.error);
  if (furnitureOnly) {
    const footprints = world.furniture.footprints.flat();
    // The shore box has a separate BlockAll hull from build_harpoon.py.
    const outside = atoms.filter(a => !a.zone && a.movable?.item.inside === 'harpoon')
      .flatMap(a => a.object.userData.footprint ?? []);
    // What starts in Förrådet blocks nothing on the web, but its box is exported for when it is taken out.
    const stored = boxes.filter(b => storedNodes.has(b.root));
    if (boxes.length - stored.length + outside.length !== footprints.length || boxes.some(b => !looseNodes.has(b.root))
      || footprints.filter(f => f.top !== undefined).length !== boxes.filter(b => b.half[2] < 100 && !storedNodes.has(b.root)).length) {
      throw Error('Imported furniture does not cover the web footprints and platforms');
    }
    // Match carry.surfaces order (hard) followed by hand_soft.extend (beds and sofas).
    // Only the web's loose roots hide. Kitchen, window and courtyard surfaces stay usable.
    const topMask = [false, true].flatMap(soft => world.cupSurfaces
      .filter(m => !!m.userData.soft === soft).map(belongs));
    return { roots: [...looseNodes].sort(), parts: [...looseParts].sort(), boxes, topMask };
  }
  lookAtom = null;
  for (const [key, byLook] of looks) {
    if (!materialTable[key]) continue;
    const list = [...byLook].map(([l, nodes]) => ({ ...JSON.parse(l), ...(byLook.size > 1 ? { nodes: [...nodes].sort() } : {}) }));
    materialTable[key].looks = list.sort((a, b) => JSON.stringify(a).localeCompare(JSON.stringify(b)));
  }
  for (const [key, { on, off }] of snowCaps) { // #2783: true when every user is capped, else the capped nodes
    if (!materialTable[key] || !on.size) continue;
    materialTable[key].snowCap = off.size ? [...on].filter(Boolean).sort() : true;
  }
  if (wanted.includes('fixture')) roots.fixture = { root: fixtureScene(W, D, unique), triangles: 0 };

  // ---- the buildings' measurement rays (#2279), cast on exactly what is exported ----
  // Geometry, not face culling: every face counts from both sides here and in the Unreal test (it sets double-sided
  // collision on the measured meshes), so a ray stops at the first surface whichever way it faces.
  const buildings = [], ray = new THREE.Raycaster(), sides = [...materials.values()].map((m) => [m, m.side]);
  for (const [m] of sides) m.side = THREE.DoubleSide;
  for (const pr of buildingProbes(W)) {
    const root = roots[pr.zone]?.root;
    if (!root) continue;
    root.updateMatrixWorld(true);
    const from = new THREE.Vector3(...pr.from), to = new THREE.Vector3(...pr.to), dir = to.clone().sub(from), far = dir.length();
    ray.set(from, dir.normalize()); ray.far = far;
    const hit = ray.intersectObject(root, true).find((h) => h.object.userData.kind !== 'collision');
    let node = null, key = null;
    if (hit) {
      for (let o = hit.object; o && o !== root; o = o.parent) if (o.userData.kind && o.userData.kind !== 'part') { node = o.userData.id; break; }
      const mats = Array.isArray(hit.object.material) ? hit.object.material : [hit.object.material];
      const gr = hit.object.geometry.groups.find((q) => hit.faceIndex * 3 >= q.start && hit.faceIndex * 3 < q.start + q.count);
      key = (mats[gr?.materialIndex ?? 0] ?? mats[0])?.name ?? null;
    }
    buildings.push({ ...pr, from: webToUnrealRounded(pr.from), to: webToUnrealRounded(pr.to), web: { from: pr.from, to: pr.to },
      hit: hit ? { web: [r4(hit.point.x), r4(hit.point.y), r4(hit.point.z)], unreal: webToUnrealRounded([hit.point.x, hit.point.y, hit.point.z]),
        distanceCm: roundCm(hit.distance * 100), node, materialKey: key } : null });
  }
  for (const [m, side] of sides) m.side = side;

  // ---- the ground (#2280): walkable nodes, control points and the route, measured on what is exported ----
  let ground = null;
  const groundZones = ['l1007-entre', 'gard', 'omgivning'].filter((z) => roots[z]);
  if (groundZones.includes('gard') && groundZones.includes('omgivning')) {
    const walkable = [];
    const flat = new THREE.Box3();
    for (const z of groundZones) roots[z].root.updateMatrixWorld(true);
    for (const z of groundZones) for (const n of roots[z].root.children) {
      // named ground batches, and the plain ground plates world.js lays under Hus L and its portik (unnamed, level)
      const plate = !n.userData.name && flat.setFromObject(n).max.y - flat.min.y < 0.005
        && Math.abs(flat.max.y - groundY((flat.min.x + flat.max.x) / 2, (flat.min.z + flat.max.z) / 2)) < 0.1;
      if (GROUND_NAME.test(n.userData.name ?? '') || plate) walkable.push(n);
    }
    const down = new THREE.Raycaster();
    const top = (x, z) => { // the first walkable surface from above (both sides count, as in the Unreal trace)
      down.set(new THREE.Vector3(x, 60, z), new THREE.Vector3(0, -1, 0)); down.far = 120;
      for (const [m] of sides) m.side = THREE.DoubleSide;
      const hit = down.intersectObjects(walkable, true)[0];
      for (const [m, side] of sides) m.side = side;
      if (!hit) return null;
      let o = hit.object; while (o.parent && o.userData.kind === 'part') o = o.parent;
      return { y: r4(hit.point.y), unrealZ: roundCm(hit.point.y * 100), node: o.userData.id, zone: o.userData.zone, name: o.userData.name ?? null };
    };
    const probes = groundProbes();
    ground = {
      source: 'tools/unreal-engine/export-scene.js groundProbes; data/elevation.json via src/elevation.js gridGround; src/surroundings.js groundY, renderedTerrainY',
      walkableName: String(GROUND_NAME), skip: String(SITE_SKIP),
      collision: walkable.map((n) => ({ id: n.userData.id, zone: n.userData.zone, name: n.userData.name ?? null })),
      points: probes.points.map((p) => ({ ...p, unreal: webToUnrealRounded([p.x, 0, p.z]).slice(0, 2), elevationY: r4(gridGround(p.x, p.z)),
        groundY: r4(groundY(p.x, p.z)), terrainY: r4(renderedTerrainY(p.x, p.z)), hit: top(p.x, p.z) })),
      route: probes.route.map((p) => ({ ...p, unreal: webToUnrealRounded([p.x, 0, p.z]).slice(0, 2), groundY: r4(groundY(p.x, p.z)), hit: top(p.x, p.z) })),
    };
    const missing = [...ground.points, ...ground.route].filter((p) => !p.hit).map((p) => p.id ?? p.label);
    if (missing.length) throw new Error(`ground probes with no walkable ground under them: ${missing.join(', ')}`);
  }

  // ---- the vegetation (#2281): every exported tree (its trunk instance and crown lobes) and hedge, with a height class ----
  const hedgeIds = new Set();
  for (const list of byZone.values()) for (const a of list) if (isHedge(a.object)) hedgeIds.add(a.id);
  const leafKeys = new Set(), stillLeafKeys = new Set();
  for (const a of byZone.get('vegetation') ?? []) {
    const ms = [a.object.material ?? []].flat();
    for (const m of ms) {
      if (!(/^tree-crowns /.test(a.object.name ?? '') || m === leafMaterial() || m === windLeafMaterial().material)) continue;
      const key = matCache.get(m)?.name;
      if (!key) continue; // the geometry may have been omitted from the GLB
      leafKeys.add(key);
      if (m === leafMaterial()) stillLeafKeys.add(key);
    }
  }
  const vegetation = roots.vegetation
    ? vegetationData(roots, hedgeIds, [...leafKeys].sort(), [...stillLeafKeys].sort(), lobeSeeds, perennialColors, world.levels[0].segments ?? [])
    : null;

  // ---- GLB per zone ----
  // #2289: the furnishing textures' images must have loaded (and canvases painted from them) before they are written
  if (textures.size) await settleImages();
  const exporter = new GLTFExporter();
  const glbs = {}, zoneReport = [];
  for (const [zoneId, { root, triangles }] of Object.entries(roots)) {
    const buf = canonicalImages(await exporter.parseAsync(root, { binary: true, onlyVisible: true, includeCustomExtensions: false, trs: true, maxTextureSize: FURNISH_TEXTURE_MAX }));
    let nodes = 0; root.traverse(() => nodes++);
    glbs[`${zoneId}.glb`] = glbBase64(buf);
    zoneReport.push({ zone: zoneId, nodes, triangles, bytes: buf.byteLength });
  }
  const windowCoverings = coverings.length ? windowCoveringPoses(coverings, interactionNodes, plainGeometry, FORMAT_VERSION) : null;
  if (windowCoverings) {
    const buf = await exporter.parseAsync(windowCoverings.root, { binary: true, onlyVisible: true, trs: true });
    glbs[`${COVERINGS_ZONE}.glb`] = glbBase64(buf);
    zoneReport.push({ zone: COVERINGS_ZONE, nodes: windowCoverings.root.children.length + 1,
      triangles: windowCoverings.triangles, bytes: buf.byteLength });
  }

  // ---- measurement data ----
  const measurements = measurementData({ world, planCopy, W, D, byZone, lightsInfo, seasons, materialTable, commit, ZONES, wanted, lifts: extra.lifts ?? [],
    coreDoors: extra.coreDoors ?? [], garage: extra.garage ?? null,
    storage, visitStorage, visitLights, interactionNodes, holdables: loose.holdables, secretary: loose.secretary });
  if (wanted.includes('l1007')) measurements.interaction.watering = wateringRows({ world,
    atoms: new Set(byZone.get('l1007').map(a => a.object)), soilIds: wateringSoilIds, leafIds: wateringLeafIds, sillPots: loose.sillPots, taps: measurements.interaction.taps });
  if (loose.flashlight) measurements.interaction.flashlight = flashlightRow(loose.flashlight, lightsInfo.materialKeys);
  if (loose.ball) measurements.interaction.basketWalk = basketWalk(loose.ball, world, extra, C.BASKET.return.outBounds); // #3217
  if (loose.mailbox) measurements.interaction.binoculars = binocularsRow(); // #2897
  // #2855: the poster rules src/posters.js spot() keeps that are not in the geometry: each level's wall outlines (onWall,
  // DRAWING.wallGap; Unreal x = web x, y = web z, in cm), the material keys of a surface whose underside takes a drawing
  // (posterCeiling: the top bunk's base, #199) and DRAWING.maxPosted
  if (wanted.includes('l1007')) {
    const ceilingKeys = new Set();
    for (const [m, keys] of lightsInfo.materialKeys ?? []) if (m.userData?.posterCeiling) for (const k of keys) ceilingKeys.add(k);
    if (!ceilingKeys.size) throw Error('No posterCeiling material (the top bunk\'s base) in the L1007 export');
    measurements.interaction.drawings = {
      wallGap: r4(100 * C.DRAWING.wallGap), maxPosted: C.DRAWING.maxPosted, ceilingKeys: [...ceilingKeys].sort(),
      walls: world.levels.map((l) => (l.wallSegments ?? []).map(([ax, az, bx, bz]) => [ax, az, bx, bz].map((v) => r4(100 * v)))),
      source: 'src/posters.js spot/onWall (DRAWING.wallGap, maxPosted), src/furniture.js bunkBase posterCeiling, src/world.js wallSegments',
    };
  }
  if (windowCoverings) {
    measurements.zones.push({ id: COVERINGS_ZONE, what: 'alternate folds of L1007 window coverings', status: 'exported', box: null });
    measurements.interaction.windowCoverings = windowCoverings.rows;
    measurements.interaction.windowCoveringLight = blindLight(world); // #2751
  }
  // These interaction meshes bypass exportMaterial to keep their exact texture and material settings.
  const nameInteractionMaterial = (material, key, { water = false } = {}) => {
    if (Object.hasOwn(materialTable, key)) throw new Error(`Duplicate interaction material key: ${key}`);
    const { info } = materialInfo(material);
    // Powered displays use the top-level unlit flag. Water effects use the nested source descriptor.
    // #2801: every other Basic (the hob's glow and digit, the pan's smear, the paddock's winter bulbs) is a powered unlit
    // label like the scene's own Basic keys (#2424/#2435), so the importer gives it the display gain; the web does not dim
    // them with a power level, so its share is 1. Without the flag they imported on Interchange's M_Unlit about 2^2.55 too
    // dark (#2964).
    const label = material.isMeshBasicMaterial && !water ? { unlit: true, powerCut: 1 } : {};
    materialTable[key] = { ...info, ...label, sourceAmbient: sourceAmbientMaterial(material) };
    material.name = key;
    return material;
  };
  const writeInteractionZone = async ({ root, zone, triangles, what, animations = [] }) => {
    const buf = canonicalImages(await exporter.parseAsync(root, { binary: true, onlyVisible: true, trs: true, animations }));
    glbs[`${zone}.glb`] = glbBase64(buf);
    let nodes = 0;
    root.traverse(() => nodes++);
    zoneReport.push({ zone, nodes, triangles, bytes: buf.byteLength });
    measurements.zones.push({ id: zone, what, status: 'exported', box: null });
  };
  if (wanted.includes('l1007') && measurements.interaction.taps.length) {
    measurements.interaction.tapVisuals = await exportTapZones(measurements.interaction.taps, world.taps,
      { spray: SHOWER_ZONE, lever: TAP_LEVER_ZONE, water: TAP_WATER_ZONE, description: 'L1007' }, writeInteractionZone, nameInteractionMaterial);
  }
  if (measurements.interaction.visits) {
    const sets = world.units.map(unit => ({ rows: measurements.interaction.visits[unit.id].taps,
      specs: unit.taps.map(tap => visitTapSpec(tap, unit)) }));
    const visuals = await exportTapZones(sets.flatMap(set => set.rows), sets.flatMap(set => set.specs),
      { spray: VISIT_TAP_ZONE, lever: VISIT_TAP_ZONE, water: VISIT_TAP_ZONE, description: 'Hus L visit' }, writeInteractionZone, nameInteractionMaterial);
    measurements.interaction.tapVisuals ??= visuals;
  }
  if (campus) {
    // Three mesh/geometry allocations draw UUIDs from Math.random. Leave the existing zones' seeded resources
    // (including the tap splash canvas) untouched by constructing the new zone after their GLBs are written.
    const campusZone = ZONES.find(z => z.id === 'campus'), list = byZone.get('campus');
    if (!list.some(({ object }) => object.name === 'football-static')) throw Error('Campus export needs the source football pitch mesh');
    const net = addFootballNets(world.football.object);
    const atom = { object: net };
    place(atom, campusZone, visibleBox(net));
    identifyStructure(atom);
    const { root, triangles } = buildRoot(campusZone.id, list);
    const buf = await exporter.parseAsync(root, { binary: true, onlyVisible: true, trs: true });
    glbs['campus.glb'] = glbBase64(buf);
    zoneReport.push({ zone: campusZone.id, nodes: root.children.length + 1, triangles, bytes: buf.byteLength });
  }
  if (lightsInfo.stairLight) measurements.stair.lightBounds = lightsInfo.stairLight.bounds;
  if (wanted.includes('l1007')) measurements.site.livingWallLight = livingWallLight(world);
  if (wanted.includes('l1007')) {
    const wall = measurements.site.livingWallLight.wall;
    measurements.site.livingWallCeilingAO = livingWallCeilingAO(world, wall);
    measurements.site.livingWestWallCeilingAO = livingWestWallCeilingAO(world, wall);
    // #2489: every other fixed wall/floor/ceiling AO overlay of L1007 and the visitable flats
    measurements.site.surfaceAO = surfaceAO(world, [measurements.site.livingWallCeilingAO.triangles,
      measurements.site.livingWestWallCeilingAO.triangles]);
  }
  if (wanted.includes('l1007')) {
    measurements.site.windowDaylight = windowDaylight(world);
    measurements.site.patioGlass = patioGlassData(world, roots.l1007.root, W, D);
    measurements.site.silviaReflection = silviaReflection(lightsInfo);
    measurements.site.kitchenReflection = kitchenReflection(lightsInfo);
  }
  if (wanted.includes('hus-l') || wanted.includes('kvarteret')) {
    const { ambient, gain, knee, cap, sharp, overcast, tint } = C.STAIR_DAYLIGHT;
    measurements.site.stairDaylight = { ambient, gain, knee, shoulder: cap - knee, sharp, overcast, tint, detail: stairDetail(),
      floors: stairFloorSets };
  }
  measurements.site.parkedVehicles = {
    vehicles: [...parked.vehicles.values()].filter(v => wanted.includes(v.zone)),
    blockers: parked.footprints.filter(v => wanted.includes(v.zone)),
  };
  for (const v of measurements.site.parkedVehicles.vehicles) if (!v.parts.length) throw Error('Missing parked vehicle: ' + v.id);
  if (campus) measurements.site.campus = campus;
  measurements.site.riverSurface = riverMaterialData();
  measurements.site.leafLitter = leafLitterData(); // #2433
  measurements.site.gravelSurface = gravelSurfaceData(); // #2433
  measurements.site.snowShelter = snowShelterData(); // #2782
  measurements.buildings = buildings;
  if (wanted.includes('hus-l') || wanted.includes('kvarteret') || wanted.includes('gard')) measurements.site.facadeLighting = facadeLightingData(world, wanted);
  if (ground) measurements.ground = ground;
  if (vegetation) measurements.vegetation = vegetation;
  for (const { root } of Object.values(roots)) root.updateMatrixWorld(true); // (the mesh centres below)
  measurements.furnishing = furnishingData(byZone, textures, worldMatrix);
  const contact = contactShadowData(world.furniture?.object, byZone, seasons);
  if (contact) measurements.furnishing.contactShadows = contact;
  const exportedParasols = parasolRows(parasols, parasolNodes, [...byZone.values()].flat());
  if (exportedParasols.length) measurements.furnishing.parasols = exportedParasols;
  if (wanted.includes('l1007')) {
    if (!lightsInfo.rugPool) throw Error('Missing living-room rug floor pool: ' + lightsInfo.error);
    measurements.furnishing.rugFloorPool = rugPoolRow(lightsInfo.rugPool, byZone.get('l1007'), roots.l1007.root, measurements.lights);
    measurements.furnishing.displayPools = displayPoolRows(lightsInfo.displayPools, lightsInfo.exportedPoolLamps, measurements.furnishing.rugFloorPool);
    measurements.furnishing.indoorHalos = indoorHaloRows(lightsInfo.halos, lightsInfo.exportedPoolLamps);
  }
  // #2468: the pints are gathered from every built piece, but only an exported slat table (`l1007-uteplats`) names them;
  // a partial export without that zone leaves the rows out, while a table exported with only some pints still fails.
  const exportedBeers = beerGlasses.filter((g) => beerParts.get(g));
  if (exportedBeers.length) measurements.furnishing.patioBeers = patioBeerRows(beerGlasses, beerParts, beerWindow);
  const snowmanAtom = loose.snowman && atoms.find((a) => a.object === loose.snowman && a.id);
  if (snowmanAtom) measurements.furnishing.snowman = snowmanRow(snowmanAtom, worldMatrix, snowmanWindow);
  if (curtains.size) measurements.furnishing.curtains = curtainRows(curtains, furnishCache, measurements.furnishing, measurements.lights, lightsInfo.exportedFloorRooms);
  // #2300: the footstep surface, outdoor sprint, rest and wake data from the web's own modules (export-player.js). Loaded
  // here, after every GLB is written, so its modules cannot shift the seeded random sequence the zones were built with.
  let playerReport = null;
  try {
    const { playerData } = await import('./export-player.js');
    const atomIdOf = new Map(); // web object -> exported node id (furniture: the piece, whose parts carry parent:<id>)
    for (const list of byZone.values()) for (const a of list) if (a.instance === undefined && a.id) atomIdOf.set(a.object, a.id);
    const idOf = (o) => { for (; o; o = o.parent) if (atomIdOf.has(o)) return atomIdOf.get(o); return null; };
    // The exported cushion box at Hus C is a separate model. Bind its original web seat to its exported lid.
    let lidSeat = null;
    if (wanted.includes('l1007') && loose.bow) {
      const { seat, box, lid } = loose.bow;
      const item = idOf(box), by = interactionNodes.get(lid.object);
      if (!item || !by || !seat) throw Error('Missing seat, exported box or lid for the Hus C cushion box');
      lidSeat = { target: seat, item, blocked: { by, text: seat.blockedText } };
    }
    const p = playerData({ world, core: extra.core ?? null, garage: extra.garage ?? null, idOf, byZone, lidSeat });
    Object.assign(measurements.spawn, { surface: p.surface, rest: p.rest, restLegsUp: p.restLegsUp, restExit: p.restExit, respawn: p.respawn, roofs: p.roofs });
    playerReport = p.report;
  } catch (e) { playerReport = { error: String(e?.stack ?? e) }; }
  if (wanted.includes('l1007')) { // #2652: the duvets made and rumpled (export-bedcare.js), after the GLBs, like the player data
    const { bedCareRows } = await import('./export-bedcare.js');
    const atomIdOf = new Map(byZone.get('l1007').filter((a) => a.instance === undefined && a.id).map((a) => [a.object, a.id]));
    const bedCare = bedCareRows({ world, nodeIds: bedCareNodeIds, idOf: (o) => atomIdOf.get(o) ?? null });
    if (!bedCare) throw Error('Missing the L1007 beds for bed care');
    measurements.interaction.bedCare = bedCare;
  }
  if (wanted.includes('l1007')) {
    const tap = measurements.interaction.taps.find((t) => t.name === 'köksblandaren');
    const original = atoms.find((atom) => atom.object === coffee?.object)?.id;
    if (!original || !tap) throw Error('Missing L1007 coffee maker or kitchen tap');
    const { COFFEE_ZONE, exportCoffee } = await import('./export-coffee.js');
    const { root, triangles, rows } = await exportCoffee(world, coffee, tap, FORMAT_VERSION, plainGeometry, nameInteractionMaterial);
    await writeInteractionZone({ root, zone: COFFEE_ZONE, triangles, what: 'L1007 coffee brewer, its tools and serving cabinet' });
    measurements.interaction.coffee = { original, ...rows };
    // #2642: the hob chain (export-hob.js): the hob's glow, the pan in its drawer and the egg from the carton to the plate
    const hobId = atoms.find((atom) => atom.object === world.hob?.object)?.id, drawerId = interactionNodes.get(world.panDrawer?.object);
    const fridgeStore = world.lifeStores?.find((s) => s.id === 'fridge'), cartonAt = loose.stored?.find((s) => s.type === 'eggCarton');
    if (!hobId || !drawerId || !fridgeStore || !cartonAt) throw Error('Missing L1007 hob, pan drawer, fridge or egg carton');
    const cartonSlot = fridgeStore.slots[cartonAt.slot].position;
    const fridgeSlots = world.lifeStores.filter((s) => s.id === 'fridge' || s.id === 'fridgeDrawer').flatMap((s) => s.slots.map((k) => k.position));
    const { HOB_ZONE, exportHob } = await import('./export-hob.js');
    const hobExport = await exportHob(world, { hob: hobId, drawer: drawerId, carton: cartonAt.id, cartonPosition: cartonSlot.toArray(), tap: tap.id, fishPack: 'furn_freezer_fishfingers' },
      fridgeSlots, FORMAT_VERSION, plainGeometry, nameInteractionMaterial);
    await writeInteractionZone({ root: hobExport.root, zone: HOB_ZONE, triangles: hobExport.triangles, what: 'L1007 hob glow, frying pan and eggs' });
    measurements.interaction.hob = hobExport.rows;
    const cartonEggs = cartonParts.filter((o) => o.userData.cartonEgg !== undefined).sort((a, b) => a.userData.cartonEgg - b.userData.cartonEgg);
    const cartonLid = cartonParts.find((o) => o.userData.cartonLid);
    measurements.interaction.hob.cartonParts = { eggs: cartonEggs.map((o) => interactionNodes.get(o)), lid: interactionNodes.get(cartonLid),
      lidOpen: 1.5 }; // (src/eggmodels.js show: lid.rotation.x = -1.5 when the carton is open)
    if (cartonEggs.length !== 6 || !cartonLid || [...measurements.interaction.hob.cartonParts.eggs, measurements.interaction.hob.cartonParts.lid].some((id) => !id))
      throw Error('The egg carton lost its six eggs or its lid: update export-scene.js cartonParts (#2874)');
    // #2641: the milk carton in the fridge and the milk in the drinking glasses (export-drinks.js), on its own seeded random
    const fridgeLid = world.lids.find((l) => l.kind === 'fridge' && !l.freezer), fridgeDoor = interactionNodes.get(fridgeLid?.door);
    const glasses = (loose.stored ?? []).filter((s) => s.type === 'glass').map((s) => ({ id: s.id, model: s.holdable.model }));
    const { DRINKS_ZONE, exportDrinks } = await import('./export-drinks.js');
    const living = (await import('./export-home-things.js')).homeThings.living; // #2341
    const drinks = await exportDrinks(world, { fridge: fridgeLid, fridgeDoor, glasses, living }, FORMAT_VERSION, plainGeometry, nameInteractionMaterial);
    await writeInteractionZone({ root: drinks.root, zone: DRINKS_ZONE, triangles: drinks.triangles, what: 'L1007 milk carton and the milk in the drinking glasses' });
    measurements.interaction.drinks = drinks.rows;
    // #2640: the microwave's panel, time button, display and turntable (export-microwave.js; rows only, no zone: its door is
    // a storage row above, the plates are the stored plates)
    const microDoor = world.lids.find((l) => l.kind === 'appliance' && l.name === 'mikron' && l.cav);
    const plates = (loose.stored ?? []).filter((s) => s.type === 'plate').map((s) => s.id);
    const { microwaveRows } = await import('./export-microwave.js');
    measurements.interaction.microwave = microwaveRows(microDoor, interactionNodes.get(microDoor?.door), plates);
    // #2898: the bins under the sink, the tied bag and the portik's drop-off (export-waste.js; rows only)
    const { wasteRows } = await import('./export-waste.js');
    measurements.interaction.waste = wasteRows(world.lids.find((l) => l.bins));
    // #2900: crumbs, dust and the vacuum's floor head (export-mess.js; rows only, the vacuum is a loose carry thing)
    const { Player: MessPlayer } = await import('../../src/player.js');
    measurements.interaction.mess = messRows(world, new MessPlayer(world, new THREE.PerspectiveCamera()));
    // #2872: the oven (export-oven.js; rows only: its door is a storage row above, the tray and the chicken home things,
    // the fish finger the hob zone's)
    const ovenDoor = world.lids.find((l) => l.kind === 'appliance' && l.name === 'ugnen' && l.rack);
    const [{ ovenRows, hoodRows, smokeAlarmRows }, { homeThings, OVEN_TRAY_ID }] = await Promise.all([import('./export-oven.js'), import('./export-home-things.js')]);
    measurements.interaction.oven = ovenRows(ovenDoor, interactionNodes.get(ovenDoor?.door), homeThings.ovenTray, homeThings.chicken,
      { tray: OVEN_TRAY_ID, chicken: 'furn_fridge_chicken', fish: measurements.interaction.hob.fish.id }, homeThings.ovenFries);
    measurements.interaction.airFryer = homeThings.airFryer;
    measurements.interaction.hood = hoodRows(world.hood); // #2341
    measurements.interaction.smokeAlarm = smokeAlarmRows();
    // #2908: the kitchen towel on the oven door (src/handwash.js kitchenTowel): its mesh nodes, which BPC_LundenHandWash dries
    // the hands on as on the bathroom towels, and the door's node they hang in
    if (loose.kitchenTowel) {
      if (!kitchenTowelIds.length) throw Error('The kitchen towel was not exported with the oven door');
      measurements.interaction.handWash = { kitchenTowel: { door: interactionNodes.get(loose.kitchenTowel.door), name: 'kökshandduken',
        meshes: [...kitchenTowelIds].sort(), source: 'src/handwash.js#kitchenTowel; src/config.js#HANDWASH' } };
    }
    // #2891: the laundry's machines (their doors are storage rows above), panels, stores and garments (export-laundry.js; rows only)
    const { laundryRows } = await import('./export-laundry.js');
    measurements.interaction.laundry = laundryRows(loose.laundry, (o) => interactionNodes.get(o));
    // #2899: the hall's jacket and shoes (src/hallcare.js): their ids, the jacket body's node (lies flat, hangs upright),
    // the tidy stores (HALL_CARE.tidy: store → the task goal) and the hall task (src/tasks.js tidyHall)
    const hallBody = interactionNodes.get(loose.hall.body);
    if (!hallBody) throw Error('Missing the exported body of the hall jacket');
    measurements.interaction.hallCare = { jacket: loose.hall.jacket, shoes: loose.hall.shoes, body: hallBody,
      flat: { rotation: [r4(loose.hall.body.rotation.x), 0, 0], lift: r4(100 * loose.hall.body.position.y) },
      tidy: loose.hall.tidy, hang: loose.hall.hang, task: 'tidyHall', source: loose.hall.source };
    // #2892: the dishwasher's door and racks (storage rows above), its panel, LED, floor spot and programme (export-dishwasher.js)
    const { dishwasherRows } = await import('./export-dishwasher.js');
    measurements.interaction.dishwasher = dishwasherRows(world.lids, (o) => interactionNodes.get(o));
  }
  // Creating variant textures consumes Three's seeded UUIDs. Keep them out of the existing export sequence.
  if (wanted.includes('l1007')) {
    measurements.interaction.furnitureMaterials = editableRugs(byZone.get('l1007'));
    // #2860: the long-pile meshes, built by each rug's own surfaces after the zones' seeded geometry is written
    const rugs = RUG_MATERIAL_IDS.map(webId => {
      const part = byZone.get('l1007').find(a => a.webId === webId), surfaces = part.object.userData.materialSurfaces;
      return { webId, part, textile: surfaces.find(s => s.id === 'textile'), pile: surfaces.find(s => s.id === 'pile') };
    });
    if (rugs.some(rug => !rug.pile)) throw Error('A rug without its Lugg surface');
    await loadPrints(rugs, settleImages);
    const pile = rugPileZone(rugs, FORMAT_VERSION, nameInteractionMaterial);
    await writeInteractionZone({ root: pile.root, zone: RUG_PILE_ZONE, triangles: pile.triangles,
      what: 'the long pile of the L1007 rugs (Lång lugg, Blågrå långlugg)' });
    for (const row of measurements.interaction.furnitureMaterials.surfaces) row.pile = pile.rows.get(row.id);
  }
  if (upholstery) measurements.interaction.furnitureMaterials.upholstery = upholsteryRows(upholstery, lightsInfo); // #2860
  if (curtains.size) measurements.interaction.furnitureMaterials.curtains = curtainMaterialRows(world.blinds.curtains, measurements.furnishing.curtains); // #2860
  if (wanted.includes('gard')) {
    const { COURTYARD_CAT_ZONE, exportCourtyardCat } = await import('./export-courtyard-cat.js');
    const { exportBestiary } = await import('./export-bestiary.js');
    const { root, animations, triangles, rows } = await exportCourtyardCat(FORMAT_VERSION, nameInteractionMaterial);
    await writeInteractionZone({ root, zone: COURTYARD_CAT_ZONE, triangles, animations, what: 'Kanel, animated courtyard cat' });
    measurements.interaction.courtyardCat = rows;
    measurements.interaction.bestiary = await exportBestiary(rows);
    // #2654: the other outdoor cats, on main.js's ground, walkable and free tests (src/main.js new OutdoorCats)
    const { exportOutdoorCats } = await import('./export-outdoor-cats.js');
    const outdoorCats = await exportOutdoorCats(FORMAT_VERSION, nameInteractionMaterial, await outdoorCatSite(world));
    for (const { root: catRoot, zone, triangles: catTriangles, animations: catClips, what } of outdoorCats.models) {
      await writeInteractionZone({ root: catRoot, zone, triangles: catTriangles, animations: catClips, what });
    }
    measurements.interaction.outdoorCats = outdoorCats.rows;
  }
  if (wanted.includes('paddock')) {
    const { exportPaddock } = await import('./export-paddock.js');
    const { root, triangles, rows } = exportPaddock(FORMAT_VERSION, nameInteractionMaterial);
    await writeInteractionZone({ root, zone: 'paddock', triangles, what: 'the web paddock fence, stile, trough and shelter with walking collision' });
    measurements.site.paddock = rows;
    // #2658: the two ponies, each a skeletal zone of its own with the web's clips, and their sampled day in the paddock
    const { paddockPonyExport } = await import('./export-paddock-ponies.js');
    const ponies = await paddockPonyExport(FORMAT_VERSION);
    for (const { zone, model, nodes, triangles, name } of ponies.models) {
      glbs[`${zone}.glb`] = glbBase64(model);
      zoneReport.push({ zone, nodes, triangles, bytes: model.byteLength });
      measurements.zones.push({ id: zone, what: `${name}, paddock pony skeletal model and clips`, status: 'exported', box: null });
    }
    measurements.site.paddockPonies = ponies.rows;
  }

  if (wanted.includes('omgivning')) {
    const { riverDuckExport } = await import('./export-river-ducks.js');
    const { models, rows } = await riverDuckExport(renderedTerrainY, FORMAT_VERSION);
    for (const { zone, model, nodes, triangles } of models) {
      glbs[`${zone}.glb`] = glbBase64(model);
      zoneReport.push({ zone, nodes, triangles, bytes: model.byteLength });
      measurements.zones.push({ id: zone, what: 'Höje å mallard skeletal model and gait clips', status: 'exported', box: null });
    }
    measurements.site.riverDucks = rows;
    // #2663: the ten squirrels, each look on the web's rig, and a summer day of the web's Squirrels on this site
    const { squirrelExport } = await import('./export-squirrels.js');
    const squirrels = await squirrelExport(FORMAT_VERSION);
    for (const { zone, model, nodes, triangles } of squirrels.models) {
      glbs[`${zone}.glb`] = glbBase64(model);
      zoneReport.push({ zone, nodes, triangles, bytes: model.byteLength });
      measurements.zones.push({ id: zone, what: 'squirrel skeletal model and clips', status: 'exported', box: null });
    }
    measurements.site.squirrels = squirrels.rows;
    // #3581: the hedgehog and what the three animals' brains need to know of their lawns
    const { hedgehogExport } = await import('./export-hedgehogs.js');
    const hedgehogs = await hedgehogExport({ world, ground: renderedTerrainY, trees: treeFeet }, FORMAT_VERSION);
    glbs[`${hedgehogs.zone}.glb`] = glbBase64(hedgehogs.model);
    zoneReport.push({ zone: hedgehogs.zone, nodes: hedgehogs.nodes, triangles: hedgehogs.triangles, bytes: hedgehogs.model.byteLength });
    measurements.zones.push({ id: hedgehogs.zone, what: 'hedgehog skeletal model and clips', status: 'exported', box: null });
    measurements.site.hedgehogs = hedgehogs.rows;
    // #2945: the small birds and corvids, one mesh per kind, and loops of the web's own flocks on this site's perches
    const { smallBirdExport } = await import('./export-small-birds.js');
    const birds = await smallBirdExport(world.roofs, FORMAT_VERSION);
    glbs[`${birds.rows.zone}.glb`] = glbBase64(birds.model);
    zoneReport.push({ zone: birds.rows.zone, nodes: birds.nodes, triangles: birds.triangles, bytes: birds.model.byteLength });
    measurements.zones.push({ id: birds.rows.zone, what: 'small bird and corvid meshes', status: 'exported', box: null });
    measurements.site.smallBirds = birds.rows;
    // #2664: the fish in Höje å, one mesh per species and the ring, and a loop of the web's swim and school functions
    const { riverFishExport } = await import('./export-river-fish.js');
    const fish = await riverFishExport(FORMAT_VERSION);
    glbs[`${fish.rows.zone}.glb`] = glbBase64(fish.model);
    zoneReport.push({ zone: fish.rows.zone, nodes: fish.nodes, triangles: fish.triangles, bytes: fish.model.byteLength });
    measurements.zones.push({ id: fish.rows.zone, what: 'Höje å fish species meshes and the rise ring', status: 'exported', box: null });
    measurements.site.riverFish = fish.rows;
    // #2665: the river's stones, weed, lily pads and flowers, the mussels' bed and the drift ribbon
    const { riverHabitatExport } = await import('./export-river-habitat.js');
    const habitat = await riverHabitatExport(FORMAT_VERSION);
    glbs[`${habitat.rows.zone}.glb`] = glbBase64(habitat.model);
    zoneReport.push({ zone: habitat.rows.zone, nodes: habitat.nodes, triangles: habitat.triangles, bytes: habitat.model.byteLength });
    measurements.zones.push({ id: habitat.rows.zone, what: 'Höje å flora, mussel and drift meshes', status: 'exported', box: null });
    measurements.site.riverHabitat = habitat.rows;
  }
  if (wanted.includes('gard')) {
    const { clubhouseMeasurements } = await import('./export-clubhouse.js');
    const { clubhouseBlocksMeasurements } = await import('./export-clubhouse-blocks.js');
    measurements.interaction.clubhouse = clubhouseMeasurements();
    measurements.interaction.clubhouseBlocks = clubhouseBlocksMeasurements();
    const { clubhouseUseMeasurements } = await import('./export-clubhouse-use.js'); // #2676: disco light and seats
    measurements.interaction.clubhouseUse = clubhouseUseMeasurements();
    measurements.interaction.cinema = (await import('./export-cinema.js')).cinemaMeasurements(); // #2677
  }
  if (campus) {
    const { FOOTBALL_BALL_ZONE, exportFootballBall, footballMeasurements } = await import('./export-football.js');
    const { root, triangles } = exportFootballBall(FORMAT_VERSION, nameInteractionMaterial);
    await writeInteractionZone({ root, zone: FOOTBALL_BALL_ZONE, triangles, what: 'the web football ball used by the local campus game' });
    measurements.interaction.football = footballMeasurements(world.football);
  }
  if (wanted.includes('omgivning')) {
    const { fishingMeasurements, fishingProps, keptMeasurements } = await import('./export-river-fishing.js');
    const rows = fishingMeasurements(renderedTerrainY);
    rows.kept = await keptMeasurements(); // #2697
    const { root, triangles } = fishingProps(rows, FORMAT_VERSION, nameInteractionMaterial);
    await writeInteractionZone({ root, zone: rows.zone, triangles, what: 'the web fishing rod, float and a caught fish of each species for river fishing (#2696)' });
    measurements.interaction.riverFishing = rows;
    { // #3581: the sandboxes' toys, the worms and the dug turf
      const { diggingExport } = await import('./export-digging.js');
      const digging = await diggingExport(world, renderedTerrainY, FORMAT_VERSION, nameInteractionMaterial);
      await writeInteractionZone({ root: digging.root, zone: digging.rows.zone, triangles: digging.triangles, what: 'the sandbox toys, a worm lying and over a finger, and the turf a spade turns' });
      measurements.interaction.digging = digging.rows;
    }
    const { yardBicycleMeasurements } = await import('./export-yard-bicycle.js');
    measurements.interaction.yardBicycle = yardBicycleMeasurements(world.bicycles, parked);
    // #2702: the other yard, courtyard and bike-room bicycles (their parts are in omgivning, gard and kvarteret)
    if (['gard', 'kvarteret'].every(zone => wanted.includes(zone))) {
      const { bicyclesMeasurements } = await import('./export-yard-bicycle.js');
      measurements.interaction.bicycles = bicyclesMeasurements(world.bicycles, extra.garage.bicycles, parked, extra.garage.storageBicycles ?? []); // #2357: and the storage cages'
    }
    // #2703: the rental e-scooters: their model zone and the web's own placement
    const { scooterModel, scooterMeasurements } = await import('./export-scooters.js');
    const scooterRows = scooterMeasurements(groundY, renderedTerrainY);
    const scooterZone = scooterModel(FORMAT_VERSION, nameInteractionMaterial);
    await writeInteractionZone({ root: scooterZone.root, zone: scooterRows.zone, triangles: scooterZone.triangles, what: 'the web rental e-scooter model (src/scooters.js scooterGeometry) for the local scooters' });
    measurements.interaction.scooters = scooterRows;
    // #3039: our car: its model zone (doors and wheels as their own nodes) and its routes from the garage to our door
    if (extra.garage) {
      const { exportCar } = await import('./export-car.js');
      const carExport = await exportCar(world, extra.garage, groundY, FORMAT_VERSION, plainGeometry, nameInteractionMaterial);
      await writeInteractionZone({ root: carExport.root, zone: carExport.rows.zone, triangles: carExport.triangles, what: 'our car, the Renault Megane (src/car.js, models/car-megane.glb), with its doors and wheels' });
      measurements.interaction.car = carExport.rows;
    }
    // #2704: another player's bicycle (the ghost's own model) and the rider's lift; the scooter reuses the zone above
    const { ghostBikeModel, peerRidesMeasurements } = await import('./export-peer-rides.js');
    const ghostBikeZone = ghostBikeModel(FORMAT_VERSION, nameInteractionMaterial);
    const peerRides = peerRidesMeasurements();
    await writeInteractionZone({ root: ghostBikeZone.root, zone: peerRides.bike.zone, triangles: ghostBikeZone.triangles, what: "another player's bicycle (src/ghostprops.js ghostBike) under a remote rider" });
    measurements.interaction.peerRides = peerRides;
    const { riverSwimMeasurements } = await import('./export-river-swim.js');
    measurements.site.riverSwim = riverSwimMeasurements();
  }
  if (wanted.includes('l1007')) measurements.interaction.changelogNote = changelogNoteMeasurements();
  if (extra.core && !extra.error) measurements.site.garageExposure = garageExposureContract(extra.core);
  if (wanted.includes('l1007')) {
    // #2655: the indoor cat behind the doors (export-indoor-cats.js); last, so every earlier zone keeps its bytes
    const { exportIndoorCats } = await import('./export-indoor-cats.js');
    const indoorCats = await exportIndoorCats(FORMAT_VERSION, nameInteractionMaterial, world, world.doors.map((d, i) => measurements.doors[i]?.id ?? null));
    for (const { root: catRoot, zone, triangles: catTriangles, animations: catClips, what } of indoorCats.models) {
      await writeInteractionZone({ root: catRoot, zone, triangles: catTriangles, animations: catClips, what });
    }
    measurements.interaction.indoorCats = indoorCats.rows;
    // #2710: Christmas Eve's guest on the sofa and his gifts (export-santa.js); last, so every earlier zone keeps its bytes
    const { exportSanta } = await import('./export-santa.js');
    const santa = await exportSanta(FORMAT_VERSION, nameInteractionMaterial, world);
    await writeInteractionZone({ root: santa.root, zone: santa.rows.zone, triangles: santa.triangles, what: "Christmas Eve's guest on the sofa, sitting and asleep, and his gift wrapped and opened (src/santa.js, src/santagifts.js)" });
    measurements.interaction.santa = santa.rows;
    // #2937: Miele and the kittens behind the doors; after Santa, so every earlier zone keeps its bytes
    for (const { root: catRoot, zone, triangles: catTriangles, animations: catClips, what } of await indoorCats.extraModels()) {
      await writeInteractionZone({ root: catRoot, zone, triangles: catTriangles, animations: catClips, what });
    }
  }
  if (wanted.includes('utegym')) { // #2686: the outdoor gym (main.js builds it outside buildWorld); last, so every earlier zone keeps its bytes
    const { GYM_ZONE, exportOutdoorGym } = await import('./export-outdoor-gym.js');
    const { root, triangles, rows } = exportOutdoorGym(FORMAT_VERSION, nameInteractionMaterial);
    await writeInteractionZone({ root, zone: GYM_ZONE, triangles, what: 'the outdoor gym at Karpvägen: gravel pad, stations, course and benches with walking collision' });
    measurements.interaction.outdoorGym = rows;
  }
  if (wanted.includes('gard') && wanted.includes('l1007-uteplats')) { // #2873: the courtyard's and the patio's kettle grills; last, so every earlier zone keeps its bytes
    const { GRILL_ZONE, exportGrills } = await import('./export-grill.js');
    const { root, triangles, rows } = await exportGrills(FORMAT_VERSION, nameInteractionMaterial, world, measurements.furnishing.items);
    await writeInteractionZone({ root, zone: GRILL_ZONE, triangles, what: "the courtyard's kettle grill (src/grill.js; the patio's is furniture), lit with E" });
    measurements.interaction.grills = rows;
  }
  if (wanted.includes('l1007') && measurements.interaction.grills) { // #2873: sausages and hot-dog buns for the grills; after them, so every earlier zone keeps its bytes
    const packAt = loose.stored?.find((s) => s.type === 'sausagePack'), bagAt = loose.stored?.find((s) => s.type === 'bunBag');
    const store = (id) => world.lifeStores?.find((s) => s.id === id);
    if (!packAt || !bagAt || !store('fridge') || !store('pantry')) throw Error('Missing L1007 sausage pack, bun bag, fridge or pantry');
    const slots = (...names) => world.lifeStores.filter((s) => names.includes(s.id)).flatMap((s) => s.slots.map((k) => k.position));
    const { SAUSAGE_ZONE, exportSausages } = await import('./export-sausages.js');
    const sausages = await exportSausages({ pack: packAt.id, bag: bagAt.id, packPosition: store('fridge').slots[packAt.slot].position.toArray(),
      bagPosition: store('pantry').slots[bagAt.slot].position.toArray() }, slots('fridge', 'fridgeDrawer'), slots('pantry'),
    FORMAT_VERSION, plainGeometry, nameInteractionMaterial);
    await writeInteractionZone({ root: sausages.root, zone: SAUSAGE_ZONE, triangles: sausages.triangles, what: 'grill sausages and hot-dog buns from the fridge and the pantry' });
    measurements.interaction.sausages = sausages.rows;
  }
  if (wanted.includes('l1007') && measurements.interaction.microwave) { // #2933: the frozen meals for the microwave; last, so every earlier zone keeps its bytes
    const store = (id) => world.lifeStores?.find((s) => s.id === id);
    const boxes = Object.fromEntries(['billysBox', 'gorbysBox', 'iceCreamBox'].map((type) => {
      const s = loose.stored?.find((t) => t.type === type), home = s && store(s.store ?? (type === 'iceCreamBox' ? 'freezerDrawer3' : 'freezerDrawer4'));
      if (!s || !home?.slots[s.slot]) throw Error('Missing the L1007 ' + type + ' or its freezer drawer slot');
      return [type, { id: s.id, position: home.slots[s.slot].position.toArray() }];
    }));
    const freezerSlots = world.lifeStores.filter((s) => s.id.startsWith('freezer')).flatMap((s) => s.slots.map((k) => k.position));
    const { FROZEN_MEALS_ZONE, exportFrozenMeals } = await import('./export-frozen-meals.js');
    const meals = await exportFrozenMeals(boxes, freezerSlots, measurements.interaction.microwave.plates, FORMAT_VERSION, plainGeometry, nameInteractionMaterial);
    await writeInteractionZone({ root: meals.root, zone: FROZEN_MEALS_ZONE, triangles: meals.triangles, what: "Billys pizzas, Gorby's pirogs and ice cream cones from the freezer's boxes" });
    measurements.interaction.frozenMeals = meals.rows;
  }
  if (wanted.includes('l1007') && world.toasterDrawer) { // #2341: the toaster in its drawer by the corner
    const drawerId = interactionNodes.get(world.toasterDrawer.object);
    if (!drawerId) throw Error('Missing the L1007 toaster drawer');
    const { TOASTER_ZONE, exportToaster } = await import('./export-toaster.js');
    const { root, triangles, rows } = await exportToaster(world, drawerId, FORMAT_VERSION, plainGeometry, nameInteractionMaterial);
    await writeInteractionZone({ root, zone: TOASTER_ZONE, triangles, what: 'the toaster in the kitchen drawer' });
    measurements.interaction.toaster = rows;
  }
  if (wanted.includes('l1007') && !loose.error) { // #2341: the bitten stages of the coffee table's fruit; last, so every earlier zone keeps its bytes
    const { FRUIT_ZONE, exportFruit } = await import('./export-fruit.js');
    const fruit = await exportFruit(FORMAT_VERSION, plainGeometry, nameInteractionMaterial);
    await writeInteractionZone({ root: fruit.root, zone: FRUIT_ZONE, triangles: fruit.triangles, what: "the fruit bowl's pieces after each bite" });
    measurements.interaction.fruit = fruit.rows;
  }
  const chickenBird = wanted.includes('l1007') && (await import('./export-home-things.js')).homeThings.chicken;
  if (chickenBird) { // #2341: the pieces off the cooked chicken; last, so every earlier zone keeps its bytes
    const { CHICKEN_PIECES_ZONE, exportChickenPieces } = await import('./export-chicken-pieces.js');
    const chicken = await exportChickenPieces(chickenBird.home.pos, FORMAT_VERSION, plainGeometry, nameInteractionMaterial);
    await writeInteractionZone({ root: chicken.root, zone: CHICKEN_PIECES_ZONE, triangles: chicken.triangles, what: 'the legs, wings and bits of the cooked chicken' });
    measurements.interaction.chickenPieces = chicken.rows;
  }
  if (measurements.interaction.clubhouse) { // #2352: the popcorn cart's moving parts; last, so every earlier zone keeps its bytes
    const { POPCORN_ZONE, exportPopcorn } = await import('./export-popcorn.js');
    const popcorn = await exportPopcorn(FORMAT_VERSION, plainGeometry, nameInteractionMaterial);
    await writeInteractionZone({ root: popcorn.root, zone: POPCORN_ZONE, triangles: popcorn.triangles, what: "the popcorn cart's kernels, glass and tubs" });
    measurements.interaction.popcorn = popcorn.rows;
  }

  return { glbs, measurements, report: { zones: zoneReport, kinds: stats, skipped, lightsError: lightsInfo.error, extraError: extra.error, looseError: loose.error, relief: { materials: [...materials].filter(([, m]) => m.normalMap).map(([key]) => key).sort(), mixed: [...reliefs.mixed].sort() }, atoms: atoms.length, split, unassigned, player: playerReport } };
}

/** GLTFExporter encodes images asynchronously (canvas.toBlob, FileReader) and appends each one's bytes when it is done,
 *  so their order in the binary chunk varies between runs. This puts the image buffer views back in image order (they
 *  are the last views, after all geometry), so two exports of one commit stay byte-identical (#2289). */
/** #2654: what main.js gives OutdoorCats: the cats' ground (cathabitat.js createCatGround), walkable (not water, road or
 *  vehicle lanes) and free (no mapped building, and the visitor's walls on the street level, as for a visitor outdoors). */
async function outdoorCatSite(world) {
  const { createCatGround, catHabitatFree } = await import('../../src/cathabitat.js');
  const { skirtTop } = await import('../../src/edgebackdrop.js');
  const { parkGround } = await import('../../src/surroundings.js');
  const { onRoad, onVehicle } = await import('../../src/roads.js');
  const { Player } = await import('../../src/player.js');
  const ground = createCatGround(parkGround, renderedTerrainY, skirtTop, C.OUTDOOR, C.EDGE_BACKDROP.level);
  const player = new Player(world, new THREE.PerspectiveCamera());
  player.pos.set(C.START.x, 0, C.START.z); // (START: outdoors on the street, so no core, garage or flat walls)
  const margin = C.OUTDOOR_CATS.exploration.footRadius - C.PLAYER.radius;
  return { ground, feet: treeFeet, crowns: aoTrees,
    walkable: (x, z) => ground(x, z) > waterYAt(x, z) + 0.3 && !onRoad(x, z, 0.8) && !onVehicle(x, z, C.OUTDOOR_CATS.exploration.roadMargin),
    free: (x, z) => catHabitatFree(x, z) && player.isFree(x, z, 0, margin) };
}

function canonicalImages(buf) {
  const dv = new DataView(buf), jsonLen = dv.getUint32(12, true);
  const json = JSON.parse(new TextDecoder().decode(new Uint8Array(buf, 20, jsonLen)));
  if (!json.images?.length || buf.byteLength <= 20 + jsonLen) return buf;
  const binLen = dv.getUint32(20 + jsonLen, true), bin = new Uint8Array(buf, 20 + jsonLen + 8, binLen);
  const views = json.images.map((im) => im.bufferView), slots = [...views].sort((x, y) => x - y), mine = new Set(views);
  const start = Math.min(...views.map((v) => json.bufferViews[v].byteOffset ?? 0));
  for (const [i, v] of json.bufferViews.entries()) if (!mine.has(i) && (v.byteOffset ?? 0) + v.byteLength > start) throw new Error('canonicalImages: image bytes are not the last views');
  const pad4 = (n) => (n + 3) & ~3;
  const parts = views.map((v) => { const d = json.bufferViews[v]; return bin.subarray(d.byteOffset ?? 0, (d.byteOffset ?? 0) + d.byteLength); });
  const newViews = json.bufferViews.slice(), out = new Uint8Array(binLen);
  out.set(bin.subarray(0, start));
  let at = start;
  parts.forEach((bytes, k) => {
    newViews[slots[k]] = { ...json.bufferViews[views[k]], byteOffset: at, byteLength: bytes.byteLength };
    json.images[k].bufferView = slots[k];
    out.set(bytes, at); at += pad4(bytes.byteLength);
  });
  if (at > binLen) throw new Error('canonicalImages: images grew');
  json.bufferViews = newViews;
  const raw = new TextEncoder().encode(JSON.stringify(json)), jsonBytes = new Uint8Array(pad4(raw.length)).fill(0x20);
  jsonBytes.set(raw);
  const res = new ArrayBuffer(12 + 8 + jsonBytes.length + 8 + binLen), rv = new DataView(res), ru = new Uint8Array(res);
  rv.setUint32(0, 0x46546c67, true); rv.setUint32(4, 2, true); rv.setUint32(8, res.byteLength, true);
  rv.setUint32(12, jsonBytes.length, true); rv.setUint32(16, 0x4e4f534a, true); ru.set(jsonBytes, 20);
  rv.setUint32(20 + jsonBytes.length, binLen, true); rv.setUint32(24 + jsonBytes.length, 0x004e4942, true); ru.set(out, 28 + jsonBytes.length);
  return res;
}

/** Read every L1007 rug's real flat textile variants after exporting the original GLBs (#2339, #2648).
 * The choices that replace the flat mesh (the living-room rug's Blågrå långlugg, a rug with a picture) and the separate 'pile' surface are
 * exported as geometry of their own by export-rug-pile.js (#2860); `unported` lists any other choice whose flat mesh hid. */
function editableRugs(atoms) {
  const surfaces = [];
  for (const webId of RUG_MATERIAL_IDS) {
    const part = atoms.find(a => a.webId === webId);
    const surface = part?.object.userData.materialSurfaces?.find(row => row.id === 'textile');
    const mesh = part?.object.children.find(child => child.isMesh);
    if (!part || !surface || !mesh) throw Error('Missing rug material surface ' + webId);
    const original = surface.choice, choices = [], unported = [];
    try {
      for (const choice of materialChoices('matta', webId)) {
        if (choice.id === 'original') {
          choices.push({ id: choice.id, name: choice.name, png: null, repeat: null });
          continue;
        }
        if (choice.id === TALL_CHOICE || choice.image) continue; // its own plush or another rug (rugPileZone)
        surface.apply(choice.id);
        const map = mesh.material.map;
        const image = map?.image;
        if (!mesh.visible || !image?.toDataURL) { unported.push(choice.id); continue; } // a long-pile mesh replaced it
        if (surface.choice !== choice.id) throw Error('Missing rug textile ' + choice.id);
        const canvas = document.createElement('canvas');
        canvas.width = image.width; canvas.height = image.height;
        const paint = canvas.getContext('2d');
        if (map.flipY) { // the same row order as GLTFExporter.processImage
          paint.translate(0, canvas.height);
          paint.scale(1, -1);
        }
        paint.drawImage(image, 0, 0);
        const png = canvas.toDataURL('image/png').split(',')[1];
        choices.push({ id: choice.id, name: choice.name, png, repeat: [map.repeat.x, map.repeat.y] });
      }
    } finally {
      surface.apply(original);
    }
    surfaces.push({ id: webId, model: part.id, surface: surface.id, name: part.name ?? null, choices, unported });
  }
  return { version: MATERIAL_VERSION, surfaces,
    source: 'src/furniture.js bindRugMaterials; src/materialcatalog.js materialChoices, RUG_MATERIAL_IDS' };
}

/** #2860: every L1007 surface of the web's `klädsel` catalogue (src/upholstery.js upholsterySurface) with the materials it
 * owns. Its private material clones are found by applying two plain choices and keeping the materials that follow both
 * (plain colours make no textures, so the seeded export sequence is untouched); the original is restored at once. */
function upholsteryOwners(zones, meshes) {
  const out = [], probe = ['upholstery-sand', 'upholstery-olive'].map(id => materialChoices('klädsel').find(c => c.id === id));
  for (const [zone, atoms] of zones) for (const part of atoms) {
    if (!part.webId) continue;
    const surfaces = [];
    part.object.traverse(o => { for (const s of o.userData.materialSurfaces ?? []) if (s.category === 'klädsel') surfaces.push(s); });
    if (!surfaces.length) continue;
    const owned = new Set(), list = [];
    part.object.traverse(o => { if (o.isMesh) for (const m of [o.material].flat()) list.push([o, m]); });
    for (const surface of surfaces) {
      if (!validMaterialChoice(part.webId, surface.id, probe[0].id)) continue; // the web keeps it local too
      const original = surface.choice, follows = new Map();
      const bumpy = new Set(list.map(([, m]) => m).filter((m) => m.bumpMap));
      let smooth = false; // #3096: another fabric than the original takes the relief away too (src/upholstery.js replaceDetails)
      try {
        for (const [k, choice] of probe.entries()) {
          surface.apply(choice.id);
          const want = new THREE.Color(choice.color).getHex();
          for (const [mesh, m] of list) if (m.color?.getHex() === want && !owned.has(m)) follows.set(m, (follows.get(m) ?? []).concat([[mesh, k]]));
          smooth ||= [...follows.keys()].some((m) => bumpy.has(m) && !m.bumpMap);
        }
      } finally { surface.apply(original); }
      const mats = [...follows].filter(([, seen]) => new Set(seen.map(([, k]) => k)).size === probe.length).map(([m]) => m);
      for (const m of mats) owned.add(m);
      const owners = list.filter(([, m]) => mats.includes(m)).map(([mesh]) => mesh);
      for (const mesh of owners) meshes.add(mesh);
      out.push({ part, zone, surface, materials: mats, meshes: owners, smooth });
    }
  }
  return out;
}

/** #2860: the exported rows of upholsteryOwners: each surface's own nodes and material keys, whether its meshes carry the
 * pattern channel, and the `klädsel` catalogue once (plain colours in linear RGB, patterns as the web's canvas, flipped like
 * GLTFExporter, with their repeat per metre of uv1). */
function upholsteryRows(owners, lightsInfo) {
  const surfaces = [];
  for (const { part, zone, surface, materials, meshes, smooth } of owners) {
    const slots = [];
    for (const m of materials) {
      const keys = [...(lightsInfo.materialKeys?.get(m) ?? [])], nodes = [...(lightsInfo.materialNodes?.get(m) ?? [])].sort();
      if (keys.length > 1) throw Error(`Upholstery material of ${part.webId}/${surface.id} has several keys`);
      if (keys.length && nodes.length) slots.push({ key: keys[0], nodes });
    }
    if (!slots.length) continue; // nothing of it is exported (hidden or web-only)
    surfaces.push({ id: part.webId, model: part.id, zone, surface: surface.id, name: surface.name ?? null, piece: part.name ?? null,
      slots, uv1: meshes.every(mesh => !!mesh.geometry.getAttribute('uv1')), ...(smooth ? { smooth } : {}) });
  }
  const choices = [], sample = owners[0]?.surface;
  if (!sample) throw Error('No upholstery surface in the L1007 export');
  const original = sample.choice;
  try {
    for (const choice of materialChoices('klädsel')) {
      if (choice.id === 'original') { choices.push({ id: choice.id, name: choice.name }); continue; }
      const row = { id: choice.id, name: choice.name, color: new THREE.Color(choice.pattern ? '#ffffff' : choice.color).toArray().map(v => Math.round(v * 1e6) / 1e6), png: null, repeat: null };
      if (choice.pattern) {
        sample.apply(choice.id);
        const map = owners[0].materials[0]?.map, image = map?.image;
        if (!image?.toDataURL || map.channel !== 1) throw Error('Missing upholstery pattern ' + choice.id);
        const canvas = document.createElement('canvas');
        canvas.width = image.width; canvas.height = image.height;
        const paint = canvas.getContext('2d');
        if (map.flipY) { paint.translate(0, canvas.height); paint.scale(1, -1); }
        paint.drawImage(image, 0, 0);
        Object.assign(row, { png: canvas.toDataURL('image/png').split(',')[1], repeat: [map.repeat.x, map.repeat.y] });
      }
      choices.push(row);
    }
  } finally { sample.apply(original); }
  return { catalogue: 'klädsel', tile: MATERIAL_LIBRARY.upholsteryTile, choices, surfaces,
    source: 'src/upholstery.js upholsterySurface; src/materialcatalog.js UPHOLSTERY_MATERIAL_CHOICES, validMaterialChoice' };
}

/** #2860: the web's `gardin` catalogue on L1007's curtains (src/curtains.js: one `textile` surface per curtain, keyed by its
 * materialId). Every choice, plain or patterned, is a canvas (fabricMap) on the print's own uv and emissive map, repeated
 * spec.tile / MATERIAL_LIBRARY.curtainTile times per print unit. The canvases are read through the web's own surface and the
 * original is restored at once; the cloth's exported nodes and key come from furnishing.curtains. */
function curtainMaterialRows(list, cloths) {
  const choices = [], surfaces = [];
  const sample = list[0]?.object.userData.materialSurfaces?.[0];
  if (!sample) throw Error('No curtain surface in the L1007 export');
  const original = sample.choice;
  try {
    for (const choice of materialChoices('gardin')) {
      if (choice.id === 'original') { choices.push({ id: choice.id, name: choice.name, png: null }); continue; }
      if (!sample.apply(choice.id)) throw Error('Missing curtain choice ' + choice.id);
      const map = list[0].mat.map, image = map?.image;
      if (!image?.toDataURL || map.channel !== 0 || list[0].mat.emissiveMap !== map) throw Error('Missing curtain canvas ' + choice.id);
      const canvas = document.createElement('canvas');
      canvas.width = image.width; canvas.height = image.height;
      const paint = canvas.getContext('2d');
      if (map.flipY) { paint.translate(0, canvas.height); paint.scale(1, -1); }
      paint.drawImage(image, 0, 0);
      choices.push({ id: choice.id, name: choice.name, png: canvas.toDataURL('image/png').split(',')[1] });
    }
  } finally { sample.apply(original); }
  for (const c of list) {
    const surface = c.object.userData.materialSurfaces?.find(s => s.category === 'gardin');
    const cloth = cloths.find(row => row.id === c.spec.materialId);
    if (!surface || !cloth) throw Error('Missing curtain surface or cloth: ' + c.spec.materialId);
    if (!validMaterialChoice(c.spec.materialId, surface.id, choices[1].id)) continue;
    const r = c.spec.tile / MATERIAL_LIBRARY.curtainTile;
    surfaces.push({ id: c.spec.materialId, surface: surface.id, name: c.spec.name ?? null, room: c.spec.room,
      repeat: [r, r], slots: [{ key: cloth.key, nodes: cloth.nodes }] });
  }
  return { catalogue: 'gardin', choices, surfaces,
    source: 'src/curtains.js Curtain materialSurfaces, fabricMap; src/materialcatalog.js CURTAIN_MATERIAL_CHOICES, CURTAIN_MATERIAL_IDS' };
}

/** Longest side of a texture image in the GLB (#2289): the web's largest canvases are 2048 px. */
const FURNISH_TEXTURE_MAX = 2048;

/** #3095: the soft shade on the floor under every standing piece (src/contactshadow.js), as the web lays it: each rectangle's
 *  centre on the piece's own floor, its two unit axes and half sides, in Unreal's world. A shape that is not shown is left out. */
function contactShadowData(furniture, byZone, seasons) {
  const entries = furniture?.children.find((o) => o.userData.contactShadows)?.userData.entries;
  if (!entries) return null;
  const roots = new Map([...byZone.values()].flat().filter((a) => a.kind === 'furniture').map((a) => [a.object, a]));
  const e = new THREE.Vector3(), rows = [];
  for (const { object, rects, base } of entries) {
    let root = object, shown = true;
    for (; root && !roots.has(root); root = root.parent) shown &&= root.visible; // (the piece itself may be out of season or in store)
    if (!root || !shown) continue;
    object.updateWorldMatrix(true, false);
    const axis = (x, z) => { e.set(x, 0, z).transformDirection(object.matrixWorld); return [r4(e.x), r4(e.z), r4(e.y)]; };
    const seasonal = seasons.get(root);
    rows.push({ id: roots.get(root).id, ...(seasonal ? { seasonal } : {}), rects: shadowRects(rects).map((r) => {
      e.set((r.x0 + r.x1) / 2, base, (r.z0 + r.z1) / 2).applyMatrix4(object.matrixWorld);
      return { centre: webToUnrealRounded([e.x, e.y, e.z]), x: axis(1, 0), y: axis(0, 1), half: [r4(50 * (r.x1 - r.x0)), r4(50 * (r.z1 - r.z0))] };
    }) });
  }
  return rows.length ? { strength: C.CONTACT_SHADOW.strength, soft: r4(100 * C.CONTACT_SHADOW.soft), radius: r4(100 * C.CONTACT_SHADOW.radius), pieces: rows,
    source: 'src/contactshadow.js buildContactShadows, src/config.js CONTACT_SHADOW' } : null;
}

/** #2289: where the web puts every piece of furniture, appliance and lamp (its node's world transform) in Unreal terms,
 *  and every furnishing texture with what it shows and where. Unreal's test (tools/unreal-engine/tests/test_furnishing.py)
 *  checks the imported actors and materials against these. Axes: Unreal local X / Y / Z are the web's local x / z / y. */
function furnishingData(byZone, textures, worldMatrix) {
  const S = (v) => [r4(v.x), r4(v.z), r4(v.y)];
  const items = [];
  const p = new THREE.Vector3(), q = new THREE.Quaternion(), s = new THREE.Vector3(), e = new THREE.Vector3();
  const axes = (quat) => ({ x: S(e.set(1, 0, 0).applyQuaternion(quat)), y: S(e.set(0, 0, 1).applyQuaternion(quat)), z: S(e.set(0, 1, 0).applyQuaternion(quat)) });
  for (const [zone, list] of byZone) for (const a of list) {
    if (!FURNISH_KINDS.has(a.kind)) continue;
    worldMatrix(a).decompose(p, q, s); // (what the GLB node gets)
    items.push({ id: a.id, kind: a.kind, zone, level: a.level, name: a.name ?? null, webId: a.webId ?? null, source: a.source ?? null,
      web: { position: [r4(p.x), r4(p.y), r4(p.z)], quaternion: [r4(q.x), r4(q.y), r4(q.z), r4(q.w)], scale: [r4(s.x), r4(s.y), r4(s.z)] },
      unreal: { location: webToUnrealRounded([p.x, p.y, p.z]), axes: axes(q), scale: [r4(s.x), r4(s.z), r4(s.y)] },
      // #3182: the piece's own footprint rectangles (src/furniture.js userData.footprint, what src/rearrange.js rugFor and
      // rugLiftFor test against a rug) in its Unreal local frame, cm: X = the web's local x, Y = its local z
      ...(a.kind === 'furniture' && a.movable && a.object.userData.footprint?.length ? { footprint: a.object.userData.footprint.map((r) => ({
        x: [r4(100 * r.x0), r4(100 * r.x1)], y: [r4(100 * r.z0), r4(100 * r.z1)] })) } : {}) });
  }
  const box = new THREE.Box3(), c = new THREE.Vector3();
  const list = [...textures.values()].sort((x, y) => x.id.localeCompare(y.id)).map((t) => {
    const img = t.map.image, from = t.kind === 'canvas' ? [...(canvasSources.get(img) ?? [])].sort() : t.file ? [t.file] : [];
    const meshes = [...t.meshes].sort(([x], [y]) => x.localeCompare(y)).map(([id, mesh]) => {
      if (!mesh.geometry.boundingBox) mesh.geometry.computeBoundingBox();
      box.copy(mesh.geometry.boundingBox).applyMatrix4(mesh.matrixWorld).getCenter(c);
      return { id, centre: { web: [r4(c.x), r4(c.y), r4(c.z)], unreal: webToUnrealRounded([c.x, c.y, c.z]) } };
    });
    return { id: t.id, name: t.name, kind: t.kind, file: t.file, images: from, width: img.width ?? null, height: img.height ?? null,
      flipY: t.map.flipY, wrap: [t.map.wrapS, t.map.wrapT], repeat: [r4(t.map.repeat.x), r4(t.map.repeat.y)], offset: [r4(t.map.offset.x), r4(t.map.offset.y)],
      rotation: r4(t.map.rotation), keys: [...t.keys].sort(), nodes: [...t.nodes].sort(), meshes };
  });
  return { kinds: [...FURNISH_KINDS], items, textures: list, maxTextureSize: FURNISH_TEXTURE_MAX,
    note: 'items: each exported furniture/appliance/lamp node, its web world transform and the same in Unreal (location cm; axes = the actor\'s forward/right/up unit vectors; scale X/Y/Z). '
      + 'textures: each base-colour image kept in the GLB (#2289), `images` = the repository files it shows (a canvas: the files drawn into it), the material keys, nodes and mesh nodes (with their world centre) that show it.',
    source: 'tools/unreal-engine/export-scene.js furnishingTexture, furnishingData' };
}

/** #2281: the trees and hedges of the export, for tools/unreal-engine/tests/test_vegetation.py. A tree is a foot of
 *  src/surroundings.js `treeFeet` whose trunk instance (a `tree-trunks|birches <cell>` node, its translation the foot)
 *  is exported (#3585: a grown tree's stands `SITE_TREES.sink` lower); its crown (`tree-crowns <species>`) or lobes (`tree-crowns <cell>` nodes) are those whose centre lies horizontally nearest to its foot
 *  in units of its crown radius (`aoTrees` r), within LOBE_REACH radii. Height = the highest top of the trunk's and its
 *  lobes' boxes (each node's local mesh box through its transform, as Unreal does) above the foot; heightClass =
 *  round(height / TREE_CLASS_M). A hedge is a node of any zone that `isHedge`; its class is
 *  round(box height / HEDGE_CLASS_M). Feet that no zone exported (beyond the terrain) are counted, not listed. */
const LOBE_REACH = 1.5, TREE_CLASS_M = 2, HEDGE_CLASS_M = 0.25;
const HEDGE_NAME = /hedge|boxwood/;
/** A hedge: the object, a parent or its material is named hedge/boxwood (src/patiohedge.js `patio-hedge`, src/boxwood.js). */
function isHedge(o) {
  for (let q = o; q; q = q.parent) if (HEDGE_NAME.test(q.name ?? '')) return true;
  return [o.material ?? []].flat().some((m) => HEDGE_NAME.test(m?.name ?? ''));
}
function vegetationData(roots, hedgeIds, leafKeys, stillLeafKeys, lobeSeeds, perennialColors, outdoorSegments) {
  const P = (v) => ({ web: [r4(v.x), r4(v.y), r4(v.z)], unreal: webToUnrealRounded([v.x, v.y, v.z]) });
  const boxOf = (n) => new THREE.Box3().setFromObject(n);
  const nodes = roots.vegetation.root.children.filter((n) => n.userData.kind !== 'collision-group');
  for (const z of Object.values(roots)) z.root.updateMatrixWorld(true);
  const byWeb = {};
  for (const n of nodes) { const k = (n.userData.name ?? '(unnamed)').replace(/ -?\d+\|-?\d+$/, ''); byWeb[k] = (byWeb[k] ?? 0) + 1; }
  const trunks = nodes.filter((n) => /^tree-(trunks|birches) /.test(n.userData.name ?? '')), SINK = C.SITE_TREES.sink;
  const lobes = nodes.filter((n) => /^tree-crowns /.test(n.userData.name ?? ''));
  const key = (x, z) => `${Math.round(x * 100)}|${Math.round(z * 100)}`;
  const trunkAt = new Map(trunks.map((n) => [key(n.position.x, n.position.z), n]));
  const trees = [], missing = [];
  treeFeet.forEach((f, i) => {
    const t = trunkAt.get(key(f.x, f.z));
    if (!t || Math.abs(t.position.y - f.y) > SINK + 0.01) return missing.push(i);
    trees.push({ foot: f, r: aoTrees[i]?.r ?? 1, trunk: t, top: boxOf(t).max.y, lobes: 0 });
  });
  // #3199: the south backdrop's woodland and big trees (`southTreeFeet`, crown radius `r`); those beyond the drawn terrain are not exported (counted as missing like the site's)
  southTreeFeet.forEach((f, i) => {
    const t = trunkAt.get(key(f.x, f.z));
    if (!t || Math.abs(t.position.y - f.y) > SINK + 0.01) return missing.push(`south ${i}`);
    trees.push({ foot: f, r: f.r ?? 1, trunk: t, top: boxOf(t).max.y, lobes: 0, backdrop: true }); // (the birds' trees are the site's own: build_audio.py, bird_song.py)
  });
  let loose = 0;
  for (const l of lobes) {
    let best = null, bd = LOBE_REACH;
    for (const t of trees) { const d = Math.hypot(l.position.x - t.foot.x, l.position.z - t.foot.z) / t.r; if (d < bd) { bd = d; best = t; } }
    if (!best) { loose++; continue; }
    best.lobes++; best.top = Math.max(best.top, boxOf(l).max.y);
  }
  const hedges = [];
  for (const [zone, { root }] of Object.entries(roots)) for (const n of root.children) {
    if (!hedgeIds.has(n.userData.id)) continue;
    const b = boxOf(n), c = b.getCenter(new THREE.Vector3()), h = b.max.y - b.min.y;
    hedges.push({ id: n.userData.id, zone, name: n.userData.name, centre: P(c), size: [r4(b.max.x - b.min.x), r4(h), r4(b.max.z - b.min.z)],
      height: r4(h), heightClass: Math.round(h / HEDGE_CLASS_M), collision: hedgeBoxes(b, outdoorSegments) });
  }
  const unboxed = hedges.filter((h) => !h.collision.length).map((h) => h.id);
  if (unboxed.length) throw new Error(`hedges without a web collision rectangle: ${unboxed.join(', ')}`);
  return {
    source: 'tools/unreal-engine/export-scene.js vegetationData; src/surroundings.js treeFeet, aoTrees, southTreeFeet (trees, #3199), hedge/boxwood nodes',
    lobeReach: LOBE_REACH, treeClassM: TREE_CLASS_M, hedgeClassM: HEDGE_CLASS_M, byWebName: byWeb, look: vegetationLook(leafKeys, stillLeafKeys),
    seeds: vegetationSeeds(roots.vegetation.root, lobeSeeds),
    perennialColors: Object.fromEntries([...perennialColors].sort(([a], [b]) => a.localeCompare(b))),
    notExported: { trees: missing.length, why: 'their foot lies beyond the drawn terrain (SITE.backgroundGround): no zone takes them' },
    looseLobes: loose,
    trunkCollision: trunkCollision(),
    trees: trees.map((t) => { const h = t.top - t.foot.y; return { id: t.trunk.userData.id, kind: t.foot.kind, foot: P(t.trunk.position),
      crownR: r4(t.r), lobes: t.lobes, height: r4(h), heightClass: Math.round(h / TREE_CLASS_M), blocks: trunkBlocks(t.foot), ...(t.backdrop && { backdrop: true }) }; }),
    hedges,
  };
}

/** The texels' own hash (not the PNG's bytes, which depend on the browser's encoder): what the Unreal textures and the
 *  materials' spec hashes follow (#2433). */
const bytesHash = (bytes) => hash53(Array.from(bytes, (v) => String.fromCharCode(v)).join(''));

/** An 8-bit grey (one channel per texel, row 0 first) or RGBA byte array as a base64 PNG, through a canvas (lossless). */
function pngBase64(bytes, width, height, channels) {
  const canvas = document.createElement('canvas');
  canvas.width = width; canvas.height = height;
  const g = canvas.getContext('2d'), img = g.createImageData(width, height);
  for (let i = 0; i < width * height; i++) for (let c = 0; c < 4; c++) img.data[i * 4 + c] = c === 3 && channels === 1 ? 255 : bytes[i * channels + (channels === 1 ? 0 : c)];
  g.putImageData(img, 0, 0);
  return canvas.toDataURL('image/png').split(',')[1];
}

/** #2521: the stairwells' fragment detail (src/stairdaylight.js): its numbers and the seeded RGBA texture (r fine grain,
 *  g broad patches) as a lossless PNG with its texel hash. */
function stairDetail() {
  const S = C.STAIR_DAYLIGHT, t = detailTexture(S.texSize), data = t.image.data;
  t.dispose();
  return { amount: S.detailAmount, wearHeight: S.wearHeight, wearHalf: S.wearHalf, wearAmount: S.wearAmount, polish: S.polish,
    scale: [...S.scale], minLevel: S.minLevel, size: S.texSize, hash: bytesHash(data), png: pngBase64(data, S.texSize, S.texSize, 4) };
}

/** #2433: the fallen autumn leaves (src/leaflitter.js, LEAF_LITTER): the density map the web bakes over WALK from the
 *  site crowns (aoTrees) and the road kerbs, as a grey PNG (row j = z0 + j cell, column i = x0 + i cell), and the numbers
 *  its ground patch draws with: the share by month (0 in the snow months, as litterAmount without real weather), each
 *  month's [fresh, old] tones as linear RGB, the per-surface share (`kinds`), the leaf grids and the far-tint mulch. */
function leafLitterData() {
  const L = C.LEAF_LITTER, density = bakeLitterDensity({ trees: aoTrees, roads: litterRoads(C.SITE.roads, roadSamples), P: L });
  const tone = (h) => new THREE.Color().setHex(h).toArray().map(r4);
  const month = (m) => (C.SEASON.snowMonths.includes(m) ? 0 : L.months[m] ?? 0);
  return {
    source: 'src/leaflitter.js bakeLitterDensity, litterRoads, litterGLSL; src/config.js LEAF_LITTER; src/surroundings.js aoTrees',
    months: Array.from({ length: 12 }, (_, i) => month(i + 1)),
    fresh: Array.from({ length: 12 }, (_, i) => tone(L.colors[i + 1]?.[0] ?? 0)),
    old: Array.from({ length: 12 }, (_, i) => tone(L.colors[i + 1]?.[1] ?? 0)),
    kinds: { ...L.kinds }, cells: [...L.cells], len: [...L.len], wide: L.wide, aa: [...L.aa], mulch: [...L.mulch], rough: L.rough,
    share: r4(leafShare(L)),
    density: { box: { x0: density.box.x0, x1: density.box.x1, z0: density.box.z0, z1: density.box.z1 }, cell: L.cell,
      width: density.nx, height: density.nz, hash: bytesHash(density.data), png: pngBase64(density.data, density.nx, density.nz, 1) },
  };
}

/** #2782: the snow shelter map (src/snowground.js shelterData, as main.js buildSnowShelter builds it on desktops): R the
 *  shelter under the registered crowns and along the houses' north faces (weather.boxes), G the plough ridge along the
 *  road edges, as a lossless RGBA PNG (row j = z0 + j cell, column i = x0 + i cell) with its texel hash and box. */
function snowShelterData() {
  const M = C.SNOW_COVER.shelterMap, n = M.size, x0 = M.centre[0] - M.extent, z0 = M.centre[1] - M.extent;
  const data = shelterData({ trees: registeredTrees(), boxes: weatherBoxes(), roadAt: (x, z) => roadFrameAt(x, z) }, M);
  return { source: 'src/snowground.js shelterData (buildSnowShelter); src/config.js SNOW_COVER.shelterMap',
    box: { x0, z0, x1: x0 + 2 * M.extent, z1: z0 + 2 * M.extent }, size: n, hash: bytesHash(data), png: pngBase64(data, n, n, 4) };
}

/** #2433: the shared gravel map (src/gravelsurface.js gravelData, GRAVEL_SURFACE): its sRGB colour and its linear
 *  relief (R) / roughness (G) tiles as PNGs, `tile` m each in world-metre UVs, and the numbers the web's shader adds. */
function gravelSurfaceData() {
  const G = C.GRAVEL_SURFACE, { color, surface, width, height } = gravelData(G);
  return {
    source: 'src/gravelsurface.js gravelData, gravelMaterial, gravelColor; src/config.js GRAVEL_SURFACE',
    tile: G.tile, mean: G.mean, depth: G.depth, roughness: [...G.roughness], broadStrength: G.broadStrength, broadScale: [...G.broadScale],
    size: width, colorHash: bytesHash(color), surfaceHash: bytesHash(surface),
    colorPng: pngBase64(color, width, height, 4), surfacePng: pngBase64(surface, width, height, 4),
  };
}

/** #2882, #2883: the rectangles the web stops the walker at for one hedge, as boxes. The web collides with the hedge's
 *  plan rectangle (src/world.js rectSegments(site.hedge), src/exterior.js the neighbours' patio hedges, src/boxwood.js
 *  the entrance hedge's runs: four segments each, pushed in a row onto world.levels[0].segments), not with the rounded,
 *  dented mesh; Unreal blocks with these boxes (build_vegetation.py), so its corners and the entrance runs match. A
 *  rectangle belongs to the hedge whose box holds it (15 cm slack: the mesh is narrowed inside the rectangle). The box
 *  runs from the hedge's foot to its top; `webTop` is the segment's own top (src/player.js `clears`) where it has one. */
const HEDGE_RECT_SLACK = 0.15;
function hedgeBoxes(b, segments) {
  const boxes = [], eq = (a, c) => Math.abs(a - c) < 1e-6;
  for (let i = 0; i + 3 < segments.length; i++) {
    const [s0, s1, s2, s3] = segments.slice(i, i + 4);
    const [x0, z0, x1] = s0, z1 = s1[3];
    if (!(eq(s0[1], z0) && eq(s0[3], z0) && eq(s1[0], x1) && eq(s1[1], z0) && eq(s1[2], x1) && eq(s2[0], x1) && eq(s2[1], z1)
      && eq(s2[2], x0) && eq(s2[3], z1) && eq(s3[0], x0) && eq(s3[1], z1) && eq(s3[2], x0) && eq(s3[3], z0)) || eq(x0, x1) || eq(z0, z1)) continue;
    const r = { x0: Math.min(x0, x1), x1: Math.max(x0, x1), z0: Math.min(z0, z1), z1: Math.max(z0, z1) }, k = HEDGE_RECT_SLACK;
    if (r.x0 < b.min.x - k || r.x1 > b.max.x + k || r.z0 < b.min.z - k || r.z1 > b.max.z + k) continue;
    const box = { x0: r4(r.x0), x1: r4(r.x1), z0: r4(r.z0), z1: r4(r.z1), y0: r4(b.min.y), y1: r4(b.max.y) };
    if (s0.length > 4) box.webTop = r4(Math.max(s0[4], s1[4], s2[4], s3[4]));
    box.unreal = { centre: webToUnrealRounded([(r.x0 + r.x1) / 2, (b.min.y + b.max.y) / 2, (r.z0 + r.z1) / 2]),
      size: webToUnrealRounded([r.x1 - r.x0, b.max.y - b.min.y, r.z1 - r.z0]) };
    boxes.push(box);
    i += 3;
  }
  return boxes;
}

/** #2308: how the web stops the walker at a trunk (src/farwalk.js): outside the home block (OUTDOOR) and within WALK,
 *  a diamond with half-width WALK.trunk[kind] (else .tree) round the foot; trunks inside the home block do not block. */
function trunkCollision() {
  return { source: 'src/farwalk.js farSegments (trunks); src/config.js WALK.trunk, OUTDOOR, WALK', shape: 'diamond',
    halfWidth: { ...C.WALK.trunk }, defaultKind: 'tree', homeBlock: { ...C.OUTDOOR },
    walk: { x0: C.WALK.x0, x1: C.WALK.x1, z0: C.WALK.z0, z1: C.WALK.z1 } };
}

/** The half-width (m) of the diamond the web blocks the walker with at this foot, or null where it does not block. */
function trunkBlocks(f) {
  const O = C.OUTDOOR, W = C.WALK, r = W.trunk[f.kind] ?? W.trunk.tree;
  if (f.x > O.x0 && f.x < O.x1 && f.z > O.z0 && f.z < O.z1) return null;
  if (f.x + r < W.x0 || f.x - r > W.x1 || f.z + r < W.z0 || f.z - r > W.z1) return null;
  return r;
}

/** #2281: what the export's plain materials lose on the leaves: the crowns' colour comes per instance from the season
 *  (src/seasons.js applySeason: SEASON.trees[month] in HSL, each tree's own r1..r3 moving hue ±0.02, saturation ±0.075 and
 *  light ±0.05), and they sway in the vertex shader (src/sitewind.js, SITE_WIND). The export's month (fixed date) gives
 *  the darkest and lightest summer leaf colour; the builder's leaf material picks between them per instance. */
function vegetationLook(leafKeys, stillLeafKeys) {
  const month = new Date().getMonth() + 1, [h, sat, l, leaves] = C.SEASON.trees[month];
  const hsl = (dh, ds, dl) => '#' + new THREE.Color().setHSL(h + dh, sat + ds, l + dl).getHexString();
  const W = C.SITE_WIND;
  return { month, leafKeys, stillLeafKeys, months: C.SEASON.trees, blossomMonths: C.SEASON.blossomMonths, leaves, leafDark: hsl(-0.02, -0.075, -0.05), leafLight: hsl(0.02, 0.075, 0.05),
    atlasTint: leafAtlasTint(), atlasMask: leafAtlasMask(),
    trees: treeLook((pixels, size) => ({ size, hash: bytesHash(pixels), png: pngBase64(pixels, size, size, 4) })), // #3585
    source: 'src/config.js SEASON.trees, SITE_WIND, WIND.power; src/seasons.js applySeason; src/sitewind.js and windsim.js',
    wind: { power: C.WIND.power, dir: W.dir, amp: W.crown.amp, freq: W.crown.freq, flutter: W.crown.flutter, flutterFreq: W.crown.flutterFreq, flutterCap: W.crown.flutterCap,
      gustFreq: W.gust.freq, gustDepth: W.gust.depth, phase: W.phase, maxDisplacement: W.maxDisplacement } };
}

/** #2432: src/seasons.js colours and sizes every crown lobe and vine from its tree's own seeds (r1 hue, r2 saturation and leaf
 *  size, r3 lightness, r4 blossom; one tree, one colour). The vegetation zone's lobe and vine nodes by id, sorted. */
function vegetationSeeds(root, lobeSeeds) {
  const ids = [];
  root.traverse((n) => { if (lobeSeeds.has(n.userData?.id)) ids.push(n.userData.id); });
  return Object.fromEntries(ids.sort().map((id) => [id, lobeSeeds.get(id)]));
}

/** #2432: the mean tint of the leaf atlas (src/foliage.js leafAtlas: a linear grey-green mask, NoColorSpace, that multiplies
 *  the instance colour) over the texels that survive the cut-out (alpha >= FOLIAGE.alphaTest), separately for the leaf-cluster
 *  cards (cells 0-2) and the opaque core (cell 3: u > 0.5, v < 0.5; the texture's first row is v = 0). The atlas is a canvas
 *  and does not travel; Unreal multiplies its crown colour by these two means. */
function leafAtlasTint() {
  const { data, width: S } = leafAtlas().image, cut = C.FOLIAGE.alphaTest * 255;
  const sums = { cards: [0, 0, 0, 0], core: [0, 0, 0, 0] };
  for (let y = 0; y < S; y++) for (let x = 0; x < S; x++) {
    const i = (y * S + x) * 4;
    if (data[i + 3] < cut) continue;
    const s = x >= S / 2 && y < S / 2 ? sums.core : sums.cards;
    s[0] += data[i]; s[1] += data[i + 1]; s[2] += data[i + 2]; s[3]++;
  }
  const mean = (s) => s.slice(0, 3).map((v) => r4(v / s[3] / 255));
  return { cards: mean(sums.cards), core: mean(sums.core), size: S, source: 'src/foliage.js leafAtlas (mean of the texels kept by FOLIAGE.alphaTest)' };
}

/** Keep the source texture's row 0 at UV v = 0, including the lower-right core's holes. Store alpha in an
 * opaque grayscale PNG so canvas encoding does not premultiply the mask. */
function leafAtlasMask() {
  const { data, width: size } = leafAtlas().image;
  const alpha = Uint8Array.from({ length: size * size }, (_, i) => data[4 * i + 3]);
  return { size, alphaTest: C.FOLIAGE.alphaTest, hash: bytesHash(alpha), png: pngBase64(alpha, size, size, 1) };
}

/** Simple collision boxes (kind `collision`): the full-height wall rectangles the web collides with and sees through
 *  (world.levels[i].wallRects), and the floor plates (Övre plan's around the stair opening). One shared unit cube,
 *  scaled per node. */
function addCollision(root, world, zoneId, W, D, unique) {
  const group = new THREE.Group(); group.name = `${zoneId}__collision`;
  group.userData = { id: group.name, kind: 'collision-group', zone: zoneId };
  const cube = new THREE.BoxGeometry(1, 1, 1);
  const mat = new THREE.MeshStandardMaterial({ name: 'collision', color: 0xff00ff });
  let n = 0;
  const add = (r, level, source) => {
    const m = new THREE.Mesh(cube, mat);
    m.position.set((r.x0 + r.x1) / 2, (r.y0 + r.y1) / 2, (r.z0 + r.z1) / 2);
    m.scale.set(r.x1 - r.x0, r.y1 - r.y0, r.z1 - r.z0);
    m.name = unique(`col_l${level}_${tag('x', m.position.x)}_${tag('z', m.position.z)}_${tag('y', m.position.y)}`);
    m.userData = { id: m.name, kind: 'collision', zone: zoneId, level, source, name: null, webId: null, materialKeys: ['collision'],
      box: { x0: r4(r.x0), x1: r4(r.x1), y0: r4(r.y0), y1: r4(r.y1), z0: r4(r.z0), z1: r4(r.z1) } };
    group.add(m); n++;
  };
  world.levels.forEach((l, li) => (l.wallRects ?? []).forEach((r, i) => add(r, li, `world.levels[${li}].wallRects[${i}]`)));
  add({ x0: 0, x1: W, z0: 0, z1: D, y0: C.LEVELS[0].floor - 0.2, y1: C.LEVELS[0].floor }, 0, 'plan floor (Entréplan)');
  const hole = world.openings?.slab?.hole ?? C.STAIR.hole, y0 = C.LEVELS[0].floor + C.LEVELS[0].ceiling, y1 = C.LEVELS[1].floor;
  for (const r of [{ x0: 0, x1: W, z0: 0, z1: hole.z0 }, { x0: 0, x1: W, z0: hole.z1, z1: D }, { x0: 0, x1: hole.x0, z0: hole.z0, z1: hole.z1 },
    { x0: hole.x1, x1: W, z0: hole.z0, z1: hole.z1 }]) if (r.x1 - r.x0 > 0.01 && r.z1 - r.z0 > 0.01) add({ ...r, y0, y1 }, 1, 'plan floor (Övre plan) minus world.openings.slab.hole');
  root.add(group);
  return n * 12;
}

/** The position-test fixture: 10 cm cubes on known points and 1 m arrows north and east (phase B compares their
 *  positions after the Unreal import with `fixture` in measurements.json). */
export function fixturePoints(W, D) {
  return [
    { id: 'fixture_corner_nw', name: 'L1007 NW outer corner', web: [0, 0, 0] },
    { id: 'fixture_corner_ne', name: 'L1007 NE outer corner', web: [W, 0, 0] },
    { id: 'fixture_corner_se', name: 'L1007 SE outer corner', web: [W, 0, D] },
    { id: 'fixture_corner_sw', name: 'L1007 SW outer corner', web: [0, 0, D] },
    { id: 'fixture_stair_foot', name: 'stair foot (west end of flight A)', web: [C.STAIR.aX0, 0, (C.STAIR.aZ[0] + C.STAIR.aZ[1]) / 2] },
    { id: 'fixture_start_eye', name: 'START at eye height', web: [C.START.x, C.PLAYER.eye, C.START.z] },
    { id: 'fixture_ovre_plan', name: 'Övre plan floor over the hall', web: [1.2, C.LEVELS[1].floor, 1.2] },
  ];
}
function fixtureScene(W, D, unique) {
  const root = new THREE.Group(); root.name = 'fixture';
  root.userData = { id: 'fixture', kind: 'zone', zone: 'fixture', formatVersion: FORMAT_VERSION };
  const cube = new THREE.BoxGeometry(0.1, 0.1, 0.1), mat = new THREE.MeshStandardMaterial({ name: 'fixture', color: 0xffcc00 });
  for (const p of fixturePoints(W, D)) {
    const m = new THREE.Mesh(cube, mat); m.position.set(...p.web); m.name = unique(p.id);
    m.userData = { id: m.name, kind: 'fixture', zone: 'fixture', level: levelOf(p.web[1]), source: 'tools/unreal-engine/export-scene.js fixturePoints', name: p.name, webId: null, materialKeys: ['fixture'] };
    root.add(m);
  }
  // arrows: a 1 m bar from the origin, 0.5 m up, with a head cube at the tip (the bar's +z end in local space)
  for (const [id, dir, yaw] of [['fixture_arrow_north', [0, 0, -1], Math.PI], ['fixture_arrow_east', [1, 0, 0], Math.PI / 2]]) {
    const g = new THREE.Group(); g.name = unique(id); g.position.set(0, 0.5, 0); g.rotation.y = yaw;
    const bar = new THREE.Mesh(new THREE.BoxGeometry(0.04, 0.04, 1).translate(0, 0, 0.5), mat), head = new THREE.Mesh(new THREE.BoxGeometry(0.12, 0.12, 0.12).translate(0, 0, 1), mat);
    bar.name = `${g.name}__1`; head.name = `${g.name}__2`;
    bar.userData = { id: bar.name, kind: 'part', parent: g.name }; head.userData = { id: head.name, kind: 'part', parent: g.name };
    g.add(bar, head);
    g.userData = { id: g.name, kind: 'fixture', zone: 'fixture', level: 0, source: 'tools/unreal-engine/export-scene.js fixtureScene', name: id.replace('fixture_arrow_', '') + ' arrow', webId: null, materialKeys: ['fixture'], direction: dir };
    root.add(g);
  }
  return root;
}

function measurementData({ world, planCopy, W, D, byZone, lightsInfo, seasons, materialTable, commit, ZONES, wanted, lifts, coreDoors = [], garage = null, storage, visitStorage, visitLights, interactionNodes, holdables = [], secretary = null }) {
  const P = (x, y, z) => ({ web: [r4(x), r4(y), r4(z)], unreal: webToUnrealRounded([x, y, z]) });
  const atomOf = new Map();
  for (const list of byZone.values()) for (const a of list) if (a.instance === undefined) atomOf.set(a.object, a);
  const storageRows = wanted.includes('l1007') ? storageMotion(storage, interactionNodes, (mesh) => !webOnly(mesh), P) : undefined;
  const startFeet = groundY(C.START.x, C.START.z);
  const doors = world.doors.map((d, i) => {
    const a = atomOf.get(d.object), y0 = d.object.position.y;
    const base = { id: a?.id ?? null, zone: a?.zone ?? null, kind: d.kind, level: levelOf(y0 + 0.05), source: a?.source ?? `world.doors[${i}]`, name: d.name ?? null };
    if (d.kind === 'swing') return { ...base, hinge: P(d.hinge[0], y0, d.hinge[1]), width: r4(d.len), height: C.DOOR_HEIGHT,
      closed: { webRotationY: r4(d.closedAngle), unrealYaw: roundCm(webRotationYToUnrealYaw(d.closedAngle)) },
      open: { webRotationY: r4(d.openAngle), unrealYaw: roundCm(webRotationYToUnrealYaw(d.openAngle)) } };
    const b = new THREE.Box3().setFromObject(d.object), c = b.getCenter(new THREE.Vector3());
    return { ...base, centre: P(c.x, c.y, c.z), size: [r4(b.max.x - b.min.x), r4(b.max.y - b.min.y), r4(b.max.z - b.min.z)] };
  });
  const windows = [];
  planCopy.floors.forEach((f, li) => f.windows.forEach((w, i) => {
    const facade = w.z0 < D / 2 ? 'north' : 'south', cx = (w.x0 + w.x1) / 2;
    const si = C.WINDOWS.map((s, k) => ({ s, k })).filter(({ s }) => s.level === li && s.facade === facade).sort((a, b) => Math.abs(a.s.x - cx) - Math.abs(b.s.x - cx))[0];
    const s = si?.s ?? {};
    const src = `data/plan.json#/floors/${li}/windows/${i}`;
    const ids = [...atomOf.values()].filter((a) => a.kind === 'window' && a.source === src).map((a) => a.id).sort();
    windows.push({ ids, level: li, facade, source: src, spec: si ? `src/config.js#WINDOWS[${si.k}]` : null,
      rect: { x0: r4(w.x0), x1: r4(w.x1), z0: r4(w.z0), z1: r4(w.z1) }, width: s.width ?? null,
      sill: s.sill ?? null, head: s.head ?? null, transom: s.transom ?? null, opens: s.opens ?? null, maxDeg: s.max ?? null,
      floorY: C.LEVELS[li].floor });
  }));
  interactionData({ world, doors, windows, atomOf, lightsInfo, P });
  doors.push(...entranceDoors({ coreDoors, garage, byZone, atomOf, P }));
  doors.push(...visitDoors({ units: world.units, atomOf, P }));
  const carry = carryData({ holdables, world, atomOf, P, interactionNodes });
  const lights = [];
  const stairProfiles = lightsInfo.stairLight?.profiles;
  const atomAbove = (o) => { for (; o; o = o.parent) if (atomOf.has(o)) return atomOf.get(o); return null; };
  for (const l of world.lamps ?? []) {
    const a = atomAbove(l.object), p = l.object.getWorldPosition(new THREE.Vector3());
    // #2307: the small lamp's pool light(s) as src/lights.js FloorLamp builds them (LIGHTING.floorLamp under each anchor's
    // or the spec's `light`); several anchors (the bench light's strip) are summed into one intensity for one Unreal light.
    // `auto`: it follows the dusk (Lights.updateAuto) unless its spec says `auto: false`.
    const pools = (l.anchors ?? [{ light: l.light }]).map((x) => ({ ...C.LIGHTING.floorLamp, ...(x.light ?? {}) }));
    const hex = (c) => (typeof c === 'number' ? '#' + c.toString(16).padStart(6, '0') : null);
    // FloorLamp places some emitters in front of a fitting (the display cabinet's is 40 cm in front of its spots).
    // Keep the fitting's origin for stable IDs. A single web light supplies its exact world-space emitter position.
    const anchors = l.lamp?.room.lamps;
    const emitter = anchors?.length === 1 ? anchors[0].pos : null;
    const stairVisibility = anchors?.map(anchor => stairProfiles?.get(anchor));
    // A merged light represents every anchor. Retain unfiltered anchors at full weight when some fall outside the stair's range.
    const profile = stairVisibility?.some(Boolean) ? stairVisibility.map((row, i) => row ?? { weight: anchors[i].intensity }) : null;
    const position = emitter ? P(emitter.x, emitter.y, emitter.z) : P(p.x, p.y + (l.height ?? 0), p.z);
    const row = { id: a?.id ?? null, kind: 'lamp', name: l.name ?? null, level: l.level ?? levelOf(p.y), room: l.room ?? null,
      objectPosition: P(p.x, p.y, p.z), position, ...(profile ? { stairVisibility: profile } : {}), seasonal: seasons.get(a?.object),
      intensity: r4(pools.reduce((sum, x) => sum + (x.intensity ?? 0), 0)), distance: pools[0].range ?? null, color: hex(pools[0].color), auto: l.auto !== false };
    const floor = l.lamp, shade = l.shade, shadeKeys = lightsInfo.materialKeys?.get(shade);
    if (a && floor && shade?.emissive && shadeKeys?.size) {
      // Call the source behaviour, after export materials have been cloned. Restore the complete
      // live fade state (and its glow surfaces), so measuring the endpoints never changes the snapshot.
      const on = floor.room.on, k = floor.k;
      let idle, lit;
      try {
        floor.set(false); idle = shade.emissiveIntensity;
        floor.set(true); lit = shade.emissiveIntensity;
      } finally {
        floor.room.on = on; floor.k = k; floor.show();
      }
      const keys = [...shadeKeys].filter(key => materialTable[key]?.emissive && !materialTable[key]?.unlit).sort();
      const nodes = [...(lightsInfo.materialNodes?.get(shade) ?? [])].filter(id => id === a.id || id.startsWith(a.id + '__')).sort();
      if (keys.length && nodes.length) row.sourceEmissive = { node: a.id, nodes, keys, colour: shade.emissive.toArray(), idle, lit,
        source: 'src/lights.js#FloorLamp.show' };
    }
    if (wanted.includes('l1007') && l.cabinetDoorMaterial) {
      // BESTÅ's real switchable additive fans are renderer surfaces, so they stay out of the collision GLB.
      // Preserve their positions, original canvas UVs and linear tint for the native furnishing material.
      const fans = [], map = l.glows[0].map;
      l.object.parent.traverse(mesh => {
        if (!mesh.isMesh || !l.glows.includes(mesh.material)) return;
        const m = mesh.material, uv = mesh.geometry.attributes.uv, position = mesh.geometry.attributes.position;
        if (m.map !== map || m.blending !== THREE.AdditiveBlending || uv.count !== 4)
          throw Error('Unexpected display-cabinet light surface');
        const corners = {};
        for (let i = 0; i < 4; i++) {
          const point = mesh.localToWorld(new THREE.Vector3().fromBufferAttribute(position, i));
          // CanvasTexture.flipY makes UV (0,1) the top-left of the original PNG.
          corners[`${uv.getX(i)},${1 - uv.getY(i)}`] = webToUnrealRounded(point.toArray());
        }
        fans.push({ corners, opacity: m.userData.on, colour: m.color.toArray() });
      });
      if (fans.length !== 5) throw Error('Missing display-cabinet light fans');
      row.cabinetWashes = { fans, veneerKey: materialInfo(l.cabinetDoorMaterial).key, maskPng: map.image.toDataURL('image/png').split(',')[1] };
    }
    lights.push(row);
    for (const anchor of anchors ?? []) lightsInfo.exportedPoolLamps?.set(anchor, row);
    lightsInfo.exportedFloorRooms?.set(row, lightsInfo.floorRooms.get(l));
  }
  for (const l of lightsInfo.lamps) {
    const row = { id: null, kind: 'room', name: null, level: l.level, room: l.room, position: P(l.pos.x, l.pos.y, l.pos.z),
      intensity: l.intensity, distance: l.distance, color: l.color, ...(l.stairVisibility ? { stairVisibility: [l.stairVisibility] } : {}), ...(l.beams ? { beams: l.beams } : {}) };
    lights.push(row);
    lightsInfo.exportedPoolLamps?.set(l.poolLamp, row);
  }
  const visitVis = visitLights?.wash?.uniforms.uLampVisV.value.image;
  for (const [i, room] of (visitLights?.rooms ?? []).entries()) {
    const { lamp, unit, level, name } = room;
    // #2634: the visit lamp's light is only the web's shader wash (src/lampwash.js): unshadowed Lambert, no specular,
    // inside its flat's box and its plan visibility polygon (walls, closed doors, the flat's outer faces), on its own
    // level. Export that polygon, the box and the level split for the Unreal light function (stair_lamp.py); #2732 can
    // give L1007's lamps the same row.
    const { wash } = visitLights;
    if (wash.entries[i]?.owner !== room) throw Error(`Visit lamp wash order differs at ${unit.id} ${name}`);
    const at = (2 * wash.n + i) * 4, box = visitLights.boxOf.get(unit);
    const washVisibility = { bounds: [[box.x0, box.z0, box.y0, box.x1, box.z1, box.y1].map(r4)], outside: 0,
      profiles: [{ origin: Array.from(wash.data.slice(at, at + 2), r4), level, split: r4(wash.data[at + 3]),
        viewerSplit: r4(wash.data[at + 3]), canPool: false, weight: 1,
        rays: Array.from(visitVis.data.slice(i * visitVis.width, (i + 1) * visitVis.width), r => Math.round(r * 1000) / 1000) }],
      source: 'src/visitlights.js, src/lampwash.js#chunks' };
    const fixture = atomOf.get(visitLights.fixtures.get(room));
    if (!fixture) throw Error(`Missing fixture in ${unit.id} ${name}`);
    const shade = visitLights.shade;
    const keys = [...(lightsInfo.materialKeys?.get(shade) ?? [])].filter(key => materialTable[key]?.emissive);
    const nodes = [...(lightsInfo.materialNodes?.get(shade) ?? [])].filter(id => id.startsWith(fixture.id + '__'));
    if (!keys.length || nodes.length !== 1) throw Error(`Missing glow material in ${fixture.id}`);
    lights.push({ id: fixture.id, kind: 'room', unit: unit.id, name: null, level, room: name,
      position: P(...lamp.pos), intensity: lamp.intensity, distance: lamp.range, color: hex(new THREE.Color(lamp.color)), washVisibility,
      sourceEmissive: { node: fixture.id, nodes, keys, colour: shade.emissive.toArray(),
        idle: 0, lit: C.VISIT_LIGHTS.glow.intensity, source: 'src/visitlights.js#fittingMaterial' } });
  }
  for (const [index, l] of (lightsInfo.patioStrings ?? []).entries()) {
    const { on, off, fade, bulbIdle, bulbBoost } = C.PATIO.stringLights;
    lights.push({ id: null, kind: 'lamp', name: 'ljusslingan', room: null, level: l.level, auto: true,
      patioDusk: { on, off, fade }, ...(index === 0 ? { patioBulbs: { idle: bulbIdle, boost: bulbBoost, toneMapped: lightsInfo.patioBulb.toneMapped } } : {}),
      position: P(l.pos.x, l.pos.y, l.pos.z), intensity: l.intensity, distance: l.range, color: '#' + l.color.toString(16).padStart(6, '0') });
  }
  // #2283: a light without an exported object (a room's ceiling light point, a lamp whose object is not a node) gets a
  // stable id of its own from kind, name or room, level and plan position, so Unreal's light actors and #2285's
  // switches share it. Lamps on an exported object keep that object's id.
  const lightIds = new Set(lights.map((l) => l.id).filter(Boolean));
  for (const l of lights) {
    if (l.id) continue;
    const [x, , z] = (l.objectPosition ?? l.position).web, base = `${l.kind}_${slug(l.name ?? l.room) || 'light'}_l${l.level}_${tag('x', x)}_${tag('z', z)}`;
    let id = base, n = 2;
    while (lightIds.has(id)) id = `${base}_${n++}`;
    lightIds.add(id); l.id = id;
  }
  return {
    formatVersion: FORMAT_VERSION,
    kind: 'lunden-measurements',
    sourceCommit: commit,
    units: { web: 'm', unreal: 'cm', angles: 'deg unless the field says rad (webRotationY)' },
    axes: { web: 'x = east, y = up, z = south (north = -z), right-handed', unreal: 'X = 100*x (east), Y = 100*z (south), Z = 100*y (up), left-handed',
      yaw: 'unrealYaw = -90 - webYawDeg (normalised); object rotation.y a (rad) -> unrealYaw = 90 - deg(a)' },
    zones: ZONES.map((z) => ({ id: z.id, what: z.what, status: z.status === 'exported' && (wanted.includes(z.id)) ? 'exported' : 'planned', box: z.box ?? null,
      ...(z.from ? { from: z.from, split: !!z.split } : {}), ...(z.skip ? { skip: String(z.skip) } : {}), ...(z.only ? { only: String(z.only) } : {}) })),
    plan: { size: { x: W, z: D }, source: planCopy.source ?? 'L1007_mattsatt_planritning.pdf', unitTop: C.UNIT_TOP,
      levels: C.LEVELS.map((l) => ({ name: l.name, storey: l.storey, floor: l.floor, ceiling: l.ceiling, top: r4(l.top),
        unreal: { floorZ: roundCm(l.floor * 100), ceilingZ: roundCm((l.floor + l.ceiling) * 100), topZ: roundCm(l.top * 100) } })),
      vertical: C.VERTICAL, doorHeight: C.DOOR_HEIGHT },
    spawn: {
      start: { ...P(C.START.x, startFeet, C.START.z), feetY: r4(startFeet), eyeY: r4(startFeet + C.PLAYER.eye), yawDeg: C.START.yawDeg, pitchDeg: C.START.pitchDeg,
        unrealEye: webToUnrealRounded([C.START.x, startFeet + C.PLAYER.eye, C.START.z]), unrealYaw: webYawToUnrealYaw(C.START.yawDeg), unrealPitch: webPitchToUnrealPitch(C.START.pitchDeg),
        source: 'src/config.js#START; feetY = src/surroundings.js groundY' },
      player: { eye: C.PLAYER.eye, crouchEye: C.PLAYER.crouchEye ?? null, radius: C.PLAYER.radius, walk: C.PLAYER.walk, run: C.PLAYER.run,
        runOutdoor: C.PLAYER.runOutdoor ?? null, stepUp: C.PLAYER.stepUp ?? null, headroom: C.PLAYER.headroom ?? null, jump: C.PLAYER.jump ?? null,
        crouchSpeed: C.PLAYER.crouchSpeed ?? null, mouseSens: C.PLAYER.mouseSens ?? null,
        pitchLimit: C.PLAYER.pitchLimit, fov: C.PLAYER.fov, // #2620: vertical degrees (the web's camera.fov)
        source: 'src/config.js#PLAYER' },
      // #2284: the fall-damage rule and its results from the web's own src/falldamage.js, so Unreal's player matches them
      // without a hand-copied formula. `samples` are free drops (gap = drop) in metres and the lives each one costs.
      fall: { hurt: C.FALL.hurt, fatal: C.FALL.fatal, free: C.FALL.free, soft: C.FALL.soft, maxReport: C.FALL.maxReport, lives: C.COMBAT.lives,
        samples: [0.5, 1, 2.9, 3, 3.1, 4.5, 6, 6.1, 9, 100, 101].map((drop) => ({ drop, gap: drop, damage: fallDamage(drop, drop, C.COMBAT.lives) })),
        source: 'src/config.js#FALL, COMBAT.lives; src/falldamage.js fallDamage' },
    },
    stair: { foot: P(C.STAIR.aX0, C.LEVELS[0].floor, (C.STAIR.aZ[0] + C.STAIR.aZ[1]) / 2), rise: r4(stairRise()), riser: r4(stairRiser()), treads: N_TREADS,
      flights: C.STAIR.treads, hole: C.STAIR.hole, railHeight: C.STAIR.railHeight, source: 'src/config.js#STAIR, src/stairs.js' },
    doors, windows, lights,
    interaction: { ...interactionExtras({ world, atomOf, lightsInfo, lights, lifts, P, storageRows, visitStorage, visitLights, interactionNodes }), ...(carry.items.length && { carry }), ...(secretary && { secretary: { drawer: secretary } }) },
    terrain: null, // filled in by tools/unreal-engine/export-world.mjs (a reference to data/elevation.json, not a copy)
    site: { sourceAmbient: sourceAmbientContract(), geo: C.SITE.geo, planNorthDeg: C.DAY?.planNorth ?? null, source: 'src/config.js#SITE.geo, DAY.planNorth',
      // #2283: the observer src/daycycle.js puts the sun and moon over (not the OSM anchor above), for Unreal's sun
      // and the web's own light and weather numbers it scales (relative web units; Unreal calibrates them, #2283)
      sky: { lat: C.DAY.lat, lon: C.DAY.lon, planNorthDeg: C.DAY.planNorth,
        light: { sunOvercast: C.LIGHTING.sky.overcast.sun, sunClear: C.LIGHTING.sky.clear.sun, moonlight: C.DAY.moonlight, moonFloor: C.DAY.moonFloor,
          moonExp: C.DAY.moonExp, sunCut: C.WEATHER.sunCut, fogFar: C.WEATHER.fogFar,
          ambientOvercast: C.LIGHTING.sky.overcast.ambient, ambientClear: C.LIGHTING.sky.clear.ambient, nightAmbient: C.DAY.nightAmbient,
          hemiSky: '#' + C.LIGHTING.sky.hemi.sky.toString(16).padStart(6, '0'), hemiGround: '#' + C.LIGHTING.sky.hemi.ground.toString(16).padStart(6, '0'),
          // #2307: the tone-mapping exposure DayCycle blends overcast -> clear, the dusk rule of the small lamps (LIGHTING.auto:
          // on below `on` daylight, off above `off`, fading over `fade` s) and the moon disc's size and earthshine
          exposureOvercast: C.LIGHTING.sky.overcast.exposure, exposureClear: C.LIGHTING.sky.clear.exposure,
          hemiOvercast: C.LIGHTING.sky.overcast.hemi, hemiClear: C.LIGHTING.sky.clear.hemi, // #2313: the hemisphere light's strength
          duskOn: C.LIGHTING.auto.on, duskOff: C.LIGHTING.auto.off, duskFade: C.LIGHTING.auto.fade,
          moonRadius: C.DAY.moonRadius, moonEarthshine: C.DAY.moonEarthshine },
        // #2307: the sky's cloud cover follows the weather's overcast (src/cloudshadow.js skyCloudState: the noise threshold
        // goes from `clearThr` over a clear sky to thr[0] -> thr[1] with overcast, reaching the shadows' from `ramp`)
        clouds: { cell: C.CLOUD_SHADOW.cell, cells: C.CLOUD_SHADOW.cells, height: C.CLOUD_SHADOW.height, sky: C.CLOUD_SHADOW.sky,
          wind: C.CLOUD_SHADOW.wind, windScale: C.CLOUD_SHADOW.windScale, drift: C.CLOUD_SHADOW.drift, thr: C.CLOUD_SHADOW.thr, clearThr: C.CLOUD_SHADOW.sky.clearThr, ramp: C.CLOUD_SHADOW.sky.ramp,
          palette: skyGradientPalette(), top: C.SKYLAYER.top, fade: C.SKYLAYER.fade },
        rain: { speed: C.WEATHER.speed, len: C.WEATHER.len, radius: C.WEATHER.radius, height: C.WEATHER.height, drops: C.WEATHER.drops,
          slantPerMs: C.WEATHER.slant.perMs, slantMax: C.WEATHER.slant.max },
        snow: { speed: C.WEATHER.snow.speed, sway: C.WEATHER.snow.sway, size: C.WEATHER.snow.size, flakes: C.WEATHER.snow.flakes,
          driftPerMs: C.WEATHER.snowDrift.perMs, driftMax: C.WEATHER.snowDrift.max },
        source: 'src/config.js#DAY, LIGHTING.sky, LIGHTING.auto, CLOUD_SHADOW, WEATHER; src/daycycle.js sunDirection, src/moon.js moonState' } },
    materials: materialTable,
    fixture: { points: fixturePoints(W, D).map((p) => ({ id: p.id, name: p.name, ...P(...p.web) })),
      arrows: [{ id: 'fixture_arrow_north', direction: 'north', web: [0, 0, -1], unreal: webToUnrealRounded([0, 0, -1]) },
        { id: 'fixture_arrow_east', direction: 'east', web: [1, 0, 0], unreal: webToUnrealRounded([1, 0, 0]) }] },
  };
}

// ---- #2285: what Unreal needs to make the doors, windows, switches and taps usable ----
const SWING_SECONDS = 1 / (3 * 0.6), SLIDE_SECONDS = 1 / (3 * 0.7); // src/doors.js SPEED 3.0 × 0.6 (swing) / × 0.7 (sliders)

/** Adds to the `doors` and `windows` rows in place: every door's start state and animation time, the sliders' open
 *  centre and wardrobe partner, and each window's opening sashes (pivot, axis, angle and a check point open/closed). */
function interactionData({ world, doors, windows, atomOf, P }) {
  world.doors.forEach((d, i) => {
    const row = doors[i];
    if (['swing', 'sliding', 'cabinet'].includes(d.kind)) row.wireId = `w${i}`; // src/main.js DoorSync.register
    row.initiallyOpen = d.target === 1;
    row.seconds = r4(d.kind === 'swing' ? SWING_SECONDS : SLIDE_SECONDS);
    if (d.kind === 'swing') return;
    const at = (pos) => (d.along ? [pos, d.y, d.face] : [d.face, d.y, pos]);
    row.closedCentre = P(...at(d.closedPos));
    row.openCentre = P(...at(d.openPos));
    if (d.kind === 'wardrobe') { // src/doors.js wardrobeDoors: opening one panel slides its partner back
      const other = world.doors.find((e) => e !== d && e.kind === 'wardrobe' && e.along === d.along && Math.abs(e.face - d.face) < 0.1
        && Math.abs(e.closedPos - d.openPos) < 0.01 && Math.abs(e.openPos - d.closedPos) < 0.01);
      row.partner = other ? atomOf.get(other.object)?.id ?? null : null;
    }
  });
  const v = new THREE.Vector3(), q = new THREE.Quaternion();
  for (const l of world.lids ?? []) {
    if (l?.name !== 'fönstret' || !atomOf.has(l.object)) continue;
    const a = atomOf.get(l.object), o = l.object, row = windows.find((w) => w.ids.includes(a.id));
    if (!row) continue;
    const sash = o.children.find((c) => c.isMesh && c.material?.transparent !== true) ?? o.children[0];
    sash.geometry.computeBoundingBox();
    const bb = sash.geometry.boundingBox, local = new THREE.Vector3((bb.min.x + bb.max.x) / 2, bb.min.y, (bb.min.z + bb.max.z) / 2);
    o.updateMatrixWorld(true);
    const point = () => local.clone().applyMatrix4(sash.matrixWorld);
    const closed = point();
    l.pose(1); o.updateMatrixWorld(true);
    const opened = point();
    l.pose(0); o.updateMatrixWorld(true);
    o.getWorldQuaternion(q);
    const axis = (l.mode === 'hinge' ? v.set(0, 1, 0) : v.copy(l.axis)).clone().applyQuaternion(q).normalize();
    const p = o.getWorldPosition(new THREE.Vector3());
    (row.sashes ??= []).push({ id: a.id, mode: l.mode, pivot: P(p.x, p.y, p.z),
      axis: { web: [r4(axis.x), r4(axis.y), r4(axis.z)], unreal: [r4(axis.x), r4(axis.z), r4(axis.y)] },
      angleDeg: r4(l.sign * l.max), seconds: r4(1 / l.speed), initiallyOpen: !!l.isOpen,
      checkClosed: P(closed.x, closed.y, closed.z), checkOpen: P(opened.x, opened.y, opened.z),
      check: 'the sash bottom rail centre (src/world.js addWindowFrame)', source: 'src/world.js addWindowFrame, src/openables.js Openable' });
  }
}

/** #2314: the doors outside L1007 that open on the web but are no `world.doors`: the stairwell doors of Hus L (the
 *  portik's glazed door and the loftgång's, src/core.js makeDoor) and the entrances of Hus A, B and C (src/corehouse.js),
 *  and the garage door (src/garage.js GarageDoor). Their leaves were exported as several nodes (frame bars, fill, handle;
 *  the garage door's sections), so a row names the interactable (`id`, not a node) and its nodes (`parts`). A stairwell
 *  door swings like a SwingDoor row (makeDoor: `max` 1.5 rad at 3 rad/s, core.js update). The garage door's sections
 *  roll up a track and in under the ceiling (GarageDoor.track); Unreal tips the closed door up about its top edge into
 *  the same open place (`pivot`, `axis`, `angleDeg`, `checkClosed` = the bottom edge's centre, `checkOpen` = where the
 *  open door's far edge lies under the ceiling), the way a window sash row does. */
function entranceDoors({ coreDoors, garage, byZone, atomOf, P }) {
  const rows = [];
  const partsUnder = (root) => {
    const ids = [];
    root.traverse((o) => { const a = atomOf.get(o); if (a?.id) ids.push(a); });
    return ids;
  };
  for (const [house, t, source, flat, core, wireId] of coreDoors) {
    const d = t?.door;
    if (!d?.pivot) continue;
    const atoms = partsUnder(d.pivot);
    if (!atoms.length) {
      if (flat && byZone.has('kvarteret')) throw Error(source + ': missing apartment leaf in kvarteret');
      continue;
    }
    const parent = new THREE.Quaternion();
    d.pivot.parent.getWorldQuaternion(parent);
    if (Math.abs(parent.w) < 1 - 1e-9) throw new Error(`${source}: the door's group is rotated; the rows assume it is not`);
    const at = new THREE.Vector3();
    d.pivot.parent.localToWorld(at.set(d.hx, 0, d.hz));
    // Sample the web builder at both stops, including the latch, then restore its original pose for the GLBs.
    const sample = angle => {
      d.angle = angle; core.placeDoor(d);
      const yaw = d.pivot.rotation.y, latch = d.pivot.localToWorld(new THREE.Vector3(d.w, d.y, 0));
      return { rotation: { webRotationY: r4(yaw), unrealYaw: roundCm((-yaw * 180 / Math.PI + 540) % 360 - 180) },
        latch: P(latch.x, latch.y, latch.z) };
    };
    const start = d.angle, closed = sample(0), open = sample(d.max);
    d.angle = start; core.placeDoor(d);
    const lv = levelOf(d.y + 0.05);
    const id = `door_hus${house}_l${lv}_${tag('x', at.x)}_${tag('z', at.z)}` + (flat ? '_' + tag('y', d.y) : '');
    rows.push({ id, wireId, zone: atoms[0].zone, kind: 'swing', level: lv, source,
      ...(flat ? { leafType: 'flat' } : {}), name: t.name ?? null, house, hinge: P(at.x, d.y, at.z), width: r4(d.w), height: 2.18,
      closed: closed.rotation, open: open.rotation, checkClosed: closed.latch, checkOpen: open.latch, initiallyOpen: d.target > 0, seconds: r4(d.max / 3), parts: atoms.map((a) => a.id) });
  }
  if (garage) {
    // One garage mesh draws many leaves. The instance index picks the moving part, including its separate glass.
    const batches = new Map();
    for (const list of byZone.values()) for (const a of list) if (a.instance !== undefined && a.id) {
      if (!batches.has(a.object)) batches.set(a.object, new Map());
      batches.get(a.object).set(a.instance, a);
    }
    const wireIds = new Map(garage.targets.filter(t => t.kind === 'cabinet' && t.door).map((t, i) => [t, `g${i}`]));
    for (const t of garage.targets) {
      const d = t.door;
      if (!d?.inst) continue;
      const leaf = batches.get(d.inst)?.get(d.index);
      if (!leaf) {
        if (byZone.has('kvarteret')) throw Error('Missing garage door instance: ' + t.name);
        continue;
      }
      const park = !!d.rect?.door?.park, parts = [leaf.id];
      if (park) {
        const glass = batches.get(garage.parkGlass)?.get(d.index);
        if (!glass || glass.zone !== leaf.zone) throw Error('Garage park leaf missing its glass: ' + leaf.id);
        parts.push(glass.id);
      }
      const baseY = leaf.box.min.y;
      const sample = a => {
        d.angle = a; garage.place(d);
        const yaw = d.pivot.rotation.y;
        return { rotation: { webRotationY: r4(yaw), unrealYaw: roundCm((-yaw * 180 / Math.PI + 540) % 360 - 180) },
          latch: P(d.segment[2], baseY, d.segment[3]) };
      };
      const start = d.angle, closed = sample(0), open = sample(d.max);
      d.angle = start; garage.place(d);
      const kind = park ? 'park' : d.steel ? 'steel' : 'cage';
      rows.push({ id: `door_garage_${kind}_${tag('x', d.hx)}_${tag('z', d.hz)}`, kind: 'swing', wireId: wireIds.get(t),
        zone: leaf.zone, level: leaf.level, name: t.name, leafType: kind, source: 'src/garage.js Garage.cageDoors and Garage.place',
        hinge: P(d.hx, baseY, d.hz), height: r4(leaf.box.max.y - baseY), width: r4(d.w),
        closed: closed.rotation, open: open.rotation, checkClosed: closed.latch, checkOpen: open.latch,
        initiallyOpen: d.target > 0, seconds: r4(d.max / C.GARAGE.storage.speed), parts });
    }
  }
  if (garage?.door?.panels) {
    const g = garage.door, GD = C.SITE.terrain.garageDoor, F = C.GARAGE.floor, zc = (GD.z0 + GD.z1) / 2;
    const atoms = [];
    for (const list of byZone.values()) for (const a of list) if (a.object === g.panels && a.id) atoms.push(a);
    atoms.sort((a, b) => a.instance - b.instance);
    if (atoms.length) {
      rows.push({ id: `door_garage_l0_${tag('x', GD.x)}_${tag('z', zc)}`, wireId: 'q0', zone: atoms[0].zone, kind: 'overhead', level: 0,
        source: 'src/garage.js GarageDoor, src/config.js#SITE.terrain.garageDoor, GARAGE.door', name: 'garageporten',
        width: r4(GD.z1 - GD.z0), height: GD.h, pivot: P(g.xd, F + GD.h, zc),
        axis: { web: [0, 0, 1], unreal: [0, 1, 0] }, angleDeg: 90,
        checkClosed: P(g.xd, F, zc), checkOpen: P(g.xd + GD.h, F + GD.h, zc),
        initiallyOpen: g.t >= 1, seconds: C.GARAGE.door.seconds, sections: C.GARAGE.door.sections,
        control: { autoSeconds: C.GARAGE.door.auto, opening: g.opening,
          buttons: g.targets.map((t, i) => {
            const atom = atomOf.get(t.pickable);
            if (!atom?.id || atom.zone !== atoms[0].zone) throw Error('Garage button missing from overhead door zone');
            const position = t.pickable.getWorldPosition(new THREE.Vector3());
            return { id: 'button_garage_' + (i ? 'inside' : 'outside'), part: atom.id, position: P(position.x, position.y, position.z) };
          }) },
        parts: atoms.map((a) => a.id),
        check: 'checkClosed = the closed door\'s bottom edge centre; checkOpen = the same edge with the door tipped up under the ceiling (the web\'s open sections span g.xd … g.xd + h at the ceiling)' });
    }
  }
  return rows;
}

/** #2613: what can be held in the hand (src/holdable.js): each Holdable's node, its pose in the view, how it lies put down
 *  and its grab box, and the tops it can be put on (world.cupSurfaces, main.js snapSpot). Camera space becomes Unreal's
 *  (forward, right, up); a model's own axes follow the same x, z, y swap as every node. */
function carryData({ holdables, world, atomOf, P, interactionNodes }) {
  const cm = (v) => v.map((x) => r4(100 * x)), axes = (q, map) => Object.fromEntries([['x', [1, 0, 0]], ['y', [0, 0, 1]], ['z', [0, 1, 0]]]
    .map(([k, e]) => [k, map(new THREE.Vector3(...e).applyQuaternion(q)).map(r4)]));
  const view = (v) => [-v.z, v.x, v.y], swap = (v) => [v.x, v.z, v.y];
  // #2891: a store without a front (the laundry basket, a wardrobe's laundry shelf) has front '' (always open)
  const frontId = (f, id) => {
    if (f === null) return '';
    const front = f && interactionNodes?.get(f.object);
    if (!front) throw Error(`Missing exported front for store ${id}`);
    return front;
  };
  const storeOf = (s) => { // #2615: a thing kept in a store goes back only while its front is open (src/stores.js shutText)
    const front = frontId(s.front, s.id);
    return { id: s.id, name: s.name, shutText: s.shutText, front, slot: s.slot, size: s.size, type: s.type, ...(s.needsOpen && { needsOpen: true }) }; // (#3285)
  };
  // #2814: every slot of the kitchen's stores (src/stores.js): its pose at the export's front state, its size class
  // (src/items.js SIZES), the one type it takes (plates, glasses) and whether it rides with its front
  const stores = (world.lifeStores ?? []).map((st) => {
    const front = frontId(st.front, st.id);
    return { id: st.id, name: st.name, front, slots: st.slots.map((k) => ({ location: P(k.position.x, k.position.y, k.position.z),
      axes: axes(k.quaternion, swap), size: k.size, ...(k.accepts && { accepts: k.accepts }), rides: k.rides })) };
  });
  const held = [], items = holdables.flatMap((h) => {
    const id = atomOf.get(h.model)?.id;
    if (!id) return []; // the zone is not in this export
    const model = h.model, parent = model.parent, pos = model.position.clone(), quat = model.quaternion.clone();
    const rest = h.isFruit ? { lift: 0, q: new THREE.Quaternion() } : (h.rest ?? restPose(model));
    if (h.isFruit) h.pose(0);
    const viewPos = h.isFruit ? model.position.clone() : h.heldPose.pos;
    const viewRot = h.isFruit ? model.quaternion.clone() : new THREE.Quaternion().setFromEuler(h.heldPose.rot);
    model.removeFromParent(); model.position.set(0, 0, 0); model.quaternion.identity(); model.updateMatrixWorld(true);
    const box = new THREE.Box3().setFromObject(h.model), c = box.getCenter(new THREE.Vector3()), half = box.getSize(new THREE.Vector3()).multiplyScalar(0.5);
    const hand = handPose(h, viewPos, viewRot, model.scale); // #2619 (while detached: Hand.gripOf takes the model out)
    h.model.position.copy(pos); h.model.quaternion.copy(quat); parent.add(h.model); h.model.updateWorldMatrix(true, true);
    const grab = { centre: cm(swap(c)), half: cm(swap(half)) };
    held.push({ h, id, grab }); // (#3579)
    return [{ id, name: h.name, pocketable: h.carryPocketable ?? pocketable(h), icon: h.carryIcon ?? inventoryIcon(h),
      held: { location: cm(view(viewPos)), axes: axes(viewRot, view) },
      rest: { lift: r4(100 * rest.lift), axes: axes(rest.q, swap) }, grab,
      ...(h.store && { store: storeOf(h.store) }), ...(hand && { hand }) }];
  });
  // #3352: a gated top (src/furniture.js surfaces `gate`, #447: the secretary's open flap) is there only while
  // its door rests in the state it has with the gate shown: the export has every front shut, so a hidden gate means open (main.js
  // `shown`); `blockedText` is the door's refusal to leave that state while something stands on it (its `blocked`)
  const surfaces = world.cupSurfaces.filter((m) => !m.userData.soft).map((m) => {
    const b = new THREE.Box3().setFromObject(m), y = m.userData.surface;
    const door = m.userData.gate ? m.userData.door : null, front = door && interactionNodes?.get(door.object);
    if (front && (door.isOpen || door.t)) throw Error(`The gated top's front ${front} is expected shut in the export`);
    return { min: P(b.min.x, y, b.min.z), max: P(b.max.x, y, b.max.z),
      ...(front && { front, open: !m.parent.visible, ...(door.blockedText && { blockedText: door.blockedText }) }) };
  });
  const G = C.LIFE.place, hole = C.STAIR.hole;
  const rugs = C.FURNITURE.filter((it) => it.type === 'rug').map((it) => ({ level: it.level, round: it.shape === 'round', centre: P(it.x, C.LEVELS[it.level].floor + it.h + 0.002, it.z),
    half: it.shape === 'round' ? [r4(50 * it.d), r4(50 * it.d)] : [r4(50 * it.w), r4(50 * it.d)], yaw: it.rot ?? 0 })); // src/rugs.js
  const showcase = showcaseRows(world, held, P);
  return { items, ...(showcase.length && { showcase }), ...(stores.length && { stores }), hand: handMeshes(), keys: INVENTORY_KEYS, surfaces, rugs, reach: r4(100 * C.HOLD.reach), grid: r4(100 * G.grid), floorGrid: r4(100 * G.floorGrid), margin: r4(100 * G.margin), turn: G.turn,
    floors: C.LEVELS.slice(0, 2).map((l) => P(0, l.floor, 0)), hole: { min: P(hole.x0, 0, hole.z0), max: P(hole.x1, 0, hole.z1) },
    // #2623: putting down outdoors (src/groundplacement.js, main.js groundPlaceSpot): the steepest support (WALK.maxSlope as
    // the least upward normal), the support tolerance and the walkable box (WALK x0..x1, z0..z1)
    // and main.js `dry`: the river sampled along its path (src/riverbridge.js riverAt, waterYAt), a point within half the
    // width of a sample and not LIFE.place.waterClearance above its water is wet
    outdoor: { minUp: r4(1 / Math.sqrt(1 + C.WALK.maxSlope ** 2)), tolerance: r4(100 * G.supportTolerance),
      waterClearance: r4(100 * G.waterClearance), walk: { min: P(C.WALK.x0, 0, C.WALK.z0), max: P(C.WALK.x1, 0, C.WALK.z1) },
      river: riverSamples() },
    source: 'src/holdable.js Holdable/restPose, src/main.js floorSpot + snapSpot + placeYaw, src/groundplacement.js (outdoor), src/rugs.js, src/config.js HOLD, LIFE.place, WALK, src/stores.js (store, stores), src/hand.js (hand, export-hand.js)' };
}

/** #2623: the river every RIVER_STEP m along src/riverbridge.js riverPath: [x, y, water z, half width] in Unreal cm. */
const RIVER_STEP = 1.5; // m: well under the narrowest half width, so the samples' circles cover the channel
function riverSamples() {
  const out = [];
  for (let i = 1; i < riverPath.length; i++) {
    const [a, b] = riverPath[i - 1], [c, d] = riverPath[i], n = Math.max(1, Math.ceil(Math.hypot(c - a, d - b) / RIVER_STEP));
    for (let k = i === 1 ? 0 : 1; k <= n; k++) {
      const x = a + (c - a) * k / n, z = b + (d - b) * k / n, r = riverAt(x, z);
      out.push([r4(100 * x), r4(100 * z), r4(100 * waterYAt(x, z, r)), r4(50 * r.width)]);
    }
  }
  return out;
}

/** #2601: the doors of the flats one can visit (VISIT_UNITS: L1004, L1201; src/visitunit.js). The same classes as L1007's,
 *  in the flat's own frame (`ox`, `oz`), exported as several nodes each, so a row names its nodes (`parts`) like a
 *  stairwell door's. Every door starts shut, as on the web. */
function visitDoors({ units, atomOf, P }) {
  const rows = [], taken = new Map();
  for (const unit of units ?? []) {
    const own = [];
    for (const [i, d] of unit.doors.entries()) {
      const parts = [];
      d.object.traverse((o) => { const a = atomOf.get(o); if (a?.id) parts.push(a); });
      if (!parts.length) continue; // the zone is not in this export
      const c = new THREE.Box3().setFromObject(d.object), mid = c.getCenter(new THREE.Vector3());
      const at = d.kind === 'swing' ? { x: d.hinge[0] + unit.ox, z: d.hinge[1] + unit.oz } : { x: mid.x, z: mid.z };
      const level = unit.levelAt(d.object.position.y), base = `door_${unit.id.toLowerCase()}_l${level}_${tag('x', at.x)}_${tag('z', at.z)}`;
      taken.set(base, (taken.get(base) ?? 0) + 1);
      const row = { id: taken.get(base) > 1 ? `${base}_${taken.get(base)}` : base, zone: parts[0].zone, kind: d.kind, level,
        source: `src/world.js visitFlatParts(${unit.id}).doors[${i}]`, name: d.name ?? null, initiallyOpen: d.target === 1,
        seconds: r4(d.kind === 'swing' ? SWING_SECONDS : SLIDE_SECONDS), parts: parts.map((a) => a.id) };
      if (d.kind === 'swing') Object.assign(row, { hinge: P(at.x, d.object.position.y, at.z), width: r4(d.len), height: C.DOOR_HEIGHT,
        closed: { webRotationY: r4(d.closedAngle), unrealYaw: roundCm(webRotationYToUnrealYaw(d.closedAngle)) },
        open: { webRotationY: r4(d.openAngle), unrealYaw: roundCm(webRotationYToUnrealYaw(d.openAngle)) } });
      else {
        const spot = (pos) => (d.along ? P(pos + unit.ox, d.y, d.face + unit.oz) : P(d.face + unit.ox, d.y, pos + unit.oz));
        Object.assign(row, { centre: P(mid.x, mid.y, mid.z), size: [r4(c.max.x - c.min.x), r4(c.max.y - c.min.y), r4(c.max.z - c.min.z)],
          closedCentre: spot(d.closedPos), openCentre: spot(d.openPos) });
      }
      rows.push(row); own.push([d, row]);
    }
    for (const [d, row] of own) if (d.kind === 'wardrobe') { // as interactionData: opening one panel slides its partner back
      const other = own.find(([e]) => e !== d && e.kind === 'wardrobe' && e.along === d.along && Math.abs(e.face - d.face) < 0.1
        && Math.abs(e.y - d.y) < 0.5 && Math.abs(e.closedPos - d.openPos) < 0.01 && Math.abs(e.openPos - d.closedPos) < 0.01);
      row.partner = other ? other[1].id : null;
    }
  }
  return rows;
}

/** Exact stream, spray, splash ring and lever meshes, grouped by the importing level. */
async function exportTapZones(rows, specs, zones, write, nameInteractionMaterial) {
  const { tapLeverFrame, tapLeverRotation, tapBasinStream, tapSplashRing, TAP_WATER_MOTION }
    = await import('../../src/water.js');
  const results = new Map(), materials = {};
  const level = (zone, what) => {
    if (!results.has(zone)) {
      const root = new THREE.Group();
      root.name = zone;
      root.userData = { id: zone, zone, kind: 'zone', formatVersion: FORMAT_VERSION };
      results.set(zone, { root, zone, what: zone === VISIT_TAP_ZONE ? 'Hus L visit tap levers, streams, sprays and splash rings' : what, triangles: 0 });
    }
    return results.get(zone);
  };
  const emit = (result, mesh, id, castShadow = false) => {
    mesh.name = id;
    mesh.userData = { id, zone: result.zone, kind: 'interactive', ...(!castShadow && { castShadow }) };
    result.root.add(mesh);
    result.triangles += (mesh.geometry.index?.count ?? mesh.geometry.attributes.position.count) / 3;
  };
  const leverMaterials = new Map();
  for (const [i, row] of rows.entries()) {
    const spec = specs[i];
    if (row.shower) {
      const result = level(zones.spray, zones.description + ' shower sprays for the interaction level');
      materials.spray ??= nameInteractionMaterial(showerSprayMaterial(), zones.spray + '_material_0');
      const mesh = showerStream(spec, materials.spray);
      mesh.position.fromArray(spec.pos);
      row.stream = row.id + '_spray';
      emit(result, mesh, row.stream);
    }
    if (spec.lever) {
      const result = level(zones.lever, zones.description + ' mixer levers for the interaction level');
      const frame = tapLeverFrame(spec.lever), mesh = frame.children[0];
      const closed = mesh.getWorldQuaternion(new THREE.Quaternion());
      mesh.rotation.x = tapLeverRotation(1);
      const delta = mesh.getWorldQuaternion(new THREE.Quaternion()).multiply(closed.clone().invert());
      row.lever = { id: row.id + '_lever', seconds: C.TAP_LEVER.seconds, openRotationDelta: [-delta.x, -delta.z, -delta.y, delta.w] };
      if (!leverMaterials.has(mesh.material)) {
        const key = zones.lever + (zones.lever === zones.spray ? '_lever_material_' : '_material_') + leverMaterials.size;
        leverMaterials.set(mesh.material, nameInteractionMaterial(mesh.material.clone(), key));
      }
      mesh.material = leverMaterials.get(mesh.material);
      mesh.position.copy(frame.position);
      mesh.quaternion.copy(closed);
      emit(result, mesh, row.lever.id, true);
    }
    const result = level(zones.water, zones.description + ' basin streams and splash rings for the interaction level');
    const splash = tapSplashRing(spec);
    const pieces = row.shower ? { splash } : { stream: tapBasinStream(spec), splash };
    for (const [role, mesh] of Object.entries(pieces)) {
      row[role] = row.id + '_' + role;
      materials[role] ??= nameInteractionMaterial(mesh.material.clone(), (zones.water === VISIT_TAP_ZONE ? 'lunden_visit_tap_' : 'lunden_tap_') + role,
        { water: true }); // (#2561: built separately in Unreal, never a powered label)
      mesh.material = materials[role];
      mesh.position.add(new THREE.Vector3().fromArray(spec.pos));
      if (role === 'splash') {
        const centre = mesh.position.toArray();
        row.splashCentre = { web: centre.map(r4), unreal: webToUnrealRounded(centre) };
      }
      emit(result, mesh, row[role]);
    }
  }
  for (const zone of new Set([zones.spray, zones.lever, zones.water])) if (results.has(zone)) await write(results.get(zone));
  const { stream, splash } = materials;
  return { ...TAP_WATER_MOTION,
    stream: stream ? { tint: stream.color.toArray(), opacity: stream.opacity, roughness: stream.roughness } : null,
    splash: { tint: splash.color.toArray(), opacity: splash.opacity } };
}

function visitTapSpec(tap, unit) {
  const offset = ([x, y, z]) => [x + unit.ox, y, z + unit.oz];
  return { ...tap, pos: offset(tap.pos), ...(tap.pick && { pick: offset(tap.pick) }),
    ...(tap.lever && { lever: { ...tap.lever, pos: offset(tap.lever.pos) } }) };
}

/** Split the renderer's batched fittings into one controllable bulb/shade per measured room. */
async function exportVisitLights(world) {
  const { VisitLights } = await import('../../src/visitlights.js');
  const lights = new VisitLights(new THREE.Group(), world.units);
  const shade = lights.meshes[0].material.clone();
  // Retain an emissive GLB slot at import. BP_LundenLamp writes the exact source's zero/full values in play.
  shade.emissive.setHex(C.VISIT_LIGHTS.glow.color);
  shade.emissiveIntensity = 0.0001;
  lights.fixtures = new Map();
  lights.shade = shade;
  for (const room of lights.rooms) {
    const fixture = new THREE.Group();
    fixture.name = `taklampan ${room.unit.id} ${room.name}`;
    const { geometry, material, userData: { mask } } = room.mesh;
    const end = room.first + room.count;
    let start = room.first;
    while (start < end) {
      const lit = mask[start];
      let stop = start + 1;
      while (stop < end && mask[stop] === lit) stop++;
      const part = new THREE.BufferGeometry();
      for (const name of ['position', 'normal']) {
        const { array, itemSize } = geometry.getAttribute(name);
        part.setAttribute(name, new THREE.BufferAttribute(array.slice(start * itemSize, stop * itemSize), itemSize));
      }
      fixture.add(new THREE.Mesh(part, lit ? shade : material));
      start = stop;
    }
    room.unit.object.add(fixture);
    lights.fixtures.set(room, fixture);
  }
  for (const mesh of lights.meshes) mesh.removeFromParent();
  return lights;
}

/** The room switches and the taps (main.js builds them next to the world; not nodes of their own in a tap's case). */
function interactionExtras({ world, atomOf, lightsInfo, lights, lifts, P, storageRows, visitStorage, visitLights, interactionNodes }) {
  const atomAbove = (o) => { for (; o; o = o.parent) if (atomOf.has(o)) return atomOf.get(o); return null; };
  const switchRow = (s) => {
    const p = s.object.getWorldPosition(new THREE.Vector3()), ry = s.object.rotation.y, n = [Math.sin(ry), Math.cos(ry)];
    // the room's ceiling/pendant light points (#2283's lamp:<id> actors) are what a switch turns on and off
    const lamps = lights.filter((l) => l.kind === 'room' && l.room === s.room && l.level === s.level && l.unit === s.unit).map((l) => l.id);
    const rocker = switchMotion(s.control, interactionNodes.get(s.control.rocker), s.setOn);
    return { id: atomAbove(s.object)?.id ?? null, level: s.level, room: s.room, lamps, position: P(p.x, p.y, p.z),
      ...(rocker && { rocker }),
      normal: { web: [r4(n[0]), 0, r4(n[1])], unreal: [r4(n[0]), r4(n[1]), 0] } };
  };
  const ids = new Set();
  const tapRow = (t, unit) => {
    const [x, y, z] = t.pos, len = Math.max(0.05, y - t.basin), dir = new THREE.Vector3(...t.dir).normalize();
    const k = len / Math.max(0.2, -dir.y), lv = unit ? unit.levelAt(y) : levelOf(y), pick = t.lever?.pos ?? t.pick ?? t.pos;
    const base = `tap_${slug(t.name) || 'tap'}_l${lv}_${tag('x', x)}_${tag('z', z)}`;
    let id = base, n = 2;
    while (ids.has(id)) id = `${base}_${n++}`;
    ids.add(id);
    return { id, name: t.name ?? null, level: lv, shower: !!t.shower, outlet: P(x, y, z),
      landing: P(x + dir.x * k, y - len, z + dir.z * k), radius: r4(Math.max(t.r ?? 0, 0.009)), pick: P(...pick) };
  };
  const switches = (lightsInfo.switches ?? []).map(switchRow);
  const taps = (world.taps ?? []).map(t => tapRow(t));
  const visits = Object.fromEntries([...visitStorage].map(([unit, targets]) => {
    const switches = visitLights.switches.filter(control => control.unit === unit).map(control => {
      const { name: room, level } = control.room.list[0];
      const setOn = (on) => { if (control.room.on !== on) control.room.toggle(); };
      const row = switchRow({ object: control.object, control, unit: unit.id, room, level, setOn });
      if (!row.id || !row.rocker || !row.lamps.length) throw Error(`Incomplete switch in ${unit.id} ${room}`);
      return row;
    });
    const taps = unit.taps.map(tap => tapRow(visitTapSpec(tap, unit), unit));
    const storage = storageMotion(targets, interactionNodes, mesh => !webOnly(mesh), P);
    if (storage.length !== targets.length) throw Error(`Missing exported fronts in ${unit.id}`);
    return [unit.id, { switches, taps, storage }];
  }));
  // the lifts' car buttons (one per stop) and landing call buttons (src/liftpanel.js)
  const liftButtons = [];
  for (const [house, lift] of lifts) {
    const seen = new Map();
    for (const t of lift?.targets ?? []) {
      if (t.kind !== 'liftbtn' && t.kind !== 'liftcall') continue;
      const kind = t.kind === 'liftbtn' ? 'car' : 'call', key = `${kind}_${t.stop}`, n = (seen.get(key) ?? 0) + 1;
      seen.set(key, n);
      const p = t.pickable.getWorldPosition(new THREE.Vector3());
      // #2597: the way its plate faces (Unreal axes), for the lit ring and the pressed look laid over it
      const plate = kind === 'car' ? lift.panel.plates[0] : lift.panel.callPlates[t.stop];
      liftButtons.push({ id: `lift_${house}_${key}${n > 1 ? '_' + n : ''}`, house, kind, stop: t.stop,
        name: t.name ?? null, position: P(p.x, p.y, p.z), normal: facing(plate.mesh) });
    }
  }
  const liftRows = lifts.map(([house, lift]) => liftMotion(house, lift, atomOf, P)).filter(Boolean);
  for (const row of liftRows) row.panel = liftPanel(lifts.find(([house]) => house === row.house)[1], atomOf, P);
  const cabinet = storageRows && world.lids.find((lid) => lid.fuse);
  const power = cabinet && powerMeasurement(cabinet, interactionNodes, storageRows, P);
  return { switches, taps, ...(visitLights && { visits }), liftButtons, ...(liftRows.length && { lifts: liftRows }), ...(storageRows && { storage: storageRows }), ...(power && { power }),
    source: 'src/lights.js Switch/switchSpots (room lamps and rocker poses), src/water.js Tap + world.taps (taps), '
      + 'src/doors.js, src/liftpanel.js (lift buttons) (#2285), src/openables.js Openable with src/interior.js and src/furniture.js (storage poses, #2332)' };
}

/** A plane's facing (its local +z) in the world, as a unit vector on Unreal axes (x, z, y of the web). */
function facing(mesh) {
  const n = mesh.getWorldDirection(new THREE.Vector3());
  return [r4(n.x), r4(n.z), r4(n.y)];
}

/** #2597: what src/liftpanel.js shows on a lift: the floor indicators (the car's first, then one per landing) with their
 *  centre, facing and size, the stops' names, the car lamp's node and the buttons' ring and pressed look. */
function liftPanel(lift, atomOf, P) {
  const L = C.LIFT_PANEL, idOf = (o) => atomOf.get(o)?.id ?? null;
  let lamp = null;
  lift.car.traverse((o) => { if (o.isMesh && o.material === lift.lamp) lamp = idOf(o); });
  const indicators = lift.panel.indicators.map((m) => {
    const p = m.getWorldPosition(new THREE.Vector3());
    return { id: idOf(m), centre: P(p.x, p.y, p.z), normal: facing(m), width: r4(L.indW * 100), height: r4(L.indW * 96 / 256 * 100) };
  });
  if (!lamp || indicators.some((i) => !i.id)) throw new Error(`Lift ${lift.S.floors}: a panel node is not exported`);
  return { floors: [...lift.S.floors], lamp, indicators, digit: L.digit, radius: r4(L.radius * 100), ring: 1.32,
    pressSeconds: L.pressMs / 1000, darkPlate: L.darkPlate, source: 'src/liftpanel.js buildLiftPanel, src/config.js LIFT_PANEL' };
}

/** #2329: what a lift moves and how (src/core.js Lift): its nodes, stops and rates from its own spec; the doors' travel is
 *  sampled from the built lift (Lift.place), so the turned shaft of Hus C needs no rule of its own. */
function liftMotion(house, lift, atomOf, P) {
  if (!lift) return null;
  const S = lift.S, ids = (root) => {
    const found = [];
    root.traverse((o) => { const a = atomOf.get(o); if (a?.id) found.push(a); });
    return found;
  };
  const doorParts = [...lift.carDoors, ...lift.landing.flat()], atoms = doorParts.map((o) => ids(o));
  const all = ids(lift.car);
  if (!all.length) return null; // the zone is not in this export
  if (atoms.some((a) => a.length !== 1)) throw new Error(`Lift ${house}: a door panel is not one exported node`);
  const at = (o) => o.getWorldPosition(new THREE.Vector3());
  const rest = { doors: lift.doors, at: lift.at };
  const pose = (k, doors) => { lift.at = k; lift.doors = doors; lift.place(); lift.car.parent.updateWorldMatrix(true, true); return [...lift.carDoors, ...lift.landing[k]].map(at); };
  const shut = pose(rest.at, 0), open = pose(rest.at, 1);
  lift.at = rest.at; lift.doors = rest.doors; lift.place(); lift.car.parent.updateWorldMatrix(true, true);
  const travel = open.map((p, i) => { const d = p.sub(shut[i]); return P(d.x, d.y, d.z); });
  // the part of the landing and the car where a standing visitor keeps the doors open (Lift.inDoorway)
  const corners = [-1, 1].flatMap((a) => [-1, 1].map((b) => lift.wpt(a < 0 ? S.door[0] - 0.25 : S.door[1] + 0.25, 0, S.z0 + b * 0.45)));
  const xs = corners.map((c) => c.x), zs = corners.map((c) => c.z), k = S.start ?? 1;
  return { house, zone: all[0].zone, start: k, stops: S.Y.map((y) => P(0, y, 0)), speed: S.speed, accel: S.accel, doorTime: S.doorTime,
    wait: S.wait, rescue: S.rescue, doorway: { min: P(Math.min(...xs), -1.3, Math.min(...zs)), max: P(Math.max(...xs), 1.3, Math.max(...zs)) },
    car: all.map((a) => a.id).filter((id) => !atoms.slice(0, 2).some(([a]) => a.id === id)),
    carDoors: atoms.slice(0, 2).map(([a], i) => ({ id: a.id, travel: travel[i] })),
    landing: S.Y.map((_, j) => [0, 1].map((i) => ({ id: atoms[2 + 2 * j + i][0].id, travel: travel[2 + i] }))),
    source: house === 'l' ? 'src/core.js Lift, src/config.js STAIRCORE.lift' : 'src/core.js Lift, src/corehouse.js, src/config.js CORE_' + house.toUpperCase() };
}

/** #2387: src/patio.js cushionsOut's months as one inclusive date window for BPC_LundenSeasons. */
export const patioCushionWindow = () => monthWindow('patioCushions', (month) => cushionsOut(month));

/** #2445: src/patio.js snowmanOut's months as one inclusive date window (1 Dec – 29 Feb, wrapping the new year). */
export const patioSnowmanWindow = () => monthWindow('snowman', (month) => snowmanOut(month));

/** #2406: src/patio.js beersOut as a date window plus `hours`, a half-open run of clock hours [from, to) on its days.
 *  The web compares decimal hours with whole-hour edges, so the PC clock's whole hour gives the same answer. */
export function patioBeerWindow() {
  const window = monthWindow('patioBeers', (month) => Array.from({ length: 24 }, (_, h) => beersOut(month, h)).some(Boolean));
  const month = window.from[0], on = Array.from({ length: 24 }, (_, h) => beersOut(month, h));
  const starts = on.flatMap((x, h) => (x && !on[(h + 23) % 24] ? [h] : []));
  if (on.every(Boolean)) return window;
  if (starts.length !== 1) throw Error(`patio beer hours are not one run: ${on}`);
  let to = starts[0];
  while (on[to % 24]) to++;
  const hours = [starts[0], to % 24];
  for (let m = 1; m <= 12; m++) { // whole-hour edges, and the same hours in every beer month
    if (!Array.from({ length: 24 }, (_, h) => beersOut(m, h)).some(Boolean)) continue;
    for (let tenth = 0; tenth < 240; tenth++) {
      if (beersOut(m, tenth / 10) !== on[Math.floor(tenth / 10)]) throw Error(`patio beers at ${m}/${tenth / 10} h break the window ${hours}`);
    }
  }
  return { ...window, hours };
}

/** The months `on(month)` holds as one inclusive date window (month, day pairs) for BPC_LundenSeasons. The months must be
 *  one run, possibly across the new year; the last day comes from a leap year (all keys exist). */
function monthWindow(what, on) {
  const out = Array.from({ length: 12 }, (_, i) => on(i + 1));
  const starts = out.flatMap((x, i) => (x && !out[(i + 11) % 12] ? [i + 1] : []));
  if (starts.length !== 1) throw Error(`${what} months are not one run: ${out}`);
  let last = starts[0];
  while (out[last % 12]) last = (last % 12) + 1;
  return { what, from: [starts[0], 1], to: [last, new Date(Date.UTC(2000, last, 0)).getUTCDate()] };
}

/** #2445: where the web stands the snowman (its node's origin on the lawn) and its season window, for test_furnishing.py. */
function snowmanRow(atom, worldMatrix, window) {
  const p = new THREE.Vector3().setFromMatrixPosition(worldMatrix(atom));
  return { id: atom.id, zone: atom.zone, position: { web: [r4(p.x), r4(p.y), r4(p.z)], unreal: webToUnrealRounded([p.x, p.y, p.z]) },
    seasonal: window, source: 'src/config.js PATIO.snowman, src/patio.js snowman and snowmanOut; tools/unreal-engine/export-scene.js patioSnowmanWindow',
    note: 'The snowman on the lawn beyond the patio hedge (#73, #2445), facing the house, shown in the web\'s snowman months. '
      + 'The web shows it whatever the weather (also with ?snow=0), so the date window is its whole rule.' };
}

/** #2406: where the web stands each pint (its base on the table top) and the world centre of each of its exported meshes,
 *  in web metres and Unreal centimetres, for tools/unreal-engine/tests/test_furnishing.py. */
function patioBeerRows(glasses, names, window) {
  const p = new THREE.Vector3(), box = new THREE.Box3(), c = new THREE.Vector3();
  const rows = glasses.map((g) => {
    g.getWorldPosition(p);
    const meshes = g.children.filter((m) => m.isMesh && !m.isInstancedMesh && names.get(m)).map((m) => {
      if (!m.geometry.boundingBox) m.geometry.computeBoundingBox();
      box.copy(m.geometry.boundingBox).applyMatrix4(m.matrixWorld).getCenter(c);
      return { id: names.get(m), centre: { web: [r4(c.x), r4(c.y), r4(c.z)], unreal: webToUnrealRounded([c.x, c.y, c.z]) } };
    });
    if (!names.get(g) || meshes.length !== 4) throw Error(`patio beer glass not exported whole: ${names.get(g)}, ${meshes.length} meshes`);
    return { id: names.get(g), base: { web: [r4(p.x), r4(p.y), r4(p.z)], unreal: webToUnrealRounded([p.x, p.y, p.z]) }, meshes };
  });
  return { glasses: rows, seasonal: window, source: 'src/patio.js slattable (item.beers) and beersOut; tools/unreal-engine/export-scene.js patioBeerWindow',
    note: 'The two pints on the slat table (#2406): each glass group node, its base on the table top and its glass, bottom, beer and foam meshes. '
      + 'The rising bubbles are a web animation and are not exported.' };
}
