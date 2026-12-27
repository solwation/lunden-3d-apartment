import {solarPanelUV,solarPanelMaterial} from './solarsurface.js';
import { neighborGlass } from './neighborglass.js';
import { paneTints } from './glasspanes.js';
import { interiorGlass, roomVertex, roomsOn, setRoomNight } from './interiormap.js';
import { GLASS_PANES as GP } from './config.js';
import { railMetal } from './railmetal.js';
import * as THREE from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { DECAL_OFFSET, HUS_L as H, HUS_L_REVEAL as RV, HUS_L_DOWNPIPES as DP, ENTRANCE_PLANTS as EP, NEIGHBOR_OPENINGS as O, COLORS, BRICK_SURFACE, FENCE_HEIGHT, SEASON, VERTICAL, storeyFloor, CORE, DOOR_HEIGHT, DOOR_TRIM, RENDER_SURFACE } from './config.js';
import { registerSnow } from './seasons.js';
import { entryParts, entryMaterials, entryHandleParts } from './entrancedoor.js';
import { wallLine, wallRect } from './roofs.js';
import { groundY } from './surroundings.js';
import { glowMaterial, poolGeometry, washGeometry, fadeGlow } from './groundglow.js';
import { pavingTexture } from './patio.js';
import { pavingMaterial } from './pavingsurface.js';
import { patioHedgeGeometry } from './patiohedge.js';
import { screenWallParts } from './screenwall.js';
import { portikPlan } from './portik.js';
import { buildEntrancePlants } from './entranceplants.js';
import { buildTerraceDecor } from './terracedecor.js';
import { buildPatioDecor } from './patiodecor.js';
import { lowMemory } from './lowmemory.js';
import { brickSurfaceTexture } from './bricksurface.js';
import { roofMap, roofColor, roofUV } from './roofsurface.js';
import { renderMaterial, renderUV, dirtPatch } from './rendersurface.js';
import { shadeMoss } from './shademoss.js';
import { snowCap } from './snowcap.js'; // #2123: snow on sills, cappings, copings, rails in the snow months
import { frost } from './frost.js'; // #2195: hoar frost
import { wetSurface } from './wetsurface.js'; // #2175: rain wets facades, roofs, cars, benches

// Brick: 250 × 65 mm + 10 mm joints → 0.26 m per brick, 0.075 m per course.
const TILE_W = 1.04, TILE_H = 0.6; // one texture tile = 4 bricks × 8 courses

function brickTexture() {
  const c = document.createElement('canvas');
  c.width = 512; c.height = 512;
  const g = c.getContext('2d');
  const mortar = new THREE.Color(COLORS.mortar).getStyle();
  g.fillStyle = mortar;
  g.fillRect(0, 0, 512, 512);
  const base = new THREE.Color(COLORS.brick);
  const bw = 128, bh = 64, joint = 8;
  let seed = 7;
  const rnd = () => ((seed = (seed * 16807) % 2147483647) / 2147483647);
  for (let row = 0; row < 8; row++) {
    const off = row % 2 ? bw / 2 : 0;
    for (let i = -1; i < 5; i++) {
      const col = base.clone().offsetHSL((rnd() - 0.5) * 0.02, (rnd() - 0.5) * 0.1, (rnd() - 0.5) * 0.07);
      g.fillStyle = col.getStyle();
      g.fillRect(i * bw + off + joint / 2, row * bh + joint / 2, bw - joint, bh - joint);
    }
  }
  const tex = new THREE.CanvasTexture(c);
  tex.wrapS = tex.wrapT = THREE.RepeatWrapping;
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.anisotropy = 8;
  return tex;
}

const brickMat = () => {
  const surface = brickSurfaceTexture();
  return new THREE.MeshStandardMaterial({ map: brickTexture(), bumpMap: surface, bumpScale: BRICK_SURFACE.bump,
    roughnessMap: surface, roughness: 1, side: THREE.DoubleSide });
};

/** Keep the simplified opaque backing behind the facade's 6 mm skin at distant depth precision.
 * Clone: the incoming wall material also belongs to real interior walls. Geometry/openings stay exact. */
export function exteriorBackingMaterial(wall) {
  const material = wall.clone();
  // Retain existing fragment lighting hooks when a composed material is supplied.
  material.onBeforeCompile = wall.onBeforeCompile;
  material.customProgramCacheKey = wall.customProgramCacheKey;
  material.polygonOffset = true;
  material.polygonOffsetFactor = -DECAL_OFFSET.factor;
  material.polygonOffsetUnits = -DECAL_OFFSET.units;
  return material;
}

/** Rectangles covering [x0,x1]×[y0,y1] minus the holes (all axis-aligned). */
function complement(x0, x1, y0, y1, holes) {
  const xs = [...new Set([x0, x1, ...holes.flatMap((h) => [h.x0, h.x1])])]
    .filter((x) => x >= x0 && x <= x1).sort((a, b) => a - b);
  const out = [];
  for (let i = 0; i < xs.length - 1; i++) {
    const xa = xs[i], xb = xs[i + 1];
    if (xb - xa < 1e-4) continue;
    const ys = holes.filter((h) => h.x0 <= xa + 1e-4 && h.x1 >= xb - 1e-4)
      .map((h) => [Math.max(y0, h.y0), Math.min(y1, h.y1)]).sort((a, b) => a[0] - b[0]);
    let y = y0;
    for (const [ha, hb] of ys) {
      if (ha > y) out.push([xa, xb, y, ha]);
      y = Math.max(y, hb);
    }
    if (y < y1) out.push([xa, xb, y, y1]);
  }
  return out;
}

/** Vertical quad in the plane z (facing −z if `north`), world-space UVs for brick. */
function quadZ(xa, xb, ya, yb, z, north) {
  const geo = new THREE.PlaneGeometry(xb - xa, yb - ya);
  if (north) geo.rotateY(Math.PI);
  geo.translate((xa + xb) / 2, (ya + yb) / 2, z);
  const pos = geo.attributes.position, uv = geo.attributes.uv;
  for (let i = 0; i < pos.count; i++) uv.setXY(i, pos.getX(i) / TILE_W, pos.getY(i) / TILE_H);
  return geo;
}

/** Vertical quad in the plane x (facing −x if `west`). */
function quadX(za, zb, ya, yb, x, west) {
  const geo = new THREE.PlaneGeometry(zb - za, yb - ya);
  geo.rotateY(west ? -Math.PI / 2 : Math.PI / 2);
  geo.translate(x, (ya + yb) / 2, (za + zb) / 2);
  const pos = geo.attributes.position, uv = geo.attributes.uv;
  for (let i = 0; i < pos.count; i++) uv.setXY(i, pos.getZ(i) / TILE_W, pos.getY(i) / TILE_H);
  return geo;
}

/** Horizontal quad in the plane y (facing −y if `down`). */
function quadY(xa, xb, za, zb, y, down) {
  const geo = new THREE.PlaneGeometry(xb - xa, zb - za);
  geo.rotateX(down ? Math.PI / 2 : -Math.PI / 2);
  geo.translate((xa + xb) / 2, y, (za + zb) / 2);
  const pos = geo.attributes.position, uv = geo.attributes.uv;
  for (let i = 0; i < pos.count; i++) uv.setXY(i, pos.getX(i) / TILE_W, pos.getZ(i) / TILE_H);
  return geo;
}

