// #3396: the shared CC0 hm08 head.
// The downloaded template is immutable. Only the mix and expression buffers belong to the wearer.
import * as T from 'three';
import { AVATAR_CONTOUR, AVATAR_FACE, AVATAR_AGE, AVATAR_BUILD, ageStepOf, avatarBuildStep, faceShapeValue } from './config.js';
import { lowMemory } from './lowmemory.js';
import { lipColour, makeupOf } from './avatarmakeup.js';
import { loadSkin, headMaterial } from './avatarheadskin.js';
import { fitHeadwear } from './avatarheadfit.js';
import { addHaircut } from './avatarhaircut.js';
import { growBeard, growBrow } from './avatarwhiskers.js'; // #3470
import { modelURL } from './modelurl.js';

let template;
async function load() {
  const path = lowMemory ? '../models/avatar-head-phone.bin' : '../models/avatar-head-desktop.bin';
  const response = await fetch(modelURL(path, import.meta.url));
  if (!response.ok) throw Error(path + ' ' + response.status);
  if (typeof DecompressionStream !== 'undefined' && response.body) {
    const raw = response.body.pipeThrough(new DecompressionStream('gzip'));
    return decodeHead(new Uint8Array(await new Response(raw).arrayBuffer()));
  }
  const { gunzipSync } = await import('three/addons/libs/fflate.module.js');
  return decodeHead(gunzipSync(new Uint8Array(await response.arrayBuffer())));
}

export function decodeHead(bytes) {
  if (new TextDecoder().decode(bytes.subarray(0,4)) !== 'LHD1') throw Error('Unknown head format');
  const data = new Uint16Array(bytes.buffer, bytes.byteOffset + 4, (bytes.length-4)/2);
  const [count, length] = data, stride = count*3 + 5;
  if (data.length !== 2 + length + stride*12) throw Error('Incomplete head');
  const poses = new Int16Array(bytes.buffer, bytes.byteOffset + 8 + length*2, stride*12);
  return { index:data.subarray(2,2+length), poses, stride };
}

// Two sexes × two ages × three builds. Shape is a function of existing,
// networked mirror steps only. In particular gender 0 is male; it is not a missing value.
export function mixHead({poses,stride}, look) {
  const female = Number(look.gender ?? look.figure) === 1;
  const age = ageStepOf(look)/(AVATAR_AGE.steps-1);
  const mass = (avatarBuildStep(look)-AVATAR_BUILD.mid)/AVATAR_BUILD.mid;
  const shape = new Float32Array(stride);
  for (const [old,a] of [[0,1-age],[1,age]]) {
    for (const [build,w] of [[0,1-Math.abs(mass)],[mass<0?1:2,Math.abs(mass)]]) {
      if (!a || !w) continue;
      const offset = ((female ? 6 : 0) + old*3 + build)*stride;
      for (let i=0; i<(offset ? stride : 5); i++) shape[i] += poses[offset+i]*a*w/20;
    }
  }
  // Coordinates after the five absolute landmarks are deltas from young male.
  for (let i=5; i<stride; i++) shape[i] += poses[i]/20;
  return shape;
}

const ease = T.MathUtils.smoothstep;
const bump = (n,r) => Math.exp(-(n*n)/(r*r));
const material = new T.MeshStandardMaterial({vertexColors:true, roughness:.74});
const eyeMaterial = new T.MeshStandardMaterial({vertexColors:true, roughness:.34});

// Spherical caps rotate about the socket. Concentric rings give the pupil and
// limbal edge a sharp boundary at both resolutions, without a separate draw.
function eyeCap(iris) {
  const steps = lowMemory ? 16 : 24;
  const pos = [], colors = [], indices = [];
  const rings = [[0,0x211c1a],[2.25,0x211c1a],[2.5,iris],[4.9,iris],[5.5,0x372f2b],
    [5.8,0xe6ded4],[8,0xe6ded4],[11,0xd4ccbf],[14,0xbfb4a6],[15.4,0xa58475]];
  for (const [row,[r,color]] of rings.entries()) {
    const c = new T.Color(color);
    for (let i=0; i<steps; i++) {
      const t = i*Math.PI*2/steps;
      pos.push(r*Math.cos(t)/1000,r*Math.sin(t)/1000,Math.sqrt(15.4**2-r*r)/1000);
      colors.push(c.r,c.g,c.b);
      const a = row*steps+i, b = row*steps+(i+1)%steps;
      if (row) indices.push(a-steps,a,b,b,b-steps,a-steps);
    }
  }
  const geo = new T.BufferGeometry();
  geo.setAttribute('position',new T.Float32BufferAttribute(pos,3));
  geo.setAttribute('normal',new T.Float32BufferAttribute(pos.map(v=>v/.0154),3));
  geo.setAttribute('color',new T.Float32BufferAttribute(colors,3));
  geo.setIndex(indices);
  return geo;
}

