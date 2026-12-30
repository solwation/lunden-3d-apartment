import { createStartupPointCache } from './startupcache.js';
import { cutSegmentOpenings } from './segmentopenings.js';
import { terrainCellGroups } from './terraincells.js';
import { lowMemory } from './lowmemory.js';
import { mergeOpaqueRects } from './occlusion.js';
import { southBankGround } from './southbank.js';
import { buildBusStop } from './busstop.js';
import {southBackdropParts} from './southbackdrop.js';
import {buildEdgeBackdrop} from './edgebackdrop.js';
import {buildWestBackdrop,buildEastBackdrop,buildNorthBackdrop,westTreeSpots,eastTreeSpots,northTreeSpots} from './sitebackdrop.js';
import { buildRiverPark, parkDeckAt, parkFillAt, renderedParkFillY, parkRampFill, parkTreeSpots, parkInfillSpots, parkShrubSpots } from './riverpark.js';
import * as THREE from 'three';
import { asphaltMaterial, asphaltUV } from './asphaltsurface.js';
import { addRoadFrame } from './streetwear.js';
import { wetGround } from './wetground.js';
import { grassUV, grassMaterial } from './grass.js';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { SITE as S, DECAL_OFFSET, COLORS, SEASON, COURTYARD, GARAGE, CORE_A, CORE_B, CORE_C, NEIGHBOR_OPENINGS as O, WINDOW_SCHEDULE as W2120, HUS_L, FOLIAGE, ELEVATION, TERRAIN_FAR, SOUTH_PLATEAU, PADDOCK, PARKING_SEAM, MUSSELS, RENDER_SURFACE, GLASS_PANES, ROOM_MAP } from './config.js';
import { gridGround, southPointGround } from './elevation.js';
import { glowMaterial, poolGeometry, washGeometry, fadeGlow, fadeGlowWithFog } from './groundglow.js';
import { neighborGlass } from './neighborglass.js';
import { interiorGlass, roomLightGlow, roomVertex, roomsOn, setRoomNight } from './interiormap.js';
import { paneTints } from './glasspanes.js';
import { windowHabit, windowLevel, windowRgb, tvOn, tvFlicker } from './windowschedule.js';
import { railMetal } from './railmetal.js';
import { registerTrees, registerSnow } from './seasons.js';
import { siteWindBounds } from './sitewind.js';
import { lobeGeometry, leafMaterial, trunkGeometry, barkMaterial, lodLeafMaterial, lodBarkMaterial, lodFarTrunkMaterial } from './foliage.js';
import { InstanceLod, lodRange } from './lod.js';
import { treeForm } from './treeform.js'; // #2131
import { buildStreet } from './street.js';
import { buildHepcat, hepcatTexture, hepcatStone } from './hepcat.js';
import { buildStreetSigns } from './streetsigns.js';
import { buildGroundAO } from './groundao.js';
import { onRoad, onWalk, pathStrip, filletGeometry, vehicleTrim, facadeWalkGeometries } from './roads.js';
import { createParkingGrade, gradedCellTriangles, gradedCellPieces, fitDrawnPlane, clipConvex } from './parkinglot1442.js';
import { wallLine, wallRect } from './roofs.js';
import { buildingRoofWalk } from './buildingroofs.js';
import { roofMap, roofColor, roofUV } from './roofsurface.js';
import { renderMaterial, renderUV, plainUV, dirtPatch } from './rendersurface.js';
import { shadeMoss } from './shademoss.js';
import { snowCap } from './snowcap.js'; // #2123
import { frost } from './frost.js'; // #2195: hoar frost
import { wetSurface } from './wetsurface.js'; // #2175
import { schoolWallPlan } from './schoolwall.js';
import {buildRiverBridges,deckAt,riverGround,riverDistance,roadBridgeSpan,bridgeRecords,riverAt,waterYAt} from './riverbridge.js';

// The rest of Kv. Lunden and its neighbourhood (SITE in config): the brick point blocks Hus A, B, C
// with low hip roofs, the schools and buildings around the plot, Sankt Lars väg and Karpvägen,
// the courtyard walks, the 3 m drop to S:t Lars park, trees and Höje å, plus a sky with clouds.
// Everything is merged/instanced: a handful of draw calls.

const T = S.terrain;
/** On the garage box (the raised courtyard)? */
const onBox = (x, z) => T.box.some((b) => x >= b.x0 && x <= b.x1 && z >= b.z0 && z <= b.z1);
const E = T.east, Wst = T.west, R = T.ramp;
/** Linear in z through [z, y] pairs, flat beyond the ends. */
function profileY(P, z) {
  if (z <= P[0][0]) return P[0][1];
  for (let i = 1; i < P.length; i++) if (z <= P[i][0]) return P[i - 1][1] + ((z - P[i - 1][0]) / (P[i][0] - P[i - 1][0])) * (P[i][1] - P[i - 1][1]);
  return P[P.length - 1][1];
}
/** The ground along Sankt Lars väg's east leg (#255, #256): T.east.profile, linear in z. */
const eastY = (z) => profileY(E.profile, z);
/** … along Karpvägen (#256): T.west.profile. */
export const westY = (z) => profileY(Wst.profile, z);
/** The ramp from the landing (R.z1, courtyard level) down north to the street by Hus L's gable (#256). */
const onRamp = (x, z) => x >= R.x0 && x <= R.x1 && z >= R.z0 && z <= R.z1;
const rampY = (z) => -R.drop * THREE.MathUtils.clamp((R.z1 - z) / (R.z1 - R.z0), 0, 1);
/** West of here the ground follows Karpvägen: the NW stair's top line south to its end, then Hus C's west façade line. */
const westEdge = (z) => (z < Wst.stair.z1 ? Wst.stair.x1 : Wst.x);
/** How deep the outdoor collision lets the visitor in through a walk-in recess's door before the stair core (corehouse.js) takes over (#637). */
const DOORWAY_DEPTH = 0.3;
/** A block's walk-in entrance (#637, #638, #639): its recess `walkIn` + a basement-specific opening or the stair core's entrance spec (CORE_A / B / C in
 *  config: `door` = the leaf's range along the face, `height`, `cut` = the opening through the recess's back wall, default the whole recess). */
const CORES = { 'Hus A': CORE_A, 'Hus B': CORE_B, 'Hus C': CORE_C };
const walkIn = (b, r) => { const E = r.walkIn ? (r.basement ?? CORES[b.name]?.entrance) : null; return E ? { E, door: E.door, height: E.height, cut: E.cut ?? (r.basement ? (r.basement.side ? [Math.min(E.door[0], r.basement.side[0]), Math.max(E.door[1], r.basement.side[1])] : E.door) : [r.a0, r.a1]) } : null; };
/** The Å-husen's entrance recesses as walkable floors (#355): a rectangle inside the house at the recess's lowest
 * storey's floor (the courtyard's level for Hus A's / B's north entrances, the park level for their side doors). */
export const recessFloors = S.blocks.flatMap((b) => (b.recesses ?? []).flatMap((r) => {
  const nz = r.face === 'n' || r.face === 's', line = { n: b.z0, s: b.z1, w: b.x0, e: b.x1 }[r.face], out = r.face === 's' || r.face === 'e' ? 1 : -1;
  const [c0, c1] = [Math.min(line, line - out * r.depth), Math.max(line, line - out * r.depth)], y = b.base + (r.from ?? 0) * S.storey;
  const floor = { block: b, r, y, ...(nz ? { x0: r.a0, x1: r.a1, z0: c0, z1: c1 } : { x0: c0, x1: c1, z0: r.a0, z1: r.a1 }) };
  // a walk-in recess (Hus A's, #637; B's, C's): the door's opening through the back wall, floored as far as the closed-off vestibule behind it
  const W = walkIn(b, r);
  if (!W) return [floor];
  const [d0, d1] = W.door;
  if (r.basement) return [floor]; // GARAGE owns the continuous doorway floor behind it (#729).
  return [floor, nz ? { block: b, r, y, x0: d0, x1: d1, z0: c1, z1: c1 + DOORWAY_DEPTH } : { block: b, r, y, x0: c0 - DOORWAY_DEPTH, x1: c0, z0: d0, z1: d1 }];
}));
// A/B's north loggias begin above solid basement corners. Their exposed first floor must also support walking;
// the terrain mesh has a deliberate hole under these houses (#647).
const raisedLoggiaFloors = [];
/** The stairs down from the courtyard (T.stairs, terraceStairs below): [x0, x1, z0, z1, y] per tread (#355: walkable). */
const stairTreads = T.stairs.flatMap((St) => {
  const drop = St.drop ?? -T.park, steps = St.steps ?? Math.round(drop / 0.17), rise = drop / steps, half = St.landing ? Math.floor(steps / 2) : -1;
  const out = [];
  let z = St.z;
  for (let k = 0; k < steps; k++) { const run = k === half - 1 ? St.landing : St.step; out.push([St.x0, St.x1, z, z + run, -rise * (k + 1)]); z += run; }
  return out;
});
/** The NW stair's tread height at x (nwStair below: tread k from x0 + k·run to x1 at foot + (k + 1)·rise), or −∞. */
function nwTread(x) {
  const St = Wst.stair;
  if (x < St.x0 || x > St.x1) return -Infinity;
  const foot = westY(St.z1), rise = -foot / St.risers, run = (St.x1 - St.x0) / (St.risers - 1);
  let k = Math.min(St.risers - 1, Math.floor((x - St.x0) / run + 1e-9));
  if (x < Math.min(St.x0 + k * run, St.x1 - 0.03)) k--;
  return foot + (k + 1) * rise;
}
/** Ground height at plan (x, z): the street / courtyard level north of Hus L and on the garage box,
 * the park level around the box, east of it Sankt Lars väg's gentler slope, west of it Karpvägen's (#256).
 * #355: also the stairs' treads and the Å-husen's entrance recesses, so the visitor walks the whole block. */
export function groundY(x, z) {
  const parkDeck=parkDeckAt(x,z); if(parkDeck!==null)return parkDeck;
  const deck=deckAt(x,z);if(deck!==null)return deck; // #532 background bridge surfaces, outside OUTDOOR

  for (const [x0, x1, z0, z1, y] of stairTreads) if (x >= x0 && x <= x1 && z > z0 && z <= z1) return y;
  for (const f of recessFloors) if (x > f.x0 && x < f.x1 && z > f.z0 && z < f.z1) return f.y;
  for (const f of raisedLoggiaFloors) if (x > f.x0 && x < f.x1 && z > f.z0 && z < f.z1) return f.y;
  if (z <= Wst.stair.z1) return Math.max(terrainY(x, z), nwTread(x)); // the NW stair's treads over the verge
  const fill=parkFillAt(x,z); // #1337: the footbridge's earth ramps
  const y=fill===null?terrainY(x,z):Math.max(terrainY(x,z),fill);
  // Once terrainGeometry has built its actual triangles, collision/contact uses that same
  // local parking surface rather than the unsplit smooth sampler used to place its vertices.
  if(!terrainGrid)return y;
  if(parkingGradeAt(x,z))return renderedTerrainY(x,z)+.01;
  // #1543: just outside a graded lot, ease from that drawn surface back to the smooth sampler, so the
  // outline is no step (the coarse cells there can lie 0.29 m under the smooth sampler).
  const w=parkingSeamWeight(x,z);
  return w>0?y+(renderedTerrainY(x,z)+.01-y)*w:y;
}
/** #1271: the ground UNDER a bridge deck (the cut the river footpath runs in); `groundY` returns the deck there. */
export const groundBelowDeckY = (x, z) => terrainY(x, z);
/** The terrain itself (the grass / asphalt surface; groundY without the stairs' treads and the recesses' floors). */
function terrainY(x,z) { const grade=parkingGradeAt(x,z);return grade?grade(x,z):plateauTerrainY(x,z); }
const plateauBuildCache = createStartupPointCache('plateau');
function plateauTerrainY(x,z) { return plateauBuildCache.read(x,z,rawPlateauTerrainY); }
function rawPlateauTerrainY(x,z) {
  if(!legacyBuildingPads)legacyBuildingPads=makeBuildingPads(terrainRawLegacyY,260,false,[]);
  if(z<=SOUTH_PLATEAU.fade[0])return paddedTerrainY(x,z,bankLegacyY,legacyBuildingPads);
  if(!buildingPads)buildingPads=makeBuildingPads();
  const next=paddedTerrainY(x,z,bankRawY,buildingPads);
  if(z>=SOUTH_PLATEAU.fade[1])return next;
  const before=paddedTerrainY(x,z,bankLegacyY,legacyBuildingPads),w=smooth((z-SOUTH_PLATEAU.fade[0])/(SOUTH_PLATEAU.fade[1]-SOUTH_PLATEAU.fade[0]));
  return before+(next-before)*w;
}
// The southern bank shapes raw terrain before existing building pads preserve their anchored levels.
const bankRawY=(x,z)=>southBankGround(x,z,terrainRawY),bankLegacyY=(x,z)=>southBankGround(x,z,terrainRawLegacyY);
function paddedTerrainY(x,z,raw,pads) {
  let out=raw(x,z);const flat=[];
  for(const pad of pads){
    if(x<pad.x0||x>pad.x1||z<pad.z0||z>pad.z1)continue;
    const d=pad.dist(x,z);if(d>=ELEVATION.pad)continue;
    const w=padWeight(x,z);if(w<=0)continue;
    if(d===0)flat.push(pad,w);else out+=smooth(1-d/ELEVATION.pad)*w*(pad.level-out);
  }
  for(let i=0;i<flat.length;i+=2)out+=flat[i+1]*(flat[i].level-out);
  return out;
}
const terrainRawLegacyY=(x,z)=>terrainRawBaseY(x,z,260);
function terrainRawY(x,z) { return southPointGround(x,z,terrainRawBaseY); }
function terrainRawBaseY(x,z,southEdge=S.backgroundGround.z1) {
  let base=terrainBase(x,z);
  const w=elevationWeight(x,z,southEdge);if(w>0)base+=w*(gridGround(x,z)-base); // #1305: the real ground levels outside the block
  const rw=riverWeight(x,z);
  return rw<=0?base:rw>=1?riverGround(x,z,base):base+rw*(riverGround(x,z,base)-base);
}
/** #1790: how much of the river's profile the terrain takes at (x, z): 1 south of z 60 (as before) and, east of x `upstream.open` (the
 *  valley of the upstream stretch, SITE.river.upstream), also north of it. Outside the river corridor it fades within `upstream.edgeFade` m of the edge;
 *  #1800: elsewhere north of z 60 it eases from 1 at z 60 to 0 over `river.northFade` m, so the old z 60 guard leaves no step (x 140-195). */
function riverWeight(x,z){
  const U=S.river.upstream,B=S.backgroundGround,F=S.river.northFade;
  const north=z>=60?1:F?smooth(Math.max(0,Math.min(1,(z-(60-F))/F))):0;
  if(!U)return north;
  let w=z<60?Math.max(north,smooth(Math.max(0,Math.min(1,(x-U.open[0])/(U.open[1]-U.open[0]))))):1;
  // #1814: the continued river now has a matching carved far-bank profile, so its edge stays a channel instead of rising over the water.
  if(w>0&&riverDistance(x,z)>=ELEVATION.river[0])w*=smooth(Math.max(0,Math.min(1,Math.min(x-B.x0,B.x1-x,z-B.z0,B.z1-z)/U.edgeFade)));
  return w;
}
/** #1306: 0 inside the protected block rectangle and within ELEVATION.river[0] m of Höje å (the designed levels stay), 1 a few metres beyond. */
function padWeight(x,z){
  const P=ELEVATION.protect,dx=Math.max(P.x0-x,0,x-P.x1),dz=Math.max(P.z0-z,0,z-P.z1);
  let w=smooth(Math.min(1,Math.hypot(dx,dz)/ELEVATION.padRamp));
  if(w>0&&z>10)w*=smooth(Math.max(0,Math.min(1,(riverDistance(x,z)-ELEVATION.river[0])/ELEVATION.padRamp)));
  return w;
}
let buildingPads=null,legacyBuildingPads=null;const skipped=[];
/** #1306 (tests): the level pads [{ name, level, x0, x1, z0, z1 }]. */
export const buildingPadSkipped=()=>{buildingPads??=makeBuildingPads();return skipped;};
export const buildingPadList=()=>(buildingPads??=makeBuildingPads()).map(({name,level,x0,x1,z0,z1})=>({name,level,x0,x1,z0,z1}));
/** #1306: one level platform per mapped far building on the elevation grid's sloping ground (outside the protected block and the river valley), so its base meets the ground instead of a plinth up to 5 m tall:
 *  the level is the mean raw ground under the footprint, the footprint is flat, the ground grades back over ELEVATION.pad m (all samplers - roads, trees, cars, backdrop bases - follow `terrainY`). */
function makeBuildingPads(raw=terrainRawY,limit=S.backgroundGround.z1,anchors=true,omitted=skipped){
  const pads=[];pads.skipped=omitted;
  for(const k of ['west','east','north','south'])for(const b of S[k].buildings){
    const ring=b.polygon.slice(0,-1),xs=ring.map(q=>q[0]),zs=ring.map(q=>q[1]);
    const x0=Math.min(...xs),x1=Math.max(...xs),z0=Math.min(...zs),z1=Math.max(...zs);
    if(z1>limit||x0<S.backgroundGround.x0||x1>S.backgroundGround.x1||z0<S.backgroundGround.z0){omitted.push([b.name,'edge']);continue;}
    const inside=(x,z)=>{let yes=false;for(let i=0,j=ring.length-1;i<ring.length;j=i++)if((ring[i][1]>z)!==(ring[j][1]>z)&&x<(ring[j][0]-ring[i][0])*(z-ring[i][1])/(ring[j][1]-ring[i][1])+ring[i][0])yes=!yes;return yes;};
    const dist=(x,z)=>{if(inside(x,z))return 0;let d=Infinity;for(let i=0,j=ring.length-1;i<ring.length;j=i++){const a=ring[j],c=ring[i],dx=c[0]-a[0],dz=c[1]-a[1],t=Math.max(0,Math.min(1,((x-a[0])*dx+(z-a[1])*dz)/(dx*dx+dz*dz||1)));d=Math.min(d,Math.hypot(x-a[0]-dx*t,z-a[1]-dz*t));}return d;};
    const pts=[];for(const q of ring)pts.push(q);
    for(let x=Math.ceil(x0/4)*4;x<=x1;x+=4)for(let z=Math.ceil(z0/4)*4;z<=z1;z+=4)if(inside(x,z))pts.push([x,z]);
    // outside the grid's ground (the block, its ramp zone, the river valley): keep the old plinth
    if(pts.some(([x,z])=>padWeight(x,z)<=0)){omitted.push([b.name,'weight']);continue;}
    const ys=pts.map(([x,z])=>raw(x,z)),lo=Math.min(...ys),hi=Math.max(...ys);
    if(hi-lo<ELEVATION.padMin){omitted.push([b.name,'flat']);continue;}
    const anchor=anchors&&z0>=SOUTH_PLATEAU.fade[1]?SOUTH_PLATEAU.points.filter(([x,z])=>dist(x,z)<=ELEVATION.southAnchor).sort((a,b)=>dist(a[0],a[1])-dist(b[0],b[1]))[0]:null;
    const level=anchor?anchor[2]:ys.reduce((a,c)=>a+c,0)/ys.length,apron=anchor?ELEVATION.southApron:0,R=ELEVATION.pad+apron;
    const gradedDist=(x,z)=>Math.max(0,dist(x,z)-apron);

    pads.push({x0:x0-R,x1:x1+R,z0:z0-R,z1:z1+R,level,dist:gradedDist,name:b.name});
  }
  return pads;
}
const smooth=t=>t*t*(3-2*t);
// #1440/#1442/#1436: OSM fixes only the lot outlines, not their levels. Fit an assumed
// plane to each lot's existing ground and blend it to the unchanged edge over the
// configured transition; roads, building pads and all outside terrain stay anchored.
const PARKING_GRADES=S.south.parking.filter(p=>p.grade).map(lot=>createParkingGrade(lot,plateauTerrainY));
function parkingGradeAt(x,z){return PARKING_GRADES.find(g=>x>=g.bounds.x0&&x<=g.bounds.x1&&z>=g.bounds.z0&&z<=g.bounds.z1&&g.contains(x,z))??null;}
// #1543: 1 on a graded lot's outline, easing to 0 at PARKING_SEAM.fade m outside it (the largest over all lots).
function parkingSeamWeight(x,z){
  const F=PARKING_SEAM.fade;let w=0;
  for(const g of PARKING_GRADES){
    const b=g.bounds;if(x<b.x0-F||x>b.x1+F||z<b.z0-F||z>b.z1+F)continue;
    const t=g.edgeDistance(x,z)/F;if(t<1)w=Math.max(w,1-smooth(t));
  }
  return w;
}
// #1443: the clipped lots (grade.clip) whose polygons overlap terrain cell [x0,x1]×[z0,z1]. #1451: a 12 m cell can touch
// two neighbouring street pockets (1379043164 and 1379043165), so all of them are returned, in config order.
function clippedGradesAt(x0,x1,z0,z1){
  const found=[];
  for(const g of PARKING_GRADES){
    if(!g.clip||x1<g.bounds.x0||x0>g.bounds.x1||z1<g.bounds.z0||z0>g.bounds.z1)continue;
    const poly=g.polygon,inCell=([x,z])=>x>x0&&x<x1&&z>z0&&z<z1,cross=(a,b,c,d)=>{const o=(p,q,r)=>Math.sign((q[0]-p[0])*(r[1]-p[1])-(q[1]-p[1])*(r[0]-p[0]));return o(a,b,c)*o(a,b,d)<0&&o(c,d,a)*o(c,d,b)<0;};
    const rect=[[x0,z0],[x1,z0],[x1,z1],[x0,z1]];
    if(poly.some(inCell)||rect.some(([x,z])=>g.contains(x,z))||poly.some((a,k)=>rect.some((c,m)=>cross(a,poly[(k+1)%poly.length],c,rect[(m+1)%4]))))found.push(g);
  }
  return found;
}
/** #1305: 0 near the block, the river valley and the mesh's outer edges (today's levels), 1 in between (the grid's ground). */
function elevationWeight(x,z,southEdge=S.backgroundGround.z1){
  const P=ELEVATION.protect,dx=Math.max(P.x0-x,0,x-P.x1),dz=Math.max(P.z0-z,0,z-P.z1);
  let w=smooth(Math.min(1,Math.hypot(dx,dz)/ELEVATION.ramp));
  if(w===0)return 0;
  const B=S.backgroundGround;w*=smooth(Math.max(0,Math.min(1,Math.min(x-B.x0,B.x1-x,southEdge-z)/ELEVATION.edge)));
  if(w>0&&z>10)w*=smooth(Math.max(0,Math.min(1,(riverDistance(x,z)-ELEVATION.river[0])/ELEVATION.river[1])));
  return w;
}
function terrainBase(x, z) {
  if (onRamp(x, z)) return rampY(z);
  if (onBox(x, z)) return 0;
  const park = T.park * THREE.MathUtils.clamp((z - T.north) / T.slope, 0, 1); // 0 north of Hus L's back
  if (x < westEdge(z)) return westY(z);
  if (z <= T.north ? x <= E.gable : x < E.x0) return z <= T.north ? 0 : park;
  // the east leg: the road's profile from our pavement on; west of it the front yard (level) or the strip along the
  // gable (from the entrance path down to the ramp's foot), joined by a bank between `level` and `walk`
  const road = eastY(z), near = road * THREE.MathUtils.clamp(z / R.z0, 0, 1);
  const street = THREE.MathUtils.lerp(near, road, THREE.MathUtils.clamp((x - E.level) / (E.walk - E.level), 0, 1));
  return THREE.MathUtils.lerp(street, Math.min(park, road), THREE.MathUtils.clamp((x - E.x1) / E.blend, 0, 1)); // never back up
}

/** Where the terrain starts north of Hus L's back (#256): the street side there is world.js's flat plate, except
 * where Sankt Lars väg's east leg or Karpvägen slope (west of `westEdge`, east of Hus L's gable). */
export const terrainNorth = Math.min(E.profile[0][0], Wst.profile[0][0]);
/** Terrain south of Hus L and along the sloping streets: a grid with lines on every box edge, so the step at the edges
 * is vertical. */
let terrainSurface = (x,z) => terrainY(x,z)-.01;
/** Rendered triangle surface for background planting/paths; no change to the player's ground queries. */
const surfaceBuildCache = createStartupPointCache('drawn terrain');
const sampleTerrainSurface = (x,z) => terrainSurface(x,z);
export const renderedTerrainY = (x,z) => surfaceBuildCache.read(x,z,sampleTerrainSurface);
/** The river park and paddock surface, including the terrain as drawn (#1672). */
export const parkGround = (x, z) => z > S.backgroundGround.z1 ? -3.01 : Math.max(groundY(x, z), renderedTerrainY(x, z));
/** #1378: the visible highest grass triangle, including the timber bridge earth fill. Only new lamp fittings use this. */
export const lampGroundY = (x,z) => Math.max(renderedTerrainY(x,z),renderedParkFillY(x,z)??-Infinity);
/** #1309: the terrain mesh's grid lines ({X, Z}, sorted; set by terrainGeometry) so a surface laid on it can be cut along the same
 * cells: each cell is two triangles split along the (X[i+1],Z[j])-(X[i],Z[j+1]) diagonal, and `renderedTerrainY` is exactly linear in each. */
