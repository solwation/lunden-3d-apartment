import { createStartupPointCache } from './startupcache.js';
import * as THREE from 'three';
import { riverSurface, addRiverFlow } from './riversurface.js';
import {mergeGeometries} from 'three/addons/utils/BufferGeometryUtils.js';
import {SITE, COLORS, ELEVATION} from './config.js';
import {pathStrip} from './roads.js';
import {bridgeConcreteUV,bridgeConcreteMaterial} from './bridgeconcrete.js';
const B=SITE.bridges,R=SITE.river;
// #1814: append only; the historical source/station indices and bridge fall anchor stay unchanged.
export const riverPath=R.path.concat(R.downstream?.path??[]);
// The river is static. Build once in station order so equal distances still pick
// the earlier segment. The optional upstream join ends at station zero.
const segments = [];
let chainage = 0;
for (let i = R.upstream?.boundary ? 0 : 1; i < riverPath.length; i++) {
 const [a, b] = i ? riverPath[i - 1] : R.upstream.boundary;
 const dx = riverPath[i][0] - a, dz = riverPath[i][1] - b;
 const len = Math.hypot(dx, dz);
 segments.push({ i, a, b, dx, dz, len, len2: len * len, along: chainage });
 if (i) chainage += len;
}
export const bridgeRecords=['road','gc'].map(kind=>{
 const s=B[kind],[a,b]=s.ends,full=Math.hypot(b[0]-a[0],b[1]-a[1]),len=s.length??full;
 const ext=kind==='road'?B.roadDeck.eastWalk.w+B.roadDeck.edge.out:0; // #1704: the road slab's extra width on the east (+x mesh) side
 const extW=kind==='road'?B.roadDeck.westFill.w:0; // #1704: closes the gap to the GC bridge on the west (-x mesh) side
 return {kind,...s,ext,extW,x:(a[0]+b[0])/2,z:(a[1]+b[1])/2,dx:(b[0]-a[0])/full,dz:(b[1]-a[1])/full,len,full};
});
// local() across-coordinate b is the mesh's x mirrored (b = -x), so the east extension lies at b < 0.
const inSlab=(r,b)=>b<=r.width/2+r.extW&&b>=-(r.width/2+r.ext);
const local=(r,x,z)=>[(x-r.x)*r.dx+(z-r.z)*r.dz,-(x-r.x)*r.dz+(z-r.z)*r.dx];
export function deckAt(x,z){return bridgeRecords.some(r=>{const[a,b]=local(r,x,z);return Math.abs(a)<=(r.full??r.len)/2&&inSlab(r,b)})?B.deckY:null;}
/** The underside of the deck over (x, z) (each bridge has its own slab thickness: road .45, GC .18, #1289), else null. */
export function deckUnderAt(x,z){const r=bridgeRecords.find(r=>{const[a,b]=local(r,x,z);return Math.abs(a)<=r.len/2&&inSlab(r,b)});return r?B.deckY-r.slab:null;}
export function roadBridgeSpan(x,z){const r=bridgeRecords[0];return Math.abs(local(r,x,z)[0])<=r.len/2;}
/** Nearest sourced river segment, with interpolated visual width/bank estimates. */
// #1358: riverAt runs several times per groundY/water query (thousands per walking frame), so the scan allocates nothing, only builds
// the result for the winning segment, and the last answer is reused (the same point is asked repeatedly within a step). Same values as before.
const riverBuildCache = createStartupPointCache('river', { clone: r => ({ ...r }) });
let lastX=NaN,lastZ=NaN,lastR=null;
export function riverAt(x,z){
 if(x===lastX&&z===lastZ)return lastR;
 const result=riverBuildCache.read(x,z,rawRiverAt);
 lastX=x;lastZ=z;lastR=result;return result; }
