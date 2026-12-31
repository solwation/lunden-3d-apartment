import fs from 'fs';
// Usage: node sun-ray.mjs <import dir/> <azimuth in plan> <elevation> '[x,y,z]'. First hits towards the sun per GLB.
const dir=process.argv[2];

const [az,el]=process.argv.slice(3,5).map(Number); // degrees, az from north clockwise
const r=Math.PI/180, D=[Math.sin(az*r)*Math.cos(el*r),Math.sin(el*r),-Math.cos(az*r)*Math.cos(el*r)];
const O=JSON.parse(process.argv[5]);
const mul=(a,b)=>{const o=new Array(16);for(let c=0;c<4;c++)for(let w=0;w<4;w++){let s=0;for(let k=0;k<4;k++)s+=a[k*4+w]*b[c*4+k];o[c*4+w]=s}return o};
const local=n=>{if(n.matrix)return n.matrix;const [x,y,z,w]=n.rotation||[0,0,0,1],s=n.scale||[1,1,1],t=n.translation||[0,0,0];
return[(1-2*(y*y+z*z))*s[0],2*(x*y+z*w)*s[0],2*(x*z-y*w)*s[0],0,2*(x*y-z*w)*s[1],(1-2*(x*x+z*z))*s[1],2*(y*z+x*w)*s[1],0,2*(x*z+y*w)*s[2],2*(y*z-x*w)*s[2],(1-2*(x*x+y*y))*s[2],0,...t,1]};
for(const f of ['l1007','l1007-uteplats','hus-l','gard','omgivning','vegetation','kvarteret','campus','fond','paddock','utegym']){
 const b=fs.readFileSync(dir+f+'.glb'),n=b.readUInt32LE(12),g=JSON.parse(b.subarray(20,20+n)),bin=b.subarray(28+n);
 const acc=i=>{const a=g.accessors[i],v=g.bufferViews[a.bufferView];const c={SCALAR:1,VEC3:3}[a.type],sz={5121:1,5123:2,5125:4,5126:4}[a.componentType];const st=v.byteStride||c*sz,o=(v.byteOffset||0)+(a.byteOffset||0);const out=new Float64Array(a.count*c);
  for(let k=0;k<a.count;k++)for(let j=0;j<c;j++){const p=o+k*st+j*sz;out[k*c+j]=a.componentType==5126?bin.readFloatLE(p):sz==4?bin.readUInt32LE(p):sz==2?bin.readUInt16LE(p):bin[p]}return out};
 const cache={},hits=[];
 const walk=(i,M)=>{const nd=g.nodes[i],m=mul(M,local(nd));if(nd.mesh!=null)for(const p of g.meshes[nd.mesh].primitives){const pa=g.accessors[p.attributes.POSITION];
  const cs=[];for(const X of[pa.min[0],pa.max[0]])for(const Y of[pa.min[1],pa.max[1]])for(const Z of[pa.min[2],pa.max[2]])cs.push([0,1,2].map(k=>m[k]*X+m[4+k]*Y+m[8+k]*Z+m[12+k]));
  let lo=0,hi=1e9;for(let k=0;k<3;k++){const a=Math.min(...cs.map(c=>c[k])),c=Math.max(...cs.map(c=>c[k]));let t0=(a-O[k])/D[k],t1=(c-O[k])/D[k];if(t0>t1)[t0,t1]=[t1,t0];lo=Math.max(lo,t0);hi=Math.min(hi,t1)}if(lo>hi)continue;
  const P=cache[p.attributes.POSITION]??=acc(p.attributes.POSITION),I=p.indices!=null?(cache['i'+p.indices]??=acc(p.indices)):Array.from({length:pa.count},(_,k)=>k);
  const v=j=>{const x=P[j*3],y=P[j*3+1],z=P[j*3+2];return[0,1,2].map(k=>m[k]*x+m[4+k]*y+m[8+k]*z+m[12+k])};let best=1e9;
  for(let k=0;k<I.length;k+=3){const A=v(I[k]),B=v(I[k+1]),C=v(I[k+2]);const e=[0,1,2].map(q=>B[q]-A[q]),h=[0,1,2].map(q=>C[q]-A[q]);const cr=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]],dt=(a,b)=>a[0]*b[0]+a[1]*b[1]+a[2]*b[2];
   const pv=cr(D,h),det=dt(e,pv);if(Math.abs(det)<1e-12)continue;const T=[0,1,2].map(q=>O[q]-A[q]),u=dt(T,pv)/det;if(u<0||u>1)continue;const Q=cr(T,e),w=dt(D,Q)/det;if(w<0||u+w>1)continue;const t=dt(h,Q)/det;if(t>.05&&t<best)best=t}
  if(best<1e9)hits.push([+best.toFixed(1),nd.name,g.materials?.[p.material]?.name])}for(const c of nd.children||[])walk(c,m)};
 for(const s of g.scenes[g.scene||0].nodes)walk(s,[1,0,0,0,0,1,0,0,0,0,1,0,0,0,0,1]);
 hits.sort((a,b)=>a[0]-b[0]);if(hits.length)console.log(f,JSON.stringify(hits.slice(0,5)))}
