import { modelURL } from './modelurl.js';
import * as THREE from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { SITE, SEASON, BICYCLE, BICYCLE_GRIP, CAR_VARIANTS } from './config.js';
import { pavingTexture } from './patio.js';
import { registerSnow } from './seasons.js';
import { grassMaterial, grassUV } from './grass.js';
import { buildCar, MEGANE } from './carmodel.js';
import { parkedCarMaterials, trimU } from './carfinish.js';
import { groundY } from './surroundings.js';
import { registerBicycleYardEdges } from './street.js';
import { buildVehicleShadow, itemsFromMatrices } from './vehicleshadow.js';
import { carTypeFor, warpGeometry } from './carvariants.js';
import { boxwood } from './boxwood.js';
import { onRoad, onWalk } from './roads.js';
import { freeCanvasAfterUpload, lowMemory } from './lowmemory.js';
import { addBikeParts, turnableInstancedBikes } from './bikeshader.js';

// Life on the street (#113, SITE.life): the car park (one row along the hedge, #208, #260) with parked cars (instanced: a body with a
// colour per car, trim, glass, tyres — four draw calls; the bodies from carmodel.js, #251), its white stall lines, the low green strip
// along Hus L's entrances, bikes only in the racks of the bike yard NW of Hus L (two draw calls), the yard's paving
// and lawns (#260). Returns { object, segments } (the parked cars and the racks block the way).

const L = SITE.life;
const keep = (g) => { const n = g.index ? g.toNonIndexed() : g; for (const k of Object.keys(n.attributes)) if (k !== 'position' && k !== 'normal' && k !== 'uv') n.deleteAttribute(k); return n; };
const merge = (geos) => mergeGeometries(geos.map(keep));
const box = (sx, sy, sz, x, y, z) => new THREE.BoxGeometry(sx, sy, sz).translate(x, y, z);
const flat = (x0, x1, z0, z1, y) => new THREE.PlaneGeometry(x1 - x0, z1 - z0).rotateX(-Math.PI / 2).translate((x0 + x1) / 2, y, (z0 + z1) / 2);

function rng(seed) { let s = seed; return () => ((s = (s * 16807) % 2147483647) / 2147483647); }

/** One parked car, facing +x (#251): the body from carmodel.js (lite), as [paint, trim (vertex colours: black, lights,
 * chrome, rims; a constant uv per part into carfinish.js's surface map, #2097), glass, tyres] geometries for instancing. */
const TRIM = { black: 0x0c0d0f, roof: 0x0b0c0e, lens: 0x15181c, led: 0xdfe4ea, blink: 0xc87a10, tail: 0x8a0f12, chrome: 0xd9dde0, rim: 0x8e949a };
const TYRE = 0x141517; // (the tyres' rubber: the batch's own material, or a trim part of the parked batches, #2201)
export function carGeometry(type = 'compact', { tyresInTrim = false } = {}) {
  const { parts: base } = buildCar(MEGANE, { lite: true });
  // #2201: another body type = the same parts warped (src/carvariants.js); 'compact' is the original geometry, untouched
  const parts = type === 'compact' ? base : Object.fromEntries(Object.entries(base).map(([k, g]) => [k, warpGeometry(g, type, { wheels: k === 'tyre' || k === 'rim' })]));
  const trim = Object.entries(tyresInTrim ? { ...TRIM, tyre: TYRE } : TRIM).filter(([k]) => parts[k]).map(([k, hex]) => {
    const g = keep(parts[k]), c = new THREE.Color(hex), n = g.attributes.position.count, col = new Float32Array(n * 3);
    for (let i = 0; i < n; i++) col.set([c.r, c.g, c.b], i * 3);
    const uv = new Float32Array(n * 2), u = trimU(k); // #2097: one texel of the trim surface map per part (roughness/metalness)
    for (let i = 0; i < n; i++) { uv[i * 2] = u; uv[i * 2 + 1] = 0.5; }
    g.setAttribute('uv', new THREE.BufferAttribute(uv, 2)); g.setAttribute('color', new THREE.BufferAttribute(col, 3));
    return g;
  });
  const bare = (g) => { g = keep(g); g.deleteAttribute('uv'); return g; };
  return [bare(parts.paint), mergeGeometries(trim), bare(parts.glass), tyresInTrim ? null : bare(parts.tyre)];
}

