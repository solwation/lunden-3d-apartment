// Run from the owner's Untappdbolaget checkout with its installed dependencies:
// TSX_TSCONFIG_PATH=tsconfig.app.json node --import tsx /path/to/lunden/tools/build-olof-portrait.mjs
// Only the regular's published model and derived skin texture enter the export.
import { createRequire, register } from 'node:module';
import { readFile, writeFile } from 'node:fs/promises';
import { pathToFileURL } from 'node:url';
const source = pathToFileURL(process.cwd() + '/');
const requireBar = createRequire(source);
register('./scripts/lib/bar-loader.mjs', source);
const fromBar = file => import(new URL('src/components/beer-butler/bar/' + file + '.ts', source));
const { loadPeople } = await fromBar('people/files');
const { regularHead } = await fromBar('people/regular-head');
const { regularGuest, regularFace } = await fromBar('regular-likeness');
const { REGULAR_FACE_LENGTH, REGULAR_EYE_LOOK } = await fromBar('regular-guest');
const { guestLids } = await fromBar('guest-model');
const { layMoves, MOVES, regularMouth } = await fromBar('regular-smile');
const { faceMapAt } = await fromBar('face-photo-map');
const T = await import(pathToFileURL(requireBar.resolve('three').replace('three.cjs','three.module.js')));
const { GLTFExporter } = await import(pathToFileURL(requireBar.resolve('three/addons/exporters/GLTFExporter.js')));
const sharp = requireBar('sharp');

globalThis.FileReader = class {
  readAsArrayBuffer(blob) { blob.arrayBuffer().then(buffer => { this.result = buffer; this.onloadend(); }); }
};
function namedMesh(geometry, name) {
  const mesh = new T.Mesh(geometry, new T.MeshStandardMaterial({name, vertexColors:true, roughness:0.75, side:T.DoubleSide}));
  mesh.name = name;
  return mesh;
}
function pad(data, value = 0) {
  return Buffer.concat([data, Buffer.alloc((4 - data.length % 4) % 4, value)]);
}
function word(n) { const data = Buffer.alloc(4); data.writeUInt32LE(n); return data; }

// The source stores sqrt(linear gain)/2. Encode gain/4 as an ordinary sRGB map.
// Both renderers restore the factor of four on the named skin material.
async function texturedGlb(scene, tier) {
  const exporter = new GLTFExporter();
  const raw = Buffer.from(await exporter.parseAsync(scene, {binary:true}));
  const jsonEnd = 20 + raw.readUInt32LE(12);
  const doc = JSON.parse(raw.toString('utf8', 20, jsonEnd));
  const file = new URL('src/components/beer-butler/bar/people/regular-head/olof-face-photo.' + tier + '.webp', source);
  const {data, info} = await sharp(await readFile(file)).removeAlpha().raw().toBuffer({resolveWithObject:true});
  for (let i=0; i<data.length; i++) {
    const linear = (data[i]/255)**2;
    data[i] = Math.round(255*(linear <= 0.0031308 ? 12.92*linear : 1.055*linear**(1/2.4)-0.055));
  }
  const image = await sharp(data,{raw:info}).png().toBuffer();
  const base = pad(raw.subarray(jsonEnd+8));
  doc.images = [{mimeType:'image/png', bufferView:doc.bufferViews.length}];
  doc.bufferViews.push({buffer:0, byteOffset:base.length, byteLength:image.length});
  doc.samplers = [{wrapS:33071,wrapT:33071}];
  doc.textures = [{source:0,sampler:0}];
  const skin = doc.materials.find(m=>m.name==='OlofFace');
  skin.pbrMetallicRoughness.baseColorTexture = {index:0};
  skin.extras = {linearGain:4};
  const binary = pad(Buffer.concat([base,image]));
  doc.buffers[0].byteLength = binary.length;
  const json = pad(Buffer.from(JSON.stringify(doc)), 32);
  return Buffer.concat([Buffer.from('glTF'),word(2),word(28+json.length+binary.length),word(json.length),Buffer.from('JSON'),json,word(binary.length),Buffer.from('BIN\0'),binary]);
}