let terrainGrid = null, terrainDetailGrid = null;
let lotTriangles = [];
/** #1443: the drawn terrain triangles ([x, z, y] corners, y as renderedTerrainY) inside clipped parking lots. */
renderedTerrainY.lotTriangles = () => lotTriangles;
/** #1450: each graded lot's plane and, for a minimax fit, the steepest drawn lot triangle before/after the fit (tests). */
renderedTerrainY.lotPlanes = () => PARKING_GRADES.map(g=>({source:g.source,plane:g.plane,fit:g.fitResult??null}));
renderedTerrainY.grid = () => terrainGrid;
// #1420: opt-in emitted river subdivisions for the paddock overlays; existing grid consumers are unchanged.
renderedTerrainY.surfaceGrid = () => terrainDetailGrid;
/** Holes in the terrain mesh [x0, x1, z0, z1]: Hus C stands at the courtyard's level (y 0), so its stair well (CORE_C.pit) would be covered by the grass (#639). */
const TERRAIN_PITS = [CORE_C.pit];
function terrainGeometry(southeastCells = null) {
  const St = Wst.stair, z0 = S.backgroundGround.z0; // #1305: from the world's north edge (the flat plate there is gone)
  const xs = new Set([S.backgroundGround.x0, -200, 200, S.backgroundGround.x1, E.x0 - 0.01, E.x0 + 0.01, E.x1, E.x1 + E.blend, E.gable, E.level, E.walk, R.x0 + 0.01, R.x1 - 0.01, R.x1 + 0.01,
      Wst.x - 0.01, Wst.x + 0.01, St.x1 - 0.01, St.x1 + 0.01]),
    zs = new Set([z0, terrainNorth, 0, T.north, 260, S.backgroundGround.z1, T.north + T.slope, ...E.profile.map((p) => p[0]), ...Wst.profile.map((p) => p[0]), R.z0, R.z1, St.z1 - 0.01, St.z1 + 0.01, T.garageDoor.z0, T.garageDoor.z1]);
  // #1311: the far west / east columns are 12 m and the far north rows 10 m apart (the ground there is the smooth DEM, no river or block)
  for (let x = S.backgroundGround.x0; x <= S.backgroundGround.x1; x += 4) if ((x >= TERRAIN_FAR.colWest && x <= TERRAIN_FAR.colEast) || (x - S.backgroundGround.x0) % 12 === 0) xs.add(x);
  for (let z = z0; z < terrainNorth; z += 5) if (z >= terrainNorth - TERRAIN_FAR.rowNear || (z - z0) % 10 === 0) zs.add(z); // the north: 5 m rows near the block (#1305; the grid is smooth, Catmull-Rom)
  for (let z = terrainNorth; z <= 260; z += 4) zs.add(z);
  for (let z = 260 + TERRAIN_FAR.southRow; z < S.backgroundGround.z1; z += TERRAIN_FAR.southRow) zs.add(z);
  for (const b of T.box) { for (const x of [b.x0, b.x1]) { xs.add(x - 0.01); xs.add(x + 0.01); } for (const z of [b.z0, b.z1]) { zs.add(z - 0.01); zs.add(z + 0.01); } }
  // #647, #975: no ground under Hus A / Hus B (base −3, the garage's basement floors lie at the park level):
  // the north face sits on the garage box edge (z0 = b.z0 − 0.01), so the pit starts there to avoid a 3 m steep
  // grass drop across basement doorways (entryA / entryB); recesses over basements keep no grass floor.
  const pits = S.blocks.filter((b) => b.base < 0 && /^Hus [AB]$/.test(b.name)).map((b) => ({
    x0: b.x0 + 0.02, x1: b.x1 - 0.02, z0: b.z0 - 0.01, z1: b.z1 - 0.02,
    keep: []
  }));
  for (const f of pits) { xs.add(f.x0); xs.add(f.x1); zs.add(f.z0); zs.add(f.z1); }
  const inPit = (x, z) => pits.some((f) => x > f.x0 && x < f.x1 && z > f.z0 && z < f.z1);
  for (const p of TERRAIN_PITS) { xs.add(p[0]); xs.add(p[1]); zs.add(p[2]); zs.add(p[3]); }
  for (const r of bridgeRecords) for (const e of [-1, 1]) { const ez = r.z + r.dz * r.len / 2 * e; zs.add(ez - 0.4 * e); zs.add(ez + 0.2 * e); } // #1271: the under-bridge cut ends inside the abutment blocks
  const X = [...xs].sort((a, b) => a - b), Z = [...zs].filter((z) => z >= z0).sort((a, b) => a - b);
  // #1450: a minimax-fitted lot plane is chosen on the drawn cells it will be cut into, before any of them is emitted.
  for(const g of PARKING_GRADES)if(g.clip&&g.fit==='minimax'){const cs=[];for(let i=0;i<X.length-1;i++)if(X[i+1]>=g.bounds.x0&&X[i]<=g.bounds.x1)for(let j=0;j<Z.length-1;j++)if(Z[j+1]>=g.bounds.z0&&Z[j]<=g.bounds.z1&&clippedGradesAt(X[i],X[i+1],Z[j],Z[j+1]).includes(g))cs.push({x0:X[i],x1:X[i+1],z0:Z[j],z1:Z[j+1],c:[[X[i],Z[j]],[X[i+1],Z[j]],[X[i],Z[j+1]],[X[i+1],Z[j+1]]].map(([x,z])=>plateauTerrainY(x,z))});const t0=performance.now();g.fitResult={...fitDrawnPlane(g,cs),cells:cs.length,ms:performance.now()-t0};}
  const pos = [], idx = [], cells=new Map(), lotCells=new Map();
  for (const z of Z) for (const x of X) pos.push(x, terrainY(x, z) - 0.01, z);
  const nx = X.length;
  terrainGrid = { X, Z, subdivisions:S.river.terrainSubdivisions };
  // #1444: a welded clipped lot (concave, civil sub-planes) first collects every cell piece's corners, so each
  // piece can carry its neighbours' vertices along its edges (no T-junction in the non-linear fade band).
  const welds=new Map();
  for(const g of PARKING_GRADES.filter(g=>g.clip&&g.weld)){const pts=[];for(let j=0;j<Z.length-1;j++){if(Z[j+1]<g.bounds.z0||Z[j]>g.bounds.z1)continue;for(let i=0;i<nx-1;i++){if(X[i+1]<g.bounds.x0||X[i]>g.bounds.x1)continue;const gs=clippedGradesAt(X[i],X[i+1],Z[j],Z[j+1]);if(!gs.includes(g))continue;for(const{g:o,piece}of gradedCellPieces(gs[0],{x0:X[i],x1:X[i+1],z0:Z[j],z1:Z[j+1]},gs.slice(1)))if(o===g)pts.push(...piece);}}welds.set(g,pts);}
  for (let j = 0; j < Z.length - 1; j++) for (let i = 0; i < nx - 1; i++) {
    const a = j * nx + i, b = a + 1, c = a + nx, d = c + 1, c2 = c;
    const mx = (X[i] + X[i + 1]) / 2, mz = (Z[j] + Z[j + 1]) / 2;
    if (mz >= terrainNorth && mz < T.north && mx > westEdge(mz) && mx < E.gable) continue; // world.js's flat plate
    if (inPit(mx, mz)) continue; // under Hus A / B (see above)
    if (TERRAIN_PITS.some((p) => mx > p[0] && mx < p[1] && mz > p[2] && mz < p[3])) continue; // a stair well's footprint (#639)
    if (Math.abs(mx - T.garageDoor.x) < 0.02 && mz > T.garageDoor.z0 && mz < T.garageDoor.z1) continue; // the box edge's face: the garage door's opening (#357)
    // Refine only the river corridor, including a flat buffer outside the widest bank.
    // Boundary samples interpolate any adjacent coarse edge, so mixed cells remain watertight.
    const fine=(i,j)=>i>=0&&j>=0&&i<X.length-1&&j<Z.length-1&&
      riverWeight((X[i]+X[i+1])/2,(Z[j]+Z[j+1])/2)>0&&riverDistance((X[i]+X[i+1])/2,(Z[j]+Z[j+1])/2)<S.river.terrainRefineRadius;
    const start = idx.length, lotGrades = clippedGradesAt(X[i],X[i+1],Z[j],Z[j+1]), lotGrade = lotGrades[0];
    if(lotGrade){
      // #1443: a cell touching a clipped parking lot is triangulated along the lot outline and its inset
      // core (gradedCellTriangles): outside the outline the old drawn triangles stay exactly, the core is
      // the lot's plane and only the band between them fades. The coarse corners are the old ungraded ones.
      const c=[[X[i],Z[j]],[X[i+1],Z[j]],[X[i],Z[j+1]],[X[i+1],Z[j+1]]].map(([x,z])=>plateauTerrainY(x,z)),tris=gradedCellTriangles(lotGrade,lotGrade.polygon,{x0:X[i],x1:X[i+1],z0:Z[j],z1:Z[j+1],c},lotGrades.slice(1),welds);
      const shared=new Map([[a,[X[i],Z[j]]],[b,[X[i+1],Z[j]]],[c2,[X[i],Z[j+1]]],[d,[X[i+1],Z[j+1]]]].filter(([k])=>!lotGrades.some(g=>g.contains(pos[k*3],pos[k*3+2]))).map(([k,[x,z]])=>[`${x},${z}`,k]));
      const vertex=([x,z,y])=>{const key=`${x},${z}`;let k=shared.get(key);if(k===undefined){k=pos.length/3;pos.push(x,y-.01,z);shared.set(key,k);}return k;};
      const drawn=tris.filter(t=>t.kind!=='core'); // the core is drawn once below, as the lot's plane
      lotCells.set(j*nx+i,{grades:lotGrades,tris:drawn.map(({kind,tri})=>({kind,tri:tri.map(([x,z,y])=>[x,z,y-.01])})),
        // #1444: a cell of a sub-plane lot also keeps its drawn pieces in plan (the core pieces cut along the sub-plane seams) for cutAtTerrain
        cut:lotGrades.some(g=>g.weld)?tris.flatMap(({kind,grade:g,tri})=>{const t=tri.map(([x,z])=>[x,z]);return kind==='core'&&g.weld?g.corePolys.map(p=>clipConvex(t,p)).filter(q=>q.length>=3):[t];}):null});
      for(const{tri}of drawn){const k=tri.map(vertex);idx.push(k[0],k[2],k[1]);}
    }else if(fine(i,j)){
      const n=S.river.terrainSubdivisions,at=(u,v)=>{
        const x=X[i]+(X[i+1]-X[i])*u/n,z=Z[j]+(Z[j+1]-Z[j])*v/n;
        let y=terrainY(x,z)-.01;
        const edge=(ax,az,bx,bz,t)=>terrainY(ax,az)*(1-t)+terrainY(bx,bz)*t-.01;
        if(u===0&&!fine(i-1,j))y=edge(X[i],Z[j],X[i],Z[j+1],v/n);
        if(u===n&&!fine(i+1,j))y=edge(X[i+1],Z[j],X[i+1],Z[j+1],v/n);
        if(v===0&&!fine(i,j-1))y=edge(X[i],Z[j],X[i+1],Z[j],u/n);
        if(v===n&&!fine(i,j+1))y=edge(X[i],Z[j+1],X[i+1],Z[j+1],u/n);
        const k=pos.length/3;pos.push(x,y,z);return k;
      };
      const row=Array.from({length:n+1},(_,v)=>Array.from({length:n+1},(_,u)=>at(u,v)));
      cells.set(j*nx+i,row);
      for(let v=0;v<n;v++)for(let u=0;u<n;u++)idx.push(row[v][u],row[v+1][u],row[v][u+1],row[v][u+1],row[v+1][u],row[v+1][u+1]);
    }else idx.push(a,c,b,b,c,d);
    // Fixed geography, whole original cells (including all river subdivisions).
    if (southeastCells && mx >= TERRAIN_FAR.renderSplit.x && mz >= TERRAIN_FAR.renderSplit.z) southeastCells.push([start, idx.length - start]);
  }
  terrainDetailGrid = { X, Z, refined: (i, j) => i >= 0 && i < X.length - 1 && j >= 0 && j < Z.length - 1 ? (cells.get(j * nx + i)?.length - 1 || 1) : 1 };
  // Same barycentric interpolation as the emitted triangles: bank paths/plants cannot hover over a curved cell.
  const find=(list,v)=>{let lo=0,hi=list.length-1;while(hi-lo>1){const mid=(lo+hi)>>1;if(list[mid]<=v)lo=mid;else hi=mid;}return lo;};
  // #1443: each clipped lot's planar core as one polygon (its edge vertices lie on the band's
  // core-side vertices' straight line at the plane's height), then all lot pieces for asphalt and paint.
  const cores=PARKING_GRADES.filter(g=>g.clip);
  // #1451: a creased lot's core is drawn as its two planar parts; #1444: a lot on civil sub-planes as those few triangles (grade.corePolys).
  for(const g of cores)for(const core of g.corePolys){const k0=pos.length/3,start=idx.length;for(const[x,z]of core)pos.push(x,g.planeY(x,z)-.01,z);const cw=Math.sign(core.reduce((s,q,k)=>{const r=core[(k+1)%core.length];return s+q[0]*r[1]-r[0]*q[1];},0));for(let k=1;k<core.length-1;k++)cw>0?idx.push(k0,k0+k+1,k0+k):idx.push(k0,k0+k,k0+k+1);if(southeastCells&&core.every(([x,z])=>x>=TERRAIN_FAR.renderSplit.x&&z>=TERRAIN_FAR.renderSplit.z))southeastCells.push([start,idx.length-start]);}
  lotTriangles=[...cores.flatMap(g=>g.corePolys.map(core=>core.map(([x,z])=>[x,z,g.planeY(x,z)-.01]))),...[...lotCells.values()].flatMap(c=>c.tris.filter(t=>t.kind==='band').map(t=>t.tri))];
  // #1444: mapped ways (145221573, 145221583) cross the sub-plane lot 145221628. Cut only along the grid, their strips would float over
  // or sink into its non-planar band, so its cells hand cutAtTerrain their drawn pieces (null elsewhere: other strips stay as they were).
  terrainGrid.lotPieces=terrainDetailGrid.lotPieces=(i,j)=>i>=0&&j>=0&&i<nx-1&&j<Z.length-1?lotCells.get(j*nx+i)?.cut??null:null;
  surfaceBuildCache.clear(); // sampler now changes from the authored function to the emitted triangle surface
  terrainSurface=(x,z)=>{
    const i=find(X,x),j=find(Z,z),lot=lotCells.get(j*nx+i);
    if(lot){const core=lot.grades.find(g=>g.inCore(x,z));if(core)return core.planeY(x,z)-.01;let best=null,bm=-Infinity;for(const{tri:[p,q,r]}of lot.tris){const det=(q[0]-p[0])*(r[1]-p[1])-(r[0]-p[0])*(q[1]-p[1]),l1=((x-p[0])*(r[1]-p[1])-(r[0]-p[0])*(z-p[1]))/det,l2=((q[0]-p[0])*(z-p[1])-(x-p[0])*(q[1]-p[1]))/det,m=Math.min(1-l1-l2,l1,l2);if(m>bm){bm=m;best=p[2]+(q[2]-p[2])*l1+(r[2]-p[2])*l2;}}return best;}
    const row=cells.get(j*nx+i),n=row?row.length-1:1;
    const u=Math.max(0,Math.min(n-1e-8,(x-X[i])/(X[i+1]-X[i])*n)),v=Math.max(0,Math.min(n-1e-8,(z-Z[j])/(Z[j+1]-Z[j])*n)),a=Math.floor(u),b=Math.floor(v),f=u-a,g=v-b;
    const y=(du,dv)=>pos[(row?row[b+dv][a+du]:(j+dv)*nx+i+du)*3+1];
    return f+g<=1?y(0,0)+(y(1,0)-y(0,0))*f+(y(0,1)-y(0,0))*g:y(1,1)+(y(0,1)-y(1,1))*(1-f)+(y(1,0)-y(1,1))*(1-g);
  };
  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  geo.setAttribute('uv', new THREE.Float32BufferAttribute(new Array((pos.length / 3) * 2).fill(0), 2));
  geo.setIndex(idx);
  geo.computeVertexNormals();
  return geo;
}

/** #1945: how much of the river bed's mud / sand tone each terrain vertex takes (the `bedMud` attribute, 0 … 1 in a byte; the terrain's own grass
 * material mixes it in, grass.js): the ground under the water line in the channel and on its banks' feet, eased in over MUSSELS.bed.fade m of depth.
 * Everything else stays 0 (grass). No new mesh, texture or draw call. */
function bedMud(geo) {
  const p = geo.attributes.position, a = new Uint8Array(p.count), M = MUSSELS.bed, top = S.bridges.waterY + 1;
  for (let i = 0; i < p.count; i++) {
    const y = p.getY(i); if (y > top) continue; // (nearly every vertex: far above any water line)
    const x = p.getX(i), z = p.getZ(i), r = riverAt(x, z); if (r.distance > r.width / 2 + r.bank) continue;
    const t = Math.max(0, Math.min(1, (waterYAt(x, z, r) - M.under - y) / M.fade)); a[i] = Math.round(255 * t * t * (3 - 2 * t));
  }
  geo.setAttribute('bedMud', new THREE.BufferAttribute(a, 1, true));
  return geo;
}

/** Retaining walls of the garage box where the ground outside is lower, a coping and a railing on top,
 * and the garage door in the west face. */
function boxWalls() {
  const opaque=[];
  const walls = [], rails = [];
  const quad = (ax, az, bx, bz, ya0, yb0, top = 0.12) => { // vertical quad from the outside ground up to y 0
    const bottom=Math.max(ya0,yb0);
    if(bottom<top&&(ax===bx||az===bz))opaque.push({x0:Math.min(ax,bx),x1:Math.max(ax,bx),z0:Math.min(az,bz),z1:Math.max(az,bz),y0:bottom,y1:top});
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.Float32BufferAttribute([ax, ya0, az, bx, yb0, bz, bx, top, bz, ax, ya0, az, bx, top, bz, ax, top, az], 3));
    const ua = (Math.abs(bx - ax) > Math.abs(bz - az) ? ax : az) / 2, ub = (Math.abs(bx - ax) > Math.abs(bz - az) ? bx : bz) / 2; // brick, 2 m per tile (#148)
    g.setAttribute('uv', new THREE.Float32BufferAttribute([ua, ya0 / 2, ub, yb0 / 2, ub, 0.06, ua, ya0 / 2, ub, 0.06, ua, 0.06], 2));
    g.computeVertexNormals();
    return g;
  };
  const slats = [], segments = [], upper = [];
  const atStairs = (x0, x1, z) => T.stairs.some((St) => Math.abs(z - St.z) < 0.05 && (x0 + x1) / 2 > St.x0 && (x0 + x1) / 2 < St.x1); // (the edge is cut at its sides, #355)
  const edges = [];
  for (const b of T.box) edges.push([b.x0, b.z0, b.x1, b.z0, 0, -1], [b.x1, b.z0, b.x1, b.z1, 1, 0], [b.x1, b.z1, b.x0, b.z1, 0, 1], [b.x0, b.z1, b.x0, b.z0, -1, 0]);
  const NW = T.west.stair; // #256: the forecourt's edge where the NW stair ends, and on to the box (Hus C's west façade line)
  edges.push([NW.x1, NW.z1, NW.x0, NW.z1, 0, -1], [T.west.x, T.box[0].z0, T.west.x, NW.z1, -1, 0]);
  for (const [ax, az, bx, bz, ox, oz] of edges) {
    const len = Math.hypot(bx - ax, bz - az), n = Math.max(1, Math.ceil(len / 1));
    // ≤ 1 m pieces, also cut where a house's side meets the edge, so the piece beside a façade is guarded right up to
    // it (#346: Hus A's NE corner left a 4 cm unguarded gap on the 1.4 m drop)
    const ts = new Set(Array.from({ length: n + 1 }, (_, k) => k / n));
    const touch = (b) => (oz ? az > b.z0 - 0.2 && az < b.z1 + 0.2 : ax > b.x0 - 0.2 && ax < b.x1 + 0.2); // a house on this edge's line
    for (const b of S.blocks.filter(touch)) for (const t of oz ? [(b.x0 - ax) / (bx - ax), (b.x1 - ax) / (bx - ax)] : [(b.z0 - az) / (bz - az), (b.z1 - az) / (bz - az)])
      if (t > 1e-4 && t < 1 - 1e-4) ts.add(t);
    if (oz) for (const St of T.stairs) if (Math.abs(az - St.z) < 0.05) for (const t of [(St.x0 - ax) / (bx - ax), (St.x1 - ax) / (bx - ax)])
      if (t > 1e-4 && t < 1 - 1e-4) ts.add(t); // … and where a stair leaves it (#355)
    if (ox < 0 && Math.abs(ax - T.garageDoor.x) < 0.1) for (const t of [(T.garageDoor.z0 - az) / (bz - az), (T.garageDoor.z1 - az) / (bz - az)])
      if (t > 1e-4 && t < 1 - 1e-4) ts.add(t); // … and at the garage door's sides (#357)
    const tl = [...ts].sort((a, b) => a - b);
    for (let k = 0; k < tl.length - 1; k++) {
      const t0 = tl[k], t1 = tl[k + 1];
      if (t1 - t0 < 1e-4) continue;
      const x0 = ax + (bx - ax) * t0, z0 = az + (bz - az) * t0, x1 = ax + (bx - ax) * t1, z1 = az + (bz - az) * t1;
      const mx = (x0 + x1) / 2 + ox * 0.05, mz = (z0 + z1) / 2 + oz * 0.05; // just outside
      if (onBox(mx, mz)) continue; // an inner edge between two box parts
      const y0 = groundY(x0 + ox * 0.05, z0 + oz * 0.05), y1 = groundY(x1 + ox * 0.05, z1 + oz * 0.05);
      if (y0 > -0.005 && y1 > -0.005) continue; // no step here
      if (S.blocks.some((b) => mx > b.x0 && mx < b.x1 && mz > b.z0 && mz < b.z1)) continue; // a house's façade is the edge here (#246)
      const atDoor = ox < 0 && Math.abs(x0 - T.garageDoor.x) < 0.1 && (z0 + z1) / 2 > T.garageDoor.z0 && (z0 + z1) / 2 < T.garageDoor.z1;
      // the visitor stays on the courtyard (#255), except down a stair (#355); over the garage door only up there (#357:
      // `upper`, player.js — the drive goes in under it)
      if (!(oz && atStairs(x0, x1, z0))) (atDoor ? upper : segments).push([x0, z0, x1, z1]);
      if (y0 > -0.05 && y1 > -0.05) continue; // too small a step for a wall
      // the walls stand 4 cm outside the box edge, in front of the terrain's own (grass) step
      const wx0 = x0 + ox * 0.04, wz0 = z0 + oz * 0.04, wx1 = x1 + ox * 0.04, wz1 = z1 + oz * 0.04;
      if (atDoor) { // the garage door's opening (#357: garage.js draws the inside, or a dark plane while it is not drawn)
        walls.push(quad(wx0 + ox * 0.02, wz0, wx1 + ox * 0.02, wz1, y0 + T.garageDoor.h, y1 + T.garageDoor.h));
      } else walls.push(quad(wx0, wz0, wx1, wz1, y0, y1, oz && atStairs(x0, x1, z0) ? 0 : 0.12)); // the stair's top riser: no coping lip (#355)
      if (atStairs(x0, x1, z0)) continue; // the stair goes down here: no railing
      // coping + a light slatted railing (posts every metre, a top rail) on the courtyard side
      const sl = new THREE.PlaneGeometry(Math.hypot(x1 - x0, z1 - z0), 0.85).rotateY(Math.abs(ox) > 0 ? Math.PI / 2 : 0).translate((x0 + x1) / 2 - ox * 0.08, 0.6, (z0 + z1) / 2 - oz * 0.08);
      slats.push(sl);
      const cop = new THREE.BoxGeometry(Math.abs(x1 - x0) + 0.3 * Math.abs(oz), 0.06, Math.abs(z1 - z0) + 0.3 * Math.abs(ox));
      rails.push(cop.translate((x0 + x1) / 2, 0.15, (z0 + z1) / 2));
      rails.push(new THREE.BoxGeometry(0.04, 0.95, 0.04).translate(x0 - ox * 0.08, 0.6, z0 - oz * 0.08));
      rails.push(new THREE.BoxGeometry(Math.abs(x1 - x0) + 0.04, 0.04, Math.abs(z1 - z0) + 0.04).translate((x0 + x1) / 2 - ox * 0.08, 1.06, (z0 + z1) / 2 - oz * 0.08));
    }
  }
  // #256: the ramp's wall along Sankt Lars väg (its top follows the ramp) with a railing, and a plinth under Hus L's east
  // gable where the ground falls along it
  const along = (ax, az, bx, bz, lo, hi, out) => { // a vertical strip from lo(x, z) up to hi(x, z), in ≤ 1 m pieces
    const n = Math.max(1, Math.ceil(Math.hypot(bx - ax, bz - az)));
    for (let k = 0; k < n; k++) {
      const [x0, z0, x1, z1] = [ax + ((bx - ax) * k) / n, az + ((bz - az) * k) / n, ax + ((bx - ax) * (k + 1)) / n, az + ((bz - az) * (k + 1)) / n];
      const g = new THREE.BufferGeometry(), y = [lo(x0, z0), lo(x1, z1), hi(x1, z1), hi(x0, z0)];
      g.setAttribute('position', new THREE.Float32BufferAttribute([x0, y[0], z0, x1, y[1], z1, x1, y[2], z1, x0, y[0], z0, x1, y[2], z1, x0, y[3], z0], 3));
      const ua = (Math.abs(bx - ax) > Math.abs(bz - az) ? x0 : z0) / 2, ub = (Math.abs(bx - ax) > Math.abs(bz - az) ? x1 : z1) / 2;
      g.setAttribute('uv', new THREE.Float32BufferAttribute(out === slats ? [0, 0, 1, 0, 1, 1, 0, 0, 1, 1, 0, 1] : [ua, y[0] / 2, ub, y[1] / 2, ub, y[2] / 2, ua, y[0] / 2, ub, y[2] / 2, ua, y[3] / 2], 2));
      g.computeVertexNormals();
      out.push(g);
    }
  };
  const R = T.ramp, rx = R.x1, top = (x, z) => groundY(R.x1 - 0.05, z);
  along(rx + 0.04, R.z0, rx + 0.04, R.z1, (x, z) => groundY(rx + 0.06, z), (x, z) => top(x, z) + 0.12, walls);
  along(rx - 0.08, R.z0, rx - 0.08, R.z1, (x, z) => top(x, z) + 0.175, (x, z) => top(x, z) + 1.025, slats);
  const tilt = Math.atan2(R.drop, R.z1 - R.z0), mid = (R.z0 + R.z1) / 2, rlen = Math.hypot(R.drop, R.z1 - R.z0);
  rails.push(new THREE.BoxGeometry(0.3, 0.06, rlen).rotateX(-tilt).translate(rx, top(0, mid) + 0.15, mid),        // coping
    new THREE.BoxGeometry(0.04, 0.04, rlen + 0.04).rotateX(-tilt).translate(rx - 0.08, top(0, mid) + 1.06, mid));  // top rail
  for (let z = R.z0; z <= R.z1 + 1e-6; z += (R.z1 - R.z0) / Math.ceil(R.z1 - R.z0)) rails.push(new THREE.BoxGeometry(0.04, 0.95, 0.04).translate(rx - 0.08, top(0, z) + 0.6, z));
  segments.push([rx, R.z0, rx, R.z1]);
  for (const St of T.stairs) { // #355: down the stairs, their handrails on both sides
    const end = stairTreads.filter((t) => t[0] === St.x0 && t[1] === St.x1).reduce((m, t) => Math.max(m, t[3]), St.z);
    segments.push([St.x0, St.z, St.x0, end], [St.x1, St.z, St.x1, end]);
  }
  along(T.east.gable + 0.01, 0, T.east.gable + 0.01, T.north, (x, z) => groundY(x + 0.05, z), () => 0.02, walls);
  const stairs = T.stairs.map(terraceStairs);
  return { walls, rails, slats, segments, upper, opaque, stairs: { solid: [...stairs.flatMap((s) => s.solid), ...nwStair()], rails: stairs.flatMap((s) => s.rails), ends: stairs.map((s) => s.end) } };
}

