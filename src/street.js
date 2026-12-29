import * as THREE from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { SITE, PATH_LIGHTS, ROAD_LIGHTS, STREET_WEAR, ASPHALT_SURFACE } from './config.js';
import { pathLampSpots } from './pathlamps.js';
import { roadLampSpots } from './roadlamps.js';
import { registerSeasonal } from './seasons.js';
import { wetGround } from './wetground.js';
import { streetWear, addRoadFrame } from './streetwear.js';
import { asphaltTextures, asphaltUV } from './asphaltsurface.js';
import { litterAmount } from './leaflitter.js';
import { samples, onRoad, along, filletOutline, nearestS, pathStrip, vehicleTrim } from './roads.js';
import { glowMaterial, poolGeometry, fadeGlow, fadeGlowWithFog } from './groundglow.js';
import { buildLampHalos, fadeHalos, poolCore } from './lamphalo.js';
import { schoolWallPlan } from './schoolwall.js';
import { cabinetBodyParts } from './elcabinetbody.js';
import { buildDrains } from './drains.js';

// Sankt Lars väg's details (#128, SITE.street; the user's photos in docs/foton/): granite curbs, darker patches
// in the asphalt, slender street lamps with a curved arm (their heads glow at night, and a soft pool of light lies on
// the ground under each, #434: additive decals, no lights), a zebra crossing, optional local work signals/warnings, a
// cobbled corner, and fallen leaves on the pavements in the autumn months. A handful of draw calls.

const S = SITE.street;
const nonIndexed = (g) => (g.index ? g.toNonIndexed() : g);
const keepPN = (g) => { g = nonIndexed(g); for (const k of Object.keys(g.attributes)) if (k !== 'position' && k !== 'normal') g.deleteAttribute(k); return g; };
const merged = (geos, mat, shadow = true) => { const m = new THREE.Mesh(mergeGeometries(geos.map(keepPN)), mat); m.castShadow = shadow; m.receiveShadow = true; return m; };
/** #2103: the repair patches' asphalt: the shared aggregate maps (world-metre UVs), a darker tone, a little smoother. */
const patchMaterial = () => { const t = asphaltTextures(), P = STREET_WEAR.patch, c = new THREE.Color().setScalar(P.tone); // linear: × the aggregate map
  const m = new THREE.MeshStandardMaterial({ color: c, map: t.color, bumpMap: t.surface, bumpScale: ASPHALT_SURFACE.depth, roughnessMap: t.surface, roughness: P.roughness });
  m.name = 'street-asphalt-patch'; return m; };
const flatRect = (x0, x1, z0, z1, y) => new THREE.PlaneGeometry(x1 - x0, z1 - z0).rotateX(-Math.PI / 2).translate((x0 + x1) / 2, y, (z0 + z1) / 2);