for (const tier of ['phone','desktop']) {
  await loadPeople(tier);
  const regular = regularGuest(), simple = tier === 'phone', fitted = regularHead(tier);
  const geometry = regularFace(simple, regular);
  layMoves(geometry, fitted, fitted.onFace);
  const pos = geometry.attributes.position, uv = new Float32Array(pos.count*2);
  for (let i=0; i<pos.count; i++) {
    const [u,v] = faceMapAt(pos.getX(i),pos.getY(i),pos.getZ(i));
    uv[2*i]=u; uv[2*i+1]=1-v;
  }
  // Preserve the chin and beard. Taper only the cut rim of the bar's neck
  // inside the moving neck that Lunden already supplies. UVs stay at rest.
  for (let i=0; i<geometry.userData.surface[1]; i++) {
    const x=pos.getX(i), y=pos.getY(i), z=pos.getZ(i);
    const blend=T.MathUtils.smoothstep(-y,.066,.12)*(1-T.MathUtils.smoothstep(z,.035,.067));
    const radius=Math.hypot(x/.039,(z+.004)/.041);
    if (radius>1 && blend>0) {
      const k=T.MathUtils.lerp(1,1/radius,blend);
      pos.setXYZ(i,x*k,y,(z+.004)*k-.004);
    }
  }
  // Split off the authored eye caps. Rotate the coloured iris and pupil with
  // the sclera round the source socket. The following lash line stays put.
  const eyes=[], eyeVerts=new Set();
  for (const [side,[first,last]] of geometry.userData.eyeballs.entries()) {
    const sectors=REGULAR_EYE_LOOK.sectors[simple ? 1 : 0];
    const whites=simple ? (2*Math.round(sectors*.6)+1)*4 : (sectors+1)*7;
    const count=whites+(sectors+1)*(simple?4:5)+(simple?0:22);
    if(first+count>last) throw Error('Eye mesh layout changed');
    const eyeGeo=new T.BufferGeometry();
    for(const key of ['position','normal','color']) {
      const a=geometry.attributes[key];
      eyeGeo.setAttribute(key,new T.Float32BufferAttribute(a.array.slice(first*3,(first+count)*3),3));
    }
    const idx=geometry.index.array, eyeIdx=[];
    for(let i=0;i<idx.length;i+=3) if(idx[i]>=first && idx[i]<first+count) {
      if(![idx[i+1],idx[i+2]].every(n=>n>=first && n<first+count)) throw Error('Eye boundary splits a triangle');
      eyeIdx.push(idx[i]-first,idx[i+1]-first,idx[i+2]-first);
    }
    for(let n=first;n<first+count;n++) eyeVerts.add(n);
    eyeGeo.setIndex(eyeIdx);
    const [cx,cy,cz]=fitted.eyes[side].centre;
    const eye=namedMesh(eyeGeo,side?'OlofEyeR':'OlofEyeL');
    eye.position.set(cx/fitted.scale[0]/1000,cy/fitted.scale[1]/1000,cz/1000);
    eyeGeo.translate(-eye.position.x,-eye.position.y,-eye.position.z);
    eyes.push(eye);
  }
  // Opposite wrapped UVs meet behind the hair. Duplicate only the vertices of
  // those triangles and sample the neutral border across the entire seam.
  const indices = Array.from(geometry.index.array).filter(n=>!eyeVerts.has(n)), seams = new Map(), duplicates = [];
  for(let i=0; i<indices.length; i+=3) {
    const tri = indices.slice(i,i+3), us = tri.map(n=>uv[2*n]);
    if(Math.max(...us)-Math.min(...us)<1) continue;
    for(let j=0;j<3;j++) {
      const n=tri[j];
      if(!seams.has(n)) {seams.set(n,pos.count+duplicates.length);duplicates.push(n);}
      indices[i+j]=seams.get(n);
    }
  }
  geometry.setAttribute('uv',new T.BufferAttribute(uv,2));
  function extend(a, isUv) {
    const size=a.itemSize, result=new a.array.constructor((pos.count+duplicates.length)*size);
    result.set(a.array);
    duplicates.forEach((v,k)=>{ const offset=(pos.count+k)*size;result.set(a.array.subarray(v*size,(v+1)*size),offset);if(isUv)result[offset]=0; });
    return new T.BufferAttribute(result,size,a.normalized);
  }
  for(const [name,a] of Object.entries(geometry.attributes)) geometry.setAttribute(name,extend(a,name==='uv'));
  for(const key of ['position','normal']) geometry.morphAttributes[key]=geometry.morphAttributes[key].map(a=>extend(a,false));
  delete geometry.morphAttributes.color; // Core glTF carries position and normal targets.
  geometry.setIndex(indices);
  const face = namedMesh(geometry,'OlofFace');
  face.morphTargetDictionary = Object.fromEntries(MOVES.map((name,i)=>[name,i]));
  const lids = namedMesh(guestLids(regular,fitted),'OlofLids');
  lids.userData.hinge = lids.geometry.userData.hinge;
  const group = new T.Group();
  group.name = 'OlofPortrait';
  group.scale.set(1/regular.width, REGULAR_FACE_LENGTH/regular.height,1);
  group.add(face,...eyes,namedMesh(regularMouth(fitted.onFace,simple),'OlofMouth'),lids);
  const result = await texturedGlb(group,tier);
  await writeFile(new URL('../models/olof-portrait-'+tier+'.glb',import.meta.url),result);
  console.log(tier, result.length, 'bytes;', indices.length/3, 'face triangles');
}