// `whiskers`: with the beard and the brows' hairs (#3470). Unreal's export (#3482) takes the head without them (`{ hairs: false }`, the shade under
// the brows stays) and the hairs as meshes of their own (`{ grid }`, the same hairs on every head; it gets their vertex and index ranges as `made`).
export function assembleHead(data, look, faceMat=material, eyesMat=eyeMaterial, whiskers=true) {
  const shape = mixHead(data,look);
  const [eyeX,noseY,noseZ,mouthY,mouthZ] = shape;
  const value = k => faceShapeValue(look,k);
  const width = value('headWidth'), length = value('headLength'), jaw = value('jaw');
  const eyeSize = value('eyeSize'), aperture = value('eyeShape');
  const ears = value('ears'), nose = value('noseSize'), noseWidth = value('noseWidth');
  const skin = new T.Color(look.skin), brow = new T.Color(look.brows ?? look.hair);
  const positions = [], colors = [], index = Array.from(data.index), complexion = [];
  const makeup = makeupOf(look), tint = lipColour(skin,look);
  const moves = {speech:[],smile:[],kiss:[],blink:[]};
  // Work in millimetres around the eyes until writing the metre-scale buffers.
  for (let i=5; i<shape.length; i+=3) {
    let x = shape[i], y = shape[i+1], z = shape[i+2];
    const ax = Math.abs(x), side = Math.sign(x);
    const socket = (1-ease(Math.abs(ax-eyeX),11,23))*(1-ease(Math.abs(y),7,19))*ease(z,-7,7);
    const ear = ease(ax,61,72)*bump(y+11,40)*bump(z+71,32);
    const lower = ease(-y,27,84)*ease(z,-78,0);
    const tip = bump(ax,16)*bump(y-noseY,14)*ease(z,noseZ-24,noseZ-8);
    const bridge = bump(ax,10)*bump(y-noseY*.58,16)*ease(z,10,26);
    const lips = bump(ax,21)*bump(y-mouthY,8)*ease(z,mouthZ-10,mouthZ-2);
    // Use the rest lip seam for every profile, so the opening follows the
    // same vertices when the mouth moves with age. The inner lining stays dark.
    const rx = Math.abs(data.poses[i]/20), ry = (data.poses[i+1]-data.poses[3])/20;
    const rz = (data.poses[i+2]-data.poses[4])/20;
    const inner = (1-ease(rx,13,22))*(1-ease(Math.abs(ry),6,17))*(1-ease(rz+.016*rx*rx,-2,1))*ease(rz,-32,-18);
    const seam = bump(ax,20)*bump(y-mouthY,1.35)*ease(z,mouthZ-10,mouthZ-1);
    const blink = socket*ease(z,5,12);
    x += socket*(x-side*eyeX)*(eyeSize-1) + ear*(x-side*63)*(ears-1);
    y += socket*(y*(eyeSize*aperture*.93-1)+2) + ear*(y+10)*(ears-1);
    z += ear*(z+71)*(ears-1);
    x *= (1+jaw*lower)*(1+tip*(noseWidth-1+(look.noseForm===3 ? .18 : 0)));
    z += tip*21*(nose-1) + bridge*(look.noseForm===1?4:look.noseForm===2?-2:0);
    y += tip*(look.noseForm===2?5:look.noseForm===1?-3:0);
    // Align the eye socket with the web head bone. Keep the open cut inside
    // the existing neck, independent of slider width, without pulling the chin in.
    z += 76;
    x *= width;
    y *= length;
    const tuck = ease(-y/length,65,123)*(1-ease(z,31,71));
    const radius = Math.hypot(x/38,(z+6)/38);
    if (radius>1) {
      const k = 1+tuck*(1/radius-1);
      x *= k;
      z = (z+6)*k-6;
    }
    positions.push(x/1000,y/1000,z/1000);
    const liner = makeup.eye>=2 ? .72 : 0, mascara = makeup.eye%2 ? .54 : 0;
    const eyelid = bump(ax-eyeX,13)*bump(shape[i+1]-2.9,1.65)*ease(shape[i+2],7,13);
    const shade = (1-.16*socket-.4*seam-.13*ear)*(1-.91*inner)*(1-Math.min(.94,liner+mascara)*eyelid);
    const u = .5+Math.atan2(data.poses[i],data.poses[i+2]+76*20)/3.2;
    const v = .52+data.poses[i+1]/4800;
    const fade = ease(z,22,55)*(1-ease(ax,60,78))*ease(y,-120,-84);
    complexion.push(T.MathUtils.clamp(u,.01,.99),T.MathUtils.clamp(v,.01,.99),lips,fade);
    colors.push(skin.r*shade*(1+.07*lips),skin.g*shade*(1-.5*lips),skin.b*shade*(1-.38*lips));
    if (makeup.lip) {
      const w = ease(lips,.24,.68);
      for (let k=0;k<3;k++) {
        const c = colors.length-3+k;
        colors[c] += ([tint.r,tint.g,tint.b][k]*shade-colors[c])*w;
      }
    }
    const open = ease(-ry,.15,1.15)*ease(z,44,84)*(1-ease(ax,8,31));
    moves.speech.push(0,-.007*open,-.002*open);
    const smile = bump(ax-24,18)*bump(y/length-mouthY,21)*ease(z,55,86);
    moves.smile.push(side*.003*smile,.005*smile,0);
    const pucker = bump(ax,26)*bump(y/length-mouthY,12)*ease(z,67,90);
    moves.kiss.push(-x*.00035*pucker,(mouthY*length-y)*.0004*pucker,.010*pucker);
    moves.blink.push(0,(-1-y)*blink/1000,.001*blink);
  }
  // There are no teeth or tongue in the bare skin mesh. Close the gap just
  // behind the lips so the underside of the head cannot show through in speech.
  const lining = positions.length/3;
  for (let i=-8; i<=8; i++) {
    const x = 2.5*i, z = mouthZ+74.5-.018*x*x;
    for (const y of [-6,4]) {
      positions.push(x*width/1000,(mouthY+y)*length/1000,z/1000);
      colors.push(.034,.009,.006);
      moves.speech.push(0,y<0 ? -.007 : 0,0);
      moves.smile.push(0,.003,0);
      moves.kiss.push(0,0,.003);
      moves.blink.push(0,0,0);
    }
    const a = lining+(i+8)*2;
    if (i>-8) index.push(a-2,a,a+1,a+1,a-1,a-2);
  }
  const geo = new T.BufferGeometry();
  geo.setAttribute('position',new T.Float32BufferAttribute(positions,3));
  geo.setIndex(index);
  geo.computeVertexNormals();
  const browTriangles = [];
  for (let i=0; i<index.length; i+=3) {
    const tri = index.slice(i,i+3);
    if (tri.some(n=>positions[3*n+1]>.002 && positions[3*n+1]<.032 && positions[3*n+2]>.055)) browTriangles.push(...tri);
  }
  // #3470: the beard, hair by hair, on the skin's own normals. Kept apart from the
  // normals computed below, which would turn every hair into a flat plate.
  const hairs = {positions,colors,index,moves,normals:Array.from(geo.attributes.normal.array)}, skinEnd = positions.length/3;
  const grow = whiskers && whiskers.hairs !== false, grid = whiskers.grid, made = [];
  const kept = (name,run)=>{ const from = [positions.length/3,index.length]; run(); made.push({name,from,to:[positions.length/3,index.length]}); };
  if (grow) kept('beard',()=>growBeard(look,n=>[0,1,2].map(k=>data.poses[5+3*n+k]/20),data.poses[0]/20,data.poses[3]/20,data.index.length,hairs,grid));
  geo.setIndex(browTriangles);
  // Follow the fitted forehead with a tapered shade on either side, and the brow's hairs over it.
  const surface = new T.Mesh(geo,material), ray = new T.Raycaster(), shadeOfBrow = whiskers ? brow.clone().lerp(skin,.45) : brow;
  const [reach,lift] = whiskers ? [.8,.0007] : [1,.0014];
  for (const sign of [-1,1]) {
    const start = positions.length/3;
    const rows = []; // the skin's depth at both edges; the hairs between them need no rays of their own
    const spot = (t,s)=>[sign*width*(eyeX-14+36*t)/1000, (.014+.005*Math.sin(t*Math.PI)-.004*t)*length + value('browY')
      + s*.0024*value('browThick')*(1-.8*t*t)*(.45+.55*ease(t,0,.2))];
    for (let i=0; i<=12; i++) {
      rows.push([-reach,reach].map(s=>{
        const [x,y] = spot(i/12,s);
        ray.set(new T.Vector3(x,y,.2),new T.Vector3(0,0,-1));
        const z = ray.intersectObject(surface,false)[0]?.point.z ?? .085;
        positions.push(x,y,z+lift);
        colors.push(shadeOfBrow.r,shadeOfBrow.g,shadeOfBrow.b);
        hairs.normals.push(sign*.25*i/12,.05,.97);
        for (const a of Object.values(moves)) a.push(0,0,0);
        return z;
      }));
      const a = start+i*2;
      if (i) index.push(...(sign===1?[a-2,a,a+1,a+1,a-1,a-2]:[a-2,a+1,a,a+1,a-2,a-1]));
    }
    if (grow) kept('brow',()=>growBrow(sign,(t,s)=>{
      const i = Math.min(11,Math.floor(t*12)), u = t*12-i, across = (s/reach+1)/2, at = ([p,q])=>p+(q-p)*across;
      return [...spot(t,s),at(rows[i])*(1-u)+at(rows[i+1])*u+.0006];
    },brow,hairs));
  }
  if (grid) grid.made = made;
  geo.setAttribute('position',new T.Float32BufferAttribute(positions,3));
  while (complexion.length/4 < positions.length/3) complexion.push(0,0,-1,0);
  geo.setAttribute('complexion',new T.Float32BufferAttribute(complexion,4));
  geo.setAttribute('color',new T.Float32BufferAttribute(colors,3));
  geo.setIndex(index);
  if (whiskers) geo.setAttribute('normal',new T.Float32BufferAttribute(hairs.normals,3));
  else { geo.deleteAttribute('normal'); geo.computeVertexNormals(); } // (the first pass lacks the brow strips' vertices)
  // The head enters the sloping neck rings. Match their normals throughout
  // the overlap, then ease back to the jaw and skull over the next 16 mm.
  const normals = geo.attributes.normal, n = new T.Vector3(), radial = new T.Vector3();
  const rings = AVATAR_CONTOUR.neck.rings;
  for (let i=0; i<skinEnd; i++) {
    const x = positions[3*i], y = positions[3*i+1]+AVATAR_FACE.eye.at[1], z = positions[3*i+2];
    if (y > rings[0][0]+.01) continue;
    let r = 1;
    while (r < rings.length-1 && y < rings[r][0]) r++;
    const [y0,a,b,c] = rings[r-1], [y1,d,e,f] = rings[r];
    const t = T.MathUtils.clamp((y0-y)/(y0-y1),0,1);
    const rx = a+(d-a)*t, rz = b+(e-b)*t, dz = z-c-(f-c)*t;
    const blend = (1-ease(Math.hypot(x/rx,dz/rz),1.08,1.42))*(1-ease(y,.05,.08));
    if (blend>0) {
      radial.set(x/rx,0,dz/rz).normalize();
      radial.y = ((d-a)*radial.x**2+(e-b)*radial.z**2+(f-c)*radial.z)/(y0-y1);
      n.fromBufferAttribute(normals,i).lerp(radial.normalize(),blend).normalize();
      normals.setXYZ(i,n.x,n.y,n.z);
    }
  }
  geo.morphTargetsRelative = true;
  geo.morphAttributes.position = Object.entries(moves).map(([name,array])=>{
    const a = new T.Float32BufferAttribute(array,3);
    a.name = name;
    return a;
  });
  const face = new T.Mesh(geo,faceMat), root = new T.Group();
  root.add(face);
  const cap = eyeCap(look.eyes ?? 0x684d3c);
  const eyes = [-1,1].map(side=>{
    const eye = new T.Mesh(cap,eyesMat);
    eye.position.set(side*eyeX*width/1000,0,.076);
    eye.scale.set(eyeSize*width,eyeSize*length,1);
    root.add(eye);
    return eye;
  });
  return {root,face,eyes,skin:skinEnd,mouth:mouthY*length,neck:value('neck'),dispose(){ geo.dispose(); cap.dispose(); }};
}

export async function makeHead(avatar) {
  template ??= load().catch(e=>{template=undefined;throw e;});
  const [data,texture] = await Promise.all([template,loadSkin()]);
  if (avatar.disposed) return;
  const face = headMaterial(avatar,texture), eyes = headMaterial(avatar,texture,true);
  const p = assembleHead(data,avatar.look,face,eyes);
  p.fit = (origin,parts)=>{
    addHaircut(avatar,p,data.index.length); // #3470
    return fitHeadwear(avatar,p,origin,parts,data.index.length);
  };
  const dispose = p.dispose;
  p.dispose = () => { dispose(); face.dispose(); eyes.dispose(); p.hair?.geometry.dispose(); p.hair?.material.dispose(); };
  return p;
}