/** A stair from the courtyard going south, down `drop` m (default: to the park level) (#148, #254, #255): treads, a
 * landing halfway if it has one, handrails. */
function terraceStairs(St) {
  const drop = St.drop ?? -T.park, foot = -drop, steps = St.steps ?? Math.round(drop / 0.17), rise = drop / steps, half = St.landing ? Math.floor(steps / 2) : -1;
  const solid = [], rails = [];
  let z = St.z, y = 0;
  for (let k = 0; k < steps; k++) {
    y -= rise;
    const run = k === half - 1 ? St.landing : St.step;
    solid.push(new THREE.BoxGeometry(St.x1 - St.x0, y - foot + 0.02, run).translate((St.x0 + St.x1) / 2, (y + foot) / 2, z + run / 2));
    z += run;
  }
  for (const x of [St.x0 - 0.06, St.x1 + 0.06]) { // handrails following the flight, posts at both ends
    const pts = [new THREE.Vector3(x, 0.95, St.z), new THREE.Vector3(x, foot + 0.95, z)];
    rails.push(new THREE.TubeGeometry(new THREE.LineCurve3(...pts), 1, 0.022, 6));
    for (const [pz, py] of [[St.z + 0.1, 0], [z - 0.1, foot]]) rails.push(new THREE.BoxGeometry(0.04, 0.95, 0.04).translate(x, py + 0.47, pz));
  }
  return { solid, rails, end: z };
}

/** The wide stair by Hus C's NW corner down to Karpvägen (#256, våning 1): risers along z, each tread from where the
 * sloping verge west of it comes up to its height south to the stair's end (the plan's stepped outline). */
function nwStair() {
  const St = T.west.stair, foot = westY(St.z1), rise = -foot / St.risers, run = (St.x1 - St.x0) / (St.risers - 1), out = [];
  const reach = (h) => { let a = T.west.profile[0][0], b = St.z1; for (let i = 0; i < 30; i++) { const m = (a + b) / 2; if (westY(m) > h) a = m; else b = m; } return a; };
  for (let k = 0; k < St.risers; k++) {
    const h = foot + (k + 1) * rise, x0 = Math.min(St.x0 + k * run, St.x1 - 0.03), z0 = reach(h - 1e-3);
    out.push(new THREE.BoxGeometry(St.x1 - x0, h - foot + 0.05, St.z1 - z0).translate((x0 + St.x1) / 2, (h + foot - 0.05) / 2, (z0 + St.z1) / 2));
  }
  return out;
}

function rng(seed) {
  let s = seed;
  return () => ((s = (s * 16807) % 2147483647) / 2147483647);
}

/** Bay width and storey height of a block (the old S:t Lars buildings are taller, narrower bays). */
const dims = (b) => (b.style ? S[b.style] ?? S : S); // the style's bay, storey (and rows); the Å-husen: SITE's

/** Old S:t Lars style bay: brick, a white string course at the floor line, a tall white-framed
 * window with a round-arched top (v = 0 is the bottom of the canvas). */
export function oldFacadeTexture() {
  const { bay, storey } = S.old;
  const pw = 208, ph = Math.round((pw * storey) / bay), c = document.createElement('canvas');
  c.width = pw; c.height = ph;
  const g = c.getContext('2d');
  const m = pw / bay;
  g.fillStyle = '#d6cfc2';
  g.fillRect(0, 0, pw, ph);
  const rand = rng(23);
  const bw = 0.26 * m, bh = 0.075 * m;
  const base = new THREE.Color(COLORS.brick).offsetHSL(0, 0.02, -0.02);
  for (let row = 0; row * bh < ph; row++) {
    for (let x = (row % 2) * -bw / 2; x < pw; x += bw) {
      g.fillStyle = base.clone().offsetHSL(0, (rand() - 0.5) * 0.1, (rand() - 0.5) * 0.08).getStyle();
      g.fillRect(x + 1, row * bh + 1, bw - 2, bh - 1.5);
    }
  }
  g.fillStyle = '#eeeae2'; // string course
  g.fillRect(0, ph - 0.14 * m, pw, 0.14 * m);
  const ww = 1.0 * m, wh = 1.9 * m, wx = (pw - ww) / 2, wy = ph - (0.95 * m + wh);
  const arch = (x, y, w, h) => { g.beginPath(); g.moveTo(x, y + h); g.lineTo(x, y + w / 2); g.arc(x + w / 2, y + w / 2, w / 2, Math.PI, 0); g.lineTo(x + w, y + h); g.closePath(); g.fill(); };
  g.fillStyle = '#f4f2ec';
  arch(wx - 6, wy - 6, ww + 12, wh + 12);
  const glass = g.createLinearGradient(0, wy, 0, wy + wh);
  glass.addColorStop(0, '#61788a');
  glass.addColorStop(1, '#2a3843');
  g.fillStyle = glass;
  arch(wx, wy, ww, wh);
  g.fillStyle = '#f4f2ec';
  g.fillRect(wx + ww / 2 - 2, wy + ww / 2, 4, wh - ww / 2);           // mullion
  g.fillRect(wx, wy + ww / 2 + wh * 0.18, ww, 4);                      // transom
  const tex = new THREE.CanvasTexture(c);
  tex.wrapS = tex.wrapT = THREE.RepeatWrapping;
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.anisotropy = 4;
  return tex;
}

const brickCourses = (g, pw, ph, m, seed, base = new THREE.Color(COLORS.brick)) => {
  const rand = rng(seed), bw = 0.26 * m, bh = 0.075 * m;
  for (let row = 0; row * bh < ph; row++) {
    for (let x = (row % 2) * -bw / 2; x < pw; x += bw) {
      g.fillStyle = base.clone().offsetHSL(0, (rand() - 0.5) * 0.1, (rand() - 0.5) * 0.08).getStyle();
      g.fillRect(x + 1, row * bh + 1, bw - 2, bh - 1.5);
    }
  }
};
const canvasTex = (c) => {
  const tex = new THREE.CanvasTexture(c);
  tex.wrapS = tex.wrapT = THREE.RepeatWrapping;
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.anisotropy = 4;
  return tex;
};

/** One bay of the buildings east of us (#127): 'longhouse' = brick with a dark window in a yellow frame
 * (HepCat Store's own atlas is src/hepcat.js, #1533). */
function sideFacadeTexture(style) {
  const { bay, storey } = S[style];
  const pw = 160, ph = Math.round((pw * storey) / bay), c = document.createElement('canvas');
  c.width = pw; c.height = ph;
  const g = c.getContext('2d'), m = pw / bay, Y = (y) => ph - y * m;
  g.fillStyle = '#d6cfc2'; g.fillRect(0, 0, pw, ph); brickCourses(g, pw, ph, m, 41);
  const win = (cx, y0, w, h, frame, bars = true) => {
    g.fillStyle = frame; g.fillRect(cx - w / 2 - 5, Y(y0 + h) - 5, w + 10, h * m + 10);
    const gr = g.createLinearGradient(0, Y(y0 + h), 0, Y(y0)); gr.addColorStop(0, '#61788a'); gr.addColorStop(1, '#2a3843');
    g.fillStyle = gr; g.fillRect(cx - w / 2, Y(y0 + h), w, h * m);
    if (bars) { g.fillStyle = frame; g.fillRect(cx - 2, Y(y0 + h), 4, h * m); }
  };
  g.fillStyle = '#6b5d4c'; g.fillRect(0, Y(0.5), pw, 0.5 * m);            // a stone plinth
  win(pw / 2, 0.9, 1.0 * m, 1.45, '#e8c43a', false);
  return canvasTex(c);
}

/** Dormers on the street side (west) of the long brick building's roof (#127). */
function dormers(list) {
  const geos = [];
  for (const b of list) {
    const top = b.base + S.longhouse.storey, n = Math.max(1, Math.round(S.longhouse.dormers * (b.z1 - b.z0) / 37));
    for (let k = 0; k < n; k++) {
      const z = b.z0 + ((k + 0.5) * (b.z1 - b.z0)) / n, x = b.x0 + 1.6;
      geos.push(new THREE.BoxGeometry(1.4, 1.1, 1.6).translate(x, top + 0.75, z));
      const cap = new THREE.CylinderGeometry(0.0001, 1.1, 0.5, 4, 1).rotateY(Math.PI / 4).scale(1.05, 1, 1.15).translate(x, top + 1.55, z);
      geos.push(cap.index ? cap.toNonIndexed() : cap);
    }
  }
  return geos.map((g) => { const x = g.index ? g.toNonIndexed() : g; return x; });
}

/** Plain brick, 2 × 2 m per tile (the wall along the street, #126). */
export function brickTexture() {
  const pw = 256, c = document.createElement('canvas');
  c.width = c.height = pw;
  const g = c.getContext('2d');
  g.fillStyle = '#cfc6b8'; g.fillRect(0, 0, pw, pw);
  brickCourses(g, pw, pw, pw / 2, 31, new THREE.Color(COLORS.brick).offsetHSL(0.01, 0.06, 0.04));
  return canvasTex(c);
}

/** The school across the street (#126): one bay over the full two storeys — white plinth, a tall arched window
 * below, a white string course, a square window with a white surround and a cornice line above. */
function schoolFacadeTexture() {
  const { bay, storey } = S.school;
  const pw = 192, ph = Math.round((pw * storey) / bay), c = document.createElement('canvas');
  c.width = pw; c.height = ph;
  const g = c.getContext('2d'), m = pw / bay, Y = (y) => ph - y * m; // y in metres from the ground
  g.fillStyle = '#d6cfc2'; g.fillRect(0, 0, pw, ph);
  brickCourses(g, pw, ph, m, 29, new THREE.Color(COLORS.brick).offsetHSL(0.01, 0.04, 0.02));
  const white = '#f3f1eb';
  g.fillStyle = white;
  g.fillRect(0, Y(0.6), pw, 0.6 * m);               // plinth
  g.fillRect(0, Y(4.35), pw, 0.25 * m);             // string course
  g.fillRect(0, Y(8.6), pw, 0.45 * m);              // frieze under the cornice
  const glass = (y0, y1) => { const gr = g.createLinearGradient(0, Y(y1), 0, Y(y0)); gr.addColorStop(0, '#61788a'); gr.addColorStop(1, '#2a3843'); return gr; };
  const ww = 1.15 * m, wx = (pw - ww) / 2;
  // ground floor: arched, white surround and keystone
  const arch = (x, yb, w, yt) => { const r = w / 2; g.beginPath(); g.moveTo(x, Y(yb)); g.lineTo(x, Y(yt) + r); g.arc(x + r, Y(yt) + r, r, Math.PI, 0); g.lineTo(x + w, Y(yb)); g.closePath(); g.fill(); };
  g.fillStyle = white; arch(wx - 7, 0.85, ww + 14, 3.35);
  g.fillStyle = glass(0.95, 3.25); arch(wx, 0.95, ww, 3.25);
  g.fillStyle = white;
  g.fillRect(wx + ww / 2 - 2, Y(3.25) + ww / 2, 4, (2.3 * m) - ww / 2); // mullion
  g.fillRect(wx, Y(2.45), ww, 4);                                       // transom
  g.fillRect(pw / 2 - 6, Y(3.42), 12, 0.22 * m);                        // keystone
  // upper floor: square-headed, white surround, a small cornice over it
  g.fillStyle = white; g.fillRect(wx - 7, Y(6.95), ww + 14, 2.0 * m + 7);
  g.fillRect(wx - 12, Y(7.12), ww + 24, 0.14 * m);
  g.fillStyle = glass(5.05, 6.85); g.fillRect(wx, Y(6.85), ww, 1.8 * m);
  g.fillStyle = white;
  g.fillRect(wx + ww / 2 - 2, Y(6.85), 4, 1.8 * m);
  g.fillRect(wx, Y(6.3), ww, 4);
  return canvasTex(c);
}

/** White corner quoins on a block: alternating long and short stones up both sides of every corner. */
function quoins(b, h) {
  const geos = [], step = 0.42;
  for (const [x, z, sx, sz] of [[b.x0, b.z0, 1, 1], [b.x1, b.z0, -1, 1], [b.x1, b.z1, -1, -1], [b.x0, b.z1, 1, -1]]) {
    for (let k = 0, y = 0.6; y + step <= h; k++, y += step) {
      const l = k % 2 ? 0.32 : 0.55;
      geos.push(new THREE.BoxGeometry(l, step - 0.05, 0.06).translate(x + sx * l / 2, b.base + y + step / 2, z - sz * 0.03)); // on the x face
      geos.push(new THREE.BoxGeometry(0.06, step - 0.05, l).translate(x - sx * 0.03, b.base + y + step / 2, z + sz * l / 2)); // on the z face
    }
  }
  return geos;
}

/** The brick wall along the far pavement, its black metal coping, the school's chimneys and greenhouse (#126), and the bus
 * shelter in the wall's east end (#1534, src/schoolwall.js): brick gable and back wall in the wall's batch, the flat roof
 * and the beam under it in the coping's, post, bench and bin in the greenhouse frame's (no new draw call or texture). */
