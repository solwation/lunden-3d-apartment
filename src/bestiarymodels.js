import * as THREE from 'three';
import { PADDOCK } from './config.js';
import { butterflyMesh, magicButterflies, foldButterfly } from './butterflymodel.js';
// Recipes use the production geometry and material factories; no gameplay constructors/timers/audio.
export async function createBestiaryModel(recipe) {
 let object, free, sharedGeometry = false, ownTextures = false;
 const mesh = (g, material = new THREE.MeshStandardMaterial({vertexColors:true,roughness:.85,side:THREE.DoubleSide})) => new THREE.Mesh(g, material);
 switch(recipe.kind) {
  case 'cat': { const m=await import('./cat.js'),b=m.BREEDS.find(b=>b.name===recipe.breed),c=b.coats.find(c=>c.name===recipe.coat),cat=m.createCatPuppet(b,c,recipe.kitten); await cat.figure.want('light'); cat.tailWrap=cat.wantWrap=1; cat.pose(0);
   object=cat.figure.current.root;object.removeFromParent();object.updateMatrixWorld(true);ownTextures=true;object.traverse(o=>{if(o.isSkinnedMesh)o.computeBoundingBox();});break; }
  case 'squirrel': { const [{squirrelGeometry},{SQUIRRELS}]=await Promise.all([import('./squirrelmodel.js'),import('./config.js')]); const s=SQUIRRELS.animals.find(s=>s.name===recipe.name); object=mesh(squirrelGeometry(s).clone()); object.scale.setScalar(s.scale); break; }
  case 'duck': { object=(await import('./foundry-duck.js')).duck({bird:recipe.female?'hen':'drake',detail:'light'}).root;sharedGeometry=true;object.updateMatrixWorld(true);
   object.traverse(o=>{if(o.isSkinnedMesh)o.computeBoundingBox();});break; } // framed by what it is, not by all it can reach
  case 'fish': { const {caughtFishGeometry,fishSkin}=await import('./riverfishmodel.js'); object=mesh(caughtFishGeometry(recipe.name),fishSkin()); sharedGeometry=true; break; }
  case 'shark': { const {swimmerGeometry,sharkSkin}=await import('./sharkfigure.js'); object=mesh(swimmerGeometry(),sharkSkin()); sharedGeometry=true; break; }
  case 'hedgehog': { object=(await import('./foundry-hedgehog.js')).hedgehog({detail:'light'}).root;object.updateMatrixWorld(true);object.traverse(o=>{if(o.isSkinnedMesh)o.computeBoundingBox();});break; }
  case 'pony': { const { ponyFigure } = await import('./ponymodel.js'), f = ponyFigure(PADDOCK.pony.animals.find(p=>p.name===recipe.name), 'full'); f.rug.visible=false; object=f.object; break; }
  case 'butterfly': object=butterflyMesh(recipe.species);sharedGeometry=true;break;
  case 'magicButterfly': object=foldButterfly(magicButterflies(new THREE.MeshBasicMaterial({side:THREE.DoubleSide})),.19);break;
  case 'gull': { const {birdBody}=await import('./birdmodel.js');object=mesh(birdBody('gull',true),new THREE.MeshStandardMaterial({vertexColors:true,roughness:.85,side:THREE.DoubleSide}));sharedGeometry=true;break; }
  case 'santa': object=(await import('./santa.js')).santaPortrait();ownTextures=true;break;
  case 'olof': { const {buildOlof}=await import('./olof.js'),{avatar}=buildOlof(); await avatar.human?.ensure(); object=avatar.object; free=()=>avatar.dispose(); break; } // (Foundry's person is otherwise built when he is first drawn)
  case 'pingping': object=(await import('./pingping.js')).pingpingModel();break; // immutable cushion maps are shared, not owned by a thumbnail
  default:throw new Error(`Unknown creature model ${recipe.kind}`);
 }
 object.traverse(o=>{o.castShadow=false;o.receiveShadow=false;});
 return {object,dispose:free??function(){const geos=new Set(),mats=new Set(),textures=new Set();object.traverse(o=>{o.skeleton?.dispose();if(o.geometry&&!sharedGeometry)geos.add(o.geometry);for(const m of Array.isArray(o.material)?o.material:o.material?[o.material]:[]){mats.add(m);if(ownTextures)for(const v of Object.values(m))if(v?.isTexture)textures.add(v);}});for(const g of geos)g.dispose();for(const m of mats)m.dispose();for(const t of textures)t.dispose();}};
}