/** The parked cars as instanced batches (#2201): one set of three (paint, trim incl. tyres, glass) per body type that occurs, each
 * tagged `carBatch` = `tag` and `carType` (the view LOD, viewlod.js, pairs them per type). `types[i]` is car i's type. */
export function parkedCarBatches(mats, colors, types, tag, instance = instanced) {
  const [paintMat, trimMat, glassMat] = parkedCarMaterials(); // #2097: clear-coat paint, matte plastic and rubber (the rubber now a trim part)
  const out = [];
  for (const type of Object.keys(CAR_VARIANTS)) {
    const at = types.map((t, i) => (t === type ? i : -1)).filter((i) => i >= 0);
    if (!at.length) continue;
    const m = at.map((i) => mats[i]), c = colors && at.map((i) => colors[i]);
    const [body, trim, glass] = carGeometry(type, { tyresInTrim: true }); // the tyres ride in the trim batch (rubber = a trim part): one draw call fewer per body type
    for (const b of [instance(body, paintMat, m, c), instance(trim, trimMat, m), instance(glass, glassMat, m)]) {
      b.userData.carBatch = tag; b.userData.carType = type; out.push(b);
    }
  }
  return out;
}

/** The coarse parked car for the phone view beyond VIEW_LOD.carNear (#1213), facing +x like carGeometry: the side profile
 * of MEGANE extruded (paint, white: the instance colour tints it), a narrower dark glasshouse on it, a dark block per axle;
 * one geometry with vertex colours (~100 triangles instead of ~5.1 k). */
export function carFarGeometry(S = MEGANE) {
  const top = S.top, front = top.filter(([x]) => x >= S.belt[0][0]), rear = top.filter(([x]) => x <= S.belt.at(-1)[0]);
  const ext = (pts, w, hex) => {
    const g = keep(new THREE.ExtrudeGeometry(new THREE.Shape(pts.map(([x, y]) => new THREE.Vector2(x, y))), { depth: w, bevelEnabled: false }).translate(0, 0, -w / 2));
    return paint(g, hex);
  };
  const paint = (g, hex) => {
    const c = new THREE.Color(hex), n = g.attributes.position.count, col = new Float32Array(n * 3);
    for (let i = 0; i < n; i++) col.set([c.r, c.g, c.b], i * 3);
    if (g.attributes.uv) g.deleteAttribute('uv');
    g.setAttribute('color', new THREE.BufferAttribute(col, 3));
    return g;
  };
  const body = ext([...front, ...S.belt.slice(1, -1), ...rear, ...[...S.bot].reverse()], S.W, 0xffffff);
  const glass = ext([...top.filter(([x]) => x < S.belt[0][0] && x > S.belt.at(-1)[0]), ...[...S.belt].reverse()].reverse(), S.W * 0.86, 0x1a2128);
  const wx = S.wheelbase / 2, d = S.wheelR * 1.8;
  const axles = [wx, -wx].map((x) => paint(keep(new THREE.BoxGeometry(d, S.wheelR + 0.08, S.W * 0.94).translate(x, (S.wheelR + 0.08) / 2, 0)), 0x141517));
  return mergeGeometries([body, glass, ...axles]);
}

let spokeMap;
/** A small shared radial spoke pattern; drawn as a wheel-sized alpha card, not individual geometry. */
export function bikeSpokeTexture() {
  if (spokeMap) return spokeMap;
  const c = document.createElement('canvas'); c.width = c.height = 128;
  const x = c.getContext('2d'); x.clearRect(0, 0, 128, 128); x.strokeStyle = '#fff'; x.lineWidth = 1.1;
  for (let i = 0; i < 18; i++) {
    const a = i * Math.PI / 9, px = 64 + Math.cos(a) * 7, py = 64 + Math.sin(a) * 7;
    x.beginPath(); x.moveTo(px, py); x.lineTo(64 + Math.cos(a + Math.PI) * 59, 64 + Math.sin(a + Math.PI) * 59); x.stroke();
  }
  spokeMap = freeCanvasAfterUpload(new THREE.CanvasTexture(c));
  return spokeMap;
}