function rawRiverAt(x,z){
 if(x===lastX&&z===lastZ)return lastR;
 let winner, t = 0, distance = Infinity;
 for (let k = 0; k < segments.length; k++) {
  const seg = segments[k], x0 = x - seg.a, z0 = z - seg.b;
  const u = Math.max(0, Math.min(1, (x0 * seg.dx + z0 * seg.dz) / seg.len2));
  const rx = x0 - u * seg.dx, rz = z0 - u * seg.dz;
  // Either component alone bounds the distance from below. Keep Math.hypot
  // for every viable candidate, including ties at the joins.
  if (Math.abs(rx) > distance || Math.abs(rz) > distance) continue;
  const d = Math.hypot(rx, rz);
  if (d < distance || seg.i === 0) { distance = d; winner = seg; t = u; }
 }
 if (!winner) return {distance: Infinity};
 const {i, a, b, dx, dz, len, along} = winner;
 const interp = (values, fallback) => {
  if (!values) return fallback;
  if (!i) return values[0] ?? fallback;
  const left = values[Math.min(i - 1, values.length - 1)], right = values[Math.min(i, values.length - 1)];
  return left + (right - left) * t;
 };
 const best = {distance, x: a + t * dx, z: b + t * dz, nx: -dz / len, nz: dx / len,
  width: interp(R.widths, R.width), valley: interp(i ? R.valleyWidths ?? R.widths : R.valleyWidths, R.width),
  bank: interp(R.banks, R.bank) * (R.bankScale ?? 1), segment: i, t,
  along: i ? along + len * t : (t - 1) * len};
 lastX=x;lastZ=z;lastR=best;return best;}
export function riverDistance(x,z){return riverAt(x,z).distance;}
/** #1790: (x, z) north of z 60 that still belongs to the river: the upstream stretch's corridor east of its valley opening
 * (SITE.river.upstream.open[0]), within the protected river distance. The z 60 guards (splash, slide) use it to cover that stretch too. */
export function upstreamRiverZone(x,z){const U=R.upstream;return !!U&&x>U.open[0]&&riverAt(x,z).distance<ELEVATION.river[0];}
// #1350: a relative interpretation of ground data; preserve the road crossing's existing vertical datum.
const fallAnchor=riverAt(bridgeRecords[0].x,bridgeRecords[0].z).along;
const fall=r=>-(r.along-fallAnchor)*(R.fall?.perM??0);
export const riverFallAt=(x,z)=>fall(riverAt(x,z));
export const waterYAt=(x,z,r=riverAt(x,z))=>B.waterY+fall(r);
export const shoreYAt=(x,z)=>(B.shoreY??-5.5)+riverFallAt(x,z);
/** Retained for interface compatibility (#1285). */
export function underpassCut(x,z){return 0;}
export const underpassAt=(x,z)=>deckAt(x,z)!==null;
/** Rectangles [cx, cz, hx, hz, dx, dz] (centre, half extents along/across the bridge, its direction) of the road bridge's piers, for collision under the deck. */
export function pierBoxes(){const out=[];for(const r of bridgeRecords)if(r.kind==='road')for(const z of [-r.len/3,0,r.len/3])for(const side of [-1,1]){
 const lx=side*r.width*.29,wx=r.x+lx*r.dz+z*r.dx,wz=r.z-lx*r.dx+z*r.dz;out.push({x:wx,z:wz,half:r.pier/2+(B.underpass?.pier??B.pierMargin??.2),dx:r.dx,dz:r.dz});}return out;}
/** #1285/#1350: channel, shore and floodplain follow the same relative longitudinal grade.
 * The bank cross-section remains a visual estimate; its outer grade blends into the existing terrain within ELEVATION.river[0]. */
export function riverGround(x,z,base){
 const r=riverAt(x,z),w2=r.width/2,d=r.distance,dy=fall(r),bedY=B.bedY+dy,shoreY=(B.shoreY??-5.5)+dy,bankSlope=Math.min(r.bank*.4,2.5),shoreSpan=B.shoreSpan??7.5,valleySpan=B.valleySpan??8.5;
 const sm=t=>t*t*(3-2*t);
 // #1944: a deeper pool down the middle of the channel (B.pool m at the centre line, eased to the old flat bed level at width/2), so a diver has room;
 // the bed's edge, the banks and the water line are where they were.
 if(d<=w2)return bedY-(B.pool??0)*sm(1-d/w2);
 if(d<w2+bankSlope){const u=sm((d-w2)/bankSlope);return bedY+(shoreY-bedY)*u;}
 // #1531: the shore flat and valley keep the #533 footprint (valleyWidths) where the open channel was narrowed after the photo,
 // so the walking shore, the paths and piers under the bridges stay where they were; only the margin between channel and shore widens.
 const shoreEnd=Math.max(w2,r.valley/2)+bankSlope+shoreSpan;
 if(d<shoreEnd)return shoreY;
 if(d<shoreEnd+valleySpan){const u=sm((d-shoreEnd)/valleySpan);return shoreY+(base+dy-shoreY)*u;}
 // Fade the floodplain's relative grade back into the existing terrain inside its protected river corridor.
 const end=shoreEnd+valleySpan,reach=Math.max(end+1e-3,ELEVATION.river[0]),u=Math.max(0,Math.min(1,(d-end)/(reach-end)));
 return base+dy*(1-sm(u));}

