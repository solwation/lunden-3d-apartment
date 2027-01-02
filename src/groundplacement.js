import * as T from 'three';
import { LIFE } from './config.js';

// #3592: a few merged surfaces cover the entire neighbourhood. Test only runs
// of triangles whose local bounds overlap the short placement ray. Use the same
// Three.js raycast, face order and materials, without changing the drawn mesh.
function ranges(mesh,stride) {
 const g=mesh.geometry, pos=g.attributes.position, index=g.index;
 const count=index?.count??pos.count;
 const boxes=[], point=new T.Vector3();
 for(let start=0;start<count;start+=stride){
  const box=new T.Box3(), end=Math.min(start+stride,count);
  for(let i=start;i<end;i++) box.expandByPoint(point.fromBufferAttribute(pos,index?index.getX(i):i));
  boxes.push(box);
 }
 const proxy=Object.create(mesh);
 proxy.geometry=Object.create(g);
 proxy.geometry.drawRange={start:0,count:0};
 return {g,pos,index,version:pos.version,indexVersion:index?.version,boxes,proxy};
}

const inverse=new T.Matrix4(), end=new T.Vector3(), segment=new T.Box3(), local=new T.Ray();
function nearby(entry,r,hits){
 const mesh=entry.mesh, g=mesh.geometry, pos=g.attributes.position, index=g.index;
 if(!mesh.layers.test(r.layers)) return 0;
 const count=index?.count??pos.count, stride=LIFE.place.batchTriangles*3;
 // Keep custom picks (including the disabled terrain splits), animated vertices
 // and material groups in their own raycast, even if a mesh changed since last use.
 if(count<=stride || mesh.raycast!==T.Mesh.prototype.raycast || mesh.getVertexPosition!==T.Mesh.prototype.getVertexPosition ||
    mesh.morphTargetInfluences?.length || pos.isInterleavedBufferAttribute || Array.isArray(mesh.material) || g.drawRange.start%3){
  r.intersectObject(mesh,false,hits);
  return count/3;
 }
 let batch=entry.batch;
 if(!batch || batch.g!==g || batch.pos!==pos || batch.index!==index || batch.version!==pos.version || batch.indexVersion!==index?.version)
  batch=entry.batch=ranges(mesh,stride);
 inverse.copy(mesh.matrixWorld).invert();
 local.copy(r.ray).applyMatrix4(inverse);
 r.ray.at(r.far,end).applyMatrix4(inverse);
 segment.makeEmpty().expandByPoint(local.origin).expandByPoint(end);
 const {proxy,boxes}=batch, range=proxy.geometry.drawRange;
 const stop=Math.min(count,g.drawRange.start+g.drawRange.count), first=hits.length;
 let tested=0;
 for(let i=0;i<boxes.length;i++){
  const box=boxes[i];
  if(!segment.intersectsBox(box)||!local.intersectsBox(box))continue;
  range.start=Math.max(i*stride,g.drawRange.start);
  range.count=Math.min((i+1)*stride,stop)-range.start;
  if(range.count<=0)continue;
  tested+=range.count/3;
  proxy.raycast(r,hits);
 }
 for(let i=first;i<hits.length;i++)hits[i].object=mesh;
 return tested;
}