let bicycleModelData = null;
let bicycleModelLoading = null;

export function loadBicycleModel() {
  if (bicycleModelData) return Promise.resolve(bicycleModelData);
  if (bicycleModelLoading) return bicycleModelLoading;

  bicycleModelLoading = new Promise((resolve, reject) => {
    try {
      const isNode = typeof process !== 'undefined' && process?.versions?.node;
      if (isNode) {
        if (typeof self === 'undefined') globalThis.self = globalThis;
        Promise.all([
          import('node:fs'),
          import('node:path'),
          import('three/examples/jsm/loaders/GLTFLoader.js')
        ]).then(([fs, path, { GLTFLoader }]) => {
          const modelPath = path.resolve(process.cwd(), 'models/bicycle.glb');
          if (!fs.existsSync(modelPath)) {
            resolve(null);
            return;
          }
          const buf = fs.readFileSync(modelPath);
          const arrayBuffer = buf.buffer.slice(buf.byteOffset, buf.byteOffset + buf.byteLength);
          new GLTFLoader().parse(arrayBuffer, '', (gltf) => {
            bicycleModelData = gltf;
            resolve(gltf);
          }, reject);
        }).catch((err) => {
          console.warn('Node GLTF bicycle load fallback:', err);
          resolve(null);
        });
      } else {
        import('three/addons/loaders/GLTFLoader.js').then(({ GLTFLoader }) => {
          const url = modelURL('../models/bicycle.glb', import.meta.url).href;
          new GLTFLoader().load(url, (gltf) => {
            bicycleModelData = gltf;
            resolve(gltf);
          }, undefined, (err) => {
            console.warn('Could not load bicycle.glb:', err);
            resolve(null);
          });
        }).catch(reject);
      }
    } catch {
      resolve(null);
    }
  });

  return bicycleModelLoading;
}

if (typeof window !== 'undefined') {
  loadBicycleModel().catch(() => {});
}

/** One bike along +x (#683): [frame (painted per instance), tyres (rubber), metal (rims, hubs, cranks, chain, pedals), spokes (alpha cards)].
 * A Swedish city bike: ~4 cm tyres, mudguards, rear carrier, shaped saddle, swept handlebar, chainring and pedals (visual guesses).
 * `lod` 1 (near, ~1 400 triangles) or 0 (far, ~480; #704): the same parts and proportions with fewer sides on the tubes and wheels
 * (a bike a few metres away looks the same; the basement's racks swap between the two by distance, `BIKE_LOD` in config). */