/** #1530: the road bridge's photo-based cross-section (SITE.bridges.roadDeck, all *guess*), built in the bridge's local frame
 * (x across, +x = model east; z along). Only the existing concrete/steel/asphalt batches are used; colours are vertex colours. */
function roadDeckParts(r,y,box,beam,slats){
 const D=B.roadDeck,C=D.colors,w=r.width/2,L=r.len,e=D.edge,P=D.parapet,Q=D.plate,G=D.guard;
 // Edge beams (kantbalkar): from the slab's underside (clearance unchanged) to e.up above the deck, slightly proud of the slab.
 box('concrete',e.w+e.out,r.slab+e.up,L,w-e.w+(e.w+e.out)/2,y-r.slab+(r.slab+e.up)/2,0); // inner east edge beam (#1704: none on the west, the footway runs on to the GC bridge)
 // West: verge with guard rail, granite kerb, raised footway (top D.walk.h over the deck).
 const walkIn=-w+e.w+D.walk.w,kerbIn=walkIn+D.kerb.w,verge=kerbIn+D.verge;
 box('asphalt',D.walk.w,D.walk.h,L,-w+e.w+D.walk.w/2,y+D.walk.h/2,0);
 box('concrete',D.kerb.w,D.kerb.h,L,walkIn+D.kerb.w/2,y+D.kerb.h/2,0,C.granite);
 box('concrete',D.kerb.w,D.kerb.h,L,w-e.w-D.kerb.w/2,y+D.kerb.h/2,0,C.granite); // east kerb at the carriageway edge
 // Guard rails (vägräcke): a flat beam facing the carriageway on posts, west on the verge, east inside the kerb.
 for(const gx of [verge-G.gap,w-e.w-D.kerb.w-G.gap]){const s=Math.sign(gx),face=gx-s*(G.post/2+G.t/2);
  box('steel',G.t,G.beam,L,face,y+G.h-G.beam/2,0,C.galv);
  for(let z=-L/2+.4;z<=L/2-.4+1e-6;z+=G.step)beam('steel',[gx,y,z],[gx,y+G.h,z],G.post,C.galv,true);}
 // West parapet.
 const parapet=(px,base=y+e.up)=>{ // photo close-up: posts, a wide flat top rail, mid/bottom rails, X braces per bay and close vertical bars (centred at x = px)
 const n=Math.max(1,Math.round(L/P.bay)),bay=L/n;
 box('steel',P.top[0],P.top[1],L,px,y+P.h-P.top[1]/2,0,C.green);
 for(const h of [P.h-P.mid,P.low])box('steel',.05,.035,L,px,y+h,0,C.green);
 for(let i=0;i<=n;i++){const z=-L/2+i*bay;beam('steel',[px,base,z],[px,y+P.h-P.top[1],z],P.post,C.green,true);
  if(i<n)for(const k of [0,1])beam('steel',[px+(k?.01:-.01),base,z+(k?bay:0)],[px+(k?.01:-.01),y+P.h-P.top[1],z+(k?0:bay)],P.brace[0],C.green,true,P.brace[1]);}
 slats(px,y+P.low,y+P.h-P.mid,-L/2,L/2,P.slatStep,P.slat,C.green);
};
 box('asphalt',D.westFill.w+e.w,D.walk.h,L,-w+(e.w-D.westFill.w)/2,y+D.walk.h/2,0); // #1704: footway continues over the former west edge beam to the GC bridge (no parapet any more)
 // East (#1704): raised G/C path outside the guard rail on the slab's extension, an outer edge beam and the same green parapet as the west.
 const xe=w+r.ext; // outer edge of the slab
 box('asphalt',r.ext-e.out,D.eastWalk.h,L,w+e.out+(r.ext-e.out)/2,y+D.eastWalk.h/2,0);
 box('concrete',e.w+e.out,r.slab+e.up,L,xe-(e.w+e.out)/2,y-r.slab+(r.slab+e.up)/2,0);
 parapet(xe-P.inset-e.out);
 // #1730: the tall green slatted rail between the guard rail and the G/C path on BOTH sides (photo vagbron-gc-bana-bada-sidor.jpg), same profile as the outer one.
 parapet(kerbIn+D.inner.west,y+D.walk.h); // west: behind the guard rail, on the raised footway
 parapet(w+D.inner.east); // east: on the inner edge beam, between kerb and G/C path
}