// #1862: actual opaque support, not the home's y=0 plane. Static world meshes are
// collected once; distance boxes cull each local ray before triangle intersection.
// Authored table/stack/container targets retain priority in main.js.
export class GroundPlacement {
 constructor({roots,camera,player,reach,grid,maxSlope,allowed,blocked,dry,tolerance=.15}){
  Object.assign(this,{camera,player,reach,grid,allowed,blocked,dry,tolerance});
  this.minUp=1/Math.sqrt(1+maxSlope*maxSlope);this.raycaster=new T.Raycaster();this.normal=new T.Vector3();this.normalMatrix=new T.Matrix3();this.entries=[];
  const seen=new Set();
  for(const root of roots){root.updateWorldMatrix(true,true);root.traverse(m=>{
   if(!m.isMesh||m.isInstancedMesh||m.isSkinnedMesh||seen.has(m)||!m.geometry) return;
   seen.add(m);if(!m.geometry.boundingBox)m.geometry.computeBoundingBox();
   this.entries.push({mesh:m,box:m.geometry.boundingBox.clone().applyMatrix4(m.matrixWorld),matrix:m.matrixWorld.clone()});
  });}
  this.lastCost={candidates:0,triangles:0};
 }
 visible(m){
  // Desktop terrain splits intentionally disable raycast; the identical hidden master owns physical queries.
  const master=m.name==='site-terrain'&&m.parent?.children.some(o=>o.name.startsWith('site-terrain-')&&o.visible);
  for(let o=m;o;o=o.parent)if((!o.visible&&!(o===m&&master))||o.userData.ghost||o.isCamera)return false;const mats=Array.isArray(m.material)?m.material:[m.material];return mats.every(v=>v.visible!==false&&!v.transparent&&v.opacity!==0);}
 hit(ray,far){
  const r=this.raycaster;r.ray.copy(ray);r.near=0;r.far=far;const hits=[];this.lastCost={candidates:0,triangles:0};
  for(const entry of this.entries){
   const {mesh,box,matrix}=entry;
   if(box.distanceToPoint(ray.origin)>far||!ray.intersectsBox(box))continue;
   mesh.updateWorldMatrix(true,false);
   if(!matrix.equals(mesh.matrixWorld)){box.copy(mesh.geometry.boundingBox).applyMatrix4(mesh.matrixWorld);matrix.copy(mesh.matrixWorld);if(box.distanceToPoint(ray.origin)>far||!ray.intersectsBox(box))continue;}
   if(!this.visible(mesh))continue;
   this.lastCost.candidates++;this.lastCost.triangles+=nearby(entry,r,hits);
  }
  return hits.sort((a,b)=>a.distance-b.distance)[0]??null;
 }
 valid(h){
  if(!h?.face)return false;
  const p=h.point,pl=this.player;
  this.normal.copy(h.face.normal).applyMatrix3(this.normalMatrix.getNormalMatrix(h.object.matrixWorld)).normalize();
  const roof=pl.world?.roofs?.under(p.x,p.z,p.y,this.tolerance);
  const walkRoof=roof&&Math.abs(roof.y-p.y)<this.tolerance;
  if(this.normal.y<=1e-5||(!walkRoof&&this.normal.y<this.minUp)||p.distanceTo(this.camera.position)>this.reach||!this.allowed(p)||!this.dry(p)||this.blocked(p))return false;
  // Only existing walkable ground/roofs, not a branch, a wall top or an unseen floor.
  const y=pl.groundAt(p.x,p.z,Math.max(pl.pos.y,p.y));
  return Number.isFinite(y)&&Math.abs(y-p.y)<this.tolerance;
 }
 spot(ray){
  const pl=this.player;
  if(pl.unit||pl.inCore||pl.flying||pl.fall||!pl.outdoors||ray.direction.y>=0)return null;
  const c=this.cache;
  c?.hit.object.updateWorldMatrix(true,false);
  if(c&&c.ray.equals(ray)&&c.matrix.equals(c.hit.object.matrixWorld)&&c.geometry===c.hit.object.geometry&&c.pos===c.geometry.attributes.position&&c.version===c.pos.version
    &&c.index===c.geometry.index&&c.indexVersion===c.index?.version&&c.start===c.geometry.drawRange.start&&c.count===c.geometry.drawRange.count&&this.visible(c.hit.object)&&this.valid(c.hit)){
   this.lastCost={candidates:0,triangles:0,cached:true};return{point:c.hit.point.clone(),distance:c.hit.point.distanceTo(this.camera.position),outdoor:true,snapped:true};
  }
  this.cache=null;
  const h=this.hit(ray,this.reach);if(!this.valid(h))return null;
  const p=h.point.clone();p.x=Math.round(p.x/this.grid)*this.grid;p.z=Math.round(p.z/this.grid)*this.grid;
  // Snapping must recheck the real support: no grid drift off an edge or into a wall.
  const down=new T.Ray(p.clone().add(new T.Vector3(0,this.tolerance,0)),new T.Vector3(0,-1,0));
  const snapped=this.hit(down,2*this.tolerance);if(!this.valid(snapped)||Math.abs(snapped.point.y-p.y)>this.tolerance)return null;
  const geometry=snapped.object.geometry, pos=geometry.attributes.position, index=geometry.index;
  this.cache={ray:ray.clone(),hit:snapped,matrix:snapped.object.matrixWorld.clone(),geometry,pos,version:pos.version,
   index,indexVersion:index?.version,start:geometry.drawRange.start,count:geometry.drawRange.count};
  return{point:snapped.point.clone(),distance:snapped.point.distanceTo(this.camera.position),outdoor:true,snapped:true};
 }
}
