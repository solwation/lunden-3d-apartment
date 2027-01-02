// Final threshold/exit cases only. Real Player + explicit analytic support/collision collaborators, no renderer/World bootstrap.
import test from'node:test';import assert from'node:assert/strict';import * as T from'three';import{Player}from'../src/player.js';import{BICYCLE as C}from'../src/config.js';
const world=()=>({size:{x:5.75,z:12.1},levels:[{segments:[],footprints:[]},{segments:[],footprints:[]}],doors:[],roofs:{above:()=>Infinity,under:()=>null}});
function make(height,x=0,speed=0){const p=new Player(world(),new T.PerspectiveCamera());p.pos.set(x,height(x),500);p.bikeGround=(x,z)=>height(x);p.groundAt=(x,z)=>height(x);p.bikeClear=()=>true;p.bikeSteepUp=()=>false;p.riding={bike:{place(){},ridden:true,pick:{visible:false}},yaw:0,speed,groundVy:0,lastStanding:p.pos.clone()};p.riding.pitch=p.bikeSupport(p.pos,0).pitch;p.camera.rotation.y=-Math.PI/2;p.analog.y=1;return p;}
const bump=x=>100-.16*x+.9*Math.exp(-(((x-30)/1.3)**2)/2);
for(const dt of[1/120,1/60,.05,.1])test('final threshold actual wheel-supported rise/flight/one landing dt '+dt,()=>{const p=make(bump),lands=[];p.onLand=(drop,gap)=>lands.push({drop,gap});let maxGap=0,air=0;for(let t=0;t<10;t+=dt){p.update(dt);const s=p.bikeSupport(p.pos,p.riding.yaw);maxGap=Math.max(maxGap,p.pos.y-s.y);air+=p.riding.airborne?1:0;assert(p.pos.toArray().every(Number.isFinite));assert(p.riding.speed<=C.motion.maxSpeed);}assert(air>0&&maxGap>.03);assert.equal(lands.length,1);console.log(JSON.stringify({dt,maxGap,lands}));});
for(const [name,height,x,v]of[['slow',bump,28,3],['flat',()=>100,0,0]])test('final threshold '+name+' negative control',()=>{const p=make(height,x,v);for(let i=0;i<200;i++){p.update(.05);assert(!p.riding.airborne);assert(!p.fall);}});
test('airborne/falling exit refuses even a valid lastStanding; grounded exit remains legal',()=>{const p=make(()=>100),r=p.riding;p.pos.y+=1;r.airborne=true;assert(p.bicycleSavePlace().equals(r.lastStanding));const before=p.pos.clone();assert.equal(p.dismountBicycle(),false);assert(p.pos.equals(before));assert.equal(p.riding,r);r.airborne=false;p.fall={top:101,gap:1};assert.equal(p.dismountBicycle(),false);p.fall=null;p.pos.y=100;assert.equal(p.dismountBicycle(),true);assert.equal(p.riding,null);assert.equal(p.pos.y,100);});
// #1948: an air pitch that puts the nose into rising ground just above the landing must not hold the bicycle in the air for good.
test('a nose-down bicycle just above an uphill landing settles on its wheels and can be left',()=>{const p=make(x=>100+.5*x),r=p.riding,rest=p.bikeSupport(p.pos,0);p.pos.y=rest.y+.03;r.airborne=true;r.pitch=-.384;p.analog.y=0;
  assert(!p.bikeHull(p.pos,0,[],{...rest,pitch:r.pitch}),'fixture: the air pose is blocked by the slope');for(let i=0;i<30;i++)p.update(1/60);
  assert(!r.airborne&&!p.fall);assert(Math.abs(p.pos.y-p.bikeSupport(p.pos,r.yaw).y)<1e-6);assert(Math.abs(r.pitch-rest.pitch)<.02);assert.equal(p.dismountBicycle(),true);});

test('room impact frees either ride, clears movement and keeps the accepted fall (#3594)',()=>{
  for(const scooter of [false,true]) {
    const p=make(()=>0,0,6), bike=p.riding.bike, impact={driver:true,dead:false,yaw:0};
    bike.isScooter=scooter;
    p.keys.add('KeyW');
    let fall;
    p.onCrash=event=>{fall=event;};
    assert.ok(p.landCrash(0,0,impact));
    assert.equal(p.riding,null);
    assert.equal(bike.ridden,false);
    assert.ok(bike.pick.visible);
    assert.equal(p.keys.size,0);
    assert.equal(p.analog.y,0);
    assert.equal(fall.impact,impact);
    assert.ok(Number.isFinite(fall.lie));
    assert.ok(p.pos.distanceTo(fall.from)>0);
  }
});

test('a pedestrian with no free landing nearby falls in place (#3594)',()=>{
  const p=make(()=>0), start=p.pos.clone(), impact={driver:false,dead:true,yaw:0};
  p.riding=null;
  p.bikeClear=()=>false;
  let fall;
  p.onCrash=event=>{fall=event;};
  assert.ok(p.landCrash(Math.PI,0,impact));
  assert.deepEqual(p.pos,start);
  assert.equal(fall.impact,impact);
});