export function bikeGeometry(lod = 1) {
  if (bicycleModelData?.scene) {
    const suffix = lod > 0 ? '' : '_Lo';
    const meshes = {};
    bicycleModelData.scene.traverse((obj) => {
      if (obj.isMesh) meshes[obj.name] = obj.geometry;
    });
    const frameG = meshes[`Bicycle_frame${suffix}`] || meshes['Bicycle_frame'];
    const tyresG = meshes[`Bicycle_tyres${suffix}`] || meshes['Bicycle_tyres'];
    const metalG = meshes[`Bicycle_metal${suffix}`] || meshes['Bicycle_metal'];
    const spokesG = meshes[`Bicycle_spokes${suffix}`] || meshes['Bicycle_spokes'];
    if (frameG && tyresG && metalG && spokesG) {
      return [frameG.clone(), tyresG.clone(), metalG.clone(), spokesG.clone()];
    }
  }
  const G = BICYCLE_GRIP;
  const near = lod > 0, T = near ? 6 : 4, TW = near ? 20 : 16; // sides of a tube / segments round a wheel
  const cyl = (r, l, seg = T) => new THREE.CylinderGeometry(r, r, l, seg, 1, !near);
  const tube = (ax, ay, bx, by, r = 0.015) => { const l = Math.hypot(bx - ax, by - ay); return cyl(r, l).rotateZ(Math.atan2(ax - bx, by - ay)).translate((ax + bx) / 2, (ay + by) / 2, 0); };
  const WX = [-0.5, 0.42], WY = 0.34, WR = 0.33;
  const fender = (cx, a0, a1) => new THREE.CylinderGeometry(WR + 0.035, WR + 0.035, 0.065, near ? 14 : 8, 1, true, a0, a1 - a0).rotateX(Math.PI / 2).rotateY(0).translate(cx, WY, 0);
  const saddle = near ? new THREE.SphereGeometry(0.1, 10, 6).scale(1.3, 0.35, 0.95).translate(-0.14, 0.8, 0) : box(0.26, 0.035, 0.19, -0.14, 0.8, 0);
  const fork = [tube(0.42, 0.34, 0.33, 0.78).translate(0, 0, 0.05), tube(0.42, 0.34, 0.33, 0.78).translate(0, 0, -0.05)];
  const stays = [0.045, -0.045].flatMap((z) => [tube(-0.5, 0.34, -0.05, 0.36).translate(0, 0, z), tube(-0.5, 0.34, -0.12, 0.62).translate(0, 0, z)]);
  const frame = merge([tube(-0.05, 0.36, 0.42 - 0.09, 0.4, 0.016), tube(-0.05, 0.36, -0.12, 0.72), tube(-0.12, 0.72, 0.34, 0.76), tube(0.34, 0.76, 0.3, 0.4, 0.017),
    tube(-0.12, 0.62, -0.14, 0.8, 0.012), saddle, ...fork, ...stays,
    tube(0.33, 0.78, 0.33, 0.92, 0.012), cyl(0.011, 0.56).rotateX(Math.PI / 2).translate(0.31, 0.95, 0),
    fender(WX[0], 0.1, Math.PI * 0.9), fender(WX[1], 0.1, Math.PI * 0.8),
    box(0.3, 0.012, 0.11, -0.6, 0.66, 0), tube(-0.5, 0.36, -0.7 + 0.12, 0.66, 0.008),
    box(0.06, 0.04, 0.03, 0.41, 0.43, 0.0)]);
  const tyres = merge([...WX.map((x) => new THREE.TorusGeometry(WR, 0.02, near ? 6 : 4, TW).translate(x, WY, 0)),
    cyl(G.radius, G.length).rotateX(Math.PI / 2).translate(G.x, G.y, G.z),
    cyl(G.radius, G.length).rotateX(Math.PI / 2).translate(G.x, G.y, -G.z)]);
  const metal = merge([...WX.flatMap((x) => [new THREE.TorusGeometry(WR - 0.02, 0.008, near ? 4 : 3, TW).translate(x, WY, 0), cyl(0.02, 0.1, near ? 8 : 5).rotateX(Math.PI / 2).translate(x, WY, 0)]),
    cyl(0.07, 0.008, near ? 12 : 8).rotateX(Math.PI / 2).translate(-0.05, 0.36, 0.06),
    box(0.015, 0.17, 0.015, -0.05, 0.275, 0.09), box(0.015, 0.17, 0.015, -0.05, 0.445, 0.09),
    box(0.1, 0.02, 0.05, -0.05, 0.19, 0.115), box(0.1, 0.02, 0.05, -0.05, 0.53, 0.115),
    box(0.45, 0.008, 0.014, -0.275, 0.4, 0.065), box(0.45, 0.008, 0.014, -0.275, 0.32, 0.065)]);
  const spokes = merge(WX.map((x) => new THREE.PlaneGeometry(WR * 2, WR * 2).translate(x, WY, 0)));
  return [frame, tyres, metal, spokes];
}

/** One wheel stall for a bike built by bikeGeometry() (same frame: origin at the bike, front wheel at x 0.42): two steel arcs
 * either side of the tyre, cradling the wheel (#683, a Velopa-style wheel holder; size is a guess). The caller adds the rail.
 * `lod` 0: coarser arcs (#704). */
export function standGeometry(lod = 1) {
  const arc = (z) => new THREE.TorusGeometry(0.32, 0.011, lod > 0 ? 5 : 3, lod > 0 ? 12 : 8, Math.PI * 0.64).rotateZ(-Math.PI * 0.82).translate(0.42, 0.34, z);
  return merge([arc(0.045), arc(-0.045)]);
}

