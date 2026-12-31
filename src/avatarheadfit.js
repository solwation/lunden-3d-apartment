// #3398. Like the bar's build-fitted-heads, transfer the clearance of each
// attachment from the procedural skull to the actual mixed skull. Two depth
// maps: radius from the head centre for hair, forward depth for facial hair.
// Units here are millimetres relative to the eyes. No raycast mesh is changed.
import { AVATAR_FACE, avatarShape, haircutName } from './config.js';
import { layHair } from './avatarhaircut.js';

const clamp = (x,a,b)=>Math.max(a,Math.min(x,b));
const smooth = (a,b,x)=>{const t=clamp((x-a)/(b-a),0,1);return t*t*(3-2*t);};
const size=96,last=size-1;
function grid(project) {
  const values = new Float32Array(size*size);
  function put(a,b,c) {
    const [x,y,z]=a,dx=b[0]-x,dy=b[1]-y,ex=c[0]-x,ey=c[1]-y,det=dx*ey-ex*dy;
    if (!det) return;
    const xmax=Math.min(last,Math.max(x,b[0],c[0])), ymax=Math.min(last,Math.max(y,b[1],c[1]));
    for(let j=Math.max(0,Math.ceil(Math.min(y,b[1],c[1])));j<=ymax;j++){
      for(let i=Math.max(0,Math.ceil(Math.min(x,b[0],c[0])));i<=xmax;i++){
        const s=((i-x)*ey-(j-y)*ex)/det, t=(dx*(j-y)-dy*(i-x))/det;
        if(s<0||t<0||s+t>1)continue;
        const k=j*size+i;
        values[k]=Math.max(values[k],z+s*(b[2]-z)+t*(c[2]-z));
      }
    }
  }
  function read(x,y,z) {
    const [a,b]=project(x,y,z);
    const i=clamp(Math.floor(a),0,last-1),j=clamp(Math.floor(b),0,last-1);
    const u=clamp(a-i,0,1),v=clamp(b-j,0,1),k=j*size+i;
    let sum=0,w=0;
    for(const [index,f] of [[k,(1-u)*(1-v)],[k+1,u*(1-v)],[k+size,(1-u)*v],[k+size+1,u*v]]){
      if(values[index]){sum+=f*values[index];w+=f;}
    }
    return w ? sum/w : 0;
  }
  return {put,read,project};
}

function shell(position,index,offset,parts,source) {
  // Left and right share a profile. At the pole use a circle near the crown.
  const radial=grid((x,y,z)=>[last*Math.atan2(Math.abs(x),z)/Math.PI,
    last*(.5+Math.atan2(y,Math.hypot(x,z))/Math.PI),Math.hypot(x,y,z)]);
  const front=grid((x,y,z)=>[last*Math.abs(x)/110,last*(y+145)/230,z]);
  const vertices=[];
  let ear=0,width=0,top=0;
  function vertex(i) {
    if(vertices[i])return vertices[i];
    const x=position.getX(i)*1000,y=(position.getY(i)-offset)*1000,z=position.getZ(i)*1000;
    const flap=!parts&&Math.abs(x)>62 && y>-47 && y<19 && z<29 && z>-27;
    if(flap)ear=Math.max(ear,Math.abs(x));
    if(!flap&&Math.abs(y)<38)width=Math.max(width,Math.abs(x));
    top=Math.max(top,y);
    return vertices[i]={r:radial.project(x,y,z),f:front.project(x,y,z),flap};
  }
  for(let i=0;i<source;i+=3) {
    if(parts&&parts.getX(i)!==1)continue;
    const a=vertex(index?index[i]:i),b=vertex(index?index[i+1]:i+1),c=vertex(index?index[i+2]:i+2);
    if(a.flap||b.flap||c.flap)continue;
    radial.put(a.r,b.r,c.r);
    front.put(a.f,b.f,c.f);
  }
  return {radial:radial.read,front:front.read,ear,width,top};
}