function boxGeo(x0, x1, y0, y1, z0, z1) {
  const geo = new THREE.BoxGeometry(x1 - x0, y1 - y0, z1 - z0);
  geo.translate((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2);
  return geo;
}

/** Solar panel tilted up to the south sun (#1232): a slab hinged on its low south edge, the north edge raised by
 * HUS_L.solar.tilt degrees. `y` = the height of the low edge's underside; one box per panel, merged with the rest. */
/** A band `w` wide just inside a rectangle's outline (#2093: Hus L's roof capping): four plan rects [x0, x1, z0, z1]
 * that tile the outline minus its inner rectangle without overlapping (the x sides full length, the z sides between). */
export function rectRing(x0, x1, z0, z1, w) {
  w = Math.min(w, (x1 - x0) / 2, (z1 - z0) / 2);
  return [[x0, x1, z0, z0 + w], [x0, x1, z1 - w, z1], [x0, x0 + w, z0 + w, z1 - w], [x1 - w, x1, z0 + w, z1 - w]];
}
export function tiltedPanelGeo(xa, xb, y, za, zb) {
  const t = H.solar.thickness, a = (H.solar.tilt * Math.PI) / 180;
  const geo = solarPanelUV(new THREE.BoxGeometry(xb - xa, t, zb - za), xb - xa, zb - za);
  geo.translate(0, t / 2, -(zb - za) / 2); // hinge = the south edge's underside at the origin
  geo.rotateX(a); // rotation about +x by +a lifts -z (the north side) and tips the face normal to +z (south)
  geo.translate((xa + xb) / 2, y, zb);
  return geo;
}
/** Height of a tilted panel's highest point above its low edge's underside. */
const solarRise = () => {
  const [za, zb] = H.solar.z[0], a = (H.solar.tilt * Math.PI) / 180;
  return (zb - za) * Math.sin(a) + H.solar.thickness * Math.cos(a);
};

/** Open brick drum (spiral stair tower) with world-space brick UVs; `gap` = { at, deg, y }: open above y over deg°
 * round the plan angle `at` (deg from +x towards +z) — the doorway onto the loftgång / landing (#444). */
function drum(x, z, r, h, gap) {
  const part = (y0, y1, a0 = 0, len = 2 * Math.PI) => { // a0 / len: CylinderGeometry's theta (x = r sin θ, z = r cos θ)
    const geo = new THREE.CylinderGeometry(r, r, y1 - y0, Math.max(3, Math.round((28 * len) / (2 * Math.PI))), 1, true, a0, len);
    geo.translate(x, (y0 + y1) / 2, z);
    const uv = geo.attributes.uv;
    for (let i = 0; i < uv.count; i++) uv.setXY(i, ((a0 + uv.getX(i) * len) * r) / TILE_W, (y0 + uv.getY(i) * (y1 - y0)) / TILE_H);
    return geo;
  };
  if (!gap) return [part(0, h)];
  const w = (gap.deg * Math.PI) / 180, a = (gap.at * Math.PI) / 180;
  return [part(0, gap.y), part(gap.y, h, Math.PI / 2 - (a + 2 * Math.PI - w / 2), 2 * Math.PI - w)];
}

/** A plan polygon ([x, z][]) extruded from y0 to y1. */
function prism(pts, y0, y1) {
  const shape = new THREE.Shape(pts.map(([x, z]) => new THREE.Vector2(x, -z)));
  const geo = new THREE.ExtrudeGeometry(shape, { depth: y1 - y0, bevelEnabled: false, curveSegments: 1 });
  return geo.rotateX(-Math.PI / 2).translate(0, y0, 0);
}

/** A ring sector round (cx, cz) from radius r0 to r1, angles a0 … a1 (rad, plan: from +x towards +z). */
function sector(cx, cz, r0, r1, a0, a1, n) {
  const pts = [];
  for (let i = 0; i <= n; i++) { const a = a0 + ((a1 - a0) * i) / n; pts.push([cx + r1 * Math.cos(a), cz + r1 * Math.sin(a)]); }
  if (r0 <= 0) pts.push([cx, cz]);
  else for (let i = n; i >= 0; i--) { const a = a0 + ((a1 - a0) * i) / n; pts.push([cx + r0 * Math.cos(a), cz + r0 * Math.sin(a)]); }
  return pts;
}

/**
 * The spiral stair inside a drum (#444, HUS_L.spiral; visual only): steel parts into `steel`, the floor and the top
 * landing into `slabs`. It climbs with the angle and arrives at the landing's near edge at `top`.
 */
function spiralStair(t, top, steel, slabs) {
  const S = H.spiral, deg = Math.PI / 180, rc = S.column, ro = t.r - S.wall;
  const rises = Math.max(2, Math.round(top / S.rise)), rise = top / rises, n = rises - 1; // the landing is the last step
  const step = S.turn * deg, half = (S.landing * deg) / 2, door = t.door * deg, aEnd = door - half;
  steel.push(new THREE.CylinderGeometry(rc, rc, top + H.railHeight, 10).translate(t.x, (top + H.railHeight) / 2, t.z));
  for (let i = 0; i < n; i++) {
    const a1 = aEnd - (n - 1 - i) * step, a0 = a1 - step - S.overlap * deg, y = (i + 1) * rise;
    steel.push(prism(sector(t.x, t.z, rc, ro, a0, a1, 3), y - S.tread, y));
  }
  // the handrail along the drum wall, rising with the treads' nosings
  const hr = S.handrail, rr = t.r - 0.08, a00 = aEnd - (n - 1) * step - step;
  const helix = new THREE.Curve();
  helix.getPoint = (u, out = new THREE.Vector3()) => {
    const a = a00 + u * (aEnd - a00);
    return out.set(t.x + rr * Math.cos(a), Math.min(top, u * n * rise + rise * 0.5) + hr.h, t.z + rr * Math.sin(a));
  };
  steel.push(new THREE.TubeGeometry(helix, Math.ceil(n * 2.5), hr.r, 6, false));
  // the floor at the bottom, the top landing (a sector round the door) and a guard on its edge over the stairwell
  slabs.push(prism(sector(t.x, t.z, 0, t.r - 0.01, 0, 2 * Math.PI, 28), 0, 0.02));
  slabs.push(prism(sector(t.x, t.z, 0, t.r - 0.01, door - half, door + half, 10), top - S.slab, top));
  const ae = door + half, ca = Math.cos(ae), sa = Math.sin(ae), len = t.r - rc;
  const mid = (rc + t.r) / 2;
  steel.push(new THREE.CylinderGeometry(hr.r, hr.r, len, 6).rotateZ(Math.PI / 2).rotateY(-ae).translate(t.x + mid * ca, top + H.railHeight - hr.r, t.z + mid * sa));
  for (let d = rc + 0.12; d < t.r - 0.05; d += 0.12) steel.push(new THREE.CylinderGeometry(0.01, 0.01, H.railHeight, 4).translate(t.x + d * ca, top + H.railHeight / 2, t.z + d * sa));
}

/**
 * Hus L around the apartment (see HUS_L in config):
 *  - våning 1–2: brick, a row of units like ours on both sides of the stair core with the portik;
 *    the other units get our façade openings as glass, and our patio/hedge/screen walls
 *  - våning 3–4: the stacked two-storey units, white render with brick pilasters, set back behind
 *    the loftgång (their own street openings per flat type, HUS_L.street, #347) (grey-green railing, a light metal fascia, recessed green doors with a small high pane and lantern each, #111) on the
 *    north side; on the courtyard side (#337, HUS_L.court) våning 3 in brick, våning 4 set back behind roof terraces,
 *    the core's brick loft rising through them; spiral stairs in brick drums at both ends
 *  - flat felt roof with solar panels and a light metal capping round its edge
 */
export function buildExterior({ W, D, roofTop, north, south, frame, wall, site, mats, visits = [] }) {
  const group = new THREE.Group();
  const bricks = [], renders = [], glassGeo = [], frames = [], solids = [], rails = [], roofs = [], pilasters = [], panels = [];
  const lampFixtures = []; // World-space placement of the exterior wall lights before their glass meshes are merged.
  const seals = [], openingHardware = [], neighborOpenings = [], flashings = []; // flashings: the windows' sill flashings (#1076)
  const patios = [], hedges = site.hedge ? [patioHedgeGeometry(site.hedge)] : [], fences = [], copings = [];
  const segments = []; // collision for the neighbours' screen walls and hedges (lawn side)
  const fenceRects = []; // #1498: the same solid patio screen walls as exact opaque rectangles (DetailCuller/color occluders)
  const loftD = H.loftgangDepth;
  const upperTop = roofTop + H.upperStoreys * H.storeyHeight;
  const entryHandles = [], entryWood = [], entryFrames = [], entryGlass = [], entryLeaves = [];
  const staticEntry = (x0,x1,y0,height,z) => {
    // Same leaf and chrome hardware as L1007, now seated in a visible outer jamb.
    frames.push(boxGeo(x0-O.frame,x0,y0,y0+height,z-O.depth/2,z+O.depth/2),boxGeo(x1,x1+O.frame,y0,y0+height,z-O.depth/2,z+O.depth/2),boxGeo(x0-O.frame,x1+O.frame,y0+height,y0+height+O.frame,z-O.depth/2,z+O.depth/2));
    for(const y of [...O.hingeYs,height-O.hingeTop])openingHardware.push(boxGeo(x0,x0+O.hinge,y0+y,y0+y+O.hingeHeight,z+O.hingeZ[0],z+O.hingeZ[1]));
    neighborOpenings.push({x0,x1,y0,y1:y0+height,z,north:true,kind:'entry'});
    const {parts,pane} = entryParts(x1-x0,height);
    for(const p of parts) {
      const [w,h,t]=p.size,[x,y,d]=p.pos;
      const geo=boxGeo(x0+x-w/2,x0+x+w/2,y0+y-h/2,y0+y+h/2,z+d-t/2,z+d+t/2);
      ({wood:entryWood,frame:entryFrames,glass:entryGlass})[p.kind].push(geo);
    }
    for(const p of entryHandleParts(x1-x0)) {
      const [w,h,t]=p.size,[x,y,d]=p.pos;
      entryHandles.push(boxGeo(x0+x-w/2,x0+x+w/2,y0+y-h/2,y0+y+h/2,z+d-t/2,z+d+t/2));
    }
    entryLeaves.push({x0,x1,y0,height,z,pane:{x0:x0+pane.x0,x1:x0+pane.x1,y0:y0+pane.y0,y1:y0+pane.y1}});
  };
  // The simplified neighbouring building masses leave the recessed entrance and its glazing clear.
  // (`extra`: more holes, #1076's reveal pockets; the doors' z reach covers a mass that starts behind its reveal pocket)
  const entrySolid = (x0,x1,y0,y1,z0,z1,extra=[]) => {
    const holes=entryLeaves.filter(d=>d.z>=z0-.1-RV.pocket&&d.z<z1+.1+RV.pocket&&d.pane.x1>x0&&d.pane.x0<x1&&d.pane.y1>y0&&d.pane.y0<y1).map(d=>({x0:d.x0,x1:d.x1,y0:d.y0,y1:d.y0+d.height}));
    return complement(x0,x1,y0,y1,[...holes,...extra]).map(([a,b,c,d])=>boxGeo(a,b,c,d,z0,z1));
  };
  const eps = 0.006;
  // #1076: the façade windows sit back in a reveal (HUS_L_REVEAL). Doors (the green entries with the light over them,
  // patio and terrace doors) stay where they were: only windows are set back.
  const isDoor = (o, northSide) => !!o.door || (northSide && o.y0 < .05 && o.y1 > 2)
    || (!northSide && o.y1 - o.y0 > DOOR_HEIGHT && [1, 2, 3, 4].some((st) => Math.abs(o.y0 - storeyFloor(st)) < O.floorTolerance));
  const recessed = (o, northSide) => !o.flush && !isDoor(o, northSide);
  /** The reveal of opening `o` from the façade face `zFace` to the frame's outer face `zFrame`: jambs and head in the
   * façade's own skin (brick or render), a sheet-metal sill flashing over the bottom up to `zFlash` (`inset`: inside L1007's
   * wall faces). */
  const reveal = (o, zFace, zFrame, northSide, skin, inset = 0, zFlash = zFrame) => {
    const za = Math.min(zFace, zFrame), zb = Math.max(zFace, zFrame), L = RV.sill, out = zFace + (northSide ? -1 : 1) * L.out;
    skin.push(quadX(za, zb, o.y0, o.y1, o.x0 + inset, false), quadX(za, zb, o.y0, o.y1, o.x1 - inset, true), quadY(o.x0, o.x1, za, zb, o.y1 - inset, true));
    flashings.push(boxGeo(o.x0 - L.ear, o.x1 + L.ear, o.y0 - L.drop, o.y0 + L.rise, Math.min(zFlash, out), Math.max(zFlash, out)));
    if (skin === renders) { // #2095: faint dirt streaks down the render from under the flashing (*guess*)
      const top = o.y0 - L.drop, nz = northSide ? -1 : 1, d = dirtPatch(o.x0 - L.ear, zFace, o.x1 + L.ear, zFace, 0, nz, top - RENDER_SURFACE.sill.length, top, 'sill');
      if (d) renders.push(d);
    }
  };
  /** A neighbour's simplified mass x0…x1 × y0…y1 × z0…z1 (z0 the street side) with its set-back windows' reveal pockets
   * (`north` / `south`: the façade openings on either side) left open to the frames' back faces (#1076). */
  const mass = (x0, x1, y0, y1, z0, z1, north = [], south = []) => {
    const m = RV.margin, P = RV.pocket;
    const pick = (list, northSide) => list.filter((o) => recessed(o, northSide) && o.x1 > x0 && o.x0 < x1 && o.y1 > y0 && o.y0 < y1)
      .map((o) => ({ x0: o.x0 - m, x1: o.x1 + m, y0: o.y0 - m, y1: o.y1 + m }));
    const n = pick(north, true), s = pick(south, false), za = n.length ? z0 + P : z0, zb = s.length ? z1 - P : z1;
    return [...entrySolid(x0, x1, y0, y1, za, zb), ...(n.length ? entrySolid(x0, x1, y0, y1, z0, za, n) : []), ...(s.length ? entrySolid(x0, x1, y0, y1, zb, z1, s) : [])];
  };

  // the units along x: west row | core | east row (ours: ox = 0); each neighbour spans its own façade strip
  const { units, core: [coreX0, coreX1], xw, xe } = husLLayout(W);

  const fakeWindow = (o, zFace, northSide, glassOut = glassGeo, skin = bricks) => {
    if(northSide && o.y0 < .05 && o.y1 > 2) {
      const height=DOOR_HEIGHT-DOOR_TRIM.gap;
      staticEntry(o.x0+.01,o.x1-.01,o.y0,height,zFace);
      // the light over the door spans the door's outer jambs, as L1007's transom spans its whole gap (#1230)
      fakeWindow({...o,x0:o.x0+.01-O.frame,x1:o.x1-.01+O.frame,y0:o.y0+height,flush:true},zFace,northSide,glassOut,skin);return;
    }
    const sign=northSide?-1:1,f=O.frame,d=O.depth/2;
    const floor=[1,2,3,4].map(storeyFloor).find(y=>Math.abs(o.y0-y)<O.floorTolerance);
    const door=!northSide&&floor!==undefined&&o.y1-o.y0>DOOR_HEIGHT;
    // a window: back in its reveal, its frame in L1007's frame plane (#1076); a door stays in the façade's face
    const back=recessed(o,northSide),z=back?zFace-sign*(RV.frame+eps):zFace;
    if(back) reveal(o,zFace,z+sign*RV.frameHalf,northSide,skin);
    const record={...o,z,north:northSide,kind:door?'patio':'window',panes:[]};neighborOpenings.push(record);
    frames.push(boxGeo(o.x0,o.x1,o.y0,o.y0+f,z-d,z+d),boxGeo(o.x0,o.x1,o.y1-f,o.y1,z-d,z+d),boxGeo(o.x0,o.x0+f,o.y0,o.y1,z-d,z+d),boxGeo(o.x1-f,o.x1,o.y0,o.y1,z-d,z+d));
    const pane=(a,b,lo,hi,zp)=>{
      if(b<=a||hi<=lo)return;
      glassOut.push(quadZ(a,b,lo,hi,zp,northSide));record.panes.push({x0:a,x1:b,y0:lo,y1:hi,z:zp});
      const r=O.gasket,zs=zp+sign*O.gasket/2;
      seals.push(boxGeo(a,b,lo,lo+r,zs-O.gasket/2,zs+O.gasket/2),boxGeo(a,b,hi-r,hi,zs-O.gasket/2,zs+O.gasket/2),boxGeo(a,a+r,lo,hi,zs-O.gasket/2,zs+O.gasket/2),boxGeo(b-r,b,lo,hi,zs-O.gasket/2,zs+O.gasket/2));
    };
    const w=o.win??{},ty=door?Math.min(o.y0+DOOR_HEIGHT-DOOR_TRIM.gap,o.y1-f):w.transom>0?o.y1-w.transom:o.y1;
    if(ty<o.y1-f){frames.push(boxGeo(o.x0,o.x1,ty-f/2,ty+f/2,z-d,z+d));pane(o.x0+f,o.x1-f,ty+f/2,o.y1-f,z+sign*.002);}
    let a=o.x0+f,b=o.x1-f;
    if(w.split>0){const side=w.opens??'a',mx=side==='a'?o.x0+w.split*(o.x1-o.x0):o.x1-w.split*(o.x1-o.x0);frames.push(boxGeo(mx-f/2,mx+f/2,o.y0,ty,z-d,z+d));if(side==='a'){pane(mx+f/2,b,o.y0+f,ty-f/2,z+sign*.002);b=mx-f/2;}else{pane(a,mx-f/2,o.y0+f,ty-f/2,z+sign*.002);a=mx+f/2;}}
    const lo=o.y0+f,hi=ty<o.y1-f?ty-f/2:o.y1-f,r=door?O.patioRail:O.sash,bottom=door?O.patioBottom:r,zs=z+sign*O.sashOut,sd=O.sashDepth/2;
    frames.push(boxGeo(a,b,lo,lo+bottom,zs-sd,zs+sd),boxGeo(a,b,hi-r,hi,zs-sd,zs+sd),boxGeo(a,a+r,lo,hi,zs-sd,zs+sd),boxGeo(b-r,b,lo,hi,zs-sd,zs+sd));
    pane(a+r,b-r,lo+bottom,hi-r,zs);
    if(door) for(const p of entryHandleParts(b-a)) {
      // Reuse L1007's actual chrome rose/neck/lever dimensions on the exterior leaf face.
      const [pw,ph,pt]=p.size,[px,py,pz]=p.pos;if(pz*sign<0)continue;
      openingHardware.push(boxGeo(a+px-pw/2,a+px+pw/2,o.y0+py-ph/2,o.y0+py+ph/2,zs+pz-pt/2,zs+pz+pt/2));
    }
  };
  const fakeWindowX = (o, x, west) => { // o: z0/z1/y0/y1 on a gable
    const s = west ? -1 : 1;
    glassGeo.push(quadX(o.z0, o.z1, o.y0, o.y1, x + s * 0.002, west));
    const f = 0.06;
    frames.push(
      boxGeo(x - 0.02, x + 0.02, o.y0, o.y0 + f, o.z0, o.z1), boxGeo(x - 0.02, x + 0.02, o.y1 - f, o.y1, o.z0, o.z1),
      boxGeo(x - 0.02, x + 0.02, o.y0, o.y1, o.z0, o.z0 + f), boxGeo(x - 0.02, x + 0.02, o.y0, o.y1, o.z1 - f, o.z1),
    );
  };
  const shift = (list, dx, dy) => list.map((o) => ({ x0: o.x0 + dx, x1: o.x1 + dx, y0: o.y0 + dy, y1: o.y1 + dy, win: o.win }));
  /** Façade quads around the holes into `out` (z plane), glass in the holes unless it is our unit. `plinth`: the floor
   * in front of a render wall (#2095: a faint splash band over it on the pieces that reach the bottom, *guess*). */
  const facade = (out, x0, x1, y0, y1, z, northSide, holes, glass = true, plinth = null) => {
    for (const [xa, xb, ya, yb] of complement(x0, x1, y0, y1, holes)) {
      out.push(quadZ(xa, xb, ya, yb, z, northSide));
      if (plinth != null && ya <= y0 + 1e-4 && yb > plinth + 0.05) {
        const d = dirtPatch(xa, z, xb, z, 0, northSide ? -1 : 1, plinth, Math.min(yb, plinth + RENDER_SURFACE.plinth.height), 'plinth');
        if (d) out.push(d);
      }
    }
    if (glass) holes.forEach((o) => fakeWindow(o, z, northSide));
  };

  // våning 1–2 (L1008, the east end unit, has its own north façade: see HUS_L.endUnitNorthHidden)
  const endUnitX = units[units.length - 1].ox;
  const northOf = (ox) => (Math.abs(ox - endUnitX) < 1e-6
    ? north.filter((o) => !H.endUnitNorthHidden.some(([a, b]) => (o.x0 + o.x1) / 2 > a && (o.x0 + o.x1) / 2 < b))
    : north);
  // `visits` (#574, #573): the ids of the flats you can walk into, built inside like ours (world.js): open holes, no mass
  const visited = (id) => visits.includes(id);
  for (const { ox, x0: ux0, x1: ux1, lower } of units) {
    const ours = Math.abs(ox) < 1e-6, real = ours || visited(lower);
    facade(bricks, ux0, ux1, 0, roofTop, -eps, true, shift(northOf(ox), ox, 0), !real);
    facade(bricks, ux0, ux1, 0, roofTop, D + eps, false, shift(south, ox, 0), !real);
    if (real) { // L1007's / a visited flat's own windows (#1076): brick reveals into world.js's frames, with their flashings
      // (to the frame's back face: what reaches into the frame is hidden in it; the flashing stops at its middle, clear of the room side)
      const zf = RV.frame + RV.frameHalf, I = RV.inset;
      shift(northOf(ox), ox, 0).filter((o) => o.win).forEach((o) => reveal(o, -eps, zf, true, bricks, I, RV.frame));
      shift(south, ox, 0).filter((o) => o.win).forEach((o) => reveal(o, D + eps, D - zf, false, bricks, I, D - RV.frame));
    }
    if (ours) continue;
    if (!real) solids.push(...mass(ux0 + 0.001, ux1 - 0.001, 0, roofTop, 0, D, shift(northOf(ox), ox, 0), shift(south, ox, 0)));
    // the neighbours' patios: same slab, hedge and screen walls as ours (within their own strip: no overlap with ours)
    if (site.patio) { // slab paving like ours: UVs in metres (x, z)
      const pg = boxGeo(Math.max(ux0, ox + site.patio.x0), Math.min(ux1, ox + site.patio.x1), -0.01, 0.0, D, site.patio.z1);
      const pp = pg.attributes.position, uv = pg.attributes.uv;
      for (let i = 0; i < pp.count; i++) uv.setXY(i, pp.getX(i), pp.getZ(i));
      patios.push(pg);
    }
    if (site.hedge) {
      const h = site.hedge;
      hedges.push(patioHedgeGeometry(h, ox));
      segments.push([ox + h.x0, h.z0, ox + h.x1, h.z0], [ox + h.x1, h.z0, ox + h.x1, h.z1],
        [ox + h.x1, h.z1, ox + h.x0, h.z1], [ox + h.x0, h.z1, ox + h.x0, h.z0]);
    }
    for (let f of site.fences ?? []) {
      // the screen walls stand on the party lines: snapped to the strip's edge; the one shared with our unit is ours
      const fx = (x) => (x < W / 2 ? ux0 : ux1) - ox;
      if (ox + fx(f.a[0]) > -0.25 && ox + fx(f.a[0]) < W + 0.25) continue;
      f = { a: [fx(f.a[0]), f.a[1]], b: [fx(f.b[0]), f.b[1]] };
      fences.push(...screenWallParts(ox + f.a[0] - 0.025, ox + f.b[0] + 0.025, 0, FENCE_HEIGHT, Math.min(f.a[1], f.b[1]), Math.max(f.a[1], f.b[1]))); // #1786 boards + posts
      fenceRects.push({ x0: ox + f.a[0] - 0.025, x1: ox + f.b[0] + 0.025, z0: Math.min(f.a[1], f.b[1]), z1: Math.max(f.a[1], f.b[1]), y0: 0, y1: FENCE_HEIGHT });
      segments.push([ox + f.a[0], f.a[1], ox + f.b[0], f.b[1]]);
    }
  }
  // stair core with the portik through the ground floor, a flat (L1101) on våning 2
  {
    const [p0, p1] = H.core.portik.map((p) => coreX0 + p), ph = H.core.portikHeight;
    const y1 = storeyFloor(1), y2 = storeyFloor(2); // våning 1 and 2 floors (VERTICAL, #344)
    // #457: stairwell street windows on våning 1 and 2 (CORE.window)
    const win1 = { x0: CORE.window.x[0], x1: CORE.window.x[1], y0: y1 + CORE.window.sill, y1: y1 + CORE.window.head };
    const win2 = { x0: CORE.window.x[0], x1: CORE.window.x[1], y0: y2 + CORE.window.sill, y1: y2 + CORE.window.head };
    const l1101Wins = (H.core.l1101 ?? []).map((o) => ({ x0: coreX0 + o.x0, x1: coreX0 + o.x1, y0: y2 + o.sill, y1: y2 + o.head }));
    const portikHole = { x0: p0, x1: p1, y0: 0, y1: ph };
    const streetHoles = [portikHole, win1, win2, ...l1101Wins];
    facade(bricks, coreX0, coreX1, 0, roofTop, -eps, true, streetHoles, false);
    const courtWin = (xa) => ({ x0: coreX0 + xa, x1: coreX0 + xa + 1.2, y0: y2 + 0.8, y1: y2 + 2.4 });
    const courtWins = [courtWin(1.0), courtWin(6.4)];
    const courtHoles = [portikHole, ...courtWins];
    facade(bricks, coreX0, coreX1, 0, roofTop, D + eps, false, courtHoles, false);
    l1101Wins.forEach((o) => fakeWindow(o, -eps, true));
    courtWins.forEach((o) => fakeWindow(o, D + eps, false));
    // Brick reveals for the real stairwell windows between the street face (-eps) and the inner face CORE.north[1]
    const nz0 = -eps, nz1 = CORE.north[1];
    for (const w of [win1, win2]) {
      bricks.push(
        quadX(nz0, nz1, w.y0, w.y1, w.x0, false), // west jamb (facing east)
        quadX(nz0, nz1, w.y0, w.y1, w.x1, true),  // east jamb (facing west)
        quadY(w.x0, w.x1, nz0, nz1, w.y1, true),  // head / lintel (facing down)
        quadY(w.x0, w.x1, nz0, nz1, w.y0, false)  // sill (facing up)
      );
    }
    // #415: the stairwell (src/core.js) is hollow — the solid west of the portik leaves out the stair band (x CORE.x0 … x1,
    // from the street wall's inner face to the lift shaft, #456; on våning 3 from the upper units' street face) and the
    // passage from the portik's door (z CORE.portikDoor.opening: the door + its sidelight, 2.2 m high); the portik's west
    // wall has that opening
    const [dz0, dz1] = CORE.portikDoor.opening, dh = 2.2; // (#456: the door + its sidelight)
    const g = 0.03; // (#448: kept a few cm off the stairwell's own walls — coplanar faces flickered)
    const nz = CORE.north[1] - g;
    const PP=portikPlan([p0,p1],D);
    // (#2562: the split sits g above the passage's 2.2 m head, inside core.js's 5 cm lintel, so the solid's underside is not
    // coplanar with the lintel's)
    for(const [ya,yb,spaces] of [[0,dh+g,[...PP.spaces,PP.connector]],[dh+g,ph,PP.spaces]]){
      const holes=spaces.map(r=>({x0:r.x0,x1:r.x1,y0:r.z0,y1:r.z1}));
      for(const [a,b,c,d] of complement(CORE.x1+g,coreX1,0,D,holes))solids.push(boxGeo(a,b,ya,yb,c,d));
    }
    // Whole core over the actual 3 m portik ceiling; upper-storey structure is unchanged.
    solids.push(...mass(CORE.x1+g,coreX1,ph,roofTop,0,D,l1101Wins,courtWins)); // (#1076: the windows' reveal pockets)
    for(const [ax,az,bx,bz] of PP.segments) {
      if(ax===bx){const sign=PP.contains(ax+.001,(az+bz)/2)?1:-1;bricks.push(quadX(az,bz,0,ph,ax+sign*eps,false))}
      else {const sign=PP.contains((ax+bx)/2,az+.001)?1:-1;bricks.push(quadZ(ax,bx,0,ph,az+sign*eps,false))}
    }
    const PW=PP.spaces[1].x0;
    bricks.push(quadX(dz0,dz1,dh,ph,PW+eps,false));
    // A real doorway through the small room's thick west wall (lintel, jambs, clear sill).
    const PD=PP.door,PR=PP.room;
    solids.push(boxGeo(PR.wallWest,PR.west,PD.height,ph,PD.z0,PD.z1));
    bricks.push(quadY(PR.wallWest,PR.west,PD.z0,PD.z1,PD.height,true));
    group.userData.portik=PP;
    // (a visited flat west of the core, #574: the mass starts at its outer face, not inside its party wall)
    const westFace = Math.max(coreX0, ...units.filter((u) => visited(u.lower) && u.ox + W > coreX0 - 0.5 && u.ox < coreX0).map((u) => u.ox + W));
    solids.push(...mass(westFace, CORE.x0 - g, 0, roofTop, 0, D, l1101Wins, courtWins),
      // solids in the stairwell north wall around the two windows (#457, #470)
      boxGeo(CORE.x0, CORE.x1, 0, win1.y0 - g, 0, nz),
      boxGeo(CORE.x0, win1.x0 - g, win1.y0, win1.y1, 0, nz), boxGeo(win1.x1 + g, CORE.x1, win1.y0, win1.y1, 0, nz),
      boxGeo(CORE.x0, CORE.x1, win1.y1 + g, win2.y0 - g, 0, nz),
      boxGeo(CORE.x0, win2.x0 - g, win2.y0, win2.y1, 0, nz), boxGeo(win2.x1 + g, CORE.x1, win2.y0, win2.y1, 0, nz),
      boxGeo(CORE.x0, CORE.x1, win2.y1 + g, roofTop - 0.2, 0, nz),
      boxGeo(CORE.x0, CORE.x1, roofTop - 0.2, roofTop, 0, CORE.loftFace - g));

  }

  // våning 3–4: the upper units (L1201–L1209), one over each lower unit and one (L1205) over the core
  const C = H.court, y3 = roofTop + H.storeyHeight, zs = D - C.setback, par = y3 + C.parapet, deckY = y3 + C.deck;
  const LT = C.core.loft, coreW = coreX0 - H.wall, loftX0 = coreW - LT.west, loftX1 = coreW + LT.w, loftTop = upperTop + LT.rise, zt = zs - LT.back, zf = D - LT.face;
  const uppers = [...units.map((u) => [u.x0, u.x1, u.ox, u.upper]), [coreX0, coreX1, null, 'L1205']];
  const Lf = H.loft, lampBox = [], lampGlow = [], balc = [], terraceRailBatches = [], litGlass = [];
  let seed = 337;
  const isLit = () => ((seed = (seed * 16807) % 2147483647) / 2147483647) < C.lit;
  const open = (list, ox, base) => list.map((o) => ({ x0: ox + o.x0, x1: ox + o.x1, y0: base + o.sill, y1: base + o.head }));
  /** Courtyard window/door: glass + frame, a share of them lit at night (litGlass). */
  const courtWindow = (o, z, skin = bricks) => fakeWindow(o, z, false, isLit() ? litGlass : glassGeo, skin);
  const S = H.street;
  /** An upper flat's street openings (HUS_L.street, #347): its own type's list, its flat-internal floor index mapped
   * to the building storey (storeyFloor, VERTICAL #344), x from the flat's west outer face `west` (L1205's entrance floor: from `east` − 5.75). */
  const streetOpenings = (type, west, east) => (S[type] ?? S.std).map((o) => {
    const base = storeyFloor(S.storey + o.floor), ox = o.east ? east - 5.75 : west;
    return { x0: ox + o.x0, x1: ox + o.x1, y0: base + (o.door ? 0 : o.sill), y1: base + (o.door ? S.doorHead : S.head), door: !!o.door };
  });
  const terraces = husLTerraces(W, D); // each flat's terrace: id, x0, x1 (#350)
  for (const [x0, x1, ox, id] of uppers) {
    const core = ox == null;
    // street side (#347): both storeys in render behind the loftgång, each flat type with its own openings
    const holes = core ? [...streetOpenings(id, coreW, coreX1 + H.wall), { x0: CORE.loftDoor.x[0], x1: CORE.loftDoor.x[1], y0: roofTop, y1: roofTop + 2.2, door: true, hole: true },
      { x0: CORE.loftDoor.side[0], x1: CORE.loftDoor.side[1], y0: roofTop, y1: roofTop + 2.2, door: true, hole: true }] // + the stairwell's door (#415, core.js draws it)
      : streetOpenings(id, ox);
    const real = visited(id); // a flat you can walk into (#573): its openings stay open, its rooms are world.js's
    facade(renders, x0, x1, roofTop, upperTop, loftD - eps, true, holes, false, roofTop);
    for (const o of holes) {
      if (!o.door) { if (!real) fakeWindow(o, loftD - eps, true, glassGeo, renders); else reveal(o, loftD - eps, loftD + RV.frame + RV.frameHalf, true, renders, RV.inset, loftD + RV.frame); continue; }
      if (o.hole) continue;
      // the entrance (#111): set back, a green door with a small thin high pane, render reveals, a lantern beside it
      const zr = loftD + Lf.recess;
      if (!real) renders.push(boxGeo(o.x0, o.x0 + 0.01, o.y0, o.y1, loftD, zr), boxGeo(o.x1 - 0.01, o.x1, o.y0, o.y1, loftD, zr), boxGeo(o.x0, o.x1, o.y1 - 0.01, o.y1, loftD, zr));
      if (!real) staticEntry(o.x0+.01,o.x1-.01,o.y0,o.y1-o.y0-.01,zr+.025);
      const lx = o.x1 + Lf.lamp.dx, ly = o.y0 + Lf.lamp.y, { w: lw, h: lh } = Lf.lamp;
      lampBox.push(boxGeo(lx - lw / 2, lx + lw / 2, ly + lh / 2, ly + lh / 2 + 0.03, loftD - 0.12, loftD), boxGeo(lx - 0.03, lx + 0.03, ly - lh / 2, ly + lh / 2, loftD - 0.02, loftD));
      lampFixtures.push({ kind: 'gallery', house: 'L', position: [lx, ly, loftD - 0.11], normal: [0, -1] });
      lampGlow.push(boxGeo(lx - lw / 2 + 0.01, lx + lw / 2 - 0.01, ly - lh / 2, ly + lh / 2, loftD - 0.11, loftD - 0.02));
    }
    // courtyard side, våning 3 (#337): brick flush with ours, up to the terrace parapet
    const low = core ? open(C.core.lower, x1 + H.wall - C.core.lowerW, roofTop) : open(C.lower, ox, roofTop);
    facade(bricks, x0, x1, roofTop, par, D + eps, false, low, false);
    if (!real) low.forEach((o) => courtWindow(o, D + eps));
    else low.filter((o) => recessed(o, false)).forEach((o) => reveal(o, D + eps, D - RV.frame - RV.frameHalf - RV.visitGap, false, bricks, RV.inset, D - RV.frame)); // (#1076; a visited flat's own frames)
    if (real) { /* (#573) its rooms are world.js's */ } else if (core) solids.push(...mass(x0 + 0.001, CORE.x0 - 0.03, roofTop, y3, loftD, D, holes, low), ...mass(CORE.x1 + 0.03, x1 - 0.001, roofTop, y3, loftD, D, holes, low), boxGeo(CORE.x0, CORE.x1, roofTop + 2.68, y3, loftD, D)); // (the stairwell's top storey, #415)
    else solids.push(...mass(x0 + 0.001, x1 - 0.001, roofTop, y3, loftD, D, holes, low));
    // våning 4, set back behind the terrace: white render with the window and the terrace door
    // the terrace door's threshold sits on the finished deck (#350)
    const ta = core ? loftX1 : x0, up = (core ? open(C.core.upper, coreW, y3) : open(C.upper, ox, y3)).map((o) => ({ ...o, y0: Math.max(o.y0, deckY) }));
    facade(renders, ta, x1, y3, upperTop, zs + eps, false, up, false, deckY);
    if (!real) up.forEach((o) => courtWindow(o, zs + eps, renders));
    else up.filter((o) => recessed(o, false)).forEach((o) => reveal(o, zs + eps, zs - RV.frame - RV.frameHalf - RV.visitGap, false, renders, RV.inset, zs - RV.frame));
    if (!real) solids.push(...mass(x0 + 0.001, x1 - 0.001, y3, upperTop, loftD, zs, holes, up));
    if (!core) continue;
    // L1205's loft over the lift (#337, #349): its courtyard face `face` behind våning 3's (0: flush), in brick, rising
    // `rise` over the roof and reaching `back` north of the set-back line — breaks the terrace row
    const lw = open([LT.win], coreW, y3);
    facade(bricks, loftX0, loftX1, par, loftTop, zf + eps, false, lw, false);
    lw.forEach((o) => courtWindow(o, zf + eps));
    for (const [x, west] of [[loftX0, true], [loftX1, false]]) {
      bricks.push(quadX(zs, zf, y3, loftTop, x + (west ? -eps : eps), west), quadX(zt, zs, upperTop, loftTop, x + (west ? -eps : eps), west));
    }
    bricks.push(quadZ(loftX0, loftX1, upperTop, loftTop, zt - eps, true));
    solids.push(...mass(loftX0, loftX1, y3, loftTop, zs, zf, [], lw), boxGeo(loftX0, loftX1, upperTop, loftTop, zt, zs));
    roofs.push(boxGeo(loftX0 - 0.03, loftX1 + 0.03, loftTop, loftTop + 0.05, zt - 0.03, zf + 0.03));
  }
  // the roof terraces (#337): a slab deck, the parapet's inner face + coping, a white railing on it (top rail, bottom
  // rail, bars every 11 cm; its top `rail` over the finished deck), skärmväggar between the units
  const zp = D - 0.25, trz = D - 0.1, capY = par + 0.05;
  for (const { x0: a, x1: b } of terraces) {
    const railStart = balc.length;
    const pg = boxGeo(a, b, y3, deckY, zs, zp);
    const pp = pg.attributes.position, uv = pg.attributes.uv;
    for (let i = 0; i < pp.count; i++) uv.setXY(i, pp.getX(i), pp.getZ(i));
    patios.push(pg);
    bricks.push(quadZ(a, b, deckY, par, zp - eps, true));
    copings.push(boxGeo(a - 0.02, b + 0.02, par, capY, zp - 0.02, D + 0.04));
    balc.push(boxGeo(a + 0.03, b - 0.03, deckY + C.rail - 0.04, deckY + C.rail, trz - 0.03, trz + 0.03), boxGeo(a + 0.03, b - 0.03, capY + 0.06, capY + 0.09, trz - 0.015, trz + 0.015));
    for (let x = a + 0.08; x < b - 0.05; x += 0.11) balc.push(boxGeo(x - 0.01, x + 0.01, capY, deckY + C.rail - 0.04, trz - 0.01, trz + 0.01));
    terraceRailBatches.push(balc.slice(railStart));
  }
  for (const [x, s] of [[xw, 1], [xe, -1]]) { // along the gables: the parapet and a railing from the set-back wall to the edge
    const railStart = balc.length;
    copings.push(boxGeo(Math.min(x - 0.04 * s, x + 0.25 * s), Math.max(x - 0.04 * s, x + 0.25 * s), par, capY, zs, D + 0.04));
    const rx = x + 0.1 * s;
    balc.push(boxGeo(rx - 0.03, rx + 0.03, deckY + C.rail - 0.04, deckY + C.rail, zs, D - 0.07));
    for (let z = zs + 0.08; z < D - 0.12; z += 0.11) balc.push(boxGeo(rx - 0.01, rx + 0.01, capY, deckY + C.rail - 0.04, z - 0.01, z + 0.01));
    terraceRailBatches.push(balc.slice(railStart));
  }
  for (let i = 0; i + 1 < terraces.length; i++) { // skärmvägg h 1.8 where two terraces meet (not at the loft, the gables)
    const x = terraces[i].x1;
    if (Math.abs(terraces[i + 1].x0 - x) < 1e-3) fences.push(...screenWallParts(x - 0.03, x + 0.03, deckY, deckY + C.screen, zs, zp));
  }
  const edges = [...new Set(uppers.flatMap(([a, b]) => [a, b]).map((x) => +x.toFixed(3)))];
  const pw = H.pilaster / 2;
  for (const x of edges) pilasters.push(boxGeo(x - pw, x + pw, roofTop, upperTop + 0.5, loftD - 0.1, loftD)); // street side only

  // Brick on both gables up to the roof. Behind the terrace, start the top strip at the parapet
  // height: the wall below already covers y3 through par. The two long façades keep their render.
  const gw = gableOpenings(H.gableWindows, storeyFloor);
  for (const [gable, x, west] of [['west', xw, true], ['east', xe, false]]) {
    const xx = x + (west ? -eps : eps), on = (st) => gw.filter((g) => g.gable === gable && st.includes(g.storey)).map((g) => ({ x0: g.z0, x1: g.z1, y0: g.y0, y1: g.y1 }));
    for (const [za, zb, ya, yb] of complement(0, D, 0, roofTop, on([1, 2]))) bricks.push(quadX(za, zb, ya, yb, xx, west));
    for (const [za, zb, ya, yb] of complement(loftD, D, roofTop, par, on([3]))) bricks.push(quadX(za, zb, ya, yb, xx, west));
    for (const [za, zb, ya, yb] of complement(loftD, zs, par, upperTop, on([4]))) bricks.push(quadX(za, zb, ya, yb, xx, west));
    gw.filter((g) => g.gable === gable).forEach((g) => fakeWindowX(g, xx, west));
  }

  // flat roof over våning 4 with a parapet, solar panels
  const rb = VERTICAL.roof.buildUp, rc = rb + VERTICAL.roof.capping; // roof build-up + capping (assumption, #344)
  roofs.push(boxGeo(xw - 0.1, xe + 0.1, upperTop, upperTop + rb, loftD - 0.1, zs + 0.1));
  // light sheet-metal capping round the roof's edge (#110), folded down over the build-up's face; the felt shows inside
  // it (#2093: it used to be one slab over the whole roof). The walk surface stays at its top (5 cm, *guess*).
  const capY0 = upperTop + rb - VERTICAL.roof.cappingDrop;
  const capping = [...rectRing(xw - 0.13, xe + 0.13, loftD - 0.13, zs + 0.13, VERTICAL.roof.cappingWidth).map(([a, b, c, d]) => boxGeo(a, b, capY0, upperTop + rc, c, d)), ...copings];
  for (const [xa, xb] of H.solar.x) for (const [za, zb] of H.solar.z) panels.push(tiltedPanelGeo(xa, xb, upperTop + rc + H.solar.lift, za, zb));

  // loftgång deck from the west drum to the east end, plus the landing to the east drum
  const towers = H.towers.map((t) => (t.gable === 'west' ? { ...t, x: xw - t.r } : t)); // right against the gable (#172)
  const [tw, te] = towers;
  const deckX0 = tw.x + tw.r * 0.8;
  solids.push(boxGeo(deckX0, xe, roofTop - 0.25, roofTop, -0.05, loftD));
  solids.push(boxGeo(te.x - 1.2, te.x + 1.2, roofTop - 0.25, roofTop, te.z + te.r * 0.7, 0));
  for (const t of towers) {
    bricks.push(...drum(t.x, t.z, t.r, roofTop + H.railHeight, { at: t.door, deg: t.gap, y: roofTop }));
    spiralStair(t, roofTop, rails, solids); // its stair inside (#444)
    for (let i = 0; i < 16; i++) { // collision: a 16-gon round the drum
      const a0 = (i / 16) * Math.PI * 2, a1 = ((i + 1) / 16) * Math.PI * 2;
      segments.push([t.x + t.r * Math.cos(a0), t.z + t.r * Math.sin(a0), t.x + t.r * Math.cos(a1), t.z + t.r * Math.sin(a1)]);
    }
  }

  // loftgång railing: a round handrail + bottom rail + balusters every 12 cm (open at the east drum's landing)
  const rz = 0.04, rh = H.railHeight;
  const fascia = [boxGeo(deckX0, xe, roofTop - 0.27, roofTop + 0.02, -0.075, -0.05)]; // sheet-metal edge of the deck (#111)
  for (const [ra, rb] of [[deckX0, te.x - 1.2], [te.x + 1.2, xe]]) {
    rails.push(new THREE.CylinderGeometry(Lf.handrailR, Lf.handrailR, rb - ra, 10).rotateZ(Math.PI / 2).translate((ra + rb) / 2, roofTop + rh - Lf.handrailR, rz));
    rails.push(boxGeo(ra, rb, roofTop + 0.08, roofTop + 0.12, rz - 0.02, rz + 0.02));
    for (let x = ra + 0.06; x < rb; x += 0.12) rails.push(boxGeo(x - 0.01, x + 0.01, roofTop, roofTop + rh, rz - 0.01, rz + 0.01));
  }
  // the same railing on the loftgång's other open edges (#449): the east end, the east drum's landing's two sides from
  // the drum wall's doorway edges to the street railing, and the gap between the west drum's doorway and the deck's corner
  const railRun = (ax, az, bx, bz) => {
    const L = Math.hypot(bx - ax, bz - az), ang = Math.atan2(bz - az, bx - ax), mx = (ax + bx) / 2, mz = (az + bz) / 2;
    rails.push(new THREE.CylinderGeometry(Lf.handrailR, Lf.handrailR, L, 10).rotateZ(Math.PI / 2).rotateY(-ang).translate(mx, roofTop + rh - Lf.handrailR, mz));
    rails.push(new THREE.BoxGeometry(L, 0.04, 0.04).rotateY(-ang).translate(mx, roofTop + 0.1, mz));
    for (let d = 0.06; d < L - 0.02; d += 0.12) {
      const u = d / L;
      rails.push(new THREE.BoxGeometry(0.02, rh, 0.02).rotateY(-ang).translate(ax + (bx - ax) * u, roofTop + rh / 2, az + (bz - az) * u));
    }
  };
  const gapEdge = (t, s) => { const a = ((t.door + (s * t.gap) / 2) * Math.PI) / 180; return [t.x + t.r * Math.cos(a), t.z + t.r * Math.sin(a)]; };
  const loftRails = [
    [xe - rz, rz, xe - rz, loftD],                    // the east end, up to the upper unit's gable
    [...gapEdge(te, -1), te.x + 1.2, rz],             // the east drum's landing: its east side …
    [...gapEdge(te, 1), te.x - 1.2, rz],              // … and its west side
    [...gapEdge(tw, -1), deckX0 + rz, rz],            // the west drum's doorway to the deck's street corner
  ];
  for (const r of loftRails) railRun(...r);

  // walking up there (#360, src/roofs.js): the surfaces and the walls standing on them, from the same measures as the
  // meshes above. Walls start under the ground (−10) where they are the building's own faces, so nobody falls into it.
  const surfaces = [], walls = [], low = -10, roofY = upperTop + rc, loftY = loftTop + 0.05;
  const surf = (id, name, x0, x1, z0, z1, y) => surfaces.push({ id, name, x0, x1, z0, z1, y });
  surf('L-loftgang', 'Loftgången', deckX0, xe, -0.05, loftD, roofTop);
  surf('L-loftgang', 'Loftgången', te.x - 1.2, te.x + 1.2, te.z + te.r * 0.7, 0, roofTop); // the landing to the east drum
  for (const t of terraces) surf(`L-terrace-${t.id}`, `Takterrassen ${t.id}`, t.x0, t.x1, zs, D - 0.1, deckY);
  surf('L-roof', 'Hus L:s tak', xw - 0.13, xe + 0.13, loftD - 0.13, zs + 0.13, roofY);
  const panelTop = roofY + H.solar.lift + solarRise(); // the tilted panels' highest edge (#1232)
  for (const [xa, xb] of H.solar.x) for (const [za, zb] of H.solar.z) surf('L-roof', 'Hus L:s tak', xa, xb, za, zb, panelTop); // step over them
  surf('L-loft', 'Loftet över hisstoppet', loftX0 - 0.03, loftX1 + 0.03, zt - 0.03, zf + 0.03, loftY);
  wallRect(walls, xw, xe, 0, D, low, roofTop); // våning 1–2 (a fall past the façades stays outside)
  // a visited flat's street door and terrace door are ways in (#573): the walls stop there below the door's head (its own
  // leaf collides, player.js); everywhere else as before
  const visitDoors = (y) => uppers.filter(([, , ox, id]) => ox != null && visited(id)).map(([, , ox, id]) => (y === roofTop
    ? streetOpenings(id, ox).find((o) => o.door) : open(C.upper, ox, y3).find((o) => o.y1 - o.y0 > 2)));
  const gappedLine = (xa, xb, z, y0, y1, gaps) => {
    let a = xa;
    for (const g of gaps.filter(Boolean).sort((p, q) => p.x0 - q.x0)) {
      if (g.x1 < xa || g.x0 > xb) continue;
      wallLine(walls, a, z, g.x0, z, y0, y1); wallLine(walls, g.x0, z, g.x1, z, g.y1, y1); a = g.x1;
    }
    wallLine(walls, a, z, xb, z, y0, y1);
  };
  gappedLine(xw, CORE.loftDoor.x[0], loftD, roofTop, roofY, visitDoors(roofTop)); // the upper units' street face, over the loftgång (no way in) …
  wallLine(walls, CORE.loftDoor.x[1], loftD, xe, loftD, roofTop, roofY);
  wallLine(walls, CORE.loftDoor.x[0], loftD, CORE.loftDoor.x[1], loftD, roofTop + 2.2, roofY); // … but the stairwell's door (#415: its leaf is core.js's)
  for (const [ra, rb2] of [[deckX0, te.x - 1.2], [te.x + 1.2, xe]]) wallLine(walls, ra, rz, rb2, rz, roofTop - 0.3, roofTop + rh); // the loftgång railing
  for (const [ax, az, bx, bz] of loftRails) wallLine(walls, ax, az, bx, bz, roofTop - 0.3, roofTop + rh); // its other edges (#449)
  wallLine(walls, xw, D - 0.1, xe, D - 0.1, roofTop, deckY + C.rail); // våning 3's courtyard face + the terraces' parapet and railing
  for (const [x, s] of [[xw, 1], [xe, -1]]) {
    wallLine(walls, x, loftD, x, zs, roofTop, roofY); // the gables
    wallLine(walls, x, zs, x, D, roofTop, par);
    wallLine(walls, x + 0.1 * s, zs, x + 0.1 * s, D, deckY, deckY + C.rail); // the railing along the gable
  }
  gappedLine(xw, loftX0, zs, y3, roofY, visitDoors(y3)); // våning 4's set-back wall behind the terraces
  wallLine(walls, loftX1, zs, xe, zs, y3, roofY);
  for (const x of [loftX0, loftX1]) { wallLine(walls, x, zs, x, zf, y3, loftY); wallLine(walls, x, zt, x, zs, upperTop, loftY); } // the loft
  wallLine(walls, loftX0, zf, loftX1, zf, y3, loftY);
  wallLine(walls, loftX0, zt, loftX1, zt, upperTop, loftY);
  for (let i = 0; i + 1 < terraces.length; i++) { // skärmväggar h 1.8
    const x = terraces[i].x1;
    if (Math.abs(terraces[i + 1].x0 - x) < 1e-3) wallLine(walls, x, zs, x, zp, deckY, deckY + C.screen);
  }
  for (const [t, name] of [[tw, 'west'], [te, 'east']]) { // the drums: their wall, open where the loftgång / landing goes in; a top landing inside
    surfaces.push({ id: `L-drum-${name}`, name: 'Spiraltrappans torn', cx: t.x, cz: t.z, r: t.r - 0.05, y: roofTop });
    for (let i = 0; i < 16; i++) {
      const a0 = (i / 16) * Math.PI * 2, a1 = ((i + 1) / 16) * Math.PI * 2;
      const s = [t.x + t.r * Math.cos(a0), t.z + t.r * Math.sin(a0), t.x + t.r * Math.cos(a1), t.z + t.r * Math.sin(a1)], mx = (s[0] + s[2]) / 2, mz = (s[1] + s[3]) / 2;
      const door = t === tw ? mx > deckX0 - 0.3 && mz > -0.05 && mz < loftD : mz > t.z + t.r * 0.6 && Math.abs(mx - t.x) < 1.2;
      walls.push({ s, y0: low, y1: door ? roofTop : roofTop + rh });
    }
  }
  group.userData.walk = { surfaces, walls };
  const plantingDoors = [
    ...units.map((u, index) => {
      const d = northOf(u.ox).find(o => o.y0 < .05 && (o.entryPane || o.y1 < 2.5));
      return d && !visited(u.lower) && { unit: u.lower, index, x0: u.ox+d.x0, x1: u.ox+d.x1, y: 0, z: 0 }; // (a visited flat is empty: no pot, #574)
    }).filter(Boolean),
    ...uppers.filter(u => u[2] != null).map(([x0,x1,ox,id], index) => {
      const d = streetOpenings(id,ox,x1).find(o => o.door);
      return d && !visited(id) && { unit: id, index, x0: d.x0, x1: d.x1, y: roofTop, z: loftD }; // (#573: empty)
    }).filter(Boolean),
  ];
  const planting = buildEntrancePlants(plantingDoors, groundY);
  group.add(planting);
  group.userData.entrancePlants = planting;
  segments.push(...planting.userData.groundSegments);
  walls.push(...planting.userData.walls);

  const patioGlow = patioLamps({ lampFixtures, units, uppers, south, coreW, y3, deckY, zs, D, eps, open, shift, lampBox, lampGlow, frames }); // #1078 (before the frames are merged)
  { // #1077: the downpipes join the wall lights' housings (one mesh); a thin collision box round each foot
    const dp = downpipes({ units, core: [coreX0, coreX1], loftX1, loftTop, roofTop, par, D, north, south, northOf, open });
    lampBox.push(...dp.geos); segments.push(...dp.segments);
  }
  const add = (geos, material, shadow = true) => {
    if (!geos.length) return;
    const mesh = new THREE.Mesh(mergeGeometries(geos.map((g) => (g.index ? g.toNonIndexed() : g))), material);
    mesh.castShadow = shadow;
    mesh.receiveShadow = true;
    group.add(mesh);
    return mesh;
  };
  shadeMoss(add(bricks, wetSurface(snowCap(brickMat()), 'brick')), groundY, 'bump'); // #2122: moss low on the shaded north faces, greener in the joints
  add(renders.map(renderUV), wetSurface(snowCap(renderMaterial({ color: H.render, roughness: 0.95 })), 'render')); // #2095: fine render grain + faint dirt (#2122: no moss: all ≥ 6 m over the street)
  add(pilasters, wetSurface(snowCap(new THREE.MeshStandardMaterial({ color: COLORS.brick, roughness: 0.95 })), 'brick'));
  add(solids, exteriorBackingMaterial(wall));
  add(frames, frame).name='neighborFrames';
  add(seals,new THREE.MeshStandardMaterial({color:O.gasketColor,roughness:O.gasketRoughness})).name='neighborSeals';
  add(openingHardware,entryMaterials().handle).name='neighborHardware';
  const glassMaterial=interiorGlass(neighborGlass()),rooms=roomsOn?roomVertex:null; // #2180: a fake room behind every near pane
  add(paneTints(glassGeo,0xffffff,GP.near,rooms),glassMaterial,false).name='neighborGlass'; // #2087: calm per-pane variation
  group.userData.neighborOpenings=neighborOpenings;
  const loftRailMesh = add(rails, wetSurface(snowCap(railMetal(new THREE.MeshStandardMaterial({ color: COLORS.balcony, metalness: 0.3 }))), 'metal'));
  if (loftRailMesh) loftRailMesh.name = 'loftRails'; // #2089: matt metal
  add([...fascia, ...capping, ...flashings], wetSurface(snowCap(new THREE.MeshStandardMaterial({ color: Lf.fascia, roughness: 0.4, metalness: 0.4 })), 'metal')); // #2123: snow on the sill flashings, cappings, copings
  const terraceRailMaterial = wetSurface(snowCap(railMetal(new THREE.MeshStandardMaterial({ color: Lf.door, metalness: 0.2 }))), 'metal'); // #2089; #2123 snow cap
  // Complete source terraces/gables get tighter native camera AND shadow frustums; phones retain their original batch.
  for (const parts of lowMemory ? [balc] : terraceRailBatches) {
    const railMesh = add(parts, terraceRailMaterial);
    if (railMesh) railMesh.name = 'terraceRails';
  }
  group.userData.terraces = { list: terraces, y3, deck: deckY, parapet: par }; // #350
  const entryMats=entryMaterials();
  add(entryWood,entryMats.wood);add(entryFrames,entryMats.frame);add(paneTints(entryGlass,0xffffff,GP.near,rooms),glassMaterial,false).name="neighborEntryGlass";
  add(entryHandles, entryMaterials().handle);
  group.userData.entryLeaves=entryLeaves;
  // #433: a wall light by every street-side front door on våning 1 (ours too): the box joins the lanterns' housings,
  // the glass their glow; the façade wash and the ground pool are two additive meshes for the whole row
  const DL = H.doorLamp, frontDoor = north.find((o) => o.y0 < 0.05 && o.y1 > 2);
  const doorWash = [], doorPool = [];
  const streetHoles = units.flatMap((u) => shift(northOf(u.ox), u.ox, 0)); // #1092: the wash stays off the doors' and windows' glass
  if (frontDoor) for (const { ox } of units) {
    const lx = ox + frontDoor.x1 + DL.dx, { w: lw, h: lh, d: ld, y: ly } = DL;
    lampBox.push(boxGeo(lx - lw / 2, lx + lw / 2, ly - lh / 2, ly + lh / 2, -ld, -eps), boxGeo(lx - lw / 2 - 0.015, lx + lw / 2 + 0.015, ly + lh / 2, ly + lh / 2 + 0.02, -ld - 0.015, -eps));
    lampFixtures.push({ kind: 'entrance', house: 'L', position: [lx, ly, -ld - 0.004], normal: [0, -1] });
    lampGlow.push(boxGeo(lx - lw / 2 + 0.015, lx + lw / 2 - 0.015, ly - lh / 2 + 0.02, ly + lh / 2 - 0.02, -ld - 0.004, -ld + 0.01));
    doorWash.push(washGeometry(lx, DL.wash.y, -eps, 0, -1, DL.wash.w, DL.wash.h, undefined, streetHoles));
    doorPool.push(poolGeometry(lx - 0.3, DL.pool.z, 1, 0, DL.pool.rx, DL.pool.rz, groundY, { rings: 5, segs: 20 }));
  }
  // #451: the portik — paved through (UVs in metres like the courtyard walks; its own material, so no snow) and its ceiling
  // lamps (opal discs; their pools / washes join the door lights' meshes and fade with them)
  const PL = H.portikLamp, [pk0, pk1] = H.core.portik.map((p) => coreX0 + p), pkx = (pk0 + pk1) / 2, pkh = H.core.portikHeight;
  {
    const cells=group.userData.portik.cells;
    const g=mergeGeometries(cells.map(r=>new THREE.PlaneGeometry(r.x1-r.x0,r.z1-r.z0).rotateX(-Math.PI/2).translate((r.x0+r.x1)/2,.006,(r.z0+r.z1)/2)));
    const p = g.attributes.position, uv = g.attributes.uv;
    for (let i = 0; i < p.count; i++) uv.setXY(i, p.getX(i), p.getZ(i));
    const m = new THREE.Mesh(g, pavingMaterial(pavingTexture())); // sheltered: retains its maps under snow
    m.receiveShadow = true; m.name = 'portikPaving';
    group.add(m);
  }
  const portikDiscs = [];
  for (const z of PL.z) {
    portikDiscs.push(new THREE.CylinderGeometry(PL.r, PL.r, 0.05, 24).translate(pkx, pkh - 0.025, z));
    doorPool.push(poolGeometry(pkx, z, 0, 1, PL.pool.ra, PL.pool.rb, groundY, { rings: 5, segs: 20 }),
      poolGeometry(pkx, z, 0, 1, PL.pool.ra * 0.7, PL.pool.rb * 0.85, () => pkh, { lift: -0.012, rings: 4, segs: 20 })); // (+ a glow on the ceiling round the disc)
    doorWash.push(washGeometry(pk0 + eps, PL.wash.y, z, 1, 0, PL.wash.w, PL.wash.h), washGeometry(pk1 - eps, PL.wash.y, z, -1, 0, PL.wash.w, PL.wash.h));
  }
  doorWash.push(...patioGlow.wash); doorPool.push(...patioGlow.pool); // #1078: the patio/terrace lamps light with these (after the front doors and the portik)
  const portikMat = new THREE.MeshBasicMaterial({ color: PL.off, toneMapped: false }), portikLit = new THREE.Color(PL.lit), portikOff = new THREE.Color(PL.off);
  add(portikDiscs, portikMat, false).name = 'portikLamps';
  const glows = doorWash.length ? [[doorWash, DL.wash.peak, THREE.FrontSide], [doorPool, DL.pool.peak, THREE.DoubleSide]].map(([geos, peak, side]) => {
    const m = new THREE.Mesh(mergeGeometries(geos), glowMaterial(DL.color));
    m.material.side = side; m.visible = false; m.renderOrder = 2; m.userData.peak = peak;
    m.userData.parts = geos.map((g) => g.attributes.position.count); // each lamp's vertex count, in order (#1092: a wash cut round openings has more than 6; tools/streetlighttest.html)
    group.add(m);
    return m;
  }) : [];
  if (glows.length) { glows[0].name = 'doorLampWash'; glows[1].name = 'doorLampPools'; }
  let doorLit = false, doorGlow = 0, doorT = performance.now();
  add(lampBox, new THREE.MeshStandardMaterial({ color: 0x2b2d30, roughness: 0.5, metalness: 0.4 }));
  const glowMat = new THREE.MeshBasicMaterial({ color: 0x55534d, toneMapped: false }), lit = new THREE.Color(H.facadeGlow.lampOn), off = new THREE.Color(H.facadeGlow.lampOff);
  add(lampGlow, glowMat, false);
  group.userData.wallLampFixtures = lampFixtures;
  /** night 0 … 1 (with the window lights): the lanterns by the loftgång doors glow after dusk. */
  // the upper units' courtyard windows (#337): a share of them lit after dusk (one material, its emissive switched)
  const litMat = interiorGlass(glassMaterial.clone());
  litMat.emissive.setHex(H.facadeGlow.window);
  litMat.emissiveIntensity = 0; // daylight until the first update, also in the static facade export
  add(paneTints(litGlass,0xffffff,GP.near,rooms), litMat, false).name="neighborLitGlass";
  group.userData.update = (night, power = true) => { // power false: a power cut in Kv. Lunden (#604): lanterns, windows, door lights out
    setRoomNight(night);
    glassMaterial.envMapIntensity=litMat.envMapIntensity=THREE.MathUtils.lerp(O.reflectionDay,O.reflectionNight,night);
    glowMat.color.copy(night > H.facadeGlow.on && power ? lit : off);
    litMat.emissiveIntensity = night > H.facadeGlow.on && power ? H.facadeGlow.intensity : 0;
    // the front-door lights (#433): on after dusk with a short fade (hysteresis: no flicker)
    const now = performance.now(), dt = Math.min(1, (now - doorT) / 1000);
    doorT = now;
    if (!doorLit && night > DL.on && power) doorLit = true; else if (doorLit && (night < DL.off || !power)) doorLit = false;
    for (const m of glows) doorGlow = fadeGlow(m, doorGlow, doorLit, m === glows[0] ? dt : 0, DL.fade, m.userData.peak);
    portikMat.color.lerpColors(portikOff, portikLit, doorGlow);
  };
  const roofMat = new THREE.MeshStandardMaterial({ map: roofMap(), color: roofColor(0x4b5157), roughness: 0.9 }); // #2088: roofing-felt strips (flat: along x, *guess*)
  registerSnow(roofMat, SEASON.snow.roof); wetSurface(roofMat, 'roof'); frost(roofMat, 'roof'); // #2195: hoar frost // #2175: a glossy film on the felt in the rain
  add(roofs.map((g) => roofUV(g, 'felt')), roofMat);
  add(panels, solarPanelMaterial(), false);
  add(patios, mats.patio, false);
  // Whole source hedges retain their geometry/shadows; tighter native frustums avoid drawing distant runs.
  for (const parts of lowMemory ? [hedges] : hedges.map((g) => [g])) add(parts, mats.hedge);
  add(fences, mats.fence);
  group.userData.segments = segments;
  group.userData.opaqueRects = fenceRects;
  group.add(group.userData.terraceDecor = buildTerraceDecor(group, D)); // #605: the furnished roof terraces (src/terracedecor.js)
  group.add(group.userData.patioDecor = buildPatioDecor({ units, site, xw, xe, D, roofTop })); // #888: furnished ground-floor patios on Hus L's back (src/patiodecor.js)
  return group;
}

/**
 * #1078: a wall light with an integrated socket (HUS_L.patioLamp, all guesses) by every courtyard-side patio door of
 * våning 1 (L1001–L1008, ours too) and every roof-terrace door (L1201–L1209). Pure geometry into the door lights'
 * existing meshes: housings into `lampBox`, the frosted glass into `lampGlow`, the socket's light cover into `frames`
 * (the white window frames; so called before those are merged); returns the brick/render washes and the patio/deck
 * pools for the door lights' `doorWash` / `doorPool` — so no new mesh, material or light; they switch with doorLamp (after dusk, out in a power cut).
 */
function patioLamps({ lampFixtures, units, uppers, south, coreW, y3, deckY, zs, D, eps, open, shift, lampBox, lampGlow, frames }) {
  const PL = H.patioLamp, { w: lw, h: lh, d: ld, socket: S } = PL, doorWash = [], doorPool = [];
  const lamp = (door, x0, x1, z, floorY, ground, depth, holes) => {
    // east of the door, unless that runs past the strip (then west)
    let lx = door.x1 + PL.dx;
    if (lx + lw / 2 + 0.05 > x1) lx = door.x0 - PL.dx;
    if (lx - lw / 2 - 0.05 < x0) return;
    const ly = floorY + PL.y, sy1 = ly - lh / 2 - S.gap, sy0 = sy1 - S.h;
    lampBox.push(boxGeo(lx - lw / 2, lx + lw / 2, ly - lh / 2, ly + lh / 2, z + eps, z + ld), // the body
      boxGeo(lx - lw / 2 - 0.015, lx + lw / 2 + 0.015, ly + lh / 2, ly + lh / 2 + 0.02, z + eps, z + ld + 0.015), // its cap
      boxGeo(lx - 0.02, lx + 0.02, sy1, ly - lh / 2, z + eps, z + 0.03), // the stem down to the socket
      boxGeo(lx - S.w / 2, lx + S.w / 2, sy0, sy1, z + eps, z + S.d)); // the socket's housing
    lampFixtures.push({ kind: 'patio', house: 'L', position: [lx, ly, z + ld + 0.004], normal: [0, 1] });
    lampGlow.push(boxGeo(lx - lw / 2 + 0.015, lx + lw / 2 - 0.015, ly - lh / 2 + 0.02, ly + lh / 2 - 0.02, z + ld - 0.01, z + ld + 0.004));
    frames.push(boxGeo(lx - S.w / 2 + 0.01, lx + S.w / 2 - 0.01, sy0 + 0.01, sy1 - 0.01, z + S.d, z + S.d + 0.008)); // its hinged cover
    doorWash.push(washGeometry(lx, floorY + PL.wash.y, z + eps, 0, 1, PL.wash.w, PL.wash.h, undefined, holes));
    const rz = Math.min(PL.pool.rz, depth / 2), cz = z + Math.min(PL.pool.z, depth / 2 + 0.05);
    doorPool.push(poolGeometry(lx, cz, 1, 0, PL.pool.rx, rz, ground, { rings: 5, segs: 20 }));
  };
  const patioDoor = south.find((o) => o.y0 < 0.05 && o.y1 > 2);
  // #1092: each wash leaves out the façade's openings (its own door, the next window, a neighbour's), so it lights the
  // brick round them and never paints the glass
  const lowHoles = units.flatMap((u) => shift(south, u.ox, 0));
  if (patioDoor) for (const { ox, x0, x1 } of units) lamp({ x0: ox + patioDoor.x0, x1: ox + patioDoor.x1 }, x0, x1, D, 0, groundY, 2 * PL.pool.z, lowHoles);
  const deck = () => deckY, upper = uppers.map(([x0, x1, ox]) => [x0, x1, ox == null ? open(H.court.core.upper, coreW, y3) : open(H.court.upper, ox, y3)]);
  const upHoles = upper.flatMap(([, , list]) => list);
  for (const [x0, x1, list] of upper) for (const o of list) if (o.y0 - y3 < 0.05) lamp(o, x0, x1, zs, deckY, deck, D - zs, upHoles);
  return { wash: doorWash, pool: doorPool };
}

/**
 * #1077: Hus L's downpipes (HUS_L_DOWNPIPES, all *guesses* after Peab's courtyard illustration): round pipes standing off the
 * brick in the seams between the flats (and beside the loft over the core), each with clips, a rainwater head at the top
 * and a shoe bending out at the foot. Street pipes hang under the loftgång's fascia, courtyard ones under the terraces'
 * coping (the loft's from its roof). Pure geometry (non-indexed, for the wall lights' housing mesh) + collision segments.
 * A pipe that would come within `clear` of a window, door, portik, wall light or entrance pot on its façade is left out (warned).
 */
function downpipes({ units, core: [cx0, cx1], loftX1, loftTop, roofTop, par, D, north, south, northOf, open }) {
  const geos = [], segments = [], { r, standoff: so, sides, offset, clear } = DP;
  const unit = (id) => units.find((u) => u.lower === id);
  const seam = ([a, b]) => (b === 'core' ? cx0 : a === 'core' ? cx1 : unit(a).x1);
  // what must stay clear on each façade (x ranges, any height): openings, wall lights, the stair core's holes
  const cw = CORE.window.x, y2 = storeyFloor(2), DL = H.doorLamp, PL = H.patioLamp, C = H.court;
  const frontDoor = north.find((o) => o.y0 < 0.05 && o.y1 > 2), patioDoor = south.find((o) => o.y0 < 0.05 && o.y1 > 2);
  const portik = H.core.portik.map((p) => cx0 + p);
  const streetBusy = [...units.flatMap((u) => [...northOf(u.ox).map((o) => [u.ox + o.x0, u.ox + o.x1]),
    ...(frontDoor ? [[u.ox + frontDoor.x1 + DL.dx - DL.w / 2, u.ox + frontDoor.x1 + DL.dx + DL.w / 2],
      ...[u.ox + frontDoor.x0 - EP.doorGap, u.ox + frontDoor.x1 + EP.doorGap].map((x) => [x - EP.foliageRadius, x + EP.foliageRadius])] : [])]), // (+ the entrance pots, #498)
    portik, cw, ...(H.core.l1101 ?? []).map((o) => [cx0 + o.x0, cx0 + o.x1])];
  const courtBusy = [...units.flatMap((u) => [...south.map((o) => [u.ox + o.x0, u.ox + o.x1]),
    ...open(C.lower, u.ox, roofTop).map((o) => [o.x0, o.x1]),
    ...(patioDoor ? [[u.ox + patioDoor.x1 + PL.dx - PL.w / 2, u.ox + patioDoor.x1 + PL.dx + PL.w / 2], [u.ox + patioDoor.x0 - PL.dx - PL.w / 2, u.ox + patioDoor.x0 - PL.dx + PL.w / 2]] : []),
    [u.x0 - 0.03, u.x0 + 0.03], [u.x1 - 0.03, u.x1 + 0.03]]), // (+ the screen walls on the party lines)
    portik, [cx0 + 1.0, cx0 + 2.2], [cx0 + 6.4, cx0 + 7.6], // the core's courtyard windows (buildExterior courtWin)
    ...open(C.core.lower, cx1 + H.wall - C.core.lowerW, roofTop).map((o) => [o.x0, o.x1])];
  const between = (a, b) => { // a cylinder from point a to point b
    const A = new THREE.Vector3(...a), B = new THREE.Vector3(...b), d = B.clone().sub(A), L = d.length();
    const g = new THREE.CylinderGeometry(r, r, L, sides, 1, true);
    g.applyQuaternion(new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0, 1, 0), d.normalize()));
    return g.translate((A.x + B.x) / 2, (A.y + B.y) / 2, (A.z + B.z) / 2);
  };
  const pipe = (x, wallZ, out, top) => { // out: −1 the street (−z), +1 the courtyard
    const z = wallZ + out * so, gy = groundY(x, z + out * DP.shoe.out), yb = gy + DP.shoe.h, { w, h, d } = DP.head;
    geos.push(between([x, yb, z], [x, top - h, z]), // the pipe, from the shoe up to the head
      between([x, yb + 0.02, z], [x, gy + 0.06, z + out * DP.shoe.out]), // the shoe, bending out
      boxGeo(x - w / 2, x + w / 2, top - h, top, Math.min(wallZ, z + out * d / 2), Math.max(wallZ, z + out * d / 2))); // the rainwater head
    for (let y = yb + 0.6; y < top - h - 0.3; y += DP.clip) geos.push(boxGeo(x - 0.012, x + 0.012, y, y + 0.03, Math.min(wallZ, z), Math.max(wallZ, z)), // a clip: its strap …
      boxGeo(x - r - 0.008, x + r + 0.008, y, y + 0.03, z - r - 0.008, z + r + 0.008)); // … round the pipe
    const za = Math.min(wallZ, z + out * (r + 0.02)), zb = Math.max(wallZ, z + out * (r + 0.02)), xa = x - r - 0.02, xb = x + r + 0.02;
    segments.push([xa, za, xb, za], [xb, za, xb, zb], [xb, zb, xa, zb], [xa, zb, xa, za]);
  };
  const place = (spec, busy, label) => {
    const x = (spec.loft ? loftX1 : seam(spec.between)) + spec.side * (spec.loft ? DP.loftOffset : offset);
    const hit = busy.find(([a, b]) => x + r + clear > a && x - r - clear < b);
    if (hit) { console.warn(`#1077: downpipe ${label} ${spec.loft ? 'loft' : spec.between.join('|')} at x ${x.toFixed(2)} clashes with ${hit.map((v) => v.toFixed(2))}; left out`); return null; }
    return x;
  };
  for (const s of DP.street) { const x = place(s, streetBusy, 'street'); if (x != null) pipe(x, 0, -1, roofTop - 0.28); } // (under the fascia)
  for (const s of DP.court) { const x = place(s, courtBusy, 'court'); if (x != null) pipe(x, D, 1, s.loft ? loftTop - 0.02 : par - 0.005, 'court'); }
  return { geos: geos.map((g) => (g.index ? g.toNonIndexed() : g)), segments };
}