function instanced(geo, material, mats, colors) {
  const m = new THREE.InstancedMesh(geo, material, mats.length);
  mats.forEach((x, i) => { m.setMatrixAt(i, x); if (colors) m.setColorAt(i, new THREE.Color(colors[i])); });
  m.castShadow = m.receiveShadow = true;
  return m;
}

export function buildStreetLife({ entrances = [] } = {}) {
  const group = new THREE.Group(), segments = [], carFootprints = [], R = rng(17);
  const white = new THREE.MeshStandardMaterial({ color: 0xeeeeea, roughness: 0.7 });
  // the car park: one row of stalls along the hedge, nose to it, from the west end to the drive (#208, #260)
  const lot = L.lot, lines = [], cars = [], carColors = [];
  const rows = [{ z0: lot.z0, z1: lot.z0 + lot.depth, yaw: Math.PI / 2 }];
  for (const row of rows) {
    for (let x = lot.x0; x <= lot.x1 + 1e-6; x += lot.stall) lines.push(flat(x - 0.06, x + 0.06, row.z0, row.z1, 0.02));
    for (let x = lot.x0; x + lot.stall <= lot.x1 + 1e-6; x += lot.stall) {
      if (R() > L.fill) continue;
      const cx = x + lot.stall / 2, cz = (row.z0 + row.z1) / 2 + (R() - 0.5) * 0.3;
      const yaw = row.yaw + (R() - 0.5) * 0.06 + (R() < 0.2 ? Math.PI : 0); // a few reversed in
      cars.push(new THREE.Matrix4().compose(new THREE.Vector3(cx, 0, cz), new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(0, 1, 0), yaw), new THREE.Vector3(0.94 + R() * 0.1, 0.95 + R() * 0.12, 0.96 + R() * 0.07))); // a little variety in size (#251)
      carColors.push(L.carColors[Math.floor(R() * L.carColors.length)]);
      const hx = 0.92, hz = 2.17; // footprint (turned 90°: across x)
      const c = [[cx - hx, cz - hz], [cx + hx, cz - hz], [cx + hx, cz + hz], [cx - hx, cz + hz]];
      carFootprints.push(c);
      c.forEach((p, i) => segments.push([...p, ...c[(i + 1) % 4]]));
    }
  }
  group.add(new THREE.Mesh(merge(lines), white));
  const carTypes = cars.map((_, i) => carTypeFor(i, 2201)); // #2201: body types by a hash of the car's index (the stream R above is untouched)
  group.add(...parkedCarBatches(cars, carColors, carTypes, 'street')); // (#1213: the phone view draws the far ones coarse, src/viewlod.js)
  // the bike yard NW of Hus L (#260): light stone paving, a lighter bike place, lawns
  const tex = pavingTexture(), tw = 2.4;
  tex.wrapS = tex.wrapT = THREE.RepeatWrapping;
  const paved = (r, y) => { const g = flat(r.x0, r.x1, r.z0, r.z1, y), uv = g.attributes.uv; // uv in metres / the texture's width
    for (let i = 0; i < uv.count; i++) uv.setXY(i, uv.getX(i) * (r.x1 - r.x0) / tw, uv.getY(i) * (r.z1 - r.z0) / tw);
    return g; };
  const paveMat = new THREE.MeshStandardMaterial({ map: tex, roughness: 0.85, color: 0xf3efe6 });
  const placeMat = new THREE.MeshStandardMaterial({ map: tex, roughness: 0.85, color: 0xfdfcf8 });
  const pave = new THREE.Mesh(paved(L.yard, 0.012), paveMat), place = new THREE.Mesh(paved(L.bikePlace, 0.016), placeMat);
  pave.receiveShadow = place.receiveShadow = true;
  registerSnow(paveMat, SEASON.snow.paving, 'paving'); registerSnow(placeMat, SEASON.snow.paving, 'paving');
  const lawnMat = grassMaterial(0x5f8a3e);
  registerSnow(lawnMat, SEASON.snow.ground, 'grass');
  const lawn = new THREE.Mesh(merge(L.lawns.map(([x0, x1, z0, z1]) => grassUV(flat(x0, x1, z0, z1, 0.02)))), lawnMat); lawn.receiveShadow = true;
  group.add(pave, place, lawn);
  // the low green strip along Hus L's entrances (#260): a concrete edge, grass, clipped boxwood
  const S = L.strip, edge = [], grass = [];
  for (const [x0, x1] of S.parts) {
    const cx = (x0 + x1) / 2, w = x1 - x0;
    edge.push(box(w, S.h, 0.08, cx, S.h / 2, S.z0 + 0.04), box(w, S.h, 0.08, cx, S.h / 2, S.z1 - 0.04));
    grass.push(grassUV(flat(x0, x1, S.z0 + 0.08, S.z1 - 0.08, S.h - 0.02)));
  }
  group.add(new THREE.Mesh(merge(edge),new THREE.MeshStandardMaterial({color:0xbdb8ae,roughness:.85})),new THREE.Mesh(merge(grass),lawnMat));
  const frontHedge=boxwood({...S.hedge,parts:S.parts,z:(S.z0+S.z1)/2,
    gaps:entrances.map(o=>[o.x0-S.hedge.entranceMargin,o.x1+S.hedge.entranceMargin])});
  frontHedge.position.y=S.h-.02;group.add(frontHedge);
  // #636: its collision segments carry the hedge's top (y, 5th number): a jump over it (player.js `clears`) is not held
  for(const sg of frontHedge.userData.segments)sg[4]=groundY((sg[0]+sg[2])/2,(sg[1]+sg[3])/2)+S.h-.02+S.hedge.height;
  segments.push(...frontHedge.userData.segments);
  // #436: concrete edges between the car park's asphalt and the grass, and round the yard's lawns (one merged mesh)
  const E = L.edges, curbs = [], inR = (r, x, z) => x > r.x0 && x < r.x1 && z > r.z0 && z < r.z1;
  const Wst = SITE.terrain.west.stair;
  const hard = (x, z) => onRoad(x, z) || onWalk(x, z) || SITE.paving.some((r) => inR(r, x, z)) || inR(L.yard, x, z)
    || (x > Wst.x0 - 0.5 && x < Wst.x1 + 0.5 && z > -3.6); // the NW stair down to Karpvägen (#256)
  const edgeRun = (ax, az, bx, bz, ox, oz, check) => { // a straight edge from a to b, (ox, oz) = out of the asphalt / lawn
    const len = Math.hypot(bx - ax, bz - az), n = Math.max(1, Math.round(len / 0.25)), per = Math.max(1, Math.round(E.step / 0.25));
    const at = (k) => [ax + ((bx - ax) * k) / n, az + ((bz - az) * k) / n];
    const box = (k0, k1) => { // sub-pieces k0 … k1 − 1 as one block, its top on the highest ground under it
      const [x0, z0] = at(k0), [x1, z1] = at(k1), mx = (x0 + x1) / 2, mz = (z0 + z1) / 2;
      const y = Math.max(groundY(x0, z0), groundY(x1, z1), groundY(mx, mz)), l = Math.hypot(x1 - x0, z1 - z0) + 0.002;
      curbs.push(new THREE.BoxGeometry(E.w, E.h + 0.08, l).rotateY(Math.atan2(bx - ax, bz - az)).translate(mx, y + (E.h - 0.08) / 2, mz));
    };
    let start = -1;
    for (let k = 0; k <= n; k++) {
      const [mx, mz] = k < n ? at(k + 0.5) : [0, 0];
      const on = k < n && !(check && hard(mx + ox * 0.3, mz + oz * 0.3));
      if (on && start < 0) start = k;
      if (start >= 0 && (!on || k - start === per)) { box(start, k); start = on ? k : -1; }
    }
  };
  const lotR = SITE.roads.find((r) => r.name === E.road);
  if (lotR) {
    const { x0, x1, z0, z1 } = lotR;
    edgeRun(x0, z0, x1, z0, 0, -1, true); edgeRun(x1, z0, x1, z1, 1, 0, true); edgeRun(x1, z1, x0, z1, 0, 1, true); edgeRun(x0, z1, x0, z0, -1, 0, true);
  }
  for (const [x0, x1, z0, z1] of L.lawns) { edgeRun(x0, z0, x1, z0); edgeRun(x1, z0, x1, z1); edgeRun(x1, z1, x0, z1); edgeRun(x0, z1, x0, z0); }
  registerBicycleYardEdges(curbs);
  if (curbs.length) {
    const curbMat = new THREE.MeshStandardMaterial({ color: E.color, roughness: 0.85 });
    registerSnow(curbMat, SEASON.snow.paving, 'paving');
    const cm = new THREE.Mesh(merge(curbs), curbMat);
    cm.name = 'concreteEdges'; cm.receiveShadow = true;
    group.add(cm);
  }
  // #529: bicycles only in the plan's yard racks (front wheel in the rack), never along entrances.
  const bikes = [], bikeColors = [], bikeRecords = [];
  const rack = [], rackSegments = [];
  for (const [ri, r] of L.racks.entries()) {
    const len = (r.n - 1) * r.gap + 0.5, cz = r.z0 + (r.n - 1) * r.gap / 2;
    rack.push(new THREE.CylinderGeometry(0.014, 0.014, len, 8).rotateX(Math.PI / 2).translate(r.x, 0.03, cz));
    for (let k = 0; k < r.n; k++) {
      const z = r.z0 + k * r.gap;
      rack.push(standGeometry().rotateY(r.dir > 0 ? 0 : Math.PI).translate(r.x - r.dir * 0.42, 0, z));
      const color = r.parked[k];
      if (color === undefined) continue;
      // The front wheel (local +0.42) sits at the rack.
      const matrix = new THREE.Matrix4().makeRotationY(r.dir > 0 ? 0 : Math.PI);
      matrix.setPosition(r.x - r.dir * 0.42, 0, z);
      bikeRecords.push({ id: `yard-${ri}-${k}`, index: bikes.length, rack: ri });
      bikes.push(matrix);
      bikeColors.push(color);
    }
    // the rack and its bikes as one block to walk round
    const xa = Math.min(r.x, r.x - r.dir * 1.3), xb = Math.max(r.x, r.x - r.dir * 1.3), za = r.z0 - 0.3, zb = r.z0 + (r.n - 1) * r.gap + 0.3;
    const c = [[xa, za], [xb, za], [xb, zb], [xa, zb]];
    const edges = c.map((p, i) => [...p, ...c[(i + 1) % 4]]); rackSegments.push(edges); segments.push(...edges);
  }
  group.add(new THREE.Mesh(merge(rack), new THREE.MeshStandardMaterial({ color: 0xb4b9bd, roughness: 0.4, metalness: 0.7 })));
  const [frame, tyres, metal, spokes] = bikeGeometry();
  addBikeParts(frame, 'frame'); addBikeParts(tyres, 'tyres'); addBikeParts(metal, 'metal'); addBikeParts(spokes, 'spokes'); // #3377: turnable parts
  const components = [instanced(metal, new THREE.MeshStandardMaterial({ color: 0xb4b9bd, roughness: 0.4, metalness: 0.7 }), bikes), instanced(frame, new THREE.MeshStandardMaterial({ color: 0xffffff, roughness: 0.4, metalness: 0.3 }), bikes, bikeColors),
    instanced(tyres, new THREE.MeshStandardMaterial({ color: 0x141414, roughness: 0.8 }), bikes),
    instanced(spokes, new THREE.MeshStandardMaterial({ color: 0xb4b9bd, alphaMap: bikeSpokeTexture(), alphaTest: 0.35, side: THREE.DoubleSide, metalness: 0.35, roughness: 0.5 }), bikes)];
  for (const mesh of components) mesh.userData.moving = true; // culling follows changed batch bounds
  // #3377: each yard bike's wheels, crank and handlebar turn in the vertex shader from one shared per-instance (wheel, crank, steer)
  const bikeTurn = turnableInstancedBikes(components[0]);
  for (const mesh of components.slice(1)) turnableInstancedBikes(mesh, bikeTurn);
  group.add(...components);
  // #2185: one contact-shadow decal for the street car park's cars and the yard's bikes (a ridden bike takes its strip off, see place())
  const vShadow = buildVehicleShadow([...itemsFromMatrices(cars, 'car', carTypes), ...itemsFromMatrices(bikes, 'bike')], () => 0, { phone: lowMemory, name: 'street-vehicle-shadow' });
  if (vShadow.mesh) group.add(vShadow.mesh);
  // #905: register only actual seeded models, in source order; keep all four shared batches.
  const pickGeometry = new THREE.BoxGeometry(1.7, 1.05, .6), pickMaterial = new THREE.MeshBasicMaterial({ visible: false, side: THREE.DoubleSide });
  const bicycles = bikeRecords.map(record => {
    const original = bikes[record.index].clone(), pos = new THREE.Vector3(), q = new THREE.Quaternion(), scale = new THREE.Vector3();
    original.decompose(pos, q, scale);
    const pick = new THREE.Mesh(pickGeometry, pickMaterial);
    pick.userData.moving = true; // interaction helper, never an invisible projectile obstacle
    group.add(pick);
    const yaw = new THREE.Euler().setFromQuaternion(q, 'YXZ').y;
    pick.position.copy(pos); pick.position.y += .525; pick.rotation.y = yaw;
    const bicycle = { ...record, position: pos, yaw, matrix: original.clone(), original, rackSegments: rackSegments[record.rack], atSource: true, ridden: false,
      place(p, yaw, pitch = 0, ride = null) { // `ride` (#2148, bikeride.js): wheel / crank / steer, turned in the vertex shader (#3377)
        const t = this.index * 3, w = ride?.wheel ?? 0, c = ride?.crank ?? 0, st = ride?.steer ?? 0, a = bikeTurn.array;
        if (a[t] !== w || a[t + 1] !== c || a[t + 2] !== st) { a[t] = w; a[t + 1] = c; a[t + 2] = st; bikeTurn.needsUpdate = true; }
        if (this.matrix && this.position.equals(p) && this.yaw === yaw && (this.pitch ?? 0) === pitch) return;
        this.position.copy(p); this.yaw = yaw; this.pitch = pitch;
        const matrix = new THREE.Matrix4().compose(p, new THREE.Quaternion().setFromEuler(new THREE.Euler(0, yaw, pitch, 'YXZ')), scale);
        this.matrix = matrix;
        for (const mesh of components) {
          mesh.setMatrixAt(this.index, matrix);
          mesh.instanceMatrix.needsUpdate = true;
          mesh.computeBoundingBox();
          mesh.computeBoundingSphere();
        }
        pick.position.copy(p); pick.position.y += .525; pick.rotation.y = yaw;
        const o = original.elements; vShadow.set(cars.length + this.index, Math.abs(p.x - o[12]) + Math.abs(p.z - o[14]) < 0.05 && Math.abs(Math.cos(yaw) - o[0]) < 0.02); // #2185
      },
      footprint(feet, headroom, hurdle) {
        if (this.selfQuery || this.atSource || this.position.y - Math.abs(Math.sin(this.pitch ?? 0)) * (Math.max(-BICYCLE.rear,BICYCLE.front)+BICYCLE.radius) > feet + headroom || this.position.y + BICYCLE.height + Math.abs(Math.sin(this.pitch ?? 0)) * (Math.max(-BICYCLE.rear,BICYCLE.front)+BICYCLE.radius) <= feet - hurdle) return [];
        const dx = Math.cos(this.yaw), dz = -Math.sin(this.yaw), r = BICYCLE.radius;
        const low=BICYCLE.rear-r-Math.max(0,Math.sin(this.pitch??0))*BICYCLE.height, high=BICYCLE.front+r+Math.max(0,-Math.sin(this.pitch??0))*BICYCLE.height;
        return [[low,-r],[high,-r],[high,r],[low,r]].map(([x,z]) => [this.position.x + dx*x-dz*z, this.position.z + dz*x+dx*z]);
      }, components, pick,
    };
    bicycle.target = { name: 'Cykeln', kind: 'bicycle', verb: 'cykla', bicycle, pickable: pick };
    pick.userData.door = bicycle.target;
    return bicycle;
  });
  return { object: group, segments, bicycles, carFootprints, rackSegments };
}