function schoolGrounds() {
  const G = S.school.greenhouse, plan = schoolWallPlan();
  const walls = plan.rects.map((r) => {
    const g = new THREE.BoxGeometry(r.x1 - r.x0, plan.h, r.z1 - r.z0).translate((r.x0 + r.x1) / 2, plan.h / 2, (r.z0 + r.z1) / 2);
    const p = g.attributes.position, n = g.attributes.normal, uv = g.attributes.uv;
    for (let i = 0; i < p.count; i++) uv.setXY(i, (Math.abs(n.getX(i)) > 0.5 ? p.getZ(i) : p.getX(i)) / 2, p.getY(i) / 2); // 2 × 2 m per tile
    return g;
  });
  const wall = mergeGeometries(walls.map((g) => g.toNonIndexed()));
  const copings = plan.rects.map((r) => new THREE.BoxGeometry(r.x1 - r.x0 + 0.06, 0.06, r.z1 - r.z0 + 0.08).translate((r.x0 + r.x1) / 2, plan.h + 0.03, (r.z0 + r.z1) / 2));
  const fittings = [], timber = [], sh = plan.shelter;
  // vertex colours let the shelter's grey timber, black fittings and grey cabinet share the greenhouse frame's one batch (#1702)
  const paint = (g, hex) => { const c = new THREE.Color(hex), n = g.attributes.position.count, a = new Float32Array(n * 3); for (let i = 0; i < n; i++) c.toArray(a, i * 3); g.setAttribute('color', new THREE.BufferAttribute(a, 3)); return g; };
  if (sh) {
    const R = sh.roof, P = sh.post, B = sh.bench, I = sh.bin, box = (x0, x1, y0, y1, z0, z1) => new THREE.BoxGeometry(x1 - x0, y1 - y0, z1 - z0).translate((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2);
    const K = { post: 0x6d6a64, bench: 0x9b9a95, black: 0x1d1f21, cabinet: 0x8c9094, sign: 0xe8ecef };
    timber.push(box(R.x0, R.x1, R.y0, R.y1, R.z0, R.z1),                                    // the flat roof: one thick slab of dark weathered timber, its fascia the slab's edge
      box(sh.x0 - plan.t, sh.x1, R.y0 - R.beam, R.y0, sh.backZ - plan.t, sh.backZ + 0.25)); // the lower beam along the back wall carrying it
    fittings.push(paint(box(P.x - P.s / 2, P.x + P.s / 2, 0, R.y0, P.z - P.s / 2, P.z + P.s / 2), K.post),   // the grey timber post
      paint(box(P.x - 0.07, P.x + 0.07, 0.95, 1.1, P.z - P.s / 2 - 0.1, P.z - P.s / 2), K.black),            // the small black box on its street side
      paint(box(B.x0, B.x1, B.h - B.t, B.h, B.z0, B.z1), K.bench),                                           // the bench's seat
      ...[B.x0 + 0.3, (B.x0 + B.x1) / 2, B.x1 - 0.3].map((x) => paint(box(x - 0.04, x + 0.04, 0, B.h - B.t, B.z0 + 0.05, B.z1 - 0.05), K.bench)), // its timber legs
      paint(box(I.x - I.w / 2, I.x + I.w / 2, I.y0, I.y1, I.z - I.d / 2, I.z + I.d / 2), K.black),           // the tall bin on the back wall
      paint(new THREE.CylinderGeometry(sh.pipe.r, sh.pipe.r, sh.pipe.y1, 6).translate(sh.pipe.x, sh.pipe.y1 / 2, sh.pipe.z), K.black), // the downpipe
      paint(box(sh.sign.x - sh.sign.w / 2, sh.sign.x + sh.sign.w / 2, sh.sign.y, sh.sign.y + sh.sign.h, sh.sign.z, sh.sign.z + 0.02), K.sign), // the street-name plate
      paint(box(sh.cabinet.x0, sh.cabinet.x1, 0, sh.cabinet.h, sh.cabinet.z0, sh.cabinet.z1), K.cabinet));    // the sheet-metal cabinet
  }
  const coping = mergeGeometries(copings.map((g) => g.toNonIndexed()));
  const campus=S.east?.buildings.find(b=>b.source==='88457612'),main=S.blocks.find(b=>b.style==='school')??{base:0,x0:Math.min(...campus.polygon.map(p=>p[0])),x1:Math.max(...campus.polygon.map(p=>p[0])),z0:Math.min(...campus.polygon.map(p=>p[1])),z1:Math.max(...campus.polygon.map(p=>p[1]))};
  const chimneys=[],top=main.base+S.school.storey;
  const rise = S.school.roofPitch * Math.min(main.x1 - main.x0, main.z1 - main.z0) / 2 + 0.3;
  for (const x of (campus ? [] : S.school.chimneys).filter(x=>x>main.x0&&x<main.x1)) chimneys.push(new THREE.BoxGeometry(0.7, 1.6, 0.5).translate(x, top + rise + 0.2, (main.z0 + main.z1) / 2 + (x % 2 ? 0.8 : -0.8)));
  // greenhouse: a dark frame and glass panes under a pitched glass roof
  const frame = [], panes = [], cx = (G.x0 + G.x1) / 2, cz = (G.z0 + G.z1) / 2, d = G.z1 - G.z0;
  for (let x = G.x0; x <= G.x1 + 1e-6; x += (G.x1 - G.x0) / 8) for (const z of [G.z0, G.z1]) frame.push(new THREE.BoxGeometry(0.05, G.h, 0.05).translate(x, G.h / 2, z));
  for (const z of [G.z0, G.z1]) frame.push(new THREE.BoxGeometry(G.x1 - G.x0, 0.05, 0.05).translate(cx, G.h, z));
  frame.push(new THREE.BoxGeometry(G.x1 - G.x0, 0.06, 0.06).translate(cx, G.h + G.ridge, cz));
  const roofLen = Math.hypot(d / 2, G.ridge), tilt = Math.atan2(G.ridge, d / 2);
  for (const sgn of [-1, 1]) panes.push(new THREE.PlaneGeometry(G.x1 - G.x0, roofLen).rotateX(-Math.PI / 2 + sgn * tilt).translate(cx, G.h + G.ridge / 2, cz + sgn * d / 4));
  panes.push(new THREE.PlaneGeometry(G.x1 - G.x0, G.h).translate(cx, G.h / 2, G.z0), new THREE.PlaneGeometry(G.x1 - G.x0, G.h).translate(cx, G.h / 2, G.z1));
  for (const x of [G.x0, G.x1]) panes.push(new THREE.PlaneGeometry(d, G.h).rotateY(Math.PI / 2).translate(x, G.h / 2, cz));
  frame.push(...fittings);
  for (const g of frame) if (!g.attributes.color) paint(g, 0x2b2e31); // the greenhouse frame's own dark grey
  return { wall: [wall], coping: [coping, ...chimneys], frame, panes, timber };
}

/** One storey × one window bay of brick façade with a white-framed window (`plain`: the bricks only, for the
 * loggias' piers and parapets, #266). */
function facadeTexture(plain = false) {
  const px = 256, c = document.createElement('canvas');
  c.width = c.height = px;
  const g = c.getContext('2d');
  const m = px / S.bay; // px per metre
  g.fillStyle = '#cfc6b8';
  g.fillRect(0, 0, px, px);
  const rand = rng(11);
  const bw = 0.26 * m, bh = 0.075 * m;
  const base = new THREE.Color(COLORS.brick);
  for (let row = 0; row * bh < px; row++) {
    for (let x = (row % 2) * -bw / 2; x < px; x += bw) {
      g.fillStyle = base.clone().offsetHSL(0, (rand() - 0.5) * 0.1, (rand() - 0.5) * 0.08).getStyle();
      g.fillRect(x + 1, row * bh + 1, bw - 2, bh - 1.5);
    }
  }
  if (plain) return canvasTex(c);
  // window: 1.3 × 1.5 m, sill 0.8 m above the storey floor (v = 0 is the bottom of the canvas); like Peab's
  // renders (#146): set back in a deep brick reveal (its shadow on the top and the left), white sashes with a
  // mullion and a transom, a soldier course of upright bricks under it and over it
  const ww = 1.3 * m, wh = 1.5 * m, wx = (px - ww) / 2, wy = px - (0.8 * m + wh);
  const soldiers = (y, h) => {
    for (let x = wx - 0.06 * m; x < wx + ww + 0.06 * m; x += 0.075 * m) {
      g.fillStyle = base.clone().offsetHSL(0, 0, -0.06 + (rand() - 0.5) * 0.06).getStyle();
      g.fillRect(x + 1, y, 0.075 * m - 2, h);
    }
  };
  g.fillStyle = '#cfc6b8'; g.fillRect(wx - 0.07 * m, wy + wh, ww + 0.14 * m, 0.2 * m); // mortar behind the soldiers
  soldiers(wy + wh + 0.01 * m, 0.18 * m);                                              // the sill: upright bricks
  g.fillStyle = '#cfc6b8'; g.fillRect(wx - 0.07 * m, wy - 0.2 * m, ww + 0.14 * m, 0.2 * m);
  soldiers(wy - 0.19 * m, 0.18 * m);                                                   // the lintel
  const glass = g.createLinearGradient(0, wy, 0, wy + wh);
  glass.addColorStop(0, '#6b8293');
  glass.addColorStop(1, '#2c3a45');
  g.fillStyle = '#f4f4f1'; g.fillRect(wx, wy, ww, wh);                                 // the white frame
  g.fillStyle = glass;
  g.fillRect(wx + 0.05 * m, wy + 0.05 * m, ww - 0.1 * m, wh - 0.1 * m);
  g.fillStyle = '#f4f4f1';
  g.fillRect(wx + ww * 0.62 - 3, wy, 6, wh);                 // mullion (a wide and a narrow light)
  g.fillRect(wx, wy + wh * 0.22, ww * 0.62, 5);              // transom over the wide light
  g.fillStyle = 'rgba(0,0,0,0.28)';                          // the deep reveal's shadow
  g.fillRect(wx, wy, ww, 0.07 * m);
  g.fillRect(wx, wy, 0.06 * m, wh);
  const tex = new THREE.CanvasTexture(c);
  tex.wrapS = tex.wrapT = THREE.RepeatWrapping;
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.anisotropy = 4;
  return tex;
}

/** The Å-husen's listed façade openings (#345) as decals: one atlas — the window of the old grid tile (white frame,
 * mullion, transom, the reveal's shadow) over v WIN…1, a soldier course of upright bricks over v 0…SOLD. */
const WIN = 0.2, SOLD = 0.16;
function openingTexture() {
  const W = 256, H = 320, c = document.createElement('canvas');
  c.width = W; c.height = H;
  const g = c.getContext('2d'), wh = H * (1 - WIN), rand = rng(12), base = new THREE.Color(COLORS.brick);
  const glass = g.createLinearGradient(0, 0, 0, wh);
  glass.addColorStop(0, '#6b8293');
  glass.addColorStop(1, '#2c3a45');
  g.fillStyle = '#f4f4f1'; g.fillRect(0, 0, W, wh);                     // the white frame
  const f = W * 0.05 / 1.3;
  g.fillStyle = glass; g.fillRect(f, f, W - 2 * f, wh - 2 * f);
  g.fillStyle = '#f4f4f1';
  g.fillRect(W * 0.62 - 3, 0, 6, wh);                                   // mullion (a wide and a narrow light)
  g.fillRect(0, wh * 0.22, W * 0.62, 5);                                // transom over the wide light
  g.fillStyle = 'rgba(0,0,0,0.28)';                                     // the deep reveal's shadow
  g.fillRect(0, 0, W, W * 0.07 / 1.3); g.fillRect(0, 0, W * 0.06 / 1.3, wh);
  const sy = H * (1 - SOLD);
  g.fillStyle = '#cfc6b8'; g.fillRect(0, sy, W, H - sy);                // mortar behind the soldiers
  for (let x = 0; x < W; x += W / 20) {
    g.fillStyle = base.clone().offsetHSL(0, 0, -0.06 + (rand() - 0.5) * 0.06).getStyle();
    g.fillRect(x + 1, sy + 2, W / 20 - 2, H - sy - 4);
  }
  const tex = canvasTex(c);
  tex.wrapS = tex.wrapT = THREE.ClampToEdgeWrapping;
  tex.name = 'site-opening-soldiers'; // #2425: the Unreal export keeps this canvas by name
  return tex;
}

/** Light slatted balcony railing (#108): vertical slats under a handrail, transparent between (alphaTest). */
function railTexture() {
  const c = document.createElement('canvas'); c.width = 128; c.height = 64;
  const g = c.getContext('2d');
  g.fillStyle = '#b9bdbd';
  for (let x = 1; x < 128; x += 16) g.fillRect(x, 6, 7, 58);
  g.fillRect(0, 0, 128, 9); g.fillRect(0, 57, 128, 7);
  const t = new THREE.CanvasTexture(c); t.wrapS = THREE.RepeatWrapping; t.colorSpace = THREE.SRGBColorSpace;
  t.name = 'site-slatted-rail';
  return t;
}

/** Is a recess on storey `st` (-1 = on any)? */
const onStorey = (r, st) => st < 0 || (st >= (r.from ?? 0) && st <= (r.to ?? Infinity));

/** The cuts in an Å-hus façade (#258): [a0, a1] spans along face n|e|s|w (plan x on n/s, z on e/w) taken by a corner
 * loggia or by a recess on storey `st` (-1 = any storey). */
function cuts(b, face, st = -1) {
  const c = b.corners, i = face === 'n' || face === 's' ? 0 : 1;
  const [lo, hi] = i === 0 ? [b.x0, b.x1] : [b.z0, b.z1];
  const [first, last] = { n: [c.nw, c.ne], s: [c.sw, c.se], w: [c.nw, c.sw], e: [c.ne, c.se] }[face];
  return [[lo, lo + first[i]], [hi - last[i], hi], ...(b.recesses ?? []).filter((r) => r.face === face && onStorey(r, st)).map((r) => [r.a0, r.a1])];
}
/** Does [a0, a1] along a face overlap a loggia or recess there? */
const inCut = (b, face, a0, a1, st = -1) => cuts(b, face, st).some(([c0, c1]) => a1 > c0 && a0 < c1)
  || (st < 0 && (S.facades?.[b.name]?.[face] ?? []).some(([o0, o1]) => a1 > o0 - 0.1 && a0 < o1 + 0.1)); // a listed opening (#345)

/** An Å-hus's plan outline on storey `st`: the rectangle with its corner loggias and the recesses of that storey. */
function outline(b, st) {
  // #1153: a corner whose loggia is buried on this storey is solid (våning −1 of Hus A/B: the plans draw full corners
  // with rooms behind them; Hus A's NE and Hus B's NE corners stand above the lower ground east of them)
  const [nw, ne, se, sw] = cornerLoggias(b).map((l) => (buriedLoggia(b, l, st) ? [0, 0] : [l.lx, l.lz]));
  const rs = (f, desc) => (b.recesses ?? []).filter((r) => r.face === f && onStorey(r, st)).sort((p, q) => (desc ? q.a0 - p.a0 : p.a0 - q.a0));
  const pts = [];
  if (nw[0]) pts.push([b.x0, b.z0 + nw[1]], [b.x0 + nw[0], b.z0 + nw[1]], [b.x0 + nw[0], b.z0]); else pts.push([b.x0, b.z0]);
  for (const r of rs('n')) pts.push([r.a0, b.z0], [r.a0, b.z0 + r.depth], [r.a1, b.z0 + r.depth], [r.a1, b.z0]);
  if (ne[0]) pts.push([b.x1 - ne[0], b.z0], [b.x1 - ne[0], b.z0 + ne[1]], [b.x1, b.z0 + ne[1]]); else pts.push([b.x1, b.z0]);
  for (const r of rs('e')) pts.push([b.x1, r.a0], [b.x1 - r.depth, r.a0], [b.x1 - r.depth, r.a1], [b.x1, r.a1]);
  if (se[0]) pts.push([b.x1, b.z1 - se[1]], [b.x1 - se[0], b.z1 - se[1]], [b.x1 - se[0], b.z1]); else pts.push([b.x1, b.z1]);
  for (const r of rs('s', true)) pts.push([r.a1, b.z1], [r.a1, b.z1 - r.depth], [r.a0, b.z1 - r.depth], [r.a0, b.z1]);
  if (sw[0]) pts.push([b.x0 + sw[0], b.z1], [b.x0 + sw[0], b.z1 - sw[1]], [b.x0, b.z1 - sw[1]]); else pts.push([b.x0, b.z1]);
  for (const r of rs('w', true)) pts.push([b.x0, r.a1], [b.x0 + r.depth, r.a1], [b.x0 + r.depth, r.a0], [b.x0, r.a0]);
  return pts;
}

/** An Å-hus's outline where the visitor walks (#355): the rectangle (the corner loggias are closed by their parapets and
 * railings in the façade line) with every entrance recess cut in. */
function groundOutline(b) {
  const rs = (f, desc) => (b.recesses ?? []).filter((r) => r.face === f).sort((p, q) => (desc ? q.a0 - p.a0 : p.a0 - q.a0));
  const pts = [[b.x0, b.z0]];
  for (const r of rs('n')) pts.push([r.a0, b.z0], [r.a0, b.z0 + r.depth], [r.a1, b.z0 + r.depth], [r.a1, b.z0]);
  pts.push([b.x1, b.z0]);
  for (const r of rs('e')) pts.push([b.x1, r.a0], [b.x1 - r.depth, r.a0], [b.x1 - r.depth, r.a1], [b.x1, r.a1]);
  pts.push([b.x1, b.z1]);
  for (const r of rs('s', true)) pts.push([r.a1, b.z1], [r.a1, b.z1 - r.depth], [r.a0, b.z1 - r.depth], [r.a0, b.z1]);
  pts.push([b.x0, b.z1]);
  for (const r of rs('w', true)) pts.push([b.x0, r.a1], [b.x0 + r.depth, r.a1], [b.x0 + r.depth, r.a0], [b.x0, r.a0]);
  return pts;
}

/** An Å-hus face's outer line: [the plan coordinate across it, +1 / −1 = it looks towards +z|+x / −z|−x]. */
const faceLine = (b, f) => ({ n: [b.z0, -1], s: [b.z1, 1], w: [b.x0, -1], e: [b.x1, 1] })[f];

/** An Å-hus's façade openings from SITE.facades (#345), one per storey and opening above the ground there:
 * { face, kind, st, a0, a1, x0, z0, x1, z1 (a line on the façade), n (facing [x, z]), y0, y1 }. */
function facadeOpenings(b) {
  const F = S.facades?.[b.name], Z = S.openingSize, out = [];
  for (const [f, list] of Object.entries(F ?? {})) {
    const [c, s] = faceLine(b, f), alongX = f === 'n' || f === 's';
    for (const [a0, a1, from, to, kind = 'window'] of list) {
      for (let st = from; st <= Math.min(to, b.storeys - 1); st++) {
        const fl = b.base + st * S.storey, door = kind === 'door', y0 = fl + (door ? 0 : Z.sill), y1 = fl + (door ? Z.door : Z.head);
        const am = (a0 + a1) / 2, g = alongX ? groundY(am, c + s * 0.6) : groundY(c + s * 0.6, am);
        if (y1 < g + 0.3) continue; // below the ground outside
        out.push({ face: f, kind, st, a0, a1, y0, y1, n: alongX ? [0, s] : [s, 0], ...(alongX ? { x0: a0, z0: c, x1: a1, z1: c } : { x0: c, z0: a0, x1: c, z1: a1 }) });
      }
    }
  }
  return out;
}

/** Soldier courses above/below the listed openings (#345), 15 mm proud of the brick.
 * The old atlas window is replaced by detailedSiteWindows (#569); night quads remain 5 cm proud. */
function openingDecals(b) {
  const geos = [];
  const quad2 = (o, a0, a1, y0, y1, v0, v1) => {
    const [nx, nz] = o.n, len = a1 - a0, alongX = nz !== 0, am = (a0 + a1) / 2;
    const g = new THREE.PlaneGeometry(len, y1 - y0).rotateY(Math.atan2(nx, nz));
    g.translate(alongX ? am : o.x0 + nx * 0.015, (y0 + y1) / 2, alongX ? o.z0 + nz * 0.015 : am);
    const uv = g.attributes.uv;
    for (let i = 0; i < uv.count; i++) uv.setY(i, v0 + uv.getY(i) * (v1 - v0));
    geos.push(g);
  };
  for (const o of facadeOpenings(b)) {
    // #569: the pane/frame decal is replaced by physical glazing and layered trim.
    quad2(o, o.a0 - 0.06, o.a1 + 0.06, o.y1 + 0.01, o.y1 + 0.19, 0, SOLD);   // the lintel
    if (o.kind !== 'door') quad2(o, o.a0 - 0.06, o.a1 + 0.06, o.y0 - 0.19, o.y0 - 0.01, 0, SOLD); // the sill
  }
  return geos;
}

/** ABC's actual listed openings: shared white frames/sashes, dark seals, opaque reflective panes. */
function detailedSiteWindows(buildings) {
  const frames=[],seals=[],glass=[],list=[];
  for(const b of buildings) for(const o of facadeOpenings(b)) list.push({...o,house:b.name,panes:siteWindowTrim(o,frames,seals,glass,b.name)});
  for(const o of boxWindowOpenings()) siteWindowTrim(o,frames,seals,glass,'garage'); // #1151: the garage's park-facing windows (not in `list`: no house rows)
  return {frames,seals,glass,list};
}

/** #1151: SITE.terrain.boxWindows as façade openings on the box's retaining walls, sill / head over the ground outside. */
function boxWindowOpenings() {
  const W = T.boxWindows, out = [];
  for (const [z, spans] of W?.edges ?? []) for (const [a0, a1] of spans) {
    const g = groundY((a0 + a1) / 2, z + 0.6), c = z + 0.04; // the brick stands 4 cm outside the box edge (boxWalls)
    out.push({ kind: 'window', a0, a1, x0: a0, z0: c, x1: a1, z1: c, n: [0, 1], y0: g + W.sill, y1: g + W.head });
  }
  return out;
}

/** One listed opening's white frame/sash, dark seals and opaque panes (#569) into the shared batches; returns its panes. */
function siteWindowTrim(o,frames,seals,glass,building) {
  const P=O.site;
  {
    const len=o.a1-o.a0,cx=(o.x0+o.x1)/2,cz=(o.z0+o.z1)/2;
    const [nx,nz]=o.n,angle=Math.atan2(nx,nz),ux=(o.x1-o.x0)/len,uz=(o.z1-o.z0)/len;
    const rect=(target,a0,a1,y0,y1,out,depth=0) => {
      const g=depth?new THREE.BoxGeometry(a1-a0,y1-y0,depth):new THREE.PlaneGeometry(a1-a0,y1-y0);
      g.rotateY(angle).translate(cx+ux*(a0+a1)/2+nx*out,(y0+y1)/2,cz+uz*(a0+a1)/2+nz*out);
      if(target===glass) g.userData.building=building;
      target.push(g);
    };
    const ring=(target,x0,x1,y0,y1,bar,out,depth=0) => {
      rect(target,x0,x0+bar,y0,y1,out,depth);rect(target,x1-bar,x1,y0,y1,out,depth);
      rect(target,x0+bar,x1-bar,y0,y0+bar,out,depth);rect(target,x0+bar,x1-bar,y1-bar,y1,out,depth);
    };
    ring(frames,-len/2,len/2,o.y0,o.y1,P.frame,P.frameOut,P.frameDepth);
    const x0=-len/2+P.frame,x1=len/2-P.frame,y0=o.y0+P.frame,y1=o.y1-P.frame;
    ring(seals,x0,x1,y0,y1,P.gasket,P.paneOut+.002);
    ring(frames,x0+P.gasket,x1-P.gasket,y0+P.gasket,y1-P.gasket,P.sash,P.sashOut);
    const inset=P.gasket+P.sash,l=x0+inset,r=x1-inset,low=y0+inset,high=y1-inset;
    const post=l+(r-l)*P.division,transom=low+(high-low)*P.transom;
    rect(frames,post-P.sash/2,post+P.sash/2,low,high,P.sashOut);
    rect(frames,l,post,transom-P.sash/2,transom+P.sash/2,P.sashOut);
    const panes=[];
    for(const [a0,a1,bottom,top] of [[l,post-P.sash/2,low,transom-P.sash/2],[l,post-P.sash/2,transom+P.sash/2,high],[post+P.sash/2,r,low,high]]) {
      rect(glass,a0,a1,bottom,top,P.paneOut);
      panes.push({x:cx+ux*(a0+a1)/2+nx*P.paneOut,y:(bottom+top)/2,z:cz+uz*(a0+a1)/2+nz*P.paneOut,width:a1-a0,height:top-bottom});
    }
    return panes;
  }
}

/** Split a non-indexed geometry's triangles by `pick(nx, nz, x, z)` → [picked, rest] (either may be null). */
function splitTris(geo, pick) {
  const p = geo.attributes.position, n = geo.attributes.normal, uv = geo.attributes.uv, sets = [[], []];
  for (let t = 0; t < p.count; t += 3) {
    const cx = (p.getX(t) + p.getX(t + 1) + p.getX(t + 2)) / 3, cz = (p.getZ(t) + p.getZ(t + 1) + p.getZ(t + 2)) / 3;
    sets[pick(n.getX(t), n.getZ(t), cx, cz, (p.getY(t) + p.getY(t + 1) + p.getY(t + 2)) / 3, n.getY(t)) ? 0 : 1].push(t);
  }
  return sets.map((ts) => {
    if (!ts.length) return null;
    const g = new THREE.BufferGeometry();
    for (const [name, a] of [['position', p], ['normal', n], ['uv', uv]]) {
      const arr = new Float32Array(ts.length * 3 * a.itemSize);
      ts.forEach((t, i) => { for (let k = 0; k < 3 * a.itemSize; k++) arr[i * 3 * a.itemSize + k] = a.array[t * a.itemSize + k]; });
      g.setAttribute(name, new THREE.BufferAttribute(arr, a.itemSize));
    }
    return g;
  });
}

/** Is the triangle (normal nx, nz, centre x, z) on an outer face of `b` that has no opening list (#345: the grid)? */
function onGridFace(b, nx, nz, x, z) {
  const F = S.facades?.[b.name] ?? {}, e = 0.02;
  if (nz < -0.9 && Math.abs(z - b.z0) < e) return !F.n;
  if (nz > 0.9 && Math.abs(z - b.z1) < e) return !F.s;
  if (nx < -0.9 && Math.abs(x - b.x0) < e) return !F.w;
  if (nx > 0.9 && Math.abs(x - b.x1) < e) return !F.e;
  return false; // the loggias' and recesses' walls (covered by the white render), the caps
}

/** An Å-hus's brick body (#145, #258): its outline extruded band by band (a band = a run of storeys with the same
 * recesses), with the façade UVs of block(). #345: split into { grid } (outer faces without an opening list: the old
 * window grid texture) and { plain } (plain brick; the listed openings are decals). */
function aHouseParts(b) {
  const grid = [], plain = [];
  for (const g of aHouse(b)) {
    const [a, r] = splitTris(g.index ? g.toNonIndexed() : g, (nx, nz, x, z) => onGridFace(b, nx, nz, x, z));
    if (a) grid.push(a);
    if (r) plain.push(r);
  }
  return { grid, plain };
}

/** #523: subtract the actual garage-facing door rectangles from A/B's north brick skin.
 * Garage owns their leaves, lintels and collision. Clip attributes together; upper-storey faces stay intact. */
function basementDoorCuts(geo, b) {
  const doors = GARAGE.rects.filter(r => r.door && r.x0 > b.x0 && r.x1 < b.x1 && r.z0 <= b.z0 && r.z1 >= b.z0);
  return cutRects(geo, b.z0, doors.map(r => ({ a0: r.x0, a1: r.x1, y0: GARAGE.floor, y1: GARAGE.floor + GARAGE.doorHead })));
}

/** #637, #638, #639: subtract a walk-in entrance (the recess's back wall over its door / sidelight, the core's `entrance.cut`) from the brick body. */
function entranceCuts(geo, b) {
  const cuts = (b.recesses ?? []).flatMap(r => {
    const W = walkIn(b, r), y0 = b.base + (r.from ?? 0) * S.storey;
    return W ? [{ face: r.face, plane: r.face === 'n' ? b.z0 + r.depth : r.face === 'w' ? b.x0 + r.depth : b.x1 - r.depth, a0: W.cut[0], a1: W.cut[1], y0, y1: y0 + W.height }] : [];
  });
  for (const c of new Set(cuts.map(c => `${c.face}${c.plane}`))) { const same = cuts.filter(q => `${q.face}${q.plane}` === c); geo = cutRects(geo, same[0].plane, same, same[0].face); }
  return geo;
}

/** Clip rectangles { a0, a1, y0, y1 } (a = x for the faces looking north, z for those looking east) out of the faces that lie in the
 *  plane z = `plane` (face 'n': looking −z) or x = `plane` (face 'e' / 'w': looking +x / −x). Attributes are clipped together. */
function cutRects(geo, plane, doors, face = 'n') {
  if (!doors.length) return geo;
  geo = geo.index ? geo.toNonIndexed() : geo;
  const attrs = ['position', 'normal', 'uv'].map(k => geo.attributes[k]), polygons = [];
  const clip = (poly, axis, edge, positive) => {
    const out = [], inside = v => positive ? v[axis] >= edge : v[axis] <= edge;
    for (let i = 0; i < poly.length; i++) {
      const a = poly[i], c = poly[(i + 1) % poly.length], ai = inside(a), ci = inside(c);
      if (ai) out.push(a);
      if (ai !== ci) { const t = (edge - a[axis]) / (c[axis] - a[axis]); out.push(a.map((v, k) => v + (c[k] - v) * t)); }
    }
    return out;
  };
  for (let i = 0; i < attrs[0].count; i += 3) {
    let pieces = [Array.from({length:3}, (_, j) => attrs.flatMap(a => Array.from(a.array.slice((i+j)*a.itemSize,(i+j+1)*a.itemSize))))];
    if (face === 'n' ? attrs[1].getZ(i) < -.9 && Math.abs(attrs[0].getZ(i) - plane) < .001 : attrs[1].getX(i) * (face === 'w' ? -1 : 1) > .9 && Math.abs(attrs[0].getX(i) - plane) < .001) for (const r of doors) {
      const kept = [];
      for (const original of pieces) {
        let inside = original;
        for (const [axis, edge, positive] of [[face === 'n' ? 0 : 2,r.a0,true],[face === 'n' ? 0 : 2,r.a1,false],[1,r.y0,true],[1,r.y1,false]]) {
          const outside = clip(inside, axis, edge, !positive);
          if (outside.length >= 3) kept.push(outside);
          inside = clip(inside, axis, edge, positive);
          if (inside.length < 3) break;
        }
      }
      pieces = kept;
    }
    polygons.push(...pieces);
  }
  const data = [[],[],[]];
  for (const p of polygons) for (let j=1;j<p.length-1;j++) for (const v of [p[0],p[j],p[j+1]]) {
    data[0].push(...v.slice(0,3));data[1].push(...v.slice(3,6));data[2].push(...v.slice(6,8));
  }
  const result = new THREE.BufferGeometry();
  ['position','normal','uv'].forEach((k,i)=>result.setAttribute(k,new THREE.Float32BufferAttribute(data[i],attrs[i].itemSize)));
  geo.dispose();return result;
}

/** The bands of an Å-hus's outline, extruded (see aHouseParts). */
function aHouse(b) {
  const geos = [], key = (st) => [...(b.recesses ?? []).map((r) => +onStorey(r, st)), ...cornerLoggias(b).map((l) => +buriedLoggia(b, l, st))].join();
  for (let st = 0; st < b.storeys;) {
    let end = st + 1;
    while (end < b.storeys && key(end) === key(st)) end++;
    const shape = new THREE.Shape(outline(b, st).map(([x, z]) => new THREE.Vector2(x, -z)));
    const geo = new THREE.ExtrudeGeometry(shape, { depth: (end - st) * S.storey, bevelEnabled: false });
    geo.rotateX(-Math.PI / 2).translate(0, b.base + st * S.storey, 0); // shape (x, -z) → plan (x, z), extruded up
    const p = geo.attributes.position, n = geo.attributes.normal, uv = geo.attributes.uv;
    for (let i = 0; i < p.count; i++) {
      const along = Math.abs(n.getX(i)) > 0.5 ? p.getZ(i) : p.getX(i);
      uv.setXY(i, along / S.bay, (p.getY(i) - b.base) / S.storey);
    }
    geo.clearGroups();
    // #637: a house with a walk-in entrance is hollow inside (the stair core): the bands' caps between its storeys (the
    // recess's own floor and ceiling are `loggias` slabs) would be floors across the stair well, so they go
    // (also the lowest cap, the underside at the base: Hus C stands at y 0 and its stair well is open down to the basement, #639)
    const walk = (b.recesses ?? []).some((r) => r.walkIn), top = b.base + b.storeys * S.storey;
    const inner = (y, ny) => walk && y < top - 0.01 && (ny < -0.9 || y > b.base + 0.01);
    const body = walk ? splitTris(geo.index ? geo.toNonIndexed() : geo, (nx, nz, x, z, y, ny) => Math.abs(ny) > 0.9 && inner(y, ny))[1] ?? geo : geo;
    geos.push(entranceCuts(basementDoorCuts(body, b), b));
    st = end;
  }
  return geos;
}

/** A vertical quad from (xa, za) to (xb, zb), y0…y1, facing (nx, nz), 1 cm proud of the wall behind it. */
function quad(xa, za, xb, zb, nx, nz, y0, y1) {
  return new THREE.PlaneGeometry(Math.abs(xb - xa) + Math.abs(zb - za), y1 - y0).rotateY(Math.atan2(nx, nz))
    .translate((xa + xb) / 2 + nx * 0.01, (y0 + y1) / 2, (za + zb) / 2 + nz * 0.01);
}

/** A slatted railing panel from (xa, za) to (xb, zb) standing on y (a slat every 12 cm). */
function railPanel(xa, za, xb, zb, y) {
  const len = Math.hypot(xb - xa, zb - za), rail = S.loggia.rail;
  const g = new THREE.PlaneGeometry(len, rail).rotateY(-Math.atan2(zb - za, xb - xa)).translate((xa + xb) / 2, y + rail / 2, (za + zb) / 2);
  const uv = g.attributes.uv;
  for (let j = 0; j < uv.count; j++) uv.setX(j, uv.getX(j) * len);
  return g;
}

/** The four corner loggias of an Å-hus: (cx, cz) = the outer corner, (sx, sz) point into the block, the loggia is
 * lx along x and lz along z; (ix, iz) = the inner corner. */
function cornerLoggias(b) {
  const C = b.corners;
  return [[b.x0, b.z0, 1, 1, C.nw], [b.x1, b.z0, -1, 1, C.ne], [b.x1, b.z1, -1, -1, C.se], [b.x0, b.z1, 1, -1, C.sw]]
    .map(([cx, cz, sx, sz, [lx, lz]]) => ({ cx, cz, sx, sz, lx, lz, ix: cx + sx * lx, iz: cz + sz * lz }));
}

/** The ground just outside a loggia's longer front (the courtyard in front of Hus A's north loggias, #266). */
const frontGround = (l) => (l.lx >= l.lz ? groundY((l.cx + l.ix) / 2, l.cz - l.sz * 0.6) : groundY(l.cx - l.sx * 0.6, (l.cz + l.iz) / 2));

/** What a loggia storey with its floor at y (st = storeys: the roof) has at its edge (#266), g = the ground there:
 * 'buried', 'ground' (at the ground: the flat's uteplats with a brick parapet), 'rail' (up in the air), 'roof'. */
function loggiaKind(b, st, y, g) {
  if (st >= b.storeys) return 'roof';
  if (y < g - 1.2) return 'buried';
  return y < g + 1.2 ? 'ground' : 'rail';
}
/** Is loggia l (cornerLoggias) buried on storey st, i.e. a solid corner there (#1153)? */
const buriedLoggia = (b, l, st) => st < b.storeys && loggiaKind(b, st, b.base + st * S.storey, frontGround(l)) === 'buried';
for (const b of S.blocks.filter((block) => block.corners)) for (const l of cornerLoggias(b)) {
  let st = 0;
  while (st < b.storeys && buriedLoggia(b, l, st)) st++;
  const y = b.base + st * S.storey;
  if (st && st < b.storeys && loggiaKind(b, st, y, frontGround(l)) === 'ground')
    raisedLoggiaFloors.push({ x0: Math.min(l.cx, l.ix), x1: Math.max(l.cx, l.ix), z0: Math.min(l.cz, l.iz), z1: Math.max(l.cz, l.iz), y });
}

/** The door and window on a loggia's longer inner wall on each storey above the ground (#266): { kind, x0, z0, x1,
 * z1 (a line along the wall), n (facing [x, z]), y0, y1 }. */
function loggiaOpenings(b) {
  const D = S.loggia.door, W = S.loggia.window, out = [];
  for (const l of cornerLoggias(b)) {
    const g = frontGround(l), alongX = l.lx >= l.lz;
    // along the long wall: a = 0 at the façade line … len at the inner corner; at(a) → [x, z]
    const len = alongX ? l.lx : l.lz, s = alongX ? l.sx : l.sz;
    const at = (a) => (alongX ? [l.cx + s * a, l.iz] : [l.ix, l.cz + s * a]), n = alongX ? [0, -l.sz] : [-l.sx, 0];
    const d1 = len - D.gap, d0 = d1 - D.w, w0 = W.from, w1 = Math.min(W.from + W.max, d0 - W.gap);
    for (let st = 0; st < b.storeys; st++) {
      const y = b.base + st * S.storey;
      if (loggiaKind(b, st, y, g) === 'buried') continue;
      const line = (kind, a0, a1, y0, y1, more) => { const [xa, za] = at(a0), [xb, zb] = at(a1); out.push({ kind, x0: xa, z0: za, x1: xb, z1: zb, n, y0: y + y0, y1: y + y1, ...more }); };
      line('door', d0, d1, 0, D.h, { a0: d0, len, depth: alongX ? l.lz : l.lx, floor: st === 0 ? 0.06 : 0 }); // (+ for its lamp, #1078)
      if (w1 - w0 > 0.5) line('window', w0, w1, W.sill, W.head);
    }
  }
  return out;
}

/** The ways in at the ground (#453): each ground-level loggia's parapet opening (next to the flat's wall, #266) and each
 * entrance recess's mouth at the ground, as lines { kind: 'loggia' | 'entrance', name, x0, z0, x1, z1, n (outwards) } —
 * nothing outside (the courtyard's benches) may stand in front of them (tools/resttest.html). */
export function groundWaysIn(blocks = S.blocks.filter((b) => !b.style && b.corners)) {
  const out = [], P = S.loggia.parapet;
  for (const b of blocks) {
    for (const l of cornerLoggias(b)) {
      const g = frontGround(l);
      if (!Array.from({ length: b.storeys }, (_, st) => loggiaKind(b, st, b.base + st * S.storey, g)).includes('ground')) continue;
      out.push(l.lx >= l.lz ? { kind: 'loggia', name: b.name, x0: l.ix - l.sx * P.open, z0: l.cz, x1: l.ix, z1: l.cz, n: [0, -l.sz] }
        : { kind: 'loggia', name: b.name, x0: l.cx, z0: l.iz - l.sz * P.open, x1: l.cx, z1: l.iz, n: [-l.sx, 0] });
    }
    for (const r of b.recesses ?? []) {
      if (r.door == null) continue;
      const nz = r.face === 'n' || r.face === 's', o = r.face === 's' || r.face === 'e' ? 1 : -1, line = { n: b.z0, s: b.z1, w: b.x0, e: b.x1 }[r.face];
      const y = b.base + r.door * S.storey, mid = (r.a0 + r.a1) / 2, g = nz ? groundY(mid, line + o * 0.6) : groundY(line + o * 0.6, mid);
      if (Math.abs(y - g) > 1.2) continue; // (a door up on a storey over the ground)
      out.push(nz ? { kind: 'entrance', name: b.name, x0: r.a0, z0: line, x1: r.a1, z1: line, n: [0, o] }
        : { kind: 'entrance', name: b.name, x0: line, z0: r.a0, x1: line, z1: r.a1, n: [o, 0] });
    }
  }
  return out;
}

/** #1471: an Å-hus's façades and loggias for walking aloft (roofs.js; at the ground the level's segments rule, #355, #1430).
 * Every upper loggia floor — the corner loggias' storeys with a railing, Hus C's east recess above its entrance — is a
 * surface at its storey's floor; the façade line is solid from below the ground to the eave except across a loggia's
 * front, where only what the meshes (`loggias`) stand there blocks, each over its own heights: the slab under each upper
 * floor with the railing on it, a ground loggia's brick parapet (its opening left free), the top slab up to the eave, the
 * brick piers. The loggias' inner walls (the flats' closed glazing) and a recess's back and sides are solid. Data only. */
function loggiaWalk(b, eave, walk) {
  const L = S.loggia, p = L.pier, P = L.parapet, yOf = (st) => b.base + st * S.storey, name = `Loggian, ${b.name}`;
  const line = (ax, az, bx, bz, y0, y1) => { if (y1 > y0 && Math.hypot(bx - ax, bz - az) > 1e-3) wallLine(walk.walls, ax, az, bx, bz, y0, y1); };
  const box = (xa, xb, za, zb, y0, y1) => wallRect(walk.walls, Math.min(xa, xb), Math.max(xa, xb), Math.min(za, zb), Math.max(za, zb), y0, y1);
  // (`visit: false`: a loggia is no roof for the first-visit stats, main.js, the HUD names it; `slab`: not climbed through, player.js)
  const floor = (xa, xb, za, zb, y) => walk.surfaces.push({ id: `loggia-${b.name}`, name, visit: false, slab: true, x0: Math.min(xa, xb), x1: Math.max(xa, xb), z0: Math.min(za, zb), z1: Math.max(za, zb), y });
  const open = { n: [], e: [], s: [], w: [] }; // per face: [a0, a1, y] = the façade line open above y (a loggia's front)
  for (const l of cornerLoggias(b)) {
    const { cx, cz, sx, sz, lx, lz, ix, iz } = l, g = frontGround(l);
    let st0 = 0; while (buriedLoggia(b, l, st0)) st0++; // (#1153: the solid corner below is the façade's)
    const y0 = yOf(st0);
    open[cz === b.z0 ? 'n' : 's'].push([Math.min(cx, ix), Math.max(cx, ix), y0]);
    open[cx === b.x0 ? 'w' : 'e'].push([Math.min(cz, iz), Math.max(cz, iz), y0]);
    const fronts = (ax, az, ya, yb) => { line(cx, cz, cx + sx * ax, cz, ya, yb); line(cx, cz, cx, cz + sz * az, ya, yb); }; // the front along x, along z
    for (let st = st0; st < b.storeys; st++) {
      const y = yOf(st), kind = loggiaKind(b, st, y, g), under = st > st0 ? y - L.slab : y;
      if (kind === 'ground') fronts(lx - (lx >= lz ? P.open : 0), lz - (lx >= lz ? 0 : P.open), under, Math.max(y, g) + P.h + P.coping); // the parapet, its opening free
      else { fronts(lx, lz, under, y + L.rail); floor(cx, ix, cz, iz, y); } // the slab, the railing on it; the floor
    }
    fronts(lx, lz, yOf(b.storeys) - L.slab, eave); // the top slab up to the eave
    box(cx, cx + sx * p, cz, cz + sz * p, y0, eave); // the piers
    if (lx > L.mid) box(cx + sx * (L.midAt - p / 2), cx + sx * (L.midAt + p / 2), cz, cz + sz * p, y0, eave);
    if (lz > L.mid) box(cx, cx + sx * p, cz + sz * (L.midAt - p / 2), cz + sz * (L.midAt + p / 2), y0, eave);
    line(cx, iz, ix, iz, y0, eave); line(ix, cz, ix, iz, y0, eave); // the inner walls
  }
  for (const r of b.recesses ?? []) { // a recess with railed floors above (Hus C's east entrance): the same rules as its meshes
    const nz = r.face === 'n' || r.face === 's', out = r.face === 's' || r.face === 'e' ? 1 : -1, ln = { n: b.z0, s: b.z1, w: b.x0, e: b.x1 }[r.face], back = ln - out * r.depth;
    const at = (a, c) => (nz ? [a, c] : [c, a]), s0 = r.from ?? 0, s1 = Math.min(r.to ?? Infinity, b.storeys - 1), [mx, mz] = at((r.a0 + r.a1) / 2, (ln + back) / 2);
    const ups = [];
    for (let st = s0; st <= s1; st++) if (st !== r.door && yOf(st) >= groundY(mx, mz) + 1.2) ups.push(st);
    if (!ups.length) continue;
    const yc = yOf(ups[0]), yt = yOf(s1 + 1);
    open[r.face].push([r.a0, r.a1, yc]);
    for (let st = ups[0]; st <= s1; st++) { // (a storey between without a railing: closed across the mouth)
      const y = yOf(st), up = ups.includes(st);
      line(...at(r.a0, ln), ...at(r.a1, ln), y - L.slab, up ? y + L.rail : yOf(st + 1));
      if (up) { const [xa, za] = at(r.a0, ln), [xb, zb] = at(r.a1, back); floor(xa, xb, za, zb, y); }
    }
    line(...at(r.a0, ln), ...at(r.a1, ln), yt - L.slab, eave); // over it up to the eave
    line(...at(r.a0, back), ...at(r.a1, back), yc, yt); line(...at(r.a0, back), ...at(r.a0, ln), yc, yt); line(...at(r.a1, back), ...at(r.a1, ln), yc, yt);
  }
  // the façade line: below a loggia's lowest floor and everywhere else solid
  for (const [f, [lo, hi], fixed] of [['n', [b.x0, b.x1], b.z0], ['s', [b.x0, b.x1], b.z1], ['w', [b.z0, b.z1], b.x0], ['e', [b.z0, b.z1], b.x1]]) {
    const seg = (a0, a1, y1) => (f === 'n' || f === 's' ? line(a0, fixed, a1, fixed, -10, y1) : line(fixed, a0, fixed, a1, -10, y1));
    let a = lo;
    for (const [a0, a1, y] of open[f].sort((u, v) => u[0] - v[0])) { if (a0 > a) seg(a, a0, eave); seg(a0, a1, y); a = Math.max(a, a1); }
    if (a < hi) seg(a, hi, eave);
  }
}

/** A box from the line (xa, za)–(xb, zb), `t` thick towards (nx, nz), y0…y1 — UVs in façade bays / storeys from
 * `base` (for the plain brick tile, #266). */
function brickBox(xa, za, xb, zb, nx, nz, t, y0, y1, base) {
  const x0 = Math.min(xa, xb, xa + nx * t), x1 = Math.max(xa, xb, xa + nx * t), z0 = Math.min(za, zb, za + nz * t), z1 = Math.max(za, zb, za + nz * t);
  const g = new THREE.BoxGeometry(x1 - x0, y1 - y0, z1 - z0).translate((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2);
  const p = g.attributes.position, n = g.attributes.normal, uv = g.attributes.uv;
  for (let i = 0; i < p.count; i++) uv.setXY(i, (Math.abs(n.getX(i)) > 0.5 ? p.getZ(i) : p.getX(i)) / S.bay, (p.getY(i) - base) / S.storey);
  return g.toNonIndexed();
}

/** A glazed opening on a wall line (#266): a frame box and a glass pane in front of it (a mullion on a wide window,
 * a push bar on a door). */
function glazing(o, frames, glass, building) {
  const len = Math.hypot(o.x1 - o.x0, o.z1 - o.z0), ang = Math.atan2(o.n[0], o.n[1]), [nx, nz] = o.n;
  const cx = (o.x0 + o.x1) / 2, cz = (o.z0 + o.z1) / 2, h = o.y1 - o.y0, f = 0.06, ux = (o.x1 - o.x0) / len, uz = (o.z1 - o.z0) / len;
  const box = (w, hh, d, along, y, off) => new THREE.BoxGeometry(w, hh, d).rotateY(ang).translate(cx + ux * along + nx * off, y, cz + uz * along + nz * off);
  frames.push(box(len + 2 * f, h + f, 0.05, 0, o.y0 + (h + f) / 2, 0.025));
  const pane = box(len - 2 * f, h - 2 * f, 0.02, 0, o.y0 + h / 2, 0.055);
  pane.userData.building = building;
  glass.push(pane);
  if (o.kind === 'window' && len > 1.5) frames.push(box(0.05, h - 2 * f, 0.03, len * 0.12, o.y0 + h / 2, 0.07)); // a mullion
  if (o.kind === 'door') frames.push(box(len - 2 * f, 0.05, 0.04, 0, o.y0 + 1.0, 0.08)); // a push bar
}

/** The house letters (#266): A | B | C side by side on one canvas, white plates with a dark letter. */
function letterTexture(letters) {
  const c = document.createElement('canvas'); c.width = 64 * letters.length; c.height = 64;
  const g = c.getContext('2d');
  letters.forEach((ch, i) => {
    g.fillStyle = '#f4f4f1'; g.fillRect(i * 64 + 2, 2, 60, 60);
    g.fillStyle = '#23292e'; g.font = 'bold 46px sans-serif'; g.textAlign = 'center'; g.textBaseline = 'middle';
    g.fillText(ch, i * 64 + 32, 35);
  });
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 4;
  t.name = 'site-house-letters';
  return t;
}

/** The entrance openings of the Å-husen's recesses (#266): the door and the sidelight on the back wall. */
function entranceOpenings(b, r) {
  if (r.walkIn) return []; // (Hus A's: a real door, its sidelight and the lobby behind are corehouse.js's, #637)
  const E = S.loggia.entrance, nz = r.face === 'n' || r.face === 's', out = r.face === 's' || r.face === 'e' ? 1 : -1;
  const back = { n: b.z0, s: b.z1, w: b.x0, e: b.x1 }[r.face] - out * r.depth, y = b.base + r.door * S.storey;
  const wide = r.a1 - r.a0 > E.w + E.side + 0.25, d0 = (r.a0 + r.a1) / 2 - (wide ? (E.w + E.side) / 2 : E.w / 2);
  const at = (a) => (nz ? [a, back] : [back, a]), n = nz ? [0, out] : [out, 0];
  const opening = (kind, a0, a1) => { const [xa, za] = at(a0), [xb, zb] = at(a1); return { kind, x0: xa, z0: za, x1: xb, z1: zb, n, y0: y, y1: y + E.h }; };
  return [opening('door', d0, d0 + E.w), ...(wide ? [opening('side', d0 + E.w + 0.06, d0 + E.w + E.side)] : [])];
}

/** The Å-husen's loggias and entrances (#145, #258, #266): slabs, white-rendered inner walls with a glazed door and a
 * window, plain brick piers, a brick parapet with an opening at the ground and railings above, a few plants, the
 * entrance doors with a sidelight, a canopy and the house letter. */
function loggias(blocks) {
  const L = S.loggia, p = L.pier, P = L.parapet, E = L.entrance;
  const slabs = [], walls = [], bricks = [], rails = [], plants = [], frames = [], glass = [], metal = [], signs = [], canopies = [];
  const lamp = { glow: [], wash: [], pool: [], fixtures: [] }; // #1078: the loggia doors' wall lights
  const letters = blocks.map((b) => b.name.slice(-1));
  const rand = rng(43);
  // #2095: faint dirt on the white render: a splash band over each floor, streaks under the windows (rendersurface.js, *guess*);
  // the strips stand in front of the render quads (1 cm proud) and join the same mesh
  const grime = (xa, za, xb, zb, nx, nz, y0, y1, kind) => { const d = dirtPatch(xa + nx * 0.01, za + nz * 0.01, xb + nx * 0.01, zb + nz * 0.01, nx, nz, y0, y1, kind); if (d) walls.push(d); };
  const splash = (xa, za, xb, zb, nx, nz, y) => grime(xa, za, xb, zb, nx, nz, y, y + RENDER_SURFACE.plinth.height, 'plinth');
  const pier = (b, x0, x1, z0, z1, y0 = b.base) => bricks.push(brickBox(x0, z0, x1, z0, 0, Math.sign(z1 - z0), Math.abs(z1 - z0), y0, b.base + b.storeys * S.storey, b.base));
  const plant = (x, y, z) => {
    if (rand() < L.plants) plants.push(new THREE.CylinderGeometry(0.17, 0.13, 0.38, 8).translate(x, y + 0.19, z), new THREE.IcosahedronGeometry(0.34, 0).translate(x, y + 0.62, z));
  };
  // a brick parapet along the façade line (xa, za)–(xb, zb) on y, P.t thick into the loggia (towards (nx, nz)), a coping on it
  const parapet = (b, xa, za, xb, zb, nx, nz, y) => {
    if (Math.hypot(xb - xa, zb - za) < 0.05) return;
    bricks.push(brickBox(xa, za, xb, zb, nx, nz, P.t, y, y + P.h, b.base));
    const x0 = Math.min(xa, xb, xa + nx * P.t), x1 = Math.max(xa, xb, xa + nx * P.t), z0 = Math.min(za, zb, za + nz * P.t), z1 = Math.max(za, zb, za + nz * P.t);
    metal.push(new THREE.BoxGeometry(x1 - x0 + 0.04, P.coping, z1 - z0 + 0.04).translate((x0 + x1) / 2, y + P.h + P.coping / 2, (z0 + z1) / 2));
  };
  for (const b of blocks) {
    const top = b.base + b.storeys * S.storey;
    for (const l of cornerLoggias(b)) {
      const { cx, cz, sx, sz, lx, lz, ix, iz } = l, mx = (cx + ix) / 2, mz = (cz + iz) / 2, g = frontGround(l);
      let st0 = 0; while (buriedLoggia(b, l, st0)) st0++; // #1153: the solid corner below (outline) needs no piers or inner walls
      const y0 = b.base + st0 * S.storey;
      pier(b, cx, cx + sx * p, cz, cz + sz * p, y0);
      if (lx > L.mid) pier(b, cx + sx * (L.midAt - p / 2), cx + sx * (L.midAt + p / 2), cz, cz + sz * p, y0); // part-way along a long front
      if (lz > L.mid) pier(b, cx, cx + sx * p, cz + sz * (L.midAt - p / 2), cz + sz * (L.midAt + p / 2), y0);
      walls.push(quad(cx, iz, ix, iz, 0, -sz, y0, top), quad(ix, cz, ix, iz, -sx, 0, y0, top)); // the rendered inner walls
      for (let st = st0; st < b.storeys; st++) { const y = b.base + st * S.storey; splash(cx, iz, ix, iz, 0, -sz, y); splash(ix, cz, ix, iz, -sx, 0, y); } // #2095
      for (let st = 0; st <= b.storeys; st++) {
        const y = b.base + st * S.storey, kind = loggiaKind(b, st, y, g);
        // #1203: no slab side at the solid corner's top (st0): it would fight the brick. Its exposed top still needs a floor (#1428).
        if (st > st0) slabs.push(new THREE.BoxGeometry(lx, L.slab, lz).translate(mx, y - L.slab / 2, mz)); // floor above / ceiling below
        else if (st === st0 && st0 > 0 && kind === 'ground') slabs.push(new THREE.PlaneGeometry(lx, lz).rotateX(-Math.PI / 2).translate(mx, y, mz));
        else if (kind === 'ground' && st0 === 0) slabs.push(new THREE.BoxGeometry(lx, 0.06, lz).translate(mx, y + 0.03, mz)); // over the plinth (#1212: not on a solid corner's top, st0 > 0: its sides stand flush with the brick, a thin light line)
        if (kind === 'ground') { // brick, with the opening next to the flat's wall on the longer front (#266)
          const ox = lx >= lz ? P.open : 0, oz = lx >= lz ? 0 : P.open, py = Math.max(y, g);
          parapet(b, cx + sx * p, cz, ix - sx * ox, cz, 0, sz, py);
          parapet(b, cx, cz + sz * p, cx, iz - sz * oz, sx, 0, py);
        } else if (kind === 'rail') rails.push(railPanel(cx + sx * p, cz + sz * 0.06, ix, cz + sz * 0.06, y), railPanel(cx + sx * 0.06, cz + sz * p, cx + sx * 0.06, iz, y));
        if (kind === 'ground' || kind === 'rail') plant(cx + sx * (p + 0.45), y, iz - sz * 0.45);
      }
    }
    for (const o of loggiaOpenings(b)) {
      glazing(o, frames, glass, b.name); if (o.kind === 'door') loggiaLamp(b.name, o, frames, walls, lamp);
      if (o.kind === 'window') { const l = Math.hypot(o.x1 - o.x0, o.z1 - o.z0), ex = (o.x1 - o.x0) / l * 0.06, ez = (o.z1 - o.z0) / l * 0.06; // (the frame's 6 cm)
        grime(o.x0 - ex, o.z0 - ez, o.x1 + ex, o.z1 + ez, ...o.n, o.y0 - RENDER_SURFACE.sill.length, o.y0, 'sill'); } // #2095
    }
    for (const r of b.recesses ?? []) {
      // `out` = +1 when the face looks towards +x / +z; `at(along, across)` → plan [x, z]
      const nz = r.face === 'n' || r.face === 's', out = r.face === 's' || r.face === 'e' ? 1 : -1;
      const line = { n: b.z0, s: b.z1, w: b.x0, e: b.x1 }[r.face], back = line - out * r.depth;
      const at = (a, c) => (nz ? [a, c] : [c, a]), nrm = (k) => (nz ? [0, k] : [k, 0]), side = (k) => (nz ? [k, 0] : [0, k]);
      const s0 = r.from ?? 0, s1 = Math.min(r.to ?? Infinity, b.storeys - 1), y0 = b.base + s0 * S.storey, y1 = b.base + (s1 + 1) * S.storey;
      // the back wall and the sides; a walk-in recess (#637, #638, #639) has only the wall over its opening (the door + sidelight, the
      // core's `entrance.cut`: corehouse.js draws those) from the door height up
      const W = walkIn(b, r), back0 = (a0, a1, ya) => { if (a1 - a0 > 1e-3) walls.push(quad(...at(a0, back), ...at(a1, back), ...nrm(out), ya, y1)); };
      if (W) { back0(r.a0, W.cut[0], y0); back0(W.cut[0], W.cut[1], y0 + W.height); back0(W.cut[1], r.a1, y0); } else back0(r.a0, r.a1, y0);
      walls.push(quad(...at(r.a0, back), ...at(r.a0, line), ...side(1), y0, y1), quad(...at(r.a1, back), ...at(r.a1, line), ...side(-1), y0, y1));
      for (let st = s0; st <= s1; st++) { // #2095: the splash band over each floor (not across a walk-in recess's opening)
        const y = b.base + st * S.storey, runs = W && st === s0 ? [[r.a0, W.cut[0]], [W.cut[1], r.a1]] : [[r.a0, r.a1]];
        for (const [a0, a1] of runs) if (a1 - a0 > 0.05) splash(...at(a0, back), ...at(a1, back), ...nrm(out), y);
        splash(...at(r.a0, back), ...at(r.a0, line), ...side(1), y); splash(...at(r.a1, back), ...at(r.a1, line), ...side(-1), y);
      }
      const [mx, mz] = at((r.a0 + r.a1) / 2, (line + back) / 2), [w, d] = nz ? [r.a1 - r.a0, r.depth] : [r.depth, r.a1 - r.a0];
      for (let st = s0; st <= s1 + 1; st++) {
        const y = b.base + st * S.storey;
        if (st > s0) slabs.push(new THREE.BoxGeometry(w, L.slab, d).translate(mx, y - L.slab / 2, mz)); // a ceiling, a loggia floor
        else if (r.basement) { // #729: one threshold floor, butt-joined to the inner passage (no duplicate Garage doorway floor).
          const fb=r.basement.floorEdge, [fx,fz]=at((r.a0+r.a1)/2,(line+fb)/2), depth=Math.abs(line-fb);
          slabs.push(new THREE.BoxGeometry(nz?w:depth,2*GARAGE.floorLift,nz?depth:d).translate(fx,y,fz));
        } else slabs.push(new THREE.BoxGeometry(w,0.04,d).translate(mx,y+0.02,mz)); // the floor (over a storey below, or the plinth, #266)
        if (st > s1 || st === r.door || y < groundY(mx, mz) + 1.2) continue;
        const f = line - out * 0.06;
        rails.push(railPanel(...at(r.a0, f), ...at(r.a1, f), y));
        const [px, pz] = at(r.a0 + 0.5, back + out * 0.45);
        plant(px, y, pz);
      }
      if (r.door != null) { // the entrance (#258, #266): a glazed door + sidelight on the back wall, a canopy, the letter
        const y = b.base + r.door * S.storey, C = E.canopy;
        for (const o of entranceOpenings(b, r)) glazing(o, frames, glass, b.name);
        const [kx, kz] = at((r.a0 + r.a1) / 2, line + out * (C.out - 0.3) / 2), [kw, kd] = nz ? [r.a1 - r.a0 + 0.4, C.out + 0.3] : [C.out + 0.3, r.a1 - r.a0 + 0.4];
        metal.push(new THREE.BoxGeometry(kw, C.t, kd).translate(kx, y + C.at + C.t / 2, kz)); // the canopy over the mouth
        canopies.push({ id: `canopy-${b.name}-${canopies.length}`, name: `Entrétaket, ${b.name}`, x0: kx - kw / 2, x1: kx + kw / 2, z0: kz - kd / 2, z1: kz + kd / 2, y: y + C.at + C.t }); // walkable (#360)
        const [lx2, lz2] = at(r.a1 + 0.5, line + out * 0.012), u = letters.indexOf(b.name.slice(-1)); // the letter beside the mouth
        const plate = new THREE.PlaneGeometry(E.sign, E.sign).rotateY(Math.atan2(...nrm(out))).translate(lx2, y + 2.3, lz2);
        const uv = plate.attributes.uv;
        for (let i = 0; i < uv.count; i++) uv.setX(i, (u + uv.getX(i)) / letters.length);
        signs.push(plate);
      }
    }
  }
  return { slabs, walls, bricks, rails, plants, frames, glass, metal, signs, letters, canopies, lamp };
}

/** #1078: the wall light with an integrated socket (HUS_L.patioLamp, guesses: the same fixture as Hus L's) beside a
 * loggia door `o` (loggiaOpenings), on the façade side of the door between it and the window: its housing, stem and
 * socket into `frames` (anthracite), the socket's cover into `walls` (white), its glass, the wash on the rendered inner
 * wall and the pool on the loggia floor into `lamp` — both kept inside the loggia (no glow hanging in the air). */
function loggiaLamp(house, o, frames, walls, lamp) {
  const PL = HUS_L.patioLamp, { w: lw, h: lh, d: ld, socket: K } = PL, [nx, nz] = o.n, ang = Math.atan2(nx, nz);
  const dl = Math.hypot(o.x1 - o.x0, o.z1 - o.z0), ux = (o.x1 - o.x0) / dl, uz = (o.z1 - o.z0) / dl; // (towards the inner corner)
  const a = o.a0 - PL.dx; // along the wall from the façade line
  if (a - lw / 2 < 0.15) return;
  const bx = o.x0 - ux * PL.dx, bz = o.z0 - uz * PL.dx, floor = o.y0 + o.floor, ly = o.y0 + PL.y, sy1 = ly - lh / 2 - K.gap, sy0 = sy1 - K.h;
  const box = (w, h, d, y, off) => new THREE.BoxGeometry(w, h, d).rotateY(ang).translate(bx + nx * off, y, bz + nz * off);
  frames.push(box(lw, lh, ld, ly, ld / 2), box(lw + 0.03, 0.02, ld + 0.015, ly + lh / 2 + 0.01, (ld + 0.015) / 2),
    box(0.04, K.gap, 0.03, sy1 + K.gap / 2, 0.015), box(K.w, K.h, K.d, (sy0 + sy1) / 2, K.d / 2));
  walls.push(box(K.w - 0.02, K.h - 0.02, 0.008, (sy0 + sy1) / 2, K.d + 0.004));
  lamp.fixtures.push({ kind: 'loggia', house: house.slice(-1), position: [bx + nx * (ld + 0.01), ly, bz + nz * (ld + 0.01)], normal: [nx, nz] });
  lamp.glow.push(box(lw - 0.03, lh - 0.04, 0.014, ly, ld + 0.003));
  const half = Math.min(a, o.len - a), wash = Math.min(PL.wash.w, 2 * half);
  lamp.wash.push(washGeometry(bx, o.y0 + PL.wash.y, bz, nx, nz, wash, PL.wash.h));
  const rx = Math.min(PL.pool.rx, half), rz = Math.min(PL.pool.rz, o.depth / 2 - 0.05);
  lamp.pool.push(poolGeometry(bx + nx * (rz + 0.02), bz + nz * (rz + 0.02), ux, uz, rx, rz, () => floor, { rings: 5, segs: 20 }));
}

/** The lowest ground under a block's footprint (sampled every 2 m). */
function lowestGround(b) {
  let lo = Infinity;
  for (let x = b.x0; x <= b.x1 + 1e-6; x += Math.max(0.5, (b.x1 - b.x0) / Math.ceil((b.x1 - b.x0) / 2)))
    for (let z = b.z0; z <= b.z1 + 1e-6; z += Math.max(0.5, (b.z1 - b.z0) / Math.ceil((b.z1 - b.z0) / 2))) lo = Math.min(lo, groundY(x, z));
  return lo;
}

/** A plinth under a block that stands on a slope, down to the lowest ground under it (#142), or null. */
function plinth(b) {
  const foot = lowestGround(b);
  if (foot > b.base - 0.05) return null;
  // #417: a skirt on each face down to the lowest ground just outside it, not a solid box — a house standing on the garage
  // box (Hus C) would otherwise fill the garage's rooms under it with brick
  const faces = [], n = 12;
  for (const [ax, az, bx, bz, ox, oz] of [[b.x0, b.z0, b.x1, b.z0, 0, -1], [b.x1, b.z0, b.x1, b.z1, 1, 0], [b.x0, b.z1, b.x1, b.z1, 0, 1], [b.x0, b.z0, b.x0, b.z1, -1, 0]]) {
    let lo = Infinity;
    for (let i = 1; i < n; i++) lo = Math.min(lo, groundY(ax + (bx - ax) * i / n + ox * 0.1, az + (bz - az) * i / n + oz * 0.1)); // (not at the corners: the next face)
    if (lo > b.base - 0.05) continue;
    const len = Math.hypot(bx - ax, bz - az), h = b.base - lo + 0.05;
    faces.push(new THREE.BoxGeometry(oz ? len : 0.3, h, oz ? 0.3 : len).translate((ax + bx) / 2 - ox * 0.15, (lo + b.base) / 2, (az + bz) / 2 - oz * 0.15));
  }
  return faces.length ? mergeGeometries(faces.map((g) => g.toNonIndexed())) : null;
}

let hepcatParts;
const hepcat = () => (hepcatParts ??= buildHepcat()); // HepCat Store's geometry, roof height and window lights (#1533)

/** Box with façade UVs: u along the wall in bays, v in storeys from the ground. */
function block(b) {
  const { bay, storey } = dims(b), h = b.storeys * storey;
  const geo = new THREE.BoxGeometry(b.x1 - b.x0, h, b.z1 - b.z0);
  geo.translate((b.x0 + b.x1) / 2, b.base + h / 2, (b.z0 + b.z1) / 2);
  const p = geo.attributes.position, n = geo.attributes.normal, uv = geo.attributes.uv;
  for (let i = 0; i < p.count; i++) {
    const along = Math.abs(n.getX(i)) > 0.5 ? p.getZ(i) : p.getX(i);
    uv.setXY(i, along / bay, (p.getY(i) - b.base) / storey);
  }
  return geo;
}

/** An Å-hus's own roof (#348): SITE.hipRoof's defaults with the block's `hip` over them, and where its eaves are:
 * { rise, overhang, edge (the metal edge's top over the wall top), box?, eave (y), top (the wall top, y) }. */
function roofSpec(b) {
  const R = { ...S.hipRoof, ...b.hip }, top = b.base + b.storeys * S.storey;
  return { ...R, top, eave: top + R.edge };
}

/** Low hip roof (Å-husen: flat-looking, the plans draw the hips, #348: per house). */
function hipRoof(b) {
  const ah = !b.style, R = ah ? roofSpec(b) : null, o = ah ? R.overhang : 0.3; // the Å-husen's eaves sit on the metal edge (#258)
  const h = ah ? R.eave : b.base + b.storeys * dims(b).storey;
  const x0 = b.x0 - o, x1 = b.x1 + o, z0 = b.z0 - o, z1 = b.z1 + o;
  const r = Math.min(x1 - x0, z1 - z0) / 2;
  const rise = ah ? R.rise : dims(b).roofPitch * r; // the Å-husen look nearly flat, the old ones are steep
  const cx = (x0 + x1) / 2, cz = (z0 + z1) / 2;
  const [ra0, ra1] = x1 - x0 >= z1 - z0 ? [[x0 + r, cz], [x1 - r, cz]] : [[cx, z0 + r], [cx, z1 - r]];
  const v = (x, y, z) => [x, y, z];
  const A = v(x0, h, z0), B = v(x1, h, z0), C = v(x1, h, z1), Dd = v(x0, h, z1);
  const P = v(ra0[0], h + rise, ra0[1]), Q = v(ra1[0], h + rise, ra1[1]);
  // P is the ridge end nearer x0/z0
  const tris = x1 - x0 >= z1 - z0
    ? [[A, P, Q], [A, Q, B], [B, Q, C], [C, Q, P], [C, P, Dd], [Dd, P, A]]
    : [[A, P, B], [B, P, Q], [B, Q, C], [C, Q, Dd], [Dd, Q, P], [Dd, P, A]];
  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.Float32BufferAttribute(tris.flat(2), 3));
  geo.setAttribute('uv', new THREE.Float32BufferAttribute(new Array(tris.length * 6).fill(0), 2));
  geo.computeVertexNormals();
  return geo;
}

/** Gable roof along the block's long side. */
function roof(b) {
  if (b.roof === 'hip') return hipRoof(b);
  const h = b.base + b.storeys * dims(b).storey, alongX = b.x1 - b.x0 >= b.z1 - b.z0;
  const [a0, a1] = alongX ? [b.z0, b.z1] : [b.x0, b.x1];
  const len = alongX ? b.x1 - b.x0 : b.z1 - b.z0;
  const ridge = Math.min(4, (a1 - a0) * 0.35);
  const shape = new THREE.Shape([new THREE.Vector2(-a0 + 0.3, 0), new THREE.Vector2(-a1 - 0.3, 0), new THREE.Vector2(-(a0 + a1) / 2, ridge)]);
  const geo = new THREE.ExtrudeGeometry(shape, { depth: len + 0.6, bevelEnabled: false });
  if (alongX) {
    geo.rotateY(Math.PI / 2); // (sx, sy, d) → (d, sy, −sx)
    geo.translate(b.x0 - 0.3, h, 0);
  } else {
    geo.scale(-1, 1, 1); // shape x = +x for blocks along z
    geo.translate(0, h, b.z0 - 0.3);
  }
  return geo; // ExtrudeGeometry is already non-indexed
}

/** Walkable roof surface and wall bounds for surrounding buildings (#1274). */
function addSurroundingRoofWalk(b, walk) {
  const o = 0.3, h = b.base + b.storeys * dims(b).storey;
  const x0 = b.x0 - o, x1 = b.x1 + o, z0 = b.z0 - o, z1 = b.z1 + o;
  let roofY;
  if (/^hepcat/.test(b.style) && hepcat()) roofY = hepcat().roofY; // the drawn hip / gable / cross gable (#1533)
  else if (b.roof === 'hip') {
    const hx = (x1 - x0) / 2, hz = (z1 - z0) / 2, r = Math.min(hx, hz);
    const k = dims(b).roofPitch;
    const cx = (x0 + x1) / 2, cz = (z0 + z1) / 2;
    roofY = (x, z) => h + k * Math.max(0, Math.min(hx - Math.abs(x - cx), hz - Math.abs(z - cz)));
  } else {
    const alongX = b.x1 - b.x0 >= b.z1 - b.z0;
    const [a0, a1] = alongX ? [b.z0, b.z1] : [b.x0, b.x1];
    const ridge = Math.min(4, (a1 - a0) * 0.35);
    const half = (a1 - a0) / 2 + o, mid = (a0 + a1) / 2;
    roofY = alongX
      ? (x, z) => h + ridge * Math.max(0, 1 - Math.abs(z - mid) / half)
      : (x, z) => h + ridge * Math.max(0, 1 - Math.abs(x - mid) / half);
  }
  walk.surfaces.push({ id: `roof-${b.name}`, name: `${b.name}s tak`, x0, x1, z0, z1, y: roofY });
  wallRect(walk.walls, b.x0, b.x1, b.z0, b.z1, -10, h);
}

/** Every tree's foot as built: [{ x, z, kind }] (tools/terraintest.html: none on asphalt or paving, #435). */
export const treeFeet = [];
/** #1714: the south backdrop's woodland and hospital-grass trunks ([{ x, z, kind: 'tree' | 'big', y, cy, r }] (#1780: foot, crown centre and radius), not the edge rows) so the walkable south (WALK.z1 ≈ 452) blocks on them like on `treeFeet`. */
export const southTreeFeet = [];
/** Every tree's crown as built: [{ x, z, r (m), y (its centre) }] (groundao.js, #1079; flare.js, #1283). */
export const aoTrees = [];
/** #2131: every site tree's species form as built: [{ x, z, y (foot), kind, species, bark, matrix (its trunk instance, 16 numbers) }];
 *  treeform.js `treeSkeleton(matrix, bark)` gives its trunk axis and main branches (the squirrels' climbing, #2132). Not the
 *  weeping specimens, the understory twigs or the far woodland. */
export const treeForms = [];

/** #1083: narrow a crown lobe (centre `pos`, instance `scale`) so its cards stay FOLIAGE.wallClearance outside every
 * SITE.blocks footprint its height overlaps; the trunk's position and the crown's height stay as placed. */
let lobeReach;
function fitCrown(pos, scale) {
  if (!lobeReach) { // the 'tree' lobe's horizontal and vertical extent at scale 1 (cards reach past the radius-1 shell)
    const p = lobeGeometry('tree').attributes.position;
    lobeReach = { r: 0, y: 0 };
    for (let i = 0; i < p.count; i++) { lobeReach.r = Math.max(lobeReach.r, Math.hypot(p.getX(i), p.getZ(i))); lobeReach.y = Math.max(lobeReach.y, Math.abs(p.getY(i))); }
  }
  const low = pos.y - scale.y * lobeReach.y, high = pos.y + scale.y * lobeReach.y;
  let room = Infinity;
  for (const b of S.blocks) {
    if (high < b.base || low > b.base + b.storeys * S.storey + S.storey) continue; // above the roof or below the house
    const dx = Math.max(b.x0 - pos.x, 0, pos.x - b.x1), dz = Math.max(b.z0 - pos.z, 0, pos.z - b.z1);
    room = Math.min(room, Math.hypot(dx, dz));
  }
  const max = (room - FOLIAGE.wallClearance) / lobeReach.r;
  if (max < scale.x) scale.x = scale.z = Math.max(max, 0.2);
  return scale;
}

function trees(rand) {
  // the trees the situation plan draws in the courtyard and the green (COURTYARD.trees), then the areas;
  // young street maples are slim, the big old trees by the school have broad crowns of several lobes (#130)
  const spots = COURTYARD.trees.map(([x, z]) => ({ x, z, y: groundY(x, z), s: 0.85 + rand() * 0.35, kind: 'tree' }));
  for (const area of S.treeAreas) {
    for (let i = 0; i < area.n; i++) {
      const x = area.x0 + rand() * (area.x1 - area.x0), z = area.z0 + rand() * (area.z1 - area.z0);
      if (S.blocks.some((b) => x > b.x0 - 2 && x < b.x1 + 2 && z > b.z0 - 2 && z < b.z1 + 2)) continue;
      if (onRoad(x, z, 1) || onWalk(x, z, 0.5)) continue; // nor on a pavement (#435)
      if (area.skip?.some(([a, b]) => x > a && x < b)) continue; // a drive (#260)
      if (riverDistance(x,z) < S.river.width/2+S.river.bank*.3) continue; // #532 no trees in the water or submerged bank
      if (T.box.some((b) => Math.min(Math.abs(x - b.x0), Math.abs(x - b.x1)) < 1.5 && z > b.z0 && z < b.z1)) continue; // not on a retaining wall
      const birch = !area.young && rand() < S.birchShare; // slim birches with white trunks among the others (#115)
      spots.push({ x, z, y: groundY(x, z), s: area.young ? 0.8 + rand() * 0.25 : 0.75 + rand() * 0.6, kind: area.young ? 'young' : birch ? 'birch' : 'tree' });
    }
  }
  const park = parkTreeSpots(renderedTerrainY);
  spots.push(...park,...westTreeSpots(renderedTerrainY),...eastTreeSpots(renderedTerrainY),...northTreeSpots(renderedTerrainY));
  for (const [x, z, s] of S.bigTrees) spots.push({ x, z, y: groundY(x, z), s, kind: 'big' });
  for (const [x, z, s] of PADDOCK.trees) spots.push({ x, z, y: z > S.backgroundGround.z1 ? -3.01 : Math.max(groundY(x, z), renderedTerrainY(x, z)), s, kind: 'big' }); // the pony paddock's shade trees (#1316; the paddock's own ground level)
  for (const [x, z] of S.vergeTrees) spots.push({ x, z, y: groundY(x, z), s: 0.8 + rand() * 0.3, kind: 'tree' }); // by Karpvägen (#257)
  for (const [x, z, s] of S.life.trees) spots.push({ x, z, y: groundY(x, z), s, kind: 'tree' }); // the bike yard's + one by the road (#260, #435)
  treeFeet.length = 0;
  treeFeet.push(...spots.map(({ x, z, y, kind, patch, source }) => ({ x, z, y, kind, patch, source })));
  // crowns: #2131 several lobes per tree in its species form (treeform.js), the weeping specimens as before
  const lobes = [];
  const trunkM = [], birchM = [], m = new THREE.Matrix4(), q = new THREE.Quaternion();
  aoTrees.length = 0; // each crown's radius and centre, for the distant ground shadows (#1079)
  treeForms.length = 0;
  /** #2131: one tree's species form (treeform.js): its leaning, turned trunk into the bark or birch batch, its lobes (each kept
   *  clear of the houses: an outer lobe that fitCrown would squeeze to under 60 % is first pulled towards the crown's centre). */
  const placeForm = (t, seeds, tone = {}) => {
    const f = treeForm(t, lowMemory), mm = m.clone().compose(f.trunk.pos, f.trunk.quat, f.trunk.scale), c = f.lobes[0].pos;
    (f.bark === 'birch' ? birchM : trunkM).push(mm);
    for (const l of f.lobes) {
      let sc = l.scale;
      for (let i = 0; i < 3; i++) { sc = fitCrown(l.pos, l.scale.clone()); if (sc.x >= l.scale.x * 0.6 || l === f.lobes[0]) break; l.pos.lerp(c, 0.5); }
      lobes.push({ pos: l.pos, rot: l.rot, scale: sc, ...seeds, ...tone });
    }
    aoTrees.push({ x: t.x, z: t.z, r: f.crown.r, y: f.crown.y });
    treeForms.push({ x: t.x, z: t.z, y: t.y, kind: t.kind, species: f.species, bark: f.bark, matrix: mm.toArray() });
  };
  for (const t of spots) {
    const r = { r1: rand(), r2: rand(), r3: rand(), r4: rand() }; // one tree, one colour (seasons.js)
    if (t.kind === 'big') {
      // #2131: the species form (treeform.js) replaces the old ring of lobes and the separate angled limb instances (the shared
      // trunk geometry now carries the branch orders); the old draws of the site's random stream are kept, so every later tree,
      // shrub and other random layout stays exactly where it was
      if (t.patch) for (let k = 0; k < S.riverPark.branchCount; k++) rand();
      const n = 4 + Math.floor(rand() * 2);
      for (let k = 0; k < n; k++) { rand(); if (k) rand(); rand(); rand(); }
      placeForm(t, r);
    } else if (t.kind === 'weepingBirch' || t.kind === 'willow') { // #1531 (riverPark.bridgeView): the photo's hängbjörk / hängpil by the bridges
      // The same trunk/crown batches: a tall crown plus a ring of narrow lobes hanging down round it (the weeping curtain).
      const willow = t.kind === 'willow', h = (willow ? 3.0 : 5.2) * t.s, crownY = t.y + h + (willow ? 2.2 : 1.6) * t.s;
      (willow ? trunkM : birchM).push(m.clone().compose(new THREE.Vector3(t.x, t.y, t.z), q.identity(), new THREE.Vector3((willow ? 1.6 : 0.7) * t.s, h, (willow ? 1.6 : 0.7) * t.s)));
      const tone = willow ? { r1: 0.9 + r.r1 * 0.1, r2: 0.6 + r.r2 * 0.4 } : { r1: 0.75 + r.r1 * 0.25 }; // willows stay green longest, birches go yellow
      const top = new THREE.Vector3(t.x, crownY, t.z);
      lobes.push({ pos: top, rot: new THREE.Quaternion().setFromEuler(new THREE.Euler(0, rand() * 6, 0)), scale: fitCrown(top, new THREE.Vector3(willow ? 3.4 : 2.0, willow ? 2.4 : 3.2, willow ? 3.4 : 2.0).multiplyScalar(t.s)), ...r, ...tone });
      const n = willow ? 7 : 5, reach = (willow ? 3.6 : 2.0) * t.s;
      for (let k = 0; k < n; k++) {
        const a = (k / n) * 6.28 + rand() * 0.5, at = new THREE.Vector3(t.x + Math.cos(a) * reach, crownY - (willow ? 2.4 : 2.6) * t.s, t.z + Math.sin(a) * reach);
        lobes.push({ pos: at, rot: new THREE.Quaternion().setFromEuler(new THREE.Euler(0, rand() * 6, 0)), scale: fitCrown(at, new THREE.Vector3(willow ? 1.5 : 1.0, willow ? 2.6 : 2.4, willow ? 1.5 : 1.0).multiplyScalar(t.s)), ...r, ...tone });
      }
      aoTrees.push({ x: t.x, z: t.z, r: reach + (willow ? 1.5 : 1.0) * t.s, y: crownY });
    } else if (t.kind === 'birch') { // a tall white trunk, a narrow drooping crown high up (#2131: treeform.js)
      rand(); // (the old crown turn: kept so the site's random stream is unchanged)
      placeForm(t, r, { r1: 0.75 + r.r1 * 0.25 }); // r1 high: they go yellow in autumn
    } else { // ordinary trees (#2131: maple / lime / oak, treeform.js) and the young street maples
      rand();
      placeForm(t, r);
    }
  }
  // Park understory uses the same seasonal crown batch, plus persistent woody twigs in the trunk batch.
  for(const t of parkShrubSpots(renderedTerrainY)){
    lobes.push({pos:new THREE.Vector3(t.x,t.y+t.s*.5,t.z),rot:q.clone().identity(),scale:new THREE.Vector3(...S.riverPark.shrubAspect).multiplyScalar(t.s),r1:rand(),r2:rand(),r3:rand(),r4:1});
    trunkM.push(m.clone().compose(new THREE.Vector3(t.x,t.y,t.z),q.clone().identity(),new THREE.Vector3(S.riverPark.twigWidth,t.s,S.riverPark.twigWidth)));
  }
  // ornamental shrubs along our pavement: small round bushes, coloured with the season like the trees
  const sh = S.shrubs;
  for (let x = sh.x0; x <= sh.x1; x += sh.step) {
    if (sh.gaps.some(([a, b]) => x > a && x < b)) continue;
    const s = 0.45 + rand() * 0.2;
    lobes.push({ pos: new THREE.Vector3(x + (rand() - 0.5) * 0.2, 0.42 * s / 0.55, sh.z + (rand() - 0.5) * 0.15), rot: new THREE.Quaternion().setFromEuler(new THREE.Euler(0, rand() * 6, 0)),
      scale: new THREE.Vector3(s * 1.2, s, s * 1.1), r1: 0.2 + rand() * 0.15, r2: 0.9, r3: 0.15 + rand() * 0.2, r4: 1 }); // one red-brown hedge; r2 high: some leaves stay; r4: no blossom
  }
  // #1804: desktop-only valley infill (SITE.riverPark.infill): ordinary one-lobe trees in the canopy's gaps, built last with their own
  // random stream so every older tree and shrub keeps its exact look; phones (lowMemory) get none.
  if (!lowMemory && S.riverPark.infill) {
    let seed = S.riverPark.infill.seed + 1; const ir = () => ((seed = seed * 16807 % 2147483647) / 2147483647);
    for (const t of parkInfillSpots(renderedTerrainY, park)) {
      treeFeet.push({ x: t.x, z: t.z, y: t.y, kind: t.kind, source: t.source });
      ir(); placeForm(t, { r1: ir(), r2: ir(), r3: ir(), r4: ir() }); // (#2131: the old crown turn's draw kept, its stream unchanged)
    }
  }
  // #679: tapered trunks with branches into the crown, crowns of leaf cards round an opaque core (src/foliage.js)
  // #1246: one InstancedMesh per FOLIAGE.cell square (not one for the whole site) so frustum culling drops the cells behind the
  // viewer; every cell keeps its bounding sphere from the full-leaf matrices set here, and seasons.js only rewrites instances.
  const trunkGeo = trunkGeometry(), cell = (x, z) => `${Math.floor(x / FOLIAGE.cell)}|${Math.floor(z / FOLIAGE.cell)}`;
  const cells = (items, at) => { const g = new Map(); for (const it of items) { const k = cell(...at(it)); (g.get(k) ?? g.set(k, []).get(k)).push(it); } return [...g.entries()].sort(([a], [b]) => (a < b ? -1 : 1)); };
  const meshes = [], col = new THREE.Color();
  const batch = (name, geo, mat, items, put) => {
    const mesh = new THREE.InstancedMesh(geo, mat, items.length); mesh.name = name; mesh.castShadow = true;
    items.forEach((it, i) => put(mesh, it, i)); mesh.computeBoundingSphere(); if (mat.userData.siteWind) siteWindBounds(mesh); meshes.push(mesh); return mesh; // #2101: crowns sway
  };
  // #1958: distance LOD with a dithered crossfade (src/lod.js): every cell keeps its full-detail mesh, and ONE far mesh per
  // kind (crowns, trunks) holds the trees beyond FOLIAGE.lod.start; both levels share the dither range (a few metres).
  const L = FOLIAGE.lod, off = typeof location !== 'undefined' && /[?&]nolod\b/.test(location.search) /* #1958: &nolod = one level everywhere (A/B) */, range = off ? lodRange(1e6, 2e6) : lowMemory ? lodRange(L.startPhone, L.endPhone) : lodRange(L.start, L.end), reach = { start: range.value.x, end: range.value.y, margin: L.margin, step: L.step, range };
  const withDepth = (mesh, { material, depth }) => { mesh.material = material; mesh.customDepthMaterial = depth; return mesh; };
  const bark = lodBarkMaterial('bark', range), birchBark = lodBarkMaterial('birch', range), leaf = lodLeafMaterial({ far: false, range });
  const barkSrc = [], birchSrc = [], crownSrc = [];
  for (const [k, items] of cells(trunkM, (mm) => [mm.elements[12], mm.elements[14]])) barkSrc.push({ mesh: withDepth(batch(`tree-trunks ${k}`, trunkGeo, bark.material, items, (mesh, mm, i) => mesh.setMatrixAt(i, mm)), bark), tint: new THREE.Color(FOLIAGE.trunk.color).multiplyScalar(L.trunkTint) });
  for (const [k, items] of cells(birchM, (mm) => [mm.elements[12], mm.elements[14]])) birchSrc.push({ mesh: withDepth(batch(`tree-birches ${k}`, trunkGeometry(false, 'birch'), birchBark.material, items, (mesh, mm, i) => mesh.setMatrixAt(i, mm)), birchBark), tint: new THREE.Color(FOLIAGE.trunk.birchColor).multiplyScalar(L.trunkTint) });
  for (const [k, items] of cells(lobes, (l) => [l.pos.x, l.pos.z])) {
    const crown = withDepth(batch(`tree-crowns ${k}`, lobeGeometry('tree'), leaf.material, items, (mesh, l, i) => { mesh.setMatrixAt(i, m.compose(l.pos, l.rot, l.scale)); mesh.setColorAt(i, col.setHSL(0.27, 0.45, 0.3)); }), leaf);
    // colours and leaf cover come from the season (seasons.js); keep each tree's own variation
    registerTrees(crown, items);
    crownSrc.push({ mesh: crown, seeds: items });
  }
  const farMesh = (name, geo, { material, depth }, sources) => {
    const mesh = new THREE.InstancedMesh(geo, material, sources.reduce((n, s) => n + s.mesh.count, 0));
    mesh.name = name; mesh.castShadow = true; mesh.customDepthMaterial = depth;
    meshes.push(mesh);
    return mesh;
  };
  const farCrowns = farMesh('tree-crowns far', lobeGeometry('far'), lodLeafMaterial({ far: true, range }), crownSrc);
  const farTrunks = farMesh('tree-trunks far', trunkGeometry(true), lodFarTrunkMaterial(range), [...barkSrc, ...birchSrc]);
  if (crownSrc.length) new InstanceLod(crownSrc, farCrowns, reach);
  if (barkSrc.length + birchSrc.length) new InstanceLod([...barkSrc, ...birchSrc], farTrunks, reach);
  return meshes;
}

/** Sky for scene.background: vertical gradient with a few soft clouds (equirectangular). */
export function skyTexture() {
  const c = document.createElement('canvas');
  c.width = 1024; c.height = 512;
  const g = c.getContext('2d');
  const grad = g.createLinearGradient(0, 0, 0, 256);
  grad.addColorStop(0, '#5f97cf');
  grad.addColorStop(1, `#${COLORS.sky.toString(16).padStart(6, '0')}`);
  g.fillStyle = grad;
  g.fillRect(0, 0, 1024, 256);
  g.fillStyle = `#${COLORS.sky.toString(16).padStart(6, '0')}`;
  g.fillRect(0, 256, 1024, 256);
  const rand = rng(5);
  for (let i = 0; i < 26; i++) {
    const cx = rand() * 1024, cy = 120 + rand() * 120, r = 18 + rand() * 40;
    for (let k = 0; k < 5; k++) {
      const x = cx + (rand() - 0.5) * r * 2.5, y = cy + (rand() - 0.5) * r * 0.5, rr = r * (0.6 + rand() * 0.6);
      const rg = g.createRadialGradient(x, y, 0, x, y, rr);
      rg.addColorStop(0, 'rgba(255,255,255,0.75)');
      rg.addColorStop(1, 'rgba(255,255,255,0)');
      g.fillStyle = rg;
      g.fillRect(x - rr, y - rr, rr * 2, rr * 2);
    }
  }
  const tex = new THREE.CanvasTexture(c);
  tex.mapping = THREE.EquirectangularReflectionMapping;
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

/** Clouds only (alpha), equirectangular, for the day-cycle sky shader (row 0 = straight up). */
export function cloudTexture() {
  const c = document.createElement('canvas');
  c.width = 1024; c.height = 512;
  const g = c.getContext('2d');
  const rand = rng(5);
  for (let i = 0; i < 30; i++) {
    const cx = rand() * 1024, cy = 110 + rand() * 130, r = 18 + rand() * 40;
    for (let k = 0; k < 5; k++) {
      const x = cx + (rand() - 0.5) * r * 2.5, y = cy + (rand() - 0.5) * r * 0.5, rr = r * (0.6 + rand() * 0.6);
      for (const xx of [x, x - 1024, x + 1024]) { // wrap around
        const rg = g.createRadialGradient(xx, y, 0, xx, y, rr);
        rg.addColorStop(0, 'rgba(255,255,255,0.8)');
        rg.addColorStop(1, 'rgba(255,255,255,0)');
        g.fillStyle = rg;
        g.fillRect(xx - rr, y - rr, rr * 2, rr * 2);
      }
    }
  }
  const tex = new THREE.CanvasTexture(c);
  tex.flipY = false;
  tex.wrapS = THREE.RepeatWrapping;
  // no mipmaps: the atan() seam in the sky shader would pick the smallest mip there (a dashed line)
  tex.generateMipmaps = false;
  tex.minFilter = THREE.LinearFilter;
  return tex;
}

/**
 * Lit windows in the neighbouring blocks: one additive quad per window (instanced), each with
 * its own evening routine, so windows light up and go dark one by one as the day passes.
 */
export function buildWindowLights(detailed=[]) {
  const spots = [];
  const localHouse = (b) => /^Hus [A-C]$/.test(b.name) ? b.name.slice(-1) : null; // Kv. Lunden's own houses go dark in a power cut (#604); the rest of the site does not
  for (const b of S.blocks) {
    if (/^hepcat/.test(b.style) && hepcat()) { if (b.style === 'hepcat') spots.push(...hepcat().lights); continue; } // its own windows (#1533)
    const faces = [
      { along: 'x', c: b.z0 - 0.03, a0: b.x0, a1: b.x1, n: [0, -1], f: 'n' }, { along: 'x', c: b.z1 + 0.03, a0: b.x0, a1: b.x1, n: [0, 1], f: 's' },
      { along: 'z', c: b.x0 - 0.03, a0: b.z0, a1: b.z1, n: [-1, 0], f: 'w' }, { along: 'z', c: b.x1 + 0.03, a0: b.z0, a1: b.z1, n: [1, 0], f: 'e' },
    ];
    for (const f of faces) {
      if (S.facades?.[b.name]?.[f.f]) continue; // listed openings (#345): below
      // window centres sit mid-bay in the façade texture (u = along / bay)
      const { bay, storey } = dims(b), old = b.style === 'old';
      // window rows: one per storey (the old windows are narrow and tall), or the school's own two (#126)
      const rows = dims(b).rows ? dims(b).rows.map((r) => ({ y: b.base + r.y, s: r.s }))
        : [...Array(b.storeys)].map((_, st) => ({ y: b.base + st * storey + (old ? 1.9 : 1.55), s: old ? [0.78, 1.3, 1] : [1, 1, 1], st }));
      for (let k = Math.ceil(f.a0 / bay - 0.5); (k + 0.5) * bay < f.a1; k++) {
        const a = (k + 0.5) * bay;
        if (a - 0.7 < f.a0 || a + 0.7 > f.a1) continue;
        const [px, pz] = f.along === 'x' ? [a, f.c] : [f.c, a];
        if (b.style === 'school' && S.blocks.some((o) => o !== b && o.style === 'school' && px > o.x0 && px < o.x1 && pz > o.z0 && pz < o.z1)) continue; // inside a pavilion
        for (const { y, s, st } of rows) {
          if (b.corners && inCut(b, f.f, a - 0.95, a + 0.95, st)) continue; // a loggia or an entrance recess there (#145, #258)
          if (y < groundY(f.along === 'x' ? a : f.c, f.along === 'x' ? f.c : a) + 0.8) continue; // below the ground
          spots.push(f.along === 'x' ? { x: a, y, z: f.c, n: f.n, s, house: localHouse(b) } : { x: f.c, y, z: a, n: f.n, s, house: localHouse(b) });
        }
      }
    }
  }
  // the loggias' windows and the lit stair halls behind the entrance doors (#266); the listed façade openings (#345)
  for (const b of S.blocks.filter((o) => o.corners)) {
    for (const o of facadeOpenings(b)) {
      const detailedOpening=detailed.find(d=>d.house===b.name&&d.face===o.face&&d.st===o.st&&d.a0===o.a0);
      if(detailedOpening){
        const routine=`${b.name}:${o.face}:${o.st}:${o.a0}`;
        for (const p of detailedOpening.panes) {
          // The flat detailed panes below roomVertex's minimum keep the opaque reflecting glass.
          const plainGlazing = Math.min(p.width, p.height) < ROOM_MAP.minPane * 2;
          spots.push({x:p.x+o.n[0]*(.05-O.site.paneOut),y:p.y,z:p.z+o.n[1]*(.05-O.site.paneOut),n:o.n,
            s:[p.width/1.25,p.height/1.45,1],routine,house:localHouse(b),plainGlazing});
        }
        continue;
      }
      const len = o.a1 - o.a0, h = o.y1 - o.y0 - 0.1;
      if (o.y0 + h / 2 < (o.n[1] ? groundY((o.a0 + o.a1) / 2, o.z0 + o.n[1] * 0.6) : groundY(o.x0 + o.n[0] * 0.6, (o.a0 + o.a1) / 2)) + 0.8) continue;
      spots.push({ x: (o.x0 + o.x1) / 2 + o.n[0] * 0.05, y: o.y0 + 0.05 + h / 2, z: (o.z0 + o.z1) / 2 + o.n[1] * 0.05, n: o.n, s: [(len - 0.1) / 1.25, h / 1.45, 1], house: localHouse(b) });
    }
    const glazed = [...loggiaOpenings(b).filter((o) => o.kind === 'window'), ...(b.recesses ?? []).filter((r) => r.door != null).flatMap((r) => entranceOpenings(b, r))];
    for (const o of glazed) {
      const len = Math.hypot(o.x1 - o.x0, o.z1 - o.z0), h = o.y1 - o.y0 - 0.12;
      spots.push({ x: (o.x0 + o.x1) / 2 + o.n[0] * 0.075, y: o.y0 + 0.06 + h / 2, z: (o.z0 + o.z1) / 2 + o.n[1] * 0.075, n: o.n, s: [(len - 0.12) / 1.25, h / 1.45, 1], hall: o.kind !== 'window', house: localHouse(b) });
    }
  }
  const geo = new THREE.PlaneGeometry(1.25, 1.45);
  const mat = roomLightGlow(new THREE.MeshBasicMaterial({ color: 0xffffff, transparent: true, blending: THREE.AdditiveBlending, depthWrite: false, toneMapped: false, fog: false })); // fog would add its colour to black (unlit) quads
  // #3454: the same depth offset as the panes behind (neighborGlass), or their slope-scaled offset hides the light at a shallow angle
  mat.polygonOffset = true; mat.polygonOffsetFactor = DECAL_OFFSET.factor; mat.polygonOffsetUnits = DECAL_OFFSET.units;
  const mesh = new THREE.InstancedMesh(geo, mat, spots.length);
  const m = new THREE.Matrix4(), q = new THREE.Quaternion(), one = new THREE.Vector3(1, 1, 1), up = new THREE.Vector3(0, 1, 0);
  const routines=new Map();
  const habits = spots.map((p, i) => {
    q.setFromAxisAngle(up, Math.atan2(p.n[0], p.n[1]));
    mesh.setMatrixAt(i, m.compose(new THREE.Vector3(p.x, p.y, p.z), q, one.set(...p.s)));
    mesh.setColorAt(i, new THREE.Color(0, 0, 0));
    if(p.routine&&routines.has(p.routine))return routines.get(p.routine);
    // #2120: its own deterministic evening (schedule, colour, TV) from a hash of the window's place, not the build order
    const key = p.routine ?? `${p.x.toFixed(2)},${p.y.toFixed(2)},${p.z.toFixed(2)}`;
    const habit = { ...windowHabit(key), key, hall: p.hall, house: p.house }; // a stair hall: lit all night (#266)
    if(p.routine)routines.set(p.routine,habit);return habit;
  });
  // #1525: Hus A–C's lit ground-floor windows spill a faint pool onto the ground in front (one additive mesh, no light
  // object; per-vertex strength = the window's own lit level). Panes sharing a routine (one detailed window) make one pool.
  const W = COURTYARD.windowSpill, spillGroups = new Map();
  spots.forEach((p, i) => {
    if (!p.house) return;
    const out = [p.x + p.n[0] * W.out, p.z + p.n[1] * W.out], sill = p.y - p.s[1] * 0.725;
    if (sill - groundY(out[0], out[1]) > W.maxUp) return;
    const key = p.routine ?? i, half = p.s[0] * 0.625, along = [p.n[1], -p.n[0]];
    const g = spillGroups.get(key) ?? { i, n: p.n, lo: Infinity, hi: -Infinity, c: 0 };
    const a = p.x * along[0] + p.z * along[1];
    g.lo = Math.min(g.lo, a - half); g.hi = Math.max(g.hi, a + half); g.c = p.x * p.n[0] + p.z * p.n[1];
    spillGroups.set(key, g);
  });
  const spillGeos = [], spillRanges = [];
  let spillVerts = 0;
  for (const g of spillGroups.values()) {
    const along = [g.n[1], -g.n[0]], a = (g.lo + g.hi) / 2, c = g.c + W.out; // back from (along, normal) coordinates
    const cx = along[0] * a + g.n[0] * c, cz = along[1] * a + g.n[1] * c;
    const geo = poolGeometry(cx, cz, along[0], along[1], Math.max(1, (g.hi - g.lo) * W.along), W.across, groundY, { rings: W.rings, segs: W.segs });
    const n = geo.attributes.position.count;
    spillRanges.push([g.i, spillVerts, n]); spillVerts += n; spillGeos.push(geo);
  }
  const spill = spillGeos.length ? new THREE.Mesh(mergeGeometries(spillGeos), fadeGlowWithFog(glowMaterial(W.color))) : null;
  if (spill) {
    // DynamicDraw: update() rewrites the colours whenever the clock moves, so the phone profile must not free them after
    // upload (lowmemory.js freeGeometryAfterUpload skips dynamic geometry); a freed array threw in render → blue screen (#1560)
    spill.geometry.setAttribute('color', new THREE.Float32BufferAttribute(new Float32Array(spillVerts * 3), 3).setUsage(THREE.DynamicDrawUsage));
    spill.material.vertexColors = true; spill.material.opacity = W.peak; spill.material.side = THREE.FrontSide; // seen from above only: one pass
    Object.assign(spill, { name: 'windowSpillPools', visible: false, renderOrder: 2 });
  }
  const col = new THREE.Color(), levels = new Float32Array(habits.length), tvs = [];
  let last = -1, lastPower = true, lastNight = -1, flickT = -1;
  const paint = (i, k, rgb, f = 1) => mesh.setColorAt(i, col.setRGB(rgb[0] * k * f, rgb[1] * k * f, rgb[2] * k * f));
  return {
    object: mesh, spill, habits, plainGlazing: spots.map(p => p.plainGlazing === true),
    /** hour 0–24, night 0 (day) … 1 (night): switch windows as their routines say; `power` false: Kv. Lunden's windows dark (#604).
     *  #2120: soft fades (re-evaluated every 0.01 h), and the few TV windows flicker blue at most every WINDOW_SCHEDULE.tv.step s. */
    update(hour, night, power = true) {
      const now = performance.now() / 1000;
      if (Math.abs(hour - last) < 0.01 && last >= 0 && power === lastPower && Math.abs(night - lastNight) < 0.01) {
        if (tvs.length && now - flickT >= W2120.tv.step) { // only the TVs' colours change: same buffer, one upload
          flickT = now;
          for (const i of tvs) paint(i, levels[i], W2120.tv.rgb, tvFlicker(habits[i], now));
          mesh.instanceColor.needsUpdate = true;
        }
        return;
      }
      last = hour; lastPower = power; lastNight = night; flickT = now; tvs.length = 0;
      habits.forEach((h, i) => {
        const k = !power && h.house ? 0 : h.hall ? 0.85 * night : windowLevel(h, hour) * (0.25 + 0.75 * night);
        const tv = k > 0 && !h.hall && tvOn(h, hour);
        if (tv) tvs.push(i);
        paint(i, k, h.hall ? [1, 0.84, 0.6] : windowRgb(h, hour), tv ? tvFlicker(h, now) : 1);
        levels[i] = k;
      });
      mesh.instanceColor.needsUpdate = true;
      if (spill) { // #1525: each pool as bright as its window (k ≤ 1), scaled by night so daytime-lit rooms leave the ground alone
        const a = spill.geometry.attributes.color.array;
        let any = false;
        for (const [i, v0, n] of spillRanges) { const v = levels[i] * night; if (v > 0.01) any = true; a.fill(v, v0 * 3, (v0 + n) * 3); }
        spill.geometry.attributes.color.needsUpdate = true; spill.visible = any;
      }
    },
  };
}

/** Horizontal strip that follows the ground (its height at the strip's centre line in x). */
function groundStrip(x0, x1, z0, z1, lift) {
  const cx = (x0 + x1) / 2;
  const cuts = [z0, z1, T.north, T.north + T.slope, ...E.profile.map((p) => p[0]), ...T.box.flatMap((b) => [b.z0, b.z1])];
  for (let z = Math.ceil(z0); z < z1; z += 2) cuts.push(z);
  const zs = [...new Set(cuts)].filter((z) => z >= z0 && z <= z1).sort((a, b) => a - b);
  const pos = [];
  for (let i = 0; i < zs.length - 1; i++) {
    const za = zs[i], zb = zs[i + 1];
    if (zb - za < 1e-3) continue;
    const ya = groundY(cx, za + 1e-3) + lift, yb = groundY(cx, zb - 1e-3) + lift;
    pos.push(x0, ya, za, x0, yb, zb, x1, ya, za, x1, ya, za, x0, yb, zb, x1, yb, zb);
  }
  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  geo.setAttribute('uv', new THREE.Float32BufferAttribute(new Array((pos.length / 3) * 2).fill(0), 2));
  geo.computeVertexNormals();
  return geo;
}

const insideRing = (x, z, p) => { let yes = false; for (let i = 0, j = p.length - 1; i < p.length; j = i++) if ((p[i][1] > z) !== (p[j][1] > z) && x < (p[j][0] - p[i][0]) * (z - p[i][1]) / (p[j][1] - p[i][1]) + p[i][0]) yes = !yes; return yes; };
/** The distant ground shadows (#1079, src/groundao.js): every tree's crown, and the wall feet of Kv. Lunden's blocks, the
 * old S:t Lars buildings, the mapped backdrop buildings (outlines and courtyard holes) and Hus L (`husL`: its rectangle). */
function siteGroundAO(backdrops, husL) {
  const rect = (b) => [[b.x0, b.z0], [b.x1, b.z0], [b.x1, b.z1], [b.x0, b.z1]];
  const walls = [];
  const add = (ring, isIn) => walls.push({ ring, outside: (x, z) => !isIn(x, z) });
  for (const b of S.blocks) { const ring = !b.style ? groundOutline(b) : rect(b); add(ring, (x, z) => insideRing(x, z, ring)); }
  if (husL) { const ring = rect(husL); add(ring, (x, z) => insideRing(x, z, ring)); }
  for (const b of [...backdrops, backdrops.south].flatMap((g) => g?.userData.buildings ?? [])) {
    if (!b.polygon) continue;
    const outer = b.polygon.slice(0, -1), holes = (b.holes ?? []).map((h) => h.slice(0, -1));
    const isIn = (x, z) => insideRing(x, z, outer) && !holes.some((h) => insideRing(x, z, h));
    for (const ring of [outer, ...holes]) add(ring, isIn);
  }
  const south = (backdrops.south?.userData.trees ?? []).map((t) => ({ x: t.x, z: t.z, r: t.r, y: t.y + t.h * 0.7 }));
  const ground = (x, z) => (z > S.backgroundGround.z1 ? -3.01 : Math.max(groundY(x, z), renderedTerrainY(x, z))); // (southbackdrop.js's far level)
  return buildGroundAO({ trees: [...aoTrees, ...south], walls, ground });
}

/** The surroundings in one synchronous call (tests, tools). */
export function buildSurroundings(opts) {
  const parts = surroundingsParts(opts);
  for (;;) { const r = parts.next(); if (r.done) return r.value; }
}

/** buildSurroundings in parts (#1133): yields a rough share (0–1) between its long synchronous parts (world.js). */
export function* surroundingsParts({ grass, husL = null }) {
  const group = new THREE.Group();
  const historicBrick=brickTexture(),glassMaterial=neighborGlass(),roomGlass=interiorGlass(glassMaterial.clone()); // #2180: the loggia/entrance glass of Hus A–C gets a fake room; the backdrops keep the plain material
  const flat = (geos, color, snow, cls = null) => {
    const mat = color.isMaterial ? color : new THREE.MeshStandardMaterial({ color, roughness: 1 });
    if (snow) registerSnow(mat, snow, cls); // #2176: cls = a ground class: patchy snow instead of one white colour
    const mesh = new THREE.Mesh(mergeGeometries(geos), mat);
    mesh.receiveShadow = true;
    group.add(mesh);
    return mesh;
  };
  // the ground south of Hus L: the raised courtyard on the garage box and the park level around it (the
  // street side north of Hus L is world.js's ground); retaining walls, railings and the garage door
  const southeastCells = lowMemory ? null : [];
  // #1945: the terrain has a grass material of its own (the same look and seasons as `grass`) that also paints the river bed under the water as mud
  const terrain = flat([bedMud(grassUV(terrainGeometry(southeastCells))), bedMud(parkRampFill(renderedTerrainY))], grassMaterial(undefined, MUSSELS.bed), SEASON.snow.ground, 'grass');
  terrain.name = 'site-terrain';
  if (southeastCells) {
    group.add(...terrainCellGroups(terrain, southeastCells));
    terrain.visible = false; // unchanged geometry/object remains available to physical and height queries
  }
  yield 0.05;
  const bw = boxWalls();
  group.userData.opaqueRects=mergeOpaqueRects(bw.opaque); // exact inscribed rectangles of the emitted solid wall faces, including doorway lintels
  const concrete = new THREE.MeshStandardMaterial({ color: 0xb9b4ab, roughness: 0.95, side: THREE.DoubleSide });
  shadeMoss(flat(bw.walls, wetSurface(snowCap(new THREE.MeshStandardMaterial({ map: historicBrick, roughness: 0.95, side: THREE.DoubleSide })), 'brick')), groundY, 'map'); // brick retaining walls (#148); #2122 moss
  const lightRail = wetSurface(snowCap(railMetal(new THREE.MeshStandardMaterial({ color: 0xb9bdbd, metalness: 0.3 }))), 'metal'); // #2089: matt metal; #2123 snow on the top rail and coping
  flat([...bw.rails, ...bw.stairs.rails.map((g) => g.toNonIndexed())].map((g) => { g = g.index ? g.toNonIndexed() : g; g.deleteAttribute('uv'); return g; }), lightRail).name = 'boxRails';
  const boxSlats = new THREE.Mesh(mergeGeometries(bw.slats.map((g) => g.toNonIndexed())), wetSurface(snowCap(railMetal(new THREE.MeshStandardMaterial({ map: railTexture(), alphaTest: 0.5, side: THREE.DoubleSide }))), 'metal'));
  boxSlats.name = 'boxSlats'; group.add(boxSlats);
  shadeMoss(flat(bw.stairs.solid, concrete, SEASON.snow.paving), groundY); // the stairs down to the park level (#148, #254); #2122 moss
  flat(T.stairs.filter((St) => St.walk).map((St) => groundStrip(St.walk.x0, St.walk.x1, St.walk.z0, St.walk.z1, 0.01)), COLORS.paving); // from a stair's foot on
  // collision for the courtyard (world.js keeps those near OUTDOOR): the box edge, and the Å-husen's outer walls (#259)
  // (#355: the outline at the ground — the loggias' parapets / railings stand in the façade line, the entrance recesses
  // are walked into; `recessFloors` gives their floors)
  group.userData.segments = [...bw.segments, ...S.blocks.filter((b) => !b.style).flatMap((b) => {
    const pts = groundOutline(b), loggiaWays = groundWaysIn([b]).filter(w => w.kind === 'loggia');
    return pts.map((p, i) => [...p, ...pts[(i + 1) % pts.length]]).flatMap((sg) => {
      // Hus A's walk-in entrance (#637): the door's opening in the recess's back wall (the door leaf and the sidelight are corehouse.js's)
      const hit = (b.recesses ?? []).map((q) => [q, walkIn(b, q)]).find(([q, W]) => W && (q.face === 'n'
        ? sg[1] === sg[3] && Math.abs(sg[1] - (b.z0 + q.depth)) < 1e-6 && Math.min(sg[0], sg[2]) <= q.a0 + 1e-6 && Math.max(sg[0], sg[2]) >= q.a1 - 1e-6
        : sg[0] === sg[2] && Math.abs(sg[0] - (q.face === 'w' ? b.x0 + q.depth : b.x1 - q.depth)) < 1e-6 && Math.min(sg[1], sg[3]) <= q.a0 + 1e-6 && Math.max(sg[1], sg[3]) >= q.a1 - 1e-6));
      if (!hit) return [sg];
      // … with a closed vestibule behind it (the outdoor collision does not leak into the house; once through, the core's own walls apply)
      const [q, W] = hit, [d0, d1] = W.door, D = DOORWAY_DEPTH, north = q.face === 'n';
      // No closed vestibule behind a basement door: Garage's actual room/collision takes over (#729).
      if (q.basement) { const c=sg[0], lo=Math.min(sg[1],sg[3]), hi=Math.max(sg[1],sg[3]);
        return [[c,lo,c,d0],[c,d1,c,hi]].filter(t=>Math.hypot(t[2]-t[0],t[3]-t[1])>1e-3); }
      const along = north ? [Math.min(sg[0], sg[2]), Math.max(sg[0], sg[2])] : [Math.min(sg[1], sg[3]), Math.max(sg[1], sg[3])], c = north ? sg[1] : sg[0], c2 = north ? c + D : c - D;
      const mk = (a, k, b, l) => (north ? [a, k, b, l] : [k, a, l, b]); // (along, across) → [x, z]
      return [mk(along[0], c, d0, c), mk(d1, c, along[1], c), mk(d0, c, d0, c2), mk(d1, c, d1, c2), mk(d0, c2, d1, c2)].filter((t) => Math.abs(t[2] - t[0]) + Math.abs(t[3] - t[1]) > 1e-3);
    }).flatMap(sg => cutSegmentOpenings(sg, loggiaWays)); // #1430: same exact visual parapet openings, after entrance/vestibule cuts
  })];
  yield 0.1;
  group.userData.upper = bw.upper; // the box's edge over the garage door: only for those up on the courtyard (#357)
  // roads (#257, src/roads.js): rectangles, centre lines with rounded corners, fillets at the junctions
  const gd = T.garageDoor; // + the drive from Karpvägen to the garage door (#254)
  // #1341: the road asphalt and pavements follow the RENDERED terrain where that lies higher than the exact ground (the mesh interpolates linearly between
  // its grid nodes and rose up to 0.24 m through the asphalt on Sankt Lars väg and 0.09 m on Karpvägen: green holes in the road), and far from the block
  // they are cut along the mesh's grid lines like the park paths (#1313; roads.js pathStrip `grid`)
  const roadGround = (x, z) => Math.max(groundY(x, z), renderedTerrainY(x, z)); roadGround.grid = () => renderedTerrainY.grid();
  const asphalt = [...S.roads, { x0: gd.drive, x1: gd.x + 0.05, z0: gd.z0 - 0.5, z1: gd.z1 + 0.5 }].flatMap((r) => r.path ? [addRoadFrame(pathStrip(r, (w) => -w / 2, (w) => w / 2, 0.012, roadGround), r)]
    : (r.fillets ? r.fillets.map((f) => filletGeometry(f, 0.012, groundY)) : [groundStrip(r.x0, r.x1, r.z0, r.z1, 0.012)]).map((g) => addRoadFrame(g, null))); // #2103: lanes per own road only
  flat(asphalt.map(asphaltUV), asphaltMaterial(), 0xd9dfe4, 'asphalt').name = 'site-asphalt'; // ploughed, a little grey; damp (#128)
  // pavements along the roads (left out where they would lie on another road's asphalt: a junction's mouth)
  const pavementClip=(road)=>road.name==='Sankt Lars väg'?c=>roadBridgeSpan(c.reduce((s,p)=>s+p[0],0)/4,c.reduce((s,p)=>s+p[1],0)/4)||c.every(([x,z])=>onRoad(x,z,-.05,road)):true;
  const walks = S.roads.flatMap((r) => (r.walks || []).map((k) => k.side > 0
    ? pathStrip(r, (w) => w / 2, (w) => w / 2 + k.w, 0.008, roadGround, pavementClip(r), undefined, vehicleTrim()) : pathStrip(r, (w) => -w / 2 - k.w, (w) => -w / 2, 0.008, roadGround, pavementClip(r), undefined, vehicleTrim())));
  const sitePaving = flat([...[...S.paving, ...S.basementPaving].map((r) => groundStrip(r.x0, r.x1, r.z0, r.z1, 0.008)), ...walks, ...facadeWalkGeometries(roadGround)], COLORS.paving, SEASON.snow.paving, 'paving');
  wetGround(sitePaving.material, 'paving'); // #2099
  sitePaving.name = 'site-paving';
  yield 0.15;
  group.add(buildRiverBridges(roadGround));
  yield 0.2;
  group.add(buildRiverPark(renderedTerrainY,renderedTerrainY));
  group.add(buildBusStop(renderedTerrainY)); // #1301
  yield 0.25;
  const backdrops = [buildWestBackdrop(renderedTerrainY,{glass:glassMaterial})];
  yield 0.32;
  backdrops.push(buildEastBackdrop(renderedTerrainY,historicBrick,glassMaterial));
  yield 0.39;
  backdrops.push(buildNorthBackdrop(renderedTerrainY,historicBrick));
  yield 0.46;
  group.add(...backdrops);
  group.userData.clocks = backdrops.flatMap(b => b.userData.clocks);
  let south; // the longest part of the startup build in #1133's measurement: in parts too
  for (const parts = southBackdropParts(renderedTerrainY);;) { const r = parts.next(); if (r.done) { south = r.value; break; } yield 0.46 + 0.09 * r.value; }
  group.add(south);
  group.add(buildEdgeBackdrop(renderedTerrainY)); // #1682: the world's edge (fields, road, boxes beyond the terrain rectangle)
  yield 0.55;
  backdrops.south = south;
  southTreeFeet.length = 0;
  // (#1780: with the trunk's foot y and the crown's centre cy / radius r, southbackdrop.js's instances, so squirrels can sit in the big ones)
  const sFoot = (t, kind) => ({ x: t.x, z: t.z, kind, y: t.y, cy: t.y + t.h * 0.7, r: t.r });
  southTreeFeet.push(...(south.userData.trees ?? []).map((t) => sFoot(t, 'tree')), ...(south.userData.bigTrees ?? []).map((t) => sFoot(t, 'big')));
  // Kv. Lunden's own blocks and the old S:t Lars buildings: own façade texture and roof colour each,
  // plus a white cornice under the old roofs (#47)
  const modern = S.blocks.filter((b) => !b.style), oldB = S.blocks.filter((b) => b.style === 'old'), school = S.blocks.filter((b) => b.style === 'school');
  const side = (st) => S.blocks.filter((b) => b.style === st);
  const mesh = (geos, material, snow) => {
    if (!geos.length) { material.dispose(); return; }
    if (snow) registerSnow(material, snow);
    const m = new THREE.Mesh(mergeGeometries(geos), material);
    m.receiveShadow = true;
    group.add(m);return m;
  };
  // #2438: original Unreal architecture policy only; never change the web castShadow flag.
  const architecture = (m, role) => { if (m) m.userData.unrealShadowCaster = role; return m; };
  const lg = loggias(modern); // corner loggias and entrances (#145, #258, #266)
  const details=detailedSiteWindows(modern);group.userData.siteNeighborOpenings=details.list;
  const bodies = modern.map(aHouseParts), grid = bodies.flatMap((p) => p.grid); // #345: listed faces plain, the rest the old grid
  if (grid.length) shadeMoss(architecture(mesh(grid, wetSurface(snowCap(new THREE.MeshStandardMaterial({ map: facadeTexture(), roughness: 0.95 })), 'brick')), 'body'), groundY, 'map'); // #2122: moss low on the north faces
  shadeMoss(architecture(mesh([...bodies.flatMap((p) => p.plain), ...lg.bricks.map((g) => g.index ? g.toNonIndexed() : g)], wetSurface(snowCap(new THREE.MeshStandardMaterial({ map: facadeTexture(true), roughness: 0.95 })), 'brick')), 'body'), groundY, 'map'); // + piers, parapets (#266)
  mesh(modern.flatMap(openingDecals), new THREE.MeshStandardMaterial({ map: openingTexture(), roughness: 0.6, polygonOffset: true, polygonOffsetFactor: -0.5, polygonOffsetUnits: -1 })); // the listed windows (#345)
  // #2095: the white render (walls, slabs) gets the fine render grain and its dirt strips; the window frames stay plain
  const white = wetSurface(snowCap(renderMaterial({ color: O.site.frameColor, roughness: 0.85, side: THREE.DoubleSide })), 'render'); // #2123: snow on slabs, parapets, sills
  shadeMoss(architecture(mesh([...lg.slabs.map((g) => renderUV(g.toNonIndexed())), ...lg.walls.map((g) => renderUV(g.index ? g.toNonIndexed() : g)), ...details.frames.map(g=>plainUV(g.index?g.toNonIndexed():g))], white), 'slab'), groundY, 'bump');
  const railMesh = new THREE.Mesh(mergeGeometries(lg.rails.map((g) => g.toNonIndexed())), wetSurface(snowCap(railMetal(new THREE.MeshStandardMaterial({ map: railTexture(), alphaTest: 0.5, side: THREE.DoubleSide }))), 'metal')); // #2089; #2123
  railMesh.name = 'loggiaRails'; architecture(railMesh, 'rail');
  group.add(railMesh);
  if (lg.plants.length) mesh(lg.plants.map((g) => { g = g.index ? g.toNonIndexed() : g; g.deleteAttribute('uv'); return g; }), new THREE.MeshStandardMaterial({ color: 0x4f7d3a, roughness: 0.9, flatShading: true }));
  const bare = (gs) => gs.map((g) => { g = g.index?g.toNonIndexed():g; g.deleteAttribute('uv'); return g; });
  mesh(bare(lg.frames), new THREE.MeshStandardMaterial({ color: 0x4a5056, roughness: 0.5, metalness: 0.3 })); // anthracite frames (#266)
  // #1078: the loggia doors' wall lights — the glass and the additive wash / pool, switched with Hus L's door lights
  const DL = HUS_L.doorLamp, lampGlass = new THREE.MeshBasicMaterial({ color: HUS_L.facadeGlow.lampOff, toneMapped: false }), glassLit = new THREE.Color(HUS_L.facadeGlow.lampOn), glassOff = new THREE.Color(HUS_L.facadeGlow.lampOff);
  group.userData.wallLampFixtures = lg.lamp.fixtures;
  const lampMesh = mesh(bare(lg.lamp.glow), lampGlass);
  if (lampMesh) lampMesh.name = 'loggiaLampGlass';
  const lampGlows = [[lg.lamp.wash, DL.wash.peak, THREE.FrontSide, 'loggiaLampWash'], [lg.lamp.pool, DL.pool.peak, THREE.DoubleSide, 'loggiaLampPools']].filter(([g]) => g.length).map(([geos, peak, side, name]) => {
    const m = new THREE.Mesh(mergeGeometries(geos), glowMaterial(DL.color));
    Object.assign(m, { name, visible: false, renderOrder: 2 }); m.material.side = side; m.userData.peak = peak;
    group.add(m);
    return m;
  });
  let lampLit = false, lampLevel = 0, lampT = performance.now();
  const updateLoggiaLamps = (night, power) => { // after dusk with a short fade (hysteresis), out in a power cut (#604)
    const now = performance.now(), dt = Math.min(1, (now - lampT) / 1000);
    lampT = now;
    if (!lampLit && night > DL.on && power) lampLit = true; else if (lampLit && (night < DL.off || !power)) lampLit = false;
    for (const m of lampGlows) lampLevel = fadeGlow(m, lampLevel, lampLit, m === lampGlows[0] ? dt : 0, DL.fade, m.userData.peak);
    lampGlass.color.copy(lampLit ? glassLit : glassOff);
  };
  mesh(bare(details.seals),new THREE.MeshStandardMaterial({color:O.gasketColor,roughness:O.gasketRoughness})).name='siteNeighborSeals';
  // The shared glass draw includes three houses and the garage retaining wall. Keep their vertex ranges for the export.
  const glassParts = [...lg.glass, ...details.glass];
  const tinted = paneTints(bare(glassParts), 0xffffff, GLASS_PANES.near, roomsOn ? roomVertex : null);
  const siteGlass = mesh(tinted, roomGlass);
  siteGlass.name = 'siteNeighborGlass';
  const ranges = [];
  let end = 0;
  glassParts.forEach((part, i) => {
    end += tinted[i].attributes.position.count;
    const building = part.userData.building;
    if (ranges.at(-1)?.building === building) ranges.at(-1).end = end;
    else ranges.push({ building, end });
  });
  siteGlass.userData.buildingRanges = ranges;
  mesh(lg.signs, snowCap(new THREE.MeshStandardMaterial({ map: letterTexture(lg.letters), roughness: 0.6 }))); // the house letters
  yield 0.7;
  // low hip roofs of roofing felt (#258; Peab's aerial render, Q&A) over the light metal edge, a few vent hoods along the ridge;
  // #348: each house its own (roofSpec), with the roof box the roof plans draw (in the sheet metal below)
  const roofSteam = group.userData.roofSteam = []; // #2204: only the existing vent hoods emit
  const roofBoxes = [], walk = { surfaces: [...lg.canopies], walls: [] }; // walking up there (#360, src/roofs.js)
  architecture(mesh(modern.flatMap((b) => {
    const R = roofSpec(b), o = R.overhang, eave = R.eave, cx = (b.x0 + b.x1) / 2, cz = (b.z0 + b.z1) / 2, r = rng(Math.round(b.x0 * 7 + b.z0 * 13));
    const hx = (b.x1 - b.x0) / 2 + o, hz = (b.z1 - b.z0) / 2 + o, k = R.rise / Math.min(hx, hz);
    const roofY = (x, z) => eave + k * Math.min(hx - Math.abs(x - cx), hz - Math.abs(z - cz)); // on the hip roof
    walk.surfaces.push({ id: `roof-${b.name}`, name: `${b.name}s tak`, x0: b.x0 - o, x1: b.x1 + o, z0: b.z0 - o, z1: b.z1 + o, y: roofY }); // you stand on the slope
    loggiaWalk(b, eave, walk); // its façades (a fall past them stays outside) with the loggias open, their floors walkable (#1471)
    if (R.box) { // from the eave line up to `h` over the highest point of the roof under it
      const B = R.box, hi = roofY(THREE.MathUtils.clamp(cx, B.x0, B.x1), THREE.MathUtils.clamp(cz, B.z0, B.z1)); // its point nearest the ridge
      roofBoxes.push(new THREE.BoxGeometry(B.x1 - B.x0, hi + B.h - eave, B.z1 - B.z0).translate((B.x0 + B.x1) / 2, (eave + hi + B.h) / 2, (B.z0 + B.z1) / 2));
      walk.surfaces.push({ id: `roof-${b.name}`, name: `${b.name}s tak`, x0: B.x0, x1: B.x1, z0: B.z0, z1: B.z1, y: hi + B.h });
      wallRect(walk.walls, B.x0, B.x1, B.z0, B.z1, eave, hi + B.h);
    }
    const geos = [hipRoof(b)];
    for (let i = 0; i < 5; i++) {
      const s2 = 0.6 + r() * 0.9, hgt = 0.5 + r() * 0.7, x = cx + (r() - 0.5) * 3, z = cz + (r() - 0.5) * Math.max(2, 2 * (hz - hx) + 2);
      const d2 = s2 * (0.7 + r() * 0.6), vy = roofY(x, z) - 0.15 + hgt;
      geos.push(new THREE.BoxGeometry(s2, hgt, d2).translate(x, vy - hgt / 2, z).toNonIndexed());
      roofSteam.push([x, vy, z]); // #2204: the actual hood top; same seeded geometry
      walk.surfaces.push({ id: `roof-${b.name}`, name: `${b.name}s tak`, x0: x - s2 / 2, x1: x + s2 / 2, z0: z - d2 / 2, z1: z + d2 / 2, y: vy }); // a vent hood: in the way, or climbed
      wallRect(walk.walls, x - s2 / 2, x + s2 / 2, z - d2 / 2, z + d2 / 2, eave, vy);
    }
    return geos.map((g) => roofUV(g, 'felt')); // #2088: roofing-felt strips down each hip's fall line (shared roof map)
  }), frost(wetSurface(new THREE.MeshStandardMaterial({ map: roofMap(), color: roofColor(0x6d7175), roughness: 0.9, side: THREE.DoubleSide }), 'roof'), 'roof'), SEASON.snow.roof), 'roof'); // #2175
  // details (#109, #146): a light grey metal edge round the flat roofs, grey downpipes at the corners and every ~12 m
  mesh(modern.map((b) => { // #348: as far out as the house's eaves, its top at the eave line
    const R = roofSpec(b), o = R.overhang, d = R.edge + 0.1;
    return new THREE.BoxGeometry(b.x1 - b.x0 + 2 * o, d, b.z1 - b.z0 + 2 * o).translate((b.x0 + b.x1) / 2, R.eave - 0.01 - d / 2, (b.z0 + b.z1) / 2);
  }).concat(lg.metal, roofBoxes), wetSurface(snowCap(new THREE.MeshStandardMaterial({ color: 0xc7cacb, roughness: 0.45, metalness: 0.2 })), 'metal')); // light grey sheet metal (#146); #2123 snow on its tops
  for (const b of S.blocks) if (b.style) addSurroundingRoofWalk(b, walk); // all surrounding buildings (#1274)
  const G = S.school?.greenhouse;
  if (G) {
    const gcz = (G.z0 + G.z1) / 2, halfGz = (G.z1 - G.z0) / 2;
    walk.surfaces.push({ id: 'greenhouse', name: 'Växthusets tak', x0: G.x0, x1: G.x1, z0: G.z0, z1: G.z1, y: (x, z) => G.h + G.ridge * Math.max(0, 1 - Math.abs(z - gcz) / halfGz) });
    wallRect(walk.walls, G.x0, G.x1, G.z0, G.z1, -10, G.h);
  }
  const SWP = schoolWallPlan();
  if (SWP) { // the wall's top (and the shelter's gable / back wall) and the shelter's flat roof (#1534) can be walked aloft
    for (const r of SWP.rects) {
      walk.surfaces.push({ id: 'school-wall', name: 'Skolmuren', x0: r.x0, x1: r.x1, z0: r.z0, z1: r.z1, y: SWP.h + 0.06 });
      wallRect(walk.walls, r.x0, r.x1, r.z0, r.z1, -10, SWP.h + 0.06);
    }
    const R = SWP.shelter?.roof, P = SWP.shelter?.post;
    if (R) {
      walk.surfaces.push({ id: 'school-shelter', name: 'Busskurens tak', x0: R.x0, x1: R.x1, z0: R.z0, z1: R.z1, y: R.y1 });
      wallRect(walk.walls, R.x0, R.x1, R.z0, R.z1, R.y0 - 0.12, R.y1);
      wallRect(walk.walls, P.x - P.s / 2, P.x + P.s / 2, P.z - P.s / 2, P.z + P.s / 2, -10, R.y0);
    }
  }
  const roofWalk = buildingRoofWalk([...backdrops, backdrops.south].flatMap((g) => g?.userData.buildings ?? [])); // every mapped building's roof and walls (#1294)
  walk.surfaces.push(...roofWalk.surfaces); walk.walls.push(...roofWalk.walls);
  group.userData.walk = walk;
  const pipes = [];
  for (const b of modern) {
    const h = b.storeys * S.storey, y = b.base + h / 2;
    for (const [x, z] of [[b.x0, b.z0], [b.x1, b.z0], [b.x1, b.z1], [b.x0, b.z1]]) pipes.push(new THREE.CylinderGeometry(0.05, 0.05, h, 6).translate(x + Math.sign((b.x0 + b.x1) / 2 - x) * 0.35, y, z + Math.sign((b.z0 + b.z1) / 2 - z) * -0.07));
    // (none in front of a loggia or a recess, #258)
    for (const [z, sgn, f] of [[b.z0, -1, 'n'], [b.z1, 1, 's']]) for (let x = b.x0 + 12; x < b.x1 - 4; x += 12) if (!inCut(b, f, x - 0.1, x + 0.1)) pipes.push(new THREE.CylinderGeometry(0.05, 0.05, h, 6).translate(x, y, z + sgn * 0.07));
    for (const [x, sgn, f] of [[b.x0, -1, 'w'], [b.x1, 1, 'e']]) for (let z = b.z0 + 12; z < b.z1 - 4; z += 12) if (!inCut(b, f, z - 0.1, z + 0.1)) pipes.push(new THREE.CylinderGeometry(0.05, 0.05, h, 6).translate(x + sgn * 0.07, y, z));
  }
  mesh(pipes, new THREE.MeshStandardMaterial({ color: 0x8f9396, roughness: 0.5, metalness: 0.3 }));
  if (school.length || S.east) { // the school across the street, its wall and greenhouse (#126)
    const white = new THREE.MeshStandardMaterial({ color: 0xf1eee6, roughness: 0.8 });
    if(school.length){mesh(school.map(block), new THREE.MeshStandardMaterial({ map: schoolFacadeTexture(), roughness: 0.95 }));
    mesh(school.map((b) => roofUV(roof(b))), new THREE.MeshStandardMaterial({ map: roofMap(), color: roofColor(0x5c6369), roughness: 0.5, metalness: 0.15, side: THREE.DoubleSide }), SEASON.snow.roof);
    mesh(school.flatMap((b) => [...quoins(b, S.school.storey), new THREE.BoxGeometry(b.x1 - b.x0 + 0.36, 0.32, b.z1 - b.z0 + 0.36)
      .translate((b.x0 + b.x1) / 2, b.base + S.school.storey - 0.16, (b.z0 + b.z1) / 2)]), white); // quoins + cornice
    }
    const sg = schoolGrounds();
    mesh(sg.wall, new THREE.MeshStandardMaterial({ map: historicBrick, roughness: 0.95 }));
    mesh(sg.coping, new THREE.MeshStandardMaterial({ color: 0x1f2124, roughness: 0.5, metalness: 0.3 }), SEASON.snow.roof);
    const schoolFrames = mesh(sg.frame, new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.6, metalness: 0.2 }));
    if (schoolFrames) schoolFrames.userData.unrealRestFamily = 'school-wall-bench';
    if (sg.timber.length) mesh(sg.timber, new THREE.MeshStandardMaterial({ color: 0x4a443d, roughness: 0.9 }), SEASON.snow.roof); // #1702: the shelter's roof, one extra draw call
    const glassMat = new THREE.MeshStandardMaterial({ color: 0xdfe8ec, roughness: 0.05, transparent: true, opacity: 0.35, depthWrite: false, side: THREE.DoubleSide });
    const gm = new THREE.Mesh(mergeGeometries(sg.panes), glassMat);
    group.add(gm);
  }
  const hc = hepcat();
  if (hc) { // HepCat Store (#127, rebuilt from the photos in #1533: src/hepcat.js) and the long brick building behind it
    const metal = new THREE.MeshStandardMaterial({ map: roofMap(), color: roofColor(0x2c3034), roughness: 0.6, metalness: 0.1, side: THREE.DoubleSide }); // black standing seam (#1533)
    const skirts = [...side('hepcat'), ...side('hepcatWhite')].map(plinth).filter(Boolean).map(hepcatStone); // stone down the slope (#142)
    mesh([hc.walls, ...skirts], new THREE.MeshStandardMaterial({ map: hepcatTexture(), roughness: 0.95 })).name = 'hepcat-walls';
    mesh(side('longhouse').map(block), new THREE.MeshStandardMaterial({ map: sideFacadeTexture('longhouse'), roughness: 0.95 }));
    mesh([hc.roof, ...side('longhouse').map(roof), ...dormers(side('longhouse'))].map((g) => roofUV(g)), metal, SEASON.snow.roof).name = 'hepcat-roof';
    mesh(hc.dark, new THREE.MeshStandardMaterial({ color: 0x2a2b2d, roughness: 0.8 })).name = 'hepcat-dark';
  }
  if (oldB.length) {
    mesh(oldB.map(block), new THREE.MeshStandardMaterial({ map: oldFacadeTexture(), roughness: 0.95 }));
    mesh(oldB.map((b) => roofUV(roof(b))), new THREE.MeshStandardMaterial({ map: roofMap(), color: roofColor(0x33383c), roughness: 0.7, metalness: 0.15, side: THREE.DoubleSide }), SEASON.snow.roof);
    mesh(oldB.map((b) => {
      const h = b.base + b.storeys * S.old.storey, o = 0.18;
      const g = new THREE.BoxGeometry(b.x1 - b.x0 + 2 * o, 0.32, b.z1 - b.z0 + 2 * o);
      return g.translate((b.x0 + b.x1) / 2, h - 0.16, (b.z0 + b.z1) / 2);
    }), new THREE.MeshStandardMaterial({ color: 0xf1eee6, roughness: 0.8 }));
  }
  // blocks on the slope south of Hus L stand on a plinth down to the ground (#142)
  const plinths = S.blocks.filter((b) => !(/^hepcat/.test(b.style) && hepcat())).map(plinth).filter(Boolean); // (HepCat: stone, #1533)
  if (plinths.length) shadeMoss(mesh(plinths, new THREE.MeshStandardMaterial({ color: 0x6e3326, roughness: 0.95 })), groundY); // #2122 moss
  yield 0.8;
  group.add(...trees(rng(3)));
  yield 0.85;
  group.add(siteGroundAO(backdrops, husL)); // distant ground shadows under the trees and along the wall feet (#1079)
  yield 0.9;
  const windows = buildWindowLights(details.list), street = buildStreet(groundY, lampGroundY, treeFeet); // #1363: path poles/pools follow actual terrain
  group.add(windows.object, ...(windows.spill ? [windows.spill] : []), street.object, buildStreetSigns(groundY)); // + street name signs at the junctions (#583)
  group.userData.streetLamps = street.lamps; // #2039: the avatars' lamp light
  group.userData.windows = { object: windows.object, habits: windows.habits, plainGlazing: windows.plainGlazing, update(hour, night, power = true) { for (const b of backdrops) b.userData.updateClocks(hour); windows.update(hour, night, power); updateLoggiaLamps(night, power); street.update(night);setRoomNight(night);glassMaterial.envMapIntensity=roomGlass.envMapIntensity=THREE.MathUtils.lerp(O.reflectionDay,O.reflectionNight,night); } };
  return group;
}
