import { snowLies } from './snowcover.js';
import * as THREE from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { SITE, SEASON, DECAL_OFFSET, PARKING_LOT, GLASS_PANES } from './config.js';
import { pathStrip, onRoad, onWalk, cutAtTerrain, vehicleTrim, isVehicleWay } from './roads.js';
import { registerSnow, registerSeasonal } from './seasons.js';
import { buildSchoolFacade, schoolTextures, schoolRoofTint, SCHOOL_ROOF_LEVEL } from './schoolfacade.js';
import { buildCampusFacade } from './campusfacades.js';
import { TowerClock } from './towerclock.js';
import { lowMemory } from './lowmemory.js';
import { BatchLod } from './lod.js';
import { parkingLots, onEastRoad, onEastBuildingAt } from './parkinglayout.js';
import { buildKarpFacade, karpBrickTexture } from './karpfacade.js';
import { buildRealgym20 } from './realgym20.js';
import { buildNordicGym } from './nordicgym.js';
import { buildNordicGymSign } from './nordicgymsign.js';
import { schoolyardParts } from './schoolyard.js';
import { grassMaterial, grassUV } from './grass.js';
import { paneTints } from './glasspanes.js';
import { wetGround } from './wetground.js';
import { roofMap, roofColor, roofUV } from './roofsurface.js';
const W=SITE.west;
const PAVE_MESH=4, PAVE_LIFT=.03; // m: #1305, paved/gravel polygons (school yards, squares) are cut into triangles no longer than PAVE_MESH and lie PAVE_LIFT higher, so they stay on the sloping terrain whose own triangles differ (*guess*)
const PAVE_CUT=100; // m: #1310, with the terrain's grid the paving is cut along the terrain's own lines (cutAtTerrain) instead of into PAVE_MESH triangles: it lies on the ground exactly and needs far fewer triangles
const ring=p=>(p[0][0]===p[p.length-1][0]&&p[0][1]===p[p.length-1][1]?p.slice(0,-1):p);
const shape=poly=>new THREE.Shape(ring(poly).map(([x,z])=>new THREE.Vector2(x,-z)));
const strip=(a,b,low,top)=>{const g=new THREE.BufferGeometry();g.setAttribute('position',new THREE.Float32BufferAttribute([a[0],low,a[1],b[0],low,b[1],b[0],top[1],b[1],a[0],low,a[1],b[0],top[1],b[1],a[0],top[0],a[1]],3));g.computeVertexNormals();return g;};
const plain=g=>{g=g.index?g.toNonIndexed():g;g.deleteAttribute('uv');return g;};
const inside=(x,z,p)=>{let yes=false;for(let i=0,j=p.length-1;i<p.length;j=i++)if((p[i][1]>z)!==(p[j][1]>z)&&x<(p[j][0]-p[i][0])*(z-p[i][1])/(p[j][1]-p[i][1])+p[i][0])yes=!yes;return yes;};
export const onWestBuilding=(x,z)=>W.buildings.some(b=>inside(x,z,b.polygon));
export function onWestAccess(x,z,margin=0){return [...W.paths,...W.access].some(p=>p.polygon?inside(x,z,p.polygon):p.path.slice(1).some(([c,d],i)=>{
 const[a,b]=p.path[i],dx=c-a,dz=d-b,t=Math.max(0,Math.min(1,((x-a)*dx+(z-b)*dz)/(dx*dx+dz*dz)));return Math.hypot(x-a-t*dx,z-b-t*dz)<p.w/2+margin;
}));}
export function westTreeSpots(ground){return W.trees.filter(([x,z])=>!onRoad(x,z,1)&&!onWalk(x,z,.5)&&!onWestBuilding(x,z)&&!onWestAccess(x,z,.5)).map(([x,z,s])=>({x,z,s,y:ground(x,z),kind:'big',patch:'west-street'}));}
export const onEastBuilding=(x,z)=>SITE.east.buildings.some(b=>inside(x,z,b.polygon)&&!(b.holes??[]).some(h=>inside(x,z,h)));
export function onEastAccess(x,z,margin=0){return [...SITE.east.paths,...SITE.east.access].some(p=>p.polygon?inside(x,z,p.polygon):p.path.slice(1).some(([c,d],i)=>{
 const[a,b]=p.path[i],dx=c-a,dz=d-b,t=Math.max(0,Math.min(1,((x-a)*dx+(z-b)*dz)/(dx*dx+dz*dz)));return Math.hypot(x-a-t*dx,z-b-t*dz)<p.w/2+margin;
}));}
const campusAccess=(E,x,z,margin=0)=>[...E.paths,...E.access].some(p=>p.polygon?inside(x,z,p.polygon):p.path.slice(1).some(([c,d],i)=>{const[a,b]=p.path[i],dx=c-a,dz=d-b,t=Math.max(0,Math.min(1,((x-a)*dx+(z-b)*dz)/(dx*dx+dz*dz)));return Math.hypot(x-a-t*dx,z-b-t*dz)<p.w/2+margin;}));
export const northTreeSpots=ground=>campusTreeSpots(SITE.north,'north',ground);
export const eastTreeSpots=ground=>campusTreeSpots(SITE.east,'east',ground);
function campusTreeSpots(E,key,ground){const points=E.trees.map(([x,z,source])=>({x,z,source}));
 for(const row of E.treeRows){const[a,b]=row.from,[c,d]=row.to,len=Math.hypot(c-a,d-b);for(let t=0;t<=len;t+=row.step)points.push({x:a+(c-a)*t/len,z:b+(d-b)*t/len,source:'aerial '+row.name});}
 let seed=key==='north'?530:535;const rand=()=>((seed=seed*16807%2147483647)/2147483647);
 for(const patch of E.treePatches){const xs=patch.polygon.map(p=>p[0]),zs=patch.polygon.map(p=>p[1]),x0=Math.min(...xs),z0=Math.min(...zs),dx=Math.max(...xs)-x0,dz=Math.max(...zs)-z0;let count=0;for(let k=0;k<patch.n*30&&count<patch.n;k++){const x=x0+dx*rand(),z=z0+dz*rand();if(!inside(x,z,patch.polygon))continue;points.push({x,z,source:'aerial '+patch.name});count++;}}
 return points.filter(({x,z})=>!onRoad(x,z,.5)&&!onWalk(x,z,.5)&&!E.buildings.some(b=>inside(x,z,b.polygon)&&!(b.holes??[]).some(h=>inside(x,z,h)))&&!campusAccess(E,x,z,.5)).map(({x,z,source},i)=>({x,z,source,s:E.treeScale[0]+(i*37%97)/97*(E.treeScale[1]-E.treeScale[0]),y:ground(x,z),kind:'big',patch:key+'-park'}));}