/** HUS_L.gableWindows (#351) with absolute heights: y0 / y1 over their building storey's floor (`floorOf` = config's
 * storeyFloor). */
export function gableOpenings(list, floorOf) {
  return list.map((g) => ({ ...g, y0: floorOf(g.storey) + g.sill, y1: floorOf(g.storey) + g.head }));
}

/**
 * The roof terraces in front of våning 4 (#350), west → east: one per upper flat with its id, the strip [x0, x1] from
 * party-wall centre to party-wall centre (the end flats out to the gable; L1204 to the loft's west wall, L1205 from its
 * east wall), z from the set-back wall (D − setback) to the parapet's outer face (D); `poly` (plan x/z), `area` (m²) and
 * `target` = the brochure's figure (HUS_L.court.areas).
 */
export function husLTerraces(W = 5.75, D = 12.7) {
  const C = H.court, { units, core: [cx0, cx1] } = husLLayout(W), coreW = cx0 - H.wall, zs = D - C.setback;
  // between the party-wall centres (not the façade strips, which keep our own unit's full 5.75 m: W)
  const list = units.map((u, i) => ({ id: u.upper, x0: i === 0 ? u.x0 : u.ox + H.wall, x1: i === units.length - 1 ? u.x1 : u.ox + H.wall + H.pitch }));
  list.find((t) => Math.abs(t.x1 - cx0) < 1e-6).x1 = coreW - C.core.loft.west; // L1204: up to the loft's west wall
  list.push({ id: 'L1205', x0: coreW + C.core.loft.w, x1: cx1 });
  list.sort((a, b) => a.x0 - b.x0);
  for (const t of list) {
    t.poly = [[t.x0, zs], [t.x1, zs], [t.x1, D], [t.x0, D]];
    t.area = Math.abs(t.poly.reduce((s, [x, z], i, p) => s + x * p[(i + 1) % p.length][1] - p[(i + 1) % p.length][0] * z, 0)) / 2;
    t.target = C.areas[t.id] ?? C.areas.std;
  }
  return list;
}

