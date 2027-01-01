import * as THREE from 'three';
import { PADDOCK } from './config.js';
import { butterflyGeometry, hingeButterfly } from './butterflymodel.js';
// Recipes use the production geometry and material factories; no gameplay constructors/timers/audio.
export async function createBestiaryModel(recipe) {
 let object, sharedGeometry = false, ownTextures = false;
 const mesh = (g, material = new THREE.MeshStandardMaterial({vertexColors:true,roughness:.85,side:THREE.DoubleSide})) => new THREE.Mesh(g, material);
 switch(recipe.kind) {
  case 'cat': { const m=await import('./cat.js'); await m.loadRiggedCatModel(); const b=m.BREEDS.find(b=>b.name===recipe.breed),c=b.coats.find(c=>c.name===recipe.coat); object=m.createCatPuppet(b,c,recipe.kitten).object; sharedGeometry=true; break; }
  case 'squirrel': { const [{squirrelGeometry},{SQUIRRELS}]=await Promise.all([import('./squirrelmodel.js'),import('./config.js')]); const s=SQUIRRELS.animals.find(s=>s.name===recipe.name); object=mesh(squirrelGeometry(s).clone()); object.scale.setScalar(s.scale); break; }
  case 'duck': object=mesh((await import('./duckmodel.js')).duckModel(recipe.female)); break;
  case 'fish': { const {caughtFishGeometry,fishSkin}=await import('./riverfishmodel.js'); object=mesh(caughtFishGeometry(recipe.name),fishSkin()); sharedGeometry=true; break; }
  case 'shark': object=mesh((await import('./sharksurface.js')).sharkBodyGeometry()); sharedGeometry=true; break;
  case 'pony': { const {ponyGeometry,ponyMaterial}=await import('./paddock.js'),p=PADDOCK.pony.animals.find(p=>p.name===recipe.name),g=ponyGeometry();
   const attr=(name,v,n)=>g.setAttribute(name,new THREE.InstancedBufferAttribute(new Float32Array(v),n));
   attr('aCoat',new THREE.Color(p.coat).toArray(),3);attr('aAccent',new THREE.Color(p.accent).toArray(),3);attr('aMark',[p.star?1:0],1);attr('aAnim',[0,0,0,0],4);attr('aAnim2',[0,0,0,0],4);
   object=new THREE.InstancedMesh(g,ponyMaterial(),1);object.setMatrixAt(0,new THREE.Matrix4()); break; }
  case 'butterfly': object=mesh(butterflyGeometry(),hingeButterfly(new THREE.MeshLambertMaterial({color:recipe.color,side:THREE.DoubleSide})));break;
  case 'magicButterfly': { const {TEXTURES}=await import('./marks.js'); object=mesh(butterflyGeometry({magic:true}),hingeButterfly(new THREE.MeshBasicMaterial({map:TEXTURES.butterfly(),transparent:true,side:THREE.DoubleSide}),{magic:true}));ownTextures=true;break; }
  case 'gull': { const {gullGeometry}=await import('./gullmodel.js');object=mesh(gullGeometry(true),new THREE.MeshStandardMaterial({vertexColors:true,roughness:.85,side:THREE.DoubleSide}));sharedGeometry=true;break; }
  case 'santa': object=(await import('./santa.js')).santaPortrait();ownTextures=true;break;
  case 'olof': { const {buildOlof}=await import('./olof.js'); object=buildOlof().object;break; }
  case 'pingping': object=(await import('./pingping.js')).pingpingModel();break; // immutable cushion maps are shared, not owned by a thumbnail
  default:throw new Error(`Unknown creature model ${recipe.kind}`);
 }
 object.traverse(o=>{o.castShadow=false;o.receiveShadow=false;});
 return {object,dispose(){const geos=new Set(),mats=new Set(),textures=new Set();object.traverse(o=>{o.skeleton?.dispose();if(o.geometry&&!sharedGeometry)geos.add(o.geometry);for(const m of Array.isArray(o.material)?o.material:o.material?[o.material]:[]){mats.add(m);if(ownTextures)for(const v of Object.values(m))if(v?.isTexture)textures.add(v);}});for(const g of geos)g.dispose();for(const m of mats)m.dispose();for(const t of textures)t.dispose();}};
}