/** Background exteriors only. Exact map footprints, illustrative facade/roof heights, no interiors/collision. */
export function buildWestBackdrop(ground,karp=null){return buildBackdrop(SITE.west,'west',ground,null,null,karp);} // #575 karp: {glass} = #569's shared neighbour glass
export function buildEastBackdrop(ground,brick,reflectiveGlass){return buildBackdrop(SITE.east,'east',ground,brick,reflectiveGlass);}
export function buildNorthBackdrop(ground,brick){return buildBackdrop(SITE.north,'north',ground,brick);}
/** #1278: a car park's asphalt cut into triangles no longer than `max` m (longest-edge bisection), as flat [x, z] triples. */
function refinedTriangles(ring,max){
 const idx=THREE.ShapeUtils.triangulateShape(ring.map(([x,z])=>new THREE.Vector2(x,z)),[]),stack=idx.map(t=>t.map(i=>[ring[i][0],ring[i][1]])),out=[];
 while(stack.length){const t=stack.pop();let li=0,ll=0;for(let i=0;i<3;i++){const a=t[i],b=t[(i+1)%3],l=Math.hypot(a[0]-b[0],a[1]-b[1]);if(l>ll){ll=l;li=i;}}
  if(ll<=max){out.push(...t);continue;}
  const a=t[li],b=t[(li+1)%3],c=t[(li+2)%3],m=[(a[0]+b[0])/2,(a[1]+b[1])/2];stack.push([a,m,c],[m,b,c]);}
 return out;
}
const flatGeometry=pos=>{pos=pos.slice();for(let i=0;i<pos.length;i+=9){const ux=pos[i+3]-pos[i],uz=pos[i+5]-pos[i+2],vx=pos[i+6]-pos[i],vz=pos[i+8]-pos[i+2];if(uz*vx-ux*vz<0)for(let k=0;k<3;k++){const t=pos[i+3+k];pos[i+3+k]=pos[i+6+k];pos[i+6+k]=t;}} // front faces up (a double-sided material would flip the normal and darken a back face)
 const g=new THREE.BufferGeometry();g.setAttribute('position',new THREE.Float32BufferAttribute(pos,3));g.setAttribute('normal',new THREE.Float32BufferAttribute(Array.from({length:pos.length/3},()=>[0,1,0]).flat(),3));return g;};