/** Lay hair under a hat or cap: thin above the ears, and inside the brim's oval. [x, y, z] in mm from the eyes. */
function underHat(p,skull,head,cap) {
  let [x,y,z]=p;
  const r=Math.hypot(x,y,z), k=1-smooth(-16,36,y)*Math.max(0,r-(skull||r)-3)*.95/r;
  x*=k;y*=k;z*=k;
  const f=smooth(-54,cap===3?-21:1,y);
  const scale=1+f*(Math.min(1,(head.width+4)/Math.hypot(x,z*(head.width+4)/(z<0?108:102)))-1);
  return [x*scale,Math.min(y,head.top+5),z*scale];
}

/** #3482: the hat's move of a grown-hair point (mm from the eyes) on the head `face` (its first `triangles` indices). */
export function hatMove(face,triangles,cap) {
  const head=shell(face.attributes.position,face.index.array,0,null,triangles);
  return q=>underHat(q,head.radial(...q),head,cap);
}

let reference;
export function fitHeadwear(avatar,p,origin,P,triangles) {
  const cut=!avatar.hairShell&&haircutName(avatar.look)!==null; // #3470: the grown hair replaces the shell in the body's mesh (kept for hits and, `hairShell`, for Unreal's export)
  const g=avatar.mesh.geometry, a=g.attributes, lk=avatar.look;
  const old=reference??=shell(a.position,null,origin,a.facePart,a.position.count);
  const target=p.face.geometry;
  const head=shell(target.attributes.position,target.index.array,0,null,triangles);
  const width=head.width/old.width, height=head.top/old.top;
  const ear=head.ear||head.width+7;
  const length=avatarShape('hairLength',lk.hairLength);
  const mouth=1000*(AVATAR_FACE.mouth.seamY-AVATAR_FACE.eye.at[1]);
  const cap=lk.hat||0, glasses=lk.glasses||0;
  const visible = new Set([P.cowlHide]);
  if(!cut)visible.add(P.hair);
  if(p.hair&&cap)layHair(p.hair,q=>underHat(q,head.radial(...q),head,cap));
  if(glasses) {
    visible.add(P.specs);
    visible.add([0,P.rimRound,P.rimSquare,P.rimSquare,P.aviator][glasses]);
    visible.add([0,P.lensRound,P.lensSquare,P.lens][glasses]);
  }
  if(lk.earrings)visible.add(P.studs+lk.earrings-1);
  if(lk.phones===1){visible.add(P.phoneCup);visible.add(P.phoneBand);}
  if(cap){visible.add([0,P.hatDome,P.hatDome,P.knit,P.hatCrown][cap]);visible.add([0,P.peakFront,P.peakBack,0,P.hatBrim][cap]);}

  // The head never uses arm deformation. Store its fitted positions in those
  // four existing lanes on this wearer only, leaving the shared data untouched.
  const fit=a.armPump.clone();
  function point(i,k) {
    let x=a.position.getX(i)*1000,y=(a.position.getY(i)-origin)*1000,z=a.position.getZ(i)*1000;
    const side=Math.sign(x),ax=Math.abs(x);
    if(k===P.hair) {
      const r=Math.hypot(x,y,z);
      const crown=smooth(.74,.97,y/r);
      // The pole and the ear cut-outs are singular in the projected mesh.
      // Ease into the crown height and the temple radius there.
      const temple=smooth(.80,.98,ax/r)*smooth(30,8,y);
      const from=old.radial(x,y,z)||old.top;
      const to=head.radial(x,y,z)||head.width;
      const shift=(to-from)*(1-crown)+crown*(head.top-old.top);
      const by=(shift*(1-temple)+(head.width-old.width)*temple);
      const low=smooth(-124,-22,y);
      const gap=r-from;
      const tuck=cap ? smooth(-16,36,y)*Math.max(0,gap-3)*.95 : 0;
      // Soften the bottom of the fringe into the temple. Keep the
      // lower locks close to the back of the ear before the shoulders.
      const fringe=smooth(27,58,z)*smooth(78,39,y);
      const delta=clamp(by-1.5-6*fringe-tuck,-38,17)*low;
      const amount=1+delta/r;
      const hy=y+17;
      x*=amount;z*=amount;y=y*amount+(length-1)*hy*smooth(0,-38,hy);
      // The brim covers the upper locks. Blend back to a free fall at
      // ear height; never compress the part resting on the shoulders.
      if(lk.style===1 || lk.style===4){
        const fall=smooth(-215,-88,y)*smooth(30,-16,y);
        const limit=head.width+11+14*smooth(-52,-120,y);
        const near=side*(Math.min(Math.abs(x),limit)+Math.max(0,Math.abs(x)-limit)*.26);
        x+=(near-x)*fall;
      }
      if(cap){
        const f=smooth(-54,cap===3?-21:1,y);
        const ratio=Math.hypot(x/(head.width+4),z/(z<0?108:102));
        const scale=1+f*(Math.min(1,1/ratio)-1);
        x*=scale;z*=scale;y=Math.min(y,head.top+5);
      }
    } else if(k===P.cowlHide) {
      // The beard wraps underneath the jaw. Transition from a frontal map
      // at the moustache to a radial map before the chin turns under.
      const from=old.front(x,y,z), r=Math.hypot(x,y,z);
      const offset=p.mouth-mouth;
      const q=1-smooth(24,78,ax);
      const chin=Math.max(smooth(-72,-97,y),smooth(38,66,ax));
      const fromR=old.radial(x,y,z),toR=head.radial(x,y,z);
      const shift=fromR&&toR?clamp(toR-fromR,-24,8):head.width-old.width;
      const gap=lk.beardCut===2 ? 3 : lk.gender ? 2 : 7;
      const r2=1+(shift+gap)/r;
      const x2=x*(width+(1-width)*q*.55), y2=y+offset*smooth(-10,-49,y);
      const to=head.front(x2,y2,z);
      const z2=from&&to&&to>20?to+clamp(z-from,-1,14):z-3;
      x=x2*(1-chin)+x*r2*chin;
      y=y2*(1-chin)+y*r2*chin;
      z=z2*(1-chin)+z*r2*chin;
    } else if(k>=P.studs&&k<=P.pearlStuds) {
      x+=side*(ear-109);
      y-=2;
      z-=6;
    } else if(k===P.phoneBand||k===P.phoneCup) {
      const band=k===P.phoneBand;
      x*= (ear+14)/114;
      y=band ? y*height+(cap?12:-5)*smooth(0,70,y) : y+5;
      z-=5;
    } else if(k>=P.hatDome&&k<=P.hatBrim) {
      x*=width;
      y*=height;
      z*=z<0?1.18:.93;
    } else {
      const along=smooth(30,122,z);
      x*=(ear-4)/101*(1-along)+along*(.95+.54*(width-.75));
      z-=19+9*(1-along);
      y+=4-7*along;
    }
    fit.setXYZW(i,x/1000,origin+y/1000,z/1000,1);
  }
  const kept=[];
  for(let i=0;i<a.position.count;i+=3){
    const k=a.facePart.getX(i);
    if(k>P.neck&&k<P.chain&&k!==P.phoneNeck) {
      if(!visible.has(k)||(k===P.cowlHide&&(!avatar.hairShell||a.region.getX(i)!==8)))continue; // #3470: the beard grows on the head itself (src/avatarwhiskers.js)
      for(let j=i;j<i+3;j++)point(j,k);
    } else if(k===P.head)continue;
    kept.push(i,i+1,i+2);
    // The inside of the long locks is visible behind the jaw down to the shoulders.
    if(k===P.hair&&lk.style===1&&a.position.getY(i)<origin-.04)kept.push(i,i+2,i+1);
  }
  g.setAttribute('armPump',fit);
  return kept;
}