/** Two background bridges, merged by material, independent of the walking boundary. No new lights or render passes. */
export function buildRiverBridges(approachGround=()=>B.deckY){
 const group=new THREE.Group();group.name='river-bridges';const parts={concrete:[],steel:[],asphalt:[],water:[]};
 // Concrete and steel carry vertex colours (#1530: kerbs, green/black/galvanised steel) so they stay one batch each.
 const base={concrete:0xaaa79e,steel:0x575f5b},col=new THREE.Color();
 const add=(kind,g,hex)=>{if(g.index)g=g.toNonIndexed();if(base[kind]!==undefined){col.setHex(hex??base[kind]);const n=g.attributes.position.count,a=new Float32Array(n*3);for(let i=0;i<n;i++)a.set([col.r,col.g,col.b],i*3);g.setAttribute('color',new THREE.BufferAttribute(a,3));}parts[kind].push(g);};
 const box=(kind,w,h,d,x,y,z,hex)=>{const g=new THREE.BoxGeometry(w,h,d).translate(x,y,z);if(kind==='concrete')bridgeConcreteUV(g,hex===B.roadDeck.colors.granite);add(kind,g,hex);};
 // `open` drops the two end caps (hidden against rails/deck) to save triangles; `depth` makes a flat bar.
 const beam=(kind,a,b,size,hex,open=false,depth=size)=>{const start=new THREE.Vector3(...a),end=new THREE.Vector3(...b),v=end.clone().sub(start);let g=new THREE.BoxGeometry(depth,v.length(),size);
  if(open){g=g.toNonIndexed();for(const k of Object.keys(g.attributes)){const at=g.attributes[k],s=at.itemSize;g.setAttribute(k,new THREE.BufferAttribute(new Float32Array([...at.array.slice(0,12*s),...at.array.slice(24*s)]),s));}}
  g.applyQuaternion(new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0,1,0),v.normalize()));g.translate(...start.add(end).multiplyScalar(.5).toArray());add(kind,g,hex);};
 // Close vertical bars as one geometry: only the two broad faces of each flat bar (4 triangles), seen from road and river.
 const slats=(x,y0,y1,z0,z1,step,[wd,th],hex)=>{const pos=[],nor=[],uv=[];
  for(let z=z0+step/2;z<z1;z+=step)for(const s of [-1,1]){const fx=x+s*th/2,a=z-wd/2,b=z+wd/2,q=s<0?[[a,y0],[b,y0],[b,y1],[a,y0],[b,y1],[a,y1]]:[[a,y0],[b,y1],[b,y0],[a,y0],[a,y1],[b,y1]];
   for(const[zz,yy]of q){pos.push(fx,yy,zz);nor.push(s,0,0);uv.push(0,0);}}
  const g=new THREE.BufferGeometry();g.setAttribute('position',new THREE.Float32BufferAttribute(pos,3));g.setAttribute('normal',new THREE.Float32BufferAttribute(nor,3));g.setAttribute('uv',new THREE.Float32BufferAttribute(uv,2));add('steel',g,hex);};
 for(const r of bridgeRecords){const before=Object.fromEntries(Object.entries(parts).map(([k,v])=>[k,v.length])),y=B.deckY;
  // Construct along local +z then rotate into the registered centreline.
  box('concrete',r.width,r.slab,r.len,0,y-r.slab/2,0);
  box('asphalt',r.width-.3,.035,r.len,0,y+.005,0);
  if(r.extW)box('concrete',r.extW,r.slab,r.len,-r.width/2-r.extW/2,y-r.slab/2,0); // #1704: west gap fill (under the footway's level)
  if(r.ext)box('concrete',r.ext,r.slab,r.len,r.width/2+r.ext/2,y-r.slab/2,0); // #1704: east G/C path slab
  if(r.kind==='gc'){const railY=y+r.truss,w=r.width/2-.05,c=B.roadDeck.colors.gcSteel;
   for(const side of [-1]){ // #1704: only the outer (west) truss; the east side joins the road's footway as one path
    beam('steel',[side*w,railY,-r.len/2],[side*w,railY,r.len/2],r.steel,c);
    beam('steel',[side*w,y+.12,-r.len/2],[side*w,y+.12,r.len/2],r.steel,c);
    for(let i=0;i<=r.panels;i++){const z=-r.len/2+i*r.len/r.panels;beam('steel',[side*w,y+.12,z],[side*w,railY,z],r.steel,c);
     if(i<r.panels)beam('steel',[side*w,i%2?railY:y+.12,z],[side*w,i%2?y+.12:railY,z+r.len/r.panels],r.steel,c);}
    for(let z=-r.len/2;z<r.len/2;z+=B.railStep)beam('steel',[side*w,y+.15,z],[side*w,y+B.rail,z],B.post*.55,c);
   }
  }else roadDeckParts(r,y,box,beam,slats);
  for(const end of [-1,1])box('concrete',r.width+.6+r.ext,y-B.bedY,1.25,r.ext/2,(y+B.bedY)/2,end*r.len/2);
  if(r.kind==='road')for(const z of [-r.len/3,0,r.len/3])for(const side of [-1,1]){
   const x=side*r.width*.29,bed=B.bedY-(B.pool??0);box('concrete',r.pier,y-r.slab-bed,r.pier,x,(y-r.slab+bed)/2,z); // (#1944: down to the pool's deepest bed)
   box('concrete',r.foot,.45,r.foot,x,bed+.225,z);
  }
  const matrix=new THREE.Matrix4().makeRotationY(Math.atan2(r.dx,r.dz)).setPosition(r.x,0,r.z);
  for(const[k,v]of Object.entries(parts))for(let i=before[k];i<v.length;i++)v[i].applyMatrix4(matrix);
 }
 const gc=bridgeRecords[1],ends=[-1,1].map(s=>[gc.x+gc.dx*gc.len/2*s,gc.z+gc.dz*gc.len/2*s]);
 for(let i=0;i<2;i++){const[x,z]=ends[i],sign=i===0?-1:1;parts.asphalt.push(pathStrip({path:[[x,z],[x+.8,z+sign*B.approach],[20,z+sign*B.approach*1.6]],w:B.gc.width},w=>-w/2,w=>w/2,.025,approachGround));}
 // #1704: the east G/C path continues past both bridge ends as an approach strip (same asphalt batch, straight on along the road), so it meets the ground/paths
 // like the GC bridge's approaches do; its width/centre follow the raised path on the slab.
 {const r=bridgeRecords[0],D=B.roadDeck,mx=r.width/2+(r.ext+D.edge.out)/2;
  for(const sign of [-1,1]){const ex=r.x+r.dz*mx+r.dx*r.len/2*sign,ez=r.z-r.dx*mx+r.dz*r.len/2*sign;
   parts.asphalt.push(pathStrip({path:[[ex,ez],[ex+r.dx*sign*B.approach,ez+r.dz*sign*B.approach]],w:r.ext-D.edge.out},w=>-w/2,w=>w/2,.025,approachGround));}}
 // #1684: the water ribbon runs under the whole bank slope (the same span riverGround uses, per vertex), so the visible shoreline is where the sloping
 // bank meets the water line, not a hard-edged sheet floating over a strip of bank below the water line. The bank above it hides the extra width.
 const value=(a,i,fallback)=>a?a[Math.min(i,a.length-1)]:fallback,slope=i=>Math.min(value(R.banks,i,R.bank)*(R.bankScale??1)*.4,2.5),widths=riverPath.map((_,i)=>value(R.widths,i,R.width)+2*slope(i));
 // The old eastern source vertex sits 6.5 m inside the terrain; overlap the continuation at the exact boundary.
 const [east,z]=R.upstream.boundary;
 parts.water.push(addRiverFlow(pathStrip({path:[[east,z],...riverPath],w:[widths[0],...widths]},w=>-w/2,w=>w/2,0,waterYAt),riverAt)); // (#2186: the river frame for the drifting ripples and the bank shading)
 // (#1944: the water is drawn from both sides, so a diver looking up sees the surface, not the sky through it; opaque, still one draw call)
 const mats={concrete:bridgeConcreteMaterial(),steel:new THREE.MeshStandardMaterial({color:0xffffff,vertexColors:true,metalness:.45,roughness:.55}),asphalt:new THREE.MeshStandardMaterial({color:COLORS.asphalt,roughness:.85}),water:riverSurface(new THREE.MeshStandardMaterial({color:COLORS.water,roughness:.15,metalness:.2,side:THREE.DoubleSide}),null,{flow:true})};
 for(const[k,list]of Object.entries(parts)){const geo=mergeGeometries(list.map(g=>g.index?g.toNonIndexed():g));const mesh=new THREE.Mesh(geo,mats[k]);mesh.name=`bridges-${k}`;mesh.castShadow=k!=='water';mesh.receiveShadow=true;group.add(mesh);list.forEach(g=>g.dispose());}
 group.userData.records=bridgeRecords;return group;
}