/** #1278: marked lines / edge strips along [a, b] pairs, `w` m wide. With the terrain's grid (#1310, `ground.grid()`) each strip is cut only where the
 * terrain bends (cutAtTerrain, like the asphalt) and sampled at the exact rendered height, so it never sags or rises against it; without a grid it is cut every 2.5 m. */
function ribbon(pairs,w,lift,ground){
 const tol=Math.min(.02,lift-PARKING_LOT.lift.asphalt-.003); // m: #1310, how far a strip may leave the exact terrain between its cuts: less than its lift over the asphalt beneath, so it stays on top (lines .02, edge .012)
 const pos=[],grid=ground.grid?.();
 for(const[a,b]of pairs){const len=Math.hypot(b[0]-a[0],b[1]-a[1]);if(len<1e-6)continue;const px=-(b[1]-a[1])/len*w/2,pz=(b[0]-a[0])/len*w/2;
  if(grid){const q=(t,s)=>[a[0]+(b[0]-a[0])*t+px*s,a[1]+(b[1]-a[1])*t+pz*s],ts=new Set([0,1]),ux=(b[0]-a[0])/len,uz=(b[1]-a[1])/len;
   // the cuts of the strip's two triangles along the terrain's grid and diagonals give every t where either long edge changes slope
   for(const tri of[[q(0,-1),q(0,1),q(1,1)],[q(0,-1),q(1,1),q(1,-1)]])for(const c of cutAtTerrain(tri,grid))for(const[x,z]of c)ts.add(Math.min(1,Math.max(0,Math.round(((x-a[0])*ux+(z-a[1])*uz)/len*1e5)/1e5)));
   const K=[...ts].sort((m,n)=>m-n),y=(t,s)=>{const[x,z]=q(t,s);return ground(x,z)+lift;},T=[0]; // keep a kink only where dropping it would move an edge more than tol (lines over a flat stretch stay one quad)
   for(let i=0;i<K.length-1;){ // from K[i], reach as far as every kink in between stays within the tolerance of the straight piece
    let end=i+1;
    for(let e=i+2;e<K.length;e++){let ok=true;for(const sd of[-1,0,1]){const y0=y(K[i],sd),y1=y(K[e],sd);for(let m=i+1;m<e&&ok;m++)if(Math.abs(y0+(y1-y0)*(K[m]-K[i])/(K[e]-K[i])-y(K[m],sd))>tol)ok=false;}if(!ok)break;end=e;}
    T.push(K[end]);i=end;}
   for(let i=0;i+1<T.length;i++){if((T[i+1]-T[i])*len<1e-3)continue;const at=(t,s)=>{const[x,z]=q(t,s);return[x,ground(x,z)+lift,z];},p0=at(T[i],-1),p1=at(T[i],1),p2=at(T[i+1],1),p3=at(T[i+1],-1);pos.push(...p0,...p1,...p2,...p0,...p2,...p3);}
   continue;}
  const n=Math.max(1,Math.ceil(len/2.5)),v=(t,s)=>{const x=a[0]+(b[0]-a[0])*t+px*s,z=a[1]+(b[1]-a[1])*t+pz*s;return[x,ground(x,z)+lift,z];};
  for(let i=0;i<n;i++){const t0=i/n,t1=(i+1)/n,p0=v(t0,-1),p1=v(t0,1),p2=v(t1,1),p3=v(t1,-1);pos.push(...p0,...p1,...p2,...p0,...p2,...p3);}}
 return pos.length?flatGeometry(pos):null;
}
/** #1278: the east car parks' extras, merged into the `access` batch (vertex colours): terrain-following asphalt, white stall lines, a flat concrete edge. */
function eastLotParts(ground,access,surfColor){
 const P=PARKING_LOT,lines=[],kerbs=[];
 for(const lot of parkingLots().lots){
  const src=SITE.east.access.find(p=>p.source===lot.source),pos=[];
  const tris=refinedTriangles(lot.polygon,P.mesh),grid=ground.grid?.();
  if(grid)for(let t=0;t<tris.length;t+=3)for(const q of cutAtTerrain(tris.slice(t,t+3),grid)){if(q.every(([x,z])=>onEastBuildingAt(x,z)))continue;for(const[x,z]of q)pos.push(x,ground(x,z)+P.lift.asphalt,z);} // (#1310: pieces wholly under a building are never seen)
  else for(const[x,z]of tris)pos.push(x,ground(x,z)+P.lift.asphalt,z);
  const asphalt=flatGeometry(pos);asphalt.userData.tint=surfColor(src);access.push(asphalt);
  for(const run of lot.runs){ // the stalls' side lines (one between every two stalls and at both ends) and one back line
   const off=run.road.w/2+PARKING_LOT.bayD/2,mid=j=>[run.a[0]+run.u[0]*j*P.bayW+run.n[0]*off,run.a[1]+run.u[1]*j*P.bayW+run.n[1]*off],hd=P.bayD/2;
   for(let j=run.k0;j<=run.k1+1;j++){const c=mid(j);lines.push([[c[0]-run.n[0]*hd,c[1]-run.n[1]*hd],[c[0]+run.n[0]*hd,c[1]+run.n[1]*hd]]);}
   const c0=mid(run.k0),c1=mid(run.k1+1);lines.push([[c0[0]+run.n[0]*hd,c0[1]+run.n[1]*hd],[c1[0]+run.n[0]*hd,c1[1]+run.n[1]*hd]]);
  }
  const r=lot.polygon;for(let i=0;i<r.length;i++){ // the edge strip, inside the outline, in 2 m pieces; none across a road mouth or by a building
   const a=r[i],b=r[(i+1)%r.length],len=Math.hypot(b[0]-a[0],b[1]-a[1]),n=Math.max(1,Math.ceil(len/2)),sgn=(r.reduce((s,q,j)=>{const w=r[(j+1)%r.length];return s+q[0]*w[1]-w[0]*q[1];},0)>0?1:-1);
   const nx=-(b[1]-a[1])/len*sgn,nz=(b[0]-a[0])/len*sgn,at=t=>[a[0]+(b[0]-a[0])*t+nx*P.kerbW/2,a[1]+(b[1]-a[1])*t+nz*P.kerbW/2];
   let run=null;for(let k=0;k<n;k++){const m=at((k+.5)/n);if(!onEastRoad(m[0],m[1],P.kerbW)&&!onEastBuildingAt(m[0],m[1])){if(run)run[1]=at((k+1)/n);else kerbs.push(run=[at(k/n),at((k+1)/n)]);}else run=null;} // (#1310: consecutive kept pieces join into one strip; the terrain cuts decide where it bends)
  }
 }
 const l=ribbon(lines,P.lineW,P.lift.line,ground),k=ribbon(kerbs,P.kerbW,P.lift.kerb,ground);
 if(l){l.userData.tint=P.lineColor;access.push(l);}
 if(k){k.userData.tint=P.kerbColor;access.push(k);}
}
// #1679: east-campus roof colours (SITE.east.roofColors, *guess* from the Google 3D views) tint the roof geometry a building
// just added to the shared schoolRoof batch (vertex colours: no extra draw call); untinted roofs keep the school's dark metal.
function tintRoof(W,b,parts,from){const rc=W.roofColors,hex=rc?.sources?.[b.source]??(b.campus?(b.campus.roofColor??rc?.styles?.[b.campus.style]):b.classic?rc?.classic:undefined);if(hex==null||!parts.schoolRoof)return;const tint=schoolRoofTint(hex);for(let i=from;i<parts.schoolRoof.length;i++)parts.schoolRoof[i].userData.tint??=tint;} // #1696: geometry with its own tint (chimney caps) keeps it
// #1731: a record's optional `sunk` (m) lowers its floor below the highest corner's ground, for a house sunk into a slope the terrain does not show.
function buildBackdrop(W,key,ground,brick=null,reflectiveGlass=null,karp=null){
 const group=new THREE.Group();group.name=key+'-backdrop';const lodOn=key==='east'&&!lowMemory,farModern=[],farEnds=[]; // #1969: the campus' detailed `modern` batches get a light far level (desktop; phones build only the light one)
const parts={facade:[],roof:[],glass:[],access:[],...(brick||W.buildings.some(b=>b.classic)?{modern:[]}: {})},records=[],modernEnds=[];
 for(const b of W.buildings){const p=b.polygon.slice(0,-1),holes=(b.holes??[]).map(h=>h.slice(0,-1)),height=b.storey??W.storey,heights=p.map(v=>ground(...v)),base=Math.max(...heights)-(b.sunk??0),bottom=Math.min(...heights,base)-.1,eave=base+b.levels*height;const footprint=shape(p);footprint.holes=holes.map(h=>new THREE.Path(h.map(([x,z])=>new THREE.Vector2(x,-z))));const wallParts=b.modern?parts.modern:parts.facade,roofFrom=parts.schoolRoof?.length??0;
  if(b.karp&&karp){parts.karpBrick??=[];parts.karpGlass??=[];parts.karpRoof??=[];records.push({...b,base,bottom,...buildKarpFacade(b,p,base,bottom,height,parts)});continue;}
  if(b.template==='realgym20'){records.push({...b,base,bottom,...buildRealgym20(b,p,base,bottom,parts,ground)});continue;} // #1532: photo-based volumes in the existing batches
  if(b.template==='nordicgym'){records.push({...b,base,bottom,...buildNordicGym(b,p,base,bottom,parts,ground)});continue;} // #1745: the gym (no OSM footprint), merged into the existing batches
  if(b.classic){if(reflectiveGlass)parts.schoolGlass??=[];parts.schoolBrick??=[];parts.schoolRoof??=[];const school=buildSchoolFacade(p,base,bottom,eave,parts);tintRoof(W,b,parts,roofFrom);records.push({...b,base,bottom,eave,...school});continue;}
  // #576–#581: photo-specific hospital facades share the school's brick, trim, glass and roof batches.
  if(b.campus){if(reflectiveGlass)parts.schoolGlass??=[];parts.schoolBrick??=[];parts.schoolRoof??=[];const mFrom=parts.modern?.length??0;records.push({...b,base,bottom,...buildCampusFacade(b,p,holes,base,bottom,parts)});tintRoof(W,b,parts,roofFrom);
   if(lodOn&&parts.modern){for(let i=mFrom;i<parts.modern.length;i++)parts.modern[i].userData.fullOnly=true;const lite=Object.fromEntries(Object.keys(parts).map(k=>[k,[]]));buildCampusFacade(b,p,holes,base,bottom,lite,true);farModern.push(...lite.modern);for(const[k,l]of Object.entries(lite))if(k!=='modern')l.forEach(g=>g.dispose());} // #1969: the same building once more, light (CAMPUS_LOD), for the far level

   // Complete northern and eastern campus source groups; the remaining western group stays together.
   if(key==='east'&&['88457552','88457606'].includes(b.source)){modernEnds.push(parts.modern.length);farEnds.push(farModern.length);}
   continue;}
  const windows=[];
  const body=new THREE.ExtrudeGeometry(footprint,{depth:eave-bottom,bevelEnabled:false,steps:1});body.rotateX(-Math.PI/2).translate(0,bottom,0);const bodyGeo=plain(body),cols=[],col=new THREE.Color();for(let i=0;i<bodyGeo.attributes.position.count;i++){col.setHex(bodyGeo.attributes.position.getY(i)<base-.03?W.plinth:(b.facade??W.facade));cols.push(col.r,col.g,col.b);}bodyGeo.setAttribute('color',new THREE.Float32BufferAttribute(cols,3));wallParts.push(bodyGeo);
  // Dominant footprint edge supplies the long roof axis, preserving diagonal building alignment.
  let edge=0,long=0;for(let i=0;i<p.length;i++){const q=p[(i+1)%p.length],len=Math.hypot(q[0]-p[i][0],q[1]-p[i][1]);if(len>long){long=len;edge=i;}}
  const a=p[edge],c=p[(edge+1)%p.length],ux=(c[0]-a[0])/long,uz=(c[1]-a[1])/long,v=q=>-uz*q[0]+ux*q[1],vs=p.map(v),mid=(Math.min(...vs)+Math.max(...vs))/2,half=(Math.max(...vs)-Math.min(...vs))/2,rise=b.roofRise??(b.levels===1?W.annexRise:W.roofRise);
  const top=q=>eave+(b.roof==='flat'?0:rise*Math.max(0,1-Math.abs(v(q)-mid)/half));
  const clip=sign=>{const out=[];for(let i=0;i<p.length;i++){const a=p[i],b=p[(i+1)%p.length],va=(v(a)-mid)*sign,vb=(v(b)-mid)*sign;if(va>=0)out.push(a);if((va>=0)!==(vb>=0)){const t=va/(va-vb);out.push([a[0]+(b[0]-a[0])*t,a[1]+(b[1]-a[1])*t]);}}return out;};
  if(b.roof==='flat'){const g=new THREE.ShapeGeometry(footprint);g.rotateX(-Math.PI/2).translate(0,eave,0);parts.roof.push(plain(g));}else for(const sign of [-1,1]){const poly=clip(sign),ps=[],contour=poly.map(q=>new THREE.Vector2(q[0],q[1]));for(const tri of THREE.ShapeUtils.triangulateShape(contour,[]))for(const i of tri)ps.push(poly[i][0],top(poly[i]),poly[i][1]);const g=new THREE.BufferGeometry();g.setAttribute('position',new THREE.Float32BufferAttribute(ps,3));g.computeVertexNormals();parts.roof.push(g);}
  for(const[x,z,w,d,h]of b.roof==='flat'?b.units??[]:[]){(group.userData.flatSteam??=[]).push([x,eave+h,z]);const g=plain(new THREE.BoxGeometry(w,h,d).translate(x,eave+h/2,z));g.userData.tint=0xd9dad6;(brick?parts.glass:wallParts).push(g);} // #1732: rooftop ventilation units on a flat roof: light metal boxes in the tinted glass batch (the facade batch would print brick on them)
  for(const [ring,hole]of [[p,false],...holes.map(h=>[h,true])])for(let i=0;i<ring.length;i++){const a=ring[i],c=ring[(i+1)%ring.length];
   // #1527: a wall under the ridge (a gable end, or a long wing's side across it) is split where it crosses, so its top follows the pitched roof instead of leaving a triangle open between the eave line and the ridge
   const va=v(a)-mid,vc=v(c)-mid,m=b.roof!=='flat'&&va*vc<0?[a[0]+(c[0]-a[0])*va/(va-vc),a[1]+(c[1]-a[1])*va/(va-vc)]:null;
   for(const[s,e]of m?[[a,m],[m,c]]:[[a,c]]){const gable=strip(s,e,eave,[top(s),top(e)]);gable.userData.tint=b.facade??W.facade;wallParts.push(gable);}
   const dx=c[0]-a[0],dz=c[1]-a[1],len=Math.hypot(dx,dz);
   const orientation=(hole?-1:1)*Math.sign(ring.reduce((sum,q,j)=>{const r=ring[(j+1)%ring.length];return sum+q[0]*r[1]-r[0]*q[1];},0));
   const nx=orientation*dz/len,nz=-orientation*dx/len; // A double-sided decal avoids assuming footprint winding from map data.
   if(len<W.bay||b.windows===false)continue;
   for(let k=1;k*W.bay+W.window[0]/2+W.frame<len;k++)for(let floor=0;floor<b.levels;floor++){
    const x=a[0]+dx/len*k*W.bay,z=a[1]+dz/len*k*W.bay,y=base+floor*height+W.sill;
    const frame=plain(new THREE.PlaneGeometry(W.window[0]+W.frame*2,W.window[1]+W.frame*2).rotateY(Math.atan2(nx,nz)).translate(x+nx*.015,y+W.window[1]/2,z+nz*.015));frame.userData.tint=b.frameColor??0xe3e0d6;(brick?parts.glass:parts.facade).push(frame);
    const geo=new THREE.PlaneGeometry(...W.window);geo.rotateY(Math.atan2(nx,nz)).translate(x+nx*.02,y+W.window[1]/2,z+nz*.02);parts.glass.push(plain(geo));windows.push({x:x+nx*.02,y:y+W.window[1]/2,z:z+nz*.02,n:[nx,nz],width:W.window[0],height:W.window[1]});
   }
  }
  records.push({...b,base,bottom,eave,ridge:eave+rise,windows,roofY:(x,z)=>top([x,z])}); // roofY: the drawn roof's height, for the walkable roof (#1294)
 }
 // #1305: a flat polygon cut into small triangles so the paving follows the real ground, `lift` m over the paths' own lift (#1737: also a yard's lawn and sand)
 const drape=(poly,lift)=>{const pos=[],grid=ground.grid?.();if(grid){const tris=refinedTriangles(ring(poly),PAVE_CUT);for(let t=0;t<tris.length;t+=3)for(const q of cutAtTerrain(tris.slice(t,t+3),grid)){if(key==='east'&&q.every(([x,z])=>onEastBuildingAt(x,z)))continue;for(const[x,z]of q)pos.push(x,ground(x,z)+W.pathLift+lift,z);}}else for(const[x,z]of refinedTriangles(ring(poly),PAVE_MESH))pos.push(x,ground(x,z)+W.pathLift+lift,z);return flatGeometry(pos);};
 for(const p of [...W.paths,...W.access]){
  const surfColor=p.color??(p.surface==='asphalt'?0x5f6164:p.surface==='gravel'?0xb5ac90:0xa7a397);
  if(p.path){const s=plain(pathStrip(p,w=>-w/2,w=>w/2,W.pathLift,ground,false,undefined,isVehicleWay(p)?null:vehicleTrim())); // #1351: clip every triangle at the drawn carriageway edge, including oblique junctions
  s.userData.tint=surfColor;parts.access.push(s);}
  else if(key==='east'&&p.capacity&&parkingLots().lots.some(l=>l.source===p.source)){if(p.yard)parts.access.push(...schoolyardParts(p.yard,ground,drape));continue;} // a car park: drawn below (#1278); #1797: its hedge (a `yard` with only hedges) still joins the access batch
  else{const pl=drape(p.polygon,PAVE_LIFT);pl.userData.tint=surfColor;parts.access.push(pl);if(p.yard)parts.access.push(...schoolyardParts(p.yard,ground,drape));} // #1737: a yard's lawn, sand, hedges and play frames join the same batch
 }
 if(key==='east')eastLotParts(ground,parts.access,p=>p.color??(p.surface==='asphalt'?0x5f6164:p.surface==='gravel'?0xb5ac90:0xa7a397));
 const mats={facade:new THREE.MeshStandardMaterial({color:0xffffff,vertexColors:true,roughness:.95,side:THREE.DoubleSide}),roof:new THREE.MeshStandardMaterial({map:roofMap(),color:roofColor(W.roof),roughness:.85,side:THREE.DoubleSide}),glass:new THREE.MeshStandardMaterial({color:0xffffff,vertexColors:true,roughness:.3,metalness:.25,side:THREE.DoubleSide,polygonOffset:true,polygonOffsetFactor:DECAL_OFFSET.factor,polygonOffsetUnits:DECAL_OFFSET.units}),access:wetGround(new THREE.MeshStandardMaterial({color:0xffffff,vertexColors:true,roughness:1,side:THREE.DoubleSide,polygonOffset:true,polygonOffsetFactor:DECAL_OFFSET.factor,polygonOffsetUnits:DECAL_OFFSET.units}),'paving')}; // #2099: the backdrops' roads/paths get wet too; #1309: paths/asphalt wear the decal depth bias too, so a coarse sample cannot sink under a terrain crease as green slivers (same as kvarteret-lunden#70)
 // #1813: actual lawns use the same world-metre grass detail, autumn tint and snow as the surrounding terrain.
 // Keep their already-draped triangles/lifts intact; sand, play pads and every other school part stay in access.
 const lawns=parts.access.filter(g=>g.userData.schoolLawn);
 if(lawns.length){parts.access=parts.access.filter(g=>!g.userData.schoolLawn);parts.lawn=lawns.map(grassUV);mats.lawn=grassMaterial();
  Object.assign(mats.lawn,{polygonOffset:true,polygonOffsetFactor:DECAL_OFFSET.factor,polygonOffsetUnits:DECAL_OFFSET.units});}
 if(brick)mats.facade.map=brick;
 if(parts.modern){mats.modern=new THREE.MeshStandardMaterial({color:0xffffff,vertexColors:true,roughness:.95,side:THREE.DoubleSide});}
 if(parts.schoolGlass)mats.schoolGlass=reflectiveGlass;
 if(parts.karpBrick){mats.karpBrick=new THREE.MeshStandardMaterial({map:karpBrickTexture(),roughness:.95,side:THREE.DoubleSide});mats.karpGlass=karp.glass;mats.karpRoof=new THREE.MeshStandardMaterial({map:roofMap(),color:roofColor(W.karp.colors.roof),roughness:.9,side:THREE.DoubleSide});registerSnow(mats.karpRoof,SEASON.snow.roof);}
 if(parts.schoolBrick){const maps=schoolTextures();mats.schoolBrick=new THREE.MeshStandardMaterial({map:maps.brick,vertexColors:true,roughness:.95,side:THREE.DoubleSide});mats.schoolRoof=new THREE.MeshStandardMaterial({map:roofMap(),color:roofColor(0xffffff,SCHOOL_ROOF_LEVEL),vertexColors:true,roughness:.65,side:THREE.DoubleSide});registerSnow(mats.schoolRoof,SEASON.snow.roof);
  // #1679: snow-covered roofs stay white rather than taking the blue-grey roof tint (same toggle as busstop.js).
  const roofMat=mats.schoolRoof;registerSeasonal(month=>{const colored=!snowLies(month);if(roofMat.vertexColors!==colored){roofMat.vertexColors=colored;roofMat.needsUpdate=true;}});}
 registerSnow(mats.roof,SEASON.snow.roof);registerSnow(mats.access,SEASON.snow.paving,'paving');
 // #2087: window panes vary calmly per pane (vertex colour); tinted frames/units in the brick glass batch keep their colour
 parts.glass=parts.glass.map(g=>brick&&(g.attributes.color||g.userData.tint!==undefined)?g:paneTints([g],W.glass,GLASS_PANES.far)[0]);
 for(const k of ['schoolGlass','karpGlass'])if(parts[k])parts[k]=paneTints(parts[k]); // neighborGlass() multiplies the colour
 // #2088: the shared roof map's seams follow each roof face's fall line (startup-only UVs; same geometry, batches and draws)
 for(const k of['roof','schoolRoof','karpRoof'])for(const g of parts[k]??[])roofUV(g,k==='karpRoof'?'felt':'metal');
 for(const [k,list]of Object.entries(parts)){if(['facade','modern','schoolBrick','schoolRoof','access'].includes(k)||k==='glass'&&brick)for(const g of k==='modern'&&lodOn?[...list,...farModern]:list)if(!g.attributes.color){const c=new THREE.Color(g.userData.tint??(k==='schoolRoof'?schoolRoofTint():k==='access'?0xa7a397:k==='glass'?W.glass:k==='schoolBrick'?0xffffff:W.facade)),cols=Array.from({length:g.attributes.position.count},()=>[c.r,c.g,c.b]).flat();g.setAttribute('color',new THREE.Float32BufferAttribute(cols,3));}if(!list.length)continue;for(const g of list)if(k==='schoolBrick'||k==='facade'&&brick){const uv=[],a=g.attributes.position,n=g.attributes.normal;for(let i=0;i<a.count;i++)uv.push((Math.abs(n.getX(i))>Math.abs(n.getZ(i))?a.getZ(i):a.getX(i))/2,a.getY(i)/2);g.setAttribute('uv',new THREE.Float32BufferAttribute(uv,2));}
  // Native per-camera/shadow frusta see complete source groups; phones retain the original master batch.
  const ends=key==='east'&&k==='modern'&&!lowMemory?[0,...modernEnds,list.length]:[0,list.length];
  for(let i=1;i<ends.length;i++){const mesh=new THREE.Mesh(mergeGeometries(list.slice(ends[i-1],ends[i])),mats[k]);mesh.name=key+'-'+k+(i>1?'-'+i:'');mesh.receiveShadow=true;mesh.castShadow=k!=='access'&&k!=='lawn'&&k!=='schoolGlass'&&k!=='karpGlass';group.add(mesh);
   if(k==='modern'&&lodOn&&farModern.length){const fe=ends.length===2?[0,farModern.length]:[0,...farEnds,farModern.length],fl=[...list.slice(ends[i-1],ends[i]).filter(g=>!g.userData.fullOnly),...farModern.slice(fe[i-1],fe[i])];
    if(fl.length){const far=new THREE.Mesh(mergeGeometries(fl),mats[k]);far.name=mesh.name+'-far';far.receiveShadow=true;far.castShadow=mesh.castShadow;group.add(far);new BatchLod(mesh,far,{...SITE.east.lod,material:()=>mats[k].clone()});}}}
  if(k==='modern')farModern.forEach(g=>g.dispose());
  list.forEach(g=>g.dispose());list.length=0;if(k==='modern')farModern.length=0;} // #3595: the merged meshes have it all, and the buildings' own functions keep `parts` alive
 for(const b of records.filter(b=>b.template==='nordicgym'&&b.model.front.sign))group.add(buildNordicGymSign(b));
 const clocks=records.filter(b=>b.clock).map(b=>new TowerClock(b.clock));
 for(const clock of clocks)group.add(clock.object);
 group.userData.clocks=clocks;group.userData.updateClocks=hour=>{for(const clock of clocks)clock.update(hour);};
 group.userData.roofSteam=[...records.flatMap(b=>b.steamOutlets??[]),...(group.userData.flatSteam??[])];delete group.userData.flatSteam; // #2204: precise tops from the actual builders
 group.userData.buildings=records;return group;
}