/** #1554: a quad whose four corners follow the ground (a crossing bar on the sloping bridge approach), `lift` m over it. */
const groundRect = (x0, x1, z0, z1, lift, groundY, step = 0.5) => {
  // cut into `step` m cells so the bar follows the terrain's folds (the road under it is cut along them), each cell flat between its corners' ground heights
  const pos = [], nx = Math.max(1, Math.round((x1 - x0) / step)), nz = Math.max(1, Math.round((z1 - z0) / step)), v = (x, z) => [x, groundY(x, z) + lift, z];
  for (let i = 0; i < nx; i++) for (let j = 0; j < nz; j++) {
    const a = x0 + (x1 - x0) * i / nx, b = x0 + (x1 - x0) * (i + 1) / nx, c = z0 + (z1 - z0) * j / nz, d = z0 + (z1 - z0) * (j + 1) / nz;
    pos.push(...v(a, c), ...v(a, d), ...v(b, d), ...v(a, c), ...v(b, d), ...v(b, c));
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  g.computeVertexNormals();
  return g;
};

/** #1554: the road's refuge island at the bridge's north end: a low kerb block whose top and sides follow the sloping ground, and its yellow bollards. */
export function bridgeheadIsland(groundY) {
  const I = S.bridgehead.island, c = [[I.x0, I.z0], [I.x1, I.z0], [I.x1, I.z1], [I.x0, I.z1]];
  const top = c.map(([x, z]) => [x, groundY(x, z) + I.lift + I.h, z]), bot = c.map(([x, z]) => [x, groundY(x, z) - 0.02, z]), pos = [];
  const quad = (a, b, d, e) => pos.push(...a, ...b, ...d, ...a, ...d, ...e);
  quad(top[0], top[3], top[2], top[1]); // up
  for (let i = 0; i < 4; i++) { const j = (i + 1) % 4; quad(top[i], bot[i], bot[j], top[j]); } // sides, whichever way they wind: normals are fixed below
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  g.computeVertexNormals();
  const n = g.attributes.normal, cx = (I.x0 + I.x1) / 2, cz = (I.z0 + I.z1) / 2, p = g.attributes.position;
  for (let t = 0; t < p.count; t += 3) { // turn every side face outwards (away from the centre)
    const fx = (p.getX(t) + p.getX(t + 1) + p.getX(t + 2)) / 3 - cx, fz = (p.getZ(t) + p.getZ(t + 1) + p.getZ(t + 2)) / 3 - cz;
    if (n.getY(t) > 0.5) continue;
    if (n.getX(t) * fx + n.getZ(t) * fz < 0) { const a = [p.getX(t + 1), p.getY(t + 1), p.getZ(t + 1)], b = [p.getX(t + 2), p.getY(t + 2), p.getZ(t + 2)]; p.setXYZ(t + 1, ...b); p.setXYZ(t + 2, ...a); }
  }
  g.computeVertexNormals();
  const bollards = I.bollards.map(([x, z]) => new THREE.CylinderGeometry(I.bollardR, I.bollardR, I.bollardH, 8).translate(x, groundY(x, z) + I.lift + I.h + I.bollardH / 2, z));
  return { kerb: g, bollards };
}

function cobbleTexture() {
  const c = document.createElement('canvas'); c.width = c.height = 128;
  const g = c.getContext('2d');
  g.fillStyle = '#6d6a66'; g.fillRect(0, 0, 128, 128);
  let s = 5; const r = () => ((s = (s * 16807) % 2147483647) / 2147483647);
  for (let y = 0; y < 128; y += 16) for (let x = (y / 16) % 2 ? -8 : 0; x < 128; x += 16) {
    g.fillStyle = `hsl(30, ${6 + r() * 8}%, ${42 + r() * 18}%)`;
    g.beginPath(); g.ellipse(x + 8, y + 8, 6.5, 6, r(), 0, Math.PI * 2); g.fill();
  }
  const t = new THREE.CanvasTexture(c); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.colorSpace = THREE.SRGBColorSpace; t.repeat.setScalar(1 / S.cobbles.tile);
  return t;
}

/** #2077: the cobbled inset occupies the existing pavement strip, using the very same sampled edges/heights.
 * The anchors choose a short section; no new road, kerb or walking surface is created. UVs keep stone scale in metres. */
export function cobbledCornerGeometry(groundY, cb = S.cobbles) {
  const road = SITE.roads.find(r => r.name === cb.road), width = road.walks.find(w => w.side === cb.side).w;
  const a = nearestS(road, ...cb.from), b = nearestS(road, ...cb.to);
  const selected = samples(road).filter(p => p.s >= Math.min(a, b) && p.s <= Math.max(a, b));
  const strip = { ...road, _samples: selected }, lo = w => cb.side > 0 ? w / 2 : -w / 2 - width,
    hi = w => cb.side > 0 ? w / 2 + width : -w / 2;
  const g = pathStrip(strip, lo, hi, cb.lift, groundY, false, undefined, vehicleTrim());
  const p = g.attributes.position, uv = g.attributes.uv;
  for (let i = 0; i < p.count; i++) uv.setXY(i, p.getX(i), p.getZ(i));
  return g;
}

/** One street lamp along local −x… pointing its arm towards +z (rotated per spot): pole, arm, head. */
function lampGeometry() {
  const { h, arm } = S.lamps;
  const pole = new THREE.CylinderGeometry(0.05, 0.08, h, 8).translate(0, h / 2, 0);
  const bend = new THREE.TorusGeometry(0.35, 0.035, 6, 10, Math.PI / 2).rotateY(Math.PI / 2).translate(0, h, 0.35);
  const reach = new THREE.CylinderGeometry(0.035, 0.035, arm - 0.35, 6).rotateX(Math.PI / 2).translate(0, h + 0.35, 0.35 + (arm - 0.35) / 2);
  const housing = new THREE.BoxGeometry(0.22, 0.09, 0.5).translate(0, h + 0.32, arm);
  return { body: [pole, bend, reach, housing], glass: new THREE.BoxGeometry(0.18, 0.02, 0.42).translate(0, h + 0.27, arm) };
}

/** Granite curbs (15 cm, 10 cm proud of the road) along a polyline of road-edge points; `out(p)` = a point just
 * outside the asphalt next to p: no curb where that lies on a road (a junction's mouth). Each block follows the slope. */
function curbRun(pts, out, groundY, list) {
  const m = new THREE.Matrix4(), up = new THREE.Vector3(0, 1, 0);
  for (let k = 1; k < pts.length; k++) {
    const p = pts[k - 1], q = pts[k], mid = { x: (p.x + q.x) / 2, z: (p.z + q.z) / 2, nx: (p.nx + q.nx) / 2, nz: (p.nz + q.nz) / 2 };
    if (onRoad(...out(mid))) continue;
    const a = new THREE.Vector3(p.x, groundY(p.x, p.z) + 0.04, p.z), b = new THREE.Vector3(q.x, groundY(q.x, q.z) + 0.04, q.z);
    const len = a.distanceTo(b);
    if (len < 1e-3) continue;
    m.lookAt(b, a, up).setPosition(a.clone().add(b).multiplyScalar(0.5));
    list.push(new THREE.BoxGeometry(0.15, 0.12, len + 0.02).applyMatrix4(m));
  }
}

// The support uses the very same transformed boxes as the rendered curbs, not a parallel road-width guess.
function curbGeometries(groundY) {
  // curbs along both edges of the roads with a centre line, and round the junctions' fillets (#257)
  const curbs = [];
  for (const r of SITE.roads) {
    if (r.path) {
      const P = samples(r);
      for (const side of [-1, 1]) {
        const edge = P.map((p) => ({ x: p.x + p.nx * side * (p.w / 2 + 0.075), z: p.z + p.nz * side * (p.w / 2 + 0.075), nx: p.nx * side, nz: p.nz * side }));
        curbRun(edge, (p) => [p.x + p.nx * 0.3, p.z + p.nz * 0.3], groundY, curbs);
      }
    }
    for (const f of r.fillets || []) {
      const cx = f.x + f.sx * f.r, cz = f.z + f.sz * f.r;
      const arc = filletOutline(f).slice(1).map(([x, z]) => { const l = Math.hypot(cx - x, cz - z); return { x: x + ((cx - x) / l) * 0.075, z: z + ((cz - z) / l) * 0.075, nx: (cx - x) / l, nz: (cz - z) / l }; });
      curbRun(arc, (p) => [p.x + p.nx * 0.3, p.z + p.nz * 0.3], groundY, curbs);
    }
  }
  return curbs;
}
let curbCells, yardCurbCells;
function indexCurbBoxes(geometries) {
  const cells=new Map();
  for(const g of geometries) {
    // BoxGeometry retains its transformed +Y face at vertices 8..11. Its top is the real sloping quad.
    const a=g.attributes.position,quad=[8,9,11,10].map(i=>new THREE.Vector3().fromBufferAttribute(a,i));
    const normal=new THREE.Vector3().fromBufferAttribute(g.attributes.normal,8),b=new THREE.Box3().setFromPoints(quad),item={quad,normal,d:normal.dot(quad[0])};
    for(let ix=Math.floor(b.min.x/2);ix<=Math.floor(b.max.x/2);ix++)for(let iz=Math.floor(b.min.z/2);iz<=Math.floor(b.max.z/2);iz++) {
      const key=ix+','+iz;if(!cells.has(key))cells.set(key,[]);cells.get(key).push(item);
    }
  }
  return cells;
}
/** Number of curb boxes; they are the first boxes in buildStreet's grey batch (36 vertices each), before the shelter paving and the island kerb (#1729). */
export function curbBoxCount(groundY) { const geos=curbGeometries(groundY),n=geos.length;for(const g of geos)g.dispose();return n; }
/** StreetLife registers its actual existing 5 cm concrete edges before merging their render geometry. */
export function registerBicycleYardEdges(geometries) { yardCurbCells=indexCurbBoxes(geometries); }
/** Bicycle-only curb top. A 2 m spatial index keeps wheel queries independent of scene size. */
export function bicycleCurbY(x,z,groundY) {
  if(!curbCells) {const geos=curbGeometries(groundY);curbCells=indexCurbBoxes(geos);for(const g of geos)g.dispose();}
  let y=-Infinity;
  for(const cells of [curbCells,yardCurbCells])for(const {quad,normal,d} of cells?.get(Math.floor(x/2)+','+Math.floor(z/2))??[]) {
    let pos=false,neg=false;
    for(let i=0;i<4;i++){const a=quad[i],b=quad[(i+1)%4],c=(b.x-a.x)*(z-a.z)-(b.z-a.z)*(x-a.x);if(c>1e-9)pos=true;if(c<-1e-9)neg=true;}
    if(!(pos&&neg))y=Math.max(y,(d-normal.x*x-normal.z*z)/normal.y);
  }
  return y;
}

/** #1534: the concrete slabs in front of the bus shelter in the school wall's east end (src/schoolwall.js), from the wall
 * (in the shelter: its back wall) to the road's curb, following the bend; the timetable pillar and the two stones. */
function shelterPaving(groundY) {
  const P = S.shelterPaving, plan = schoolWallPlan();
  if (!P || !plan) return [];
  const sh = plan.shelter, front = SITE.school.wall.z + plan.t / 2;
  const top = (x) => (sh && x > (sh.wallEnd ?? sh.x1) ? sh.backZ - P.behind : sh && x >= sh.x0 ? sh.backZ : front); // past the open end: on into the campus road's mouth
  const xs = [];
  for (let x = P.x0; x < P.x1; x += P.step) xs.push(x);
  xs.push(P.x1);
  if (sh) xs.push(sh.x0 - 1e-3, sh.x0, sh.x1, sh.x1 + 1e-3);
  xs.sort((a, b) => a - b);
  const col = xs.map((x) => { let z = top(x); while (z < 0 && !onRoad(x, z + 0.05, P.curb)) z += 0.05; return [x, top(x), z]; });
  const pos = [], v = (x, z) => [x, groundY(x, z) + P.lift, z];
  for (let i = 1; i < col.length; i++) {
    const [xa, ta, ba] = col[i - 1], [xb, tb, bb] = col[i];
    if (xb - xa < 1e-6) continue;
    pos.push(...v(xa, ta), ...v(xa, ba), ...v(xb, bb), ...v(xa, ta), ...v(xb, bb), ...v(xb, tb)); // counter-clockwise seen from above
  }
  const slabs = new THREE.BufferGeometry();
  slabs.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  slabs.computeVertexNormals();
  const T = S.timetable, [tx, tz] = T.at;
  const out = [slabs, new THREE.BoxGeometry(T.w, T.h, T.d).translate(tx, groundY(tx, tz) + T.h / 2, tz)];
  for (const [x, z, r] of [...S.stones, ...(sh?.boulder ? [[sh.boulder.x, sh.boulder.z, sh.boulder.r]] : [])]) out.push(new THREE.IcosahedronGeometry(r, 0).scale(1.25, 0.7, 1).translate(x, groundY(x, z) + r * 0.45, z));
  return out;
}

/** Each repair lies on one planar stretch of road. Keep one quad per patch, 4 mm above the asphalt (+12 mm). */
export function asphaltPatchGeometry([x, z, w, d], roadGround) {
  return groundRect(x - w / 2, x + w / 2, z - d / 2, z + d / 2, 0.016, roadGround, Math.max(w, d));
}

export function buildStreet(groundY, pathGround = groundY, trees = []) {
  const group = new THREE.Group(); group.name='street-details';
  const grey = wetGround(new THREE.MeshStandardMaterial({ color: 0xa9a7a2, roughness: 0.85 }), 'paving'); // #2099: kerbs and slabs wet in rain
  const curbs = curbGeometries(groundY);
  const island = bridgeheadIsland(pathGround); // #1554: the road's own surface follows the rendered terrain (pathGround), not the analytic groundY
  group.add(merged([...curbs, ...shelterPaving(groundY), island.kerb], grey, false)); // #1534: the shelter's slabs, pillar and stones share the curbs' grey
  // #3427: use the same road height as the drains. A fixed world height left the HepCat repair floating over the slope.
  const roadGround = (x, z) => Math.max(groundY(x, z), pathGround(x, z));
  const patches = merged([...S.patches, ...STREET_WEAR.patches].map(rect => asphaltPatchGeometry(rect, roadGround)),
    wetGround(patchMaterial(), 'asphalt'), false);
  asphaltUV(patches.geometry); patches.name = 'street-asphalt-patches';
  group.add(patches);
  // #2121: manhole covers, gully grates by the kerbs and the courtyard's drain grates (one flat vertex-coloured mesh)
  group.add(buildDrains(roadGround, groundY));
  // zebra crossing: 50 cm white bars along the traffic, across the road
  const cr = S.crossing, bars = [];
  for (let z = cr.z0 + 0.25; z + 0.5 <= cr.z1; z += 1.0) bars.push(flatRect(cr.x0, cr.x1, z, z + 0.5, 0.018));
  for (const c of S.bridgehead.crossings) { // #1554: across the north-south road at the bridge, bars clear of the island
    const I = S.bridgehead.island;
    for (let x = c.x0 + 0.25; x + 0.5 <= c.x1 + 1e-9; x += 1.0) if (x + 0.5 <= I.x0 || x >= I.x1) bars.push(groundRect(x, x + 0.5, c.z0, c.z1, 0.045, pathGround));
  }
  const zebra = merged(bars, wetGround(streetWear(new THREE.MeshStandardMaterial({ color: 0xeeeeea, roughness: 0.7 }), 'paint'), 'paint'), false);
  addRoadFrame(zebra.geometry); zebra.name = 'street-zebra'; // #2103: the bars flake where the wheels run
  group.add(zebra);
  // cobbled corner
  const cb = S.cobbles;
  const cobbleGround = (x, z) => Math.max(groundY(x, z), pathGround(x, z));
  cobbleGround.grid = pathGround.grid;
  const cob = new THREE.Mesh(cobbledCornerGeometry(cobbleGround, cb), wetGround(new THREE.MeshStandardMaterial({ map: cobbleTexture(), roughness: 0.8 }), 'paving'));
  cob.name = 'street-cobbled-corner';
  cob.receiveShadow = true;
  group.add(cob);
  // street lamps (instanced): along our pavement facing the road, and along the east leg
  const spots = [];
  for (const row of S.lamps.rows) {
    const road = SITE.roads.find((r) => r.name === row.road);
    for (const p of along(road, row.from, row.to, row.step, (w) => row.side * (w / 2 + row.off))) {
      spots.push([p.x, p.z, Math.atan2(-row.side * p.nx, -row.side * p.nz)]); // the arm over the road: (sin yaw, cos yaw)
    }
  }
  // #1363: park fittings share all three existing batches, materials and night control.
  const paths = pathLampSpots(trees);
  group.userData.pathLamps = paths;
  spots.push(...paths.map(p => [p.x,p.z,p.yaw,true]));
  const pathEnd = spots.length;
  const roads = roadLampSpots(trees, spots.map(([x,z])=>({x,z})));
  group.userData.roadLamps = roads;
  spots.push(...roads.map(p=>[p.x,p.z,p.yaw,'road']));
  const L = lampGeometry();
  const body = new THREE.InstancedMesh(mergeGeometries(L.body.map(keepPN)), new THREE.MeshStandardMaterial({ color: 0x3a3d40, roughness: 0.6, metalness: 0.3 }), spots.length);
  const headMat = new THREE.MeshStandardMaterial({ color: 0xf2efe6, emissive: 0xffe2a8, emissiveIntensity: 0, roughness: 0.4 });
  const head = new THREE.InstancedMesh(keepPN(L.glass), headMat, spots.length);
  const m = new THREE.Matrix4(), q = new THREE.Quaternion(), one = new THREE.Vector3(1, 1, 1), lampAt = [];
  spots.forEach(([x, z, yaw, path], i) => {
    one.set(1, path === true ? PATH_LIGHTS.height / S.lamps.h : 1, 1);
    m.compose(new THREE.Vector3(x, (path ? pathGround : groundY)(x, z), z), q.setFromAxisAngle(new THREE.Vector3(0, 1, 0), yaw), one);
    body.setMatrixAt(i, m); head.setMatrixAt(i, m);
    // #2039: the head (the glass) and its pool's mean radius, for the avatars' lamp light (avatarlight.js lampLight)
    const shape = path === true ? PATH_LIGHTS.pool : path === 'road' ? ROAD_LIGHTS.pool : S.lamps.pool, at = new THREE.Vector3(0, S.lamps.h + 0.27, S.lamps.arm).applyMatrix4(m);
    lampAt.push(at.x, at.y, at.z, (shape.along + shape.across) / 2);
  });
  body.castShadow = true;
  body.name = 'streetLampPosts'; head.name = 'streetLampHeads';
  group.add(body, head);
  // #434: a warm pool on the ground under each head (one merged additive mesh), a little longer along the road
  const P = S.lamps.pool;
  const poolGeometries = spots.map(([x, z, yaw, path]) => {
    const ax = Math.sin(yaw), az = Math.cos(yaw); // the arm's direction (across the road)
    const shape = path === true ? PATH_LIGHTS.pool : path === 'road' ? ROAD_LIGHTS.pool : P;
    return poolGeometry(x + ax * S.lamps.arm, z + az * S.lamps.arm, -az, ax,
      shape.along, shape.across, path ? pathGround : groundY, path ? shape : {});
  });
  const pools = new THREE.Mesh(mergeGeometries(poolGeometries), poolCore(fadeGlowWithFog(glowMaterial(P.color)), P)); // #2104: brighter under the head
  pools.userData.pathStart = poolGeometries.slice(0, pathEnd-paths.length).reduce((n,g)=>n+g.attributes.position.count,0);
  pools.userData.roadStart = poolGeometries.slice(0,pathEnd).reduce((n,g)=>n+g.attributes.position.count,0);
  pools.name = 'streetLampPools';
  pools.visible = false;
  pools.renderOrder = 2;
  group.add(pools);
  // #2104: a soft halo round each head (one additive billboard mesh, the same fade as the pools)
  const H = S.lamps.halo;
  const halos = buildLampHalos(lampAt, { ...H, scale: (i) => (spots[i][3] === true ? H.path : 1) });
  group.add(halos);
  let lit = false, glow = 0;
  // the building site's temporary traffic light (yellow case on a trolley) and warning triangles on stands
  const tl = S.trafficLight, yellow = [], black = [], lamps = [];
  if(tl){
  yellow.push(new THREE.BoxGeometry(0.5, 0.35, 0.4).translate(tl.x, 0.25, tl.z), new THREE.CylinderGeometry(0.04, 0.04, 1.9, 8).translate(tl.x, 1.3, tl.z));
  black.push(new THREE.BoxGeometry(0.22, 0.75, 0.28).translate(tl.x, 2.5, tl.z)); // a head facing each way along the road
  for (const [dy, col] of [[0.22, 0xff2a1a], [0, 0xffb21a], [-0.22, 0x2aff6a]]) {
    lamps.push([mergeGeometries([-1, 1].map((sx) => keepPN(new THREE.CircleGeometry(0.075, 14).rotateY(sx * Math.PI / 2).translate(tl.x + sx * 0.142, 2.5 + dy, tl.z)))), col]);
  }
  }
  for (const [x, z] of S.warnings) {
    black.push(new THREE.CylinderGeometry(0.025, 0.025, 1.0, 6).translate(x, 0.5, z), new THREE.BoxGeometry(0.5, 0.05, 0.35).translate(x, 0.03, z));
    yellow.push(new THREE.CylinderGeometry(0.0001, 0.4, 0.05, 3).rotateX(Math.PI / 2).rotateZ(Math.PI).translate(x, 1.2, z - 0.03)); // the triangle
  }
  yellow.push(...island.bollards); // #1554: the island's bollards share the yellow batch
  group.add(merged(yellow, new THREE.MeshStandardMaterial({ color: 0xf2c014, roughness: 0.5 })));
  if(black.length)group.add(merged(black, new THREE.MeshStandardMaterial({ color: 0x1b1c1e, roughness: 0.6 })));
  const signalMats = lamps.map(([geo, col], i) => { const mat = new THREE.MeshStandardMaterial({ color: 0x222222, emissive: col, emissiveIntensity: i === 0 ? 1.2 : 0.05 }); group.add(new THREE.Mesh(geo, mat)); return mat; });
  // signs (#129): canvas faces on both sides, poles merged
  const poles = [], faces = [];
  const texCache = new Map(); // #1554: signs of one kind (the two crossing signs) share one texture
  const sign = (draw, w, h, [x, z, yaw], y, { pole = true, tex = 256, label = '', faceOffset = .012 } = {}) => {
    let t = texCache.get(draw);
    if (!t) {
      const c = document.createElement('canvas'); c.width = tex; c.height = Math.round((tex * h) / w);
      draw(c.getContext('2d'), c.width, c.height);
      t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; texCache.set(draw, t);
    }
    const r = THREE.MathUtils.degToRad(yaw);
    for (const back of [0, Math.PI]) {
      const pl = new THREE.Mesh(new THREE.PlaneGeometry(w, h), new THREE.MeshStandardMaterial({ map: t, roughness: 0.6, userData: { exportMap: true } })); // exportMap: the Unreal export keeps the picture (#2362)
      pl.position.set(x + Math.sin(r + back) * faceOffset, y + groundY(x, z), z + Math.cos(r + back) * faceOffset);
      pl.rotation.y = r + back;
      if(label){pl.name='street-bus-stop-sign';pl.userData.label=label;}
      faces.push(pl);
    }
    if (pole) poles.push(new THREE.CylinderGeometry(0.03, 0.03, y + h / 2, 8).translate(x, groundY(x, z) + (y + h / 2) / 2, z));
  };
  const stopSign = (g, w, h) => { // Generic Swedish bus-stop board, no operator logo; one shared canvas for both poles.
    g.fillStyle = '#f6c21a'; g.fillRect(0, 0, w, h); g.fillStyle = '#1d4f91'; g.fillRect(10, 10, w - 20, h * 0.62);
    g.fillStyle = '#fff'; g.fillRect(w * 0.25, h * 0.14, w * 0.5, h * 0.3); g.fillStyle = '#1d4f91'; g.fillRect(w * 0.3, h * 0.18, w * 0.4, h * 0.12);
    g.beginPath(); g.arc(w * 0.35, h * 0.47, 12, 0, 7); g.arc(w * 0.65, h * 0.47, 12, 0, 7); g.fillStyle = '#fff'; g.fill();
    const split=S.busStopName.lastIndexOf(' '),lines=[S.busStopName.slice(0,split),S.busStopName.slice(split+1)];
    g.fillStyle='#111';g.textAlign='center';
    lines.forEach((line,i)=>{let size=32;g.font=`bold ${size}px sans-serif`;while(size>16&&g.measureText(line).width>w-24)g.font=`bold ${--size}px sans-serif`;g.fillText(line,w/2,h*(i?.91:.77),w-24);});
  };
  for(const at of[S.busStop,S.restoredBusStop])sign(stopSign,.42,.62,at,2.3,{label:S.busStopName,faceOffset:S.busStopFaceOffset});
  sign((g, w, h) => { // "parkering förbjuden": a red ring, a blue disc, one red bar
    g.beginPath(); g.arc(w / 2, h / 2, w / 2 - 4, 0, 7); g.fillStyle = '#d61f26'; g.fill();
    g.beginPath(); g.arc(w / 2, h / 2, w / 2 - 30, 0, 7); g.fillStyle = '#1d5fb4'; g.fill();
    g.save(); g.translate(w / 2, h / 2); g.rotate(-Math.PI / 4); g.fillStyle = '#d61f26'; g.fillRect(-w / 2 + 26, -14, w - 52, 28); g.restore();
  }, 0.6, 0.6, S.noParking, 2.2);
  sign((g, w, h) => { g.fillStyle = '#151515'; g.fillRect(0, 0, w, h); g.fillStyle = '#f2e2c6'; g.textAlign = 'center';
    g.font = 'bold 50px Georgia, serif'; g.fillText('HEPCAT', w / 2, h * 0.3); g.font = 'italic 38px Georgia, serif'; g.fillText('Store', w / 2, h * 0.45);
    g.font = '22px sans-serif'; g.fillText('Välkommen in!', w / 2, h * 0.75); }, 0.6, 0.9, S.aBoard, 0.55, { pole: false });
  // #1554: the blue "pedestrian crossing" signs at the bridge's crossing and the orange vertical HEMSÖ flag by the school's yard (all guess, see SITE.street.bridgehead)
  const BH = S.bridgehead;
  const crossingSign = (g, w, h) => {
    g.fillStyle = '#fff'; g.fillRect(0, 0, w, h); g.fillStyle = '#1d4f91'; g.fillRect(w * 0.05, h * 0.05, w * 0.9, h * 0.9);
    g.fillStyle = '#fff'; g.beginPath(); g.moveTo(w * 0.5, h * 0.14); g.lineTo(w * 0.86, h * 0.82); g.lineTo(w * 0.14, h * 0.82); g.closePath(); g.fill();
    g.fillStyle = '#111'; g.beginPath(); g.arc(w * 0.5, h * 0.4, w * 0.045, 0, 7); g.fill(); g.fillRect(w * 0.47, h * 0.45, w * 0.06, h * 0.22);
  };
  for (const at of BH.signs) sign(crossingSign, 0.6, 0.6, at, BH.signY, { tex: 128 });
  const F = BH.flag;
  sign((g, w, h) => {
    g.fillStyle = '#e8883a'; g.fillRect(0, 0, w, h); g.fillStyle = '#fff'; g.translate(w / 2, h / 2); g.rotate(-Math.PI / 2);
    g.font = `bold ${Math.round(w * 0.72)}px sans-serif`; g.textAlign = 'center'; g.textBaseline = 'middle'; g.fillText('HEMSÖ', 0, 0);
  }, F.w, F.h, [...F.at, F.yaw], F.pole - F.h / 2, { tex: 128 });
  poles.push(...cabinetBodyParts(pathGround)); // #1707: the grey electrical cabinet's body (its door and the spray cans: src/elcabinet.js); no draw call of its own
  group.add(merged(poles, new THREE.MeshStandardMaterial({ color: 0x8e9296, roughness: 0.4, metalness: 0.5 })), ...faces);
  // fallen leaves on the pavements and verges in the autumn months (one instanced mesh)
  let seed = 9; const rnd = () => ((seed = (seed * 16807) % 2147483647) / 2147483647);
  const leaf = new THREE.InstancedMesh(new THREE.CircleGeometry(0.045, 5).rotateX(-Math.PI / 2), new THREE.MeshStandardMaterial({ roughness: 0.9, side: THREE.DoubleSide }), S.leaves.n);
  const c = new THREE.Color();
  for (let i = 0; i < S.leaves.n; i++) {
    const [x0, x1, z0, z1] = S.leaves.areas[i % S.leaves.areas.length]; // (#2105: interleaved, so a smaller count thins every area)
    const lx = x0 + rnd() * (x1 - x0), ly = 0.02 + rnd() * 0.004, lz = z0 + rnd() * (z1 - z0); // on the ground (#256)
    m.compose(new THREE.Vector3(lx, ly + groundY(lx, lz), lz), q.setFromAxisAngle(new THREE.Vector3(0, 1, 0), rnd() * 6.3), one.set(0.7 + rnd() * 0.7, 1, 0.5 + rnd() * 0.5));
    leaf.setMatrixAt(i, m);
    leaf.setColorAt(i, c.setHSL(0.04 + rnd() * 0.1, 0.6 + rnd() * 0.3, 0.3 + rnd() * 0.2));
  }
  leaf.receiveShadow = true;
  group.add(leaf);
  registerSeasonal((month) => { leaf.count = Math.round(S.leaves.n * Math.min(1, litterAmount(month))); leaf.visible = S.leaves.months.includes(month) && leaf.count > 0; }); // #2105: more towards late autumn
  let phase = 0, last = performance.now();
  return {
    object: group,
    /** #2039: the lamps as a light set for the avatars: `at` = [x, y, z, reach, …] per head, `glow` 0 … 1 (the pools' fade). */
    lamps: { at: Float32Array.from(lampAt), get glow() { return glow; } },
    /** night 0 (day) … 1: the lamp heads glow and their pools fade in; the traffic light cycles (called with the window lights). */
    update(night) {
      const now = performance.now(), dt = Math.min(1, (now - last) / 1000);
      if (!lit && night > P.on) lit = true; else if (lit && night < P.off) lit = false; // hysteresis: no flicker at dusk
      glow = fadeGlow(pools, glow, lit, dt, P.fade, P.peak);
      headMat.emissiveIntensity = 1.6 * glow;
      fadeHalos(halos, glow, H.peak);
      phase = (phase + dt) % 30;
      last = now;
      const state = phase < 12 ? 0 : phase < 14 ? 1 : phase < 28 ? 2 : 1; // red, yellow, green, yellow
      signalMats.forEach((mat, i) => { mat.emissiveIntensity = i === state ? 1.4 : 0.05; });
    },
  };
}