/**
 * Hus L along x (#252, våningsöversikterna): the units share their party walls, so they follow each other at
 * HUS_L.pitch between the wall centres (our own plan draws both 0.2 m walls in full: W = 5.75). Unit k's openings
 * sit at ox = k × pitch, like ours at 0; its façade strip runs between its wall centres (ox + wall … ox + wall +
 * pitch), clipped against our unit [0, W]; the end units reach `gableExtra` past their last wall centre (thicker
 * gables). The core lies between the wall centres either side of it. Returns the units (ox, x0, x1, the flat ids
 * `lower` (våning 1–2) / `upper` (våning 3–4); west → east),
 * the core [x0, x1] and the gables xw / xe.
 */
export function husLLayout(W = 5.75) {
  const P = H.pitch, c = H.wall, units = [];
  const span = (ox) => (Math.abs(ox) < 1e-6 ? { ox, x0: 0, x1: W }
    : ox < 0 ? { ox, x0: ox + c, x1: Math.min(ox + c + P, 0) } : { ox, x0: Math.max(ox + c, W), x1: ox + c + P });
  const coreX1 = -H.before * P, coreX0 = coreX1 - H.core.w;
  for (let k = H.west; k >= 1; k--) units.push(span(coreX0 - k * P));
  for (let k = -H.before; k <= H.after; k++) units.push(span(k * P));
  // the flats' numbers (våningsöversikterna): våning 1–2 L1001… west → east (L1101 over the portik), våning 3–4 L1201…
  // with L1205 over the core
  const id = (n) => `L1${String(n).padStart(3, '0')}`;
  units.forEach((u, i) => Object.assign(u, { lower: id(i + 1), upper: id(200 + i + (i < H.west ? 1 : 2)) }));
  units[0].x0 -= H.gableExtra;
  units[units.length - 1].x1 += H.gableExtra;
  return { units, core: [coreX0 + c, coreX1 + c], portik: H.core.portik.map((p) => coreX0 + c + p), xw: units[0].x0, xe: units[units.length - 1].x1 };
}
