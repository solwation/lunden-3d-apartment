// #3427: measure the actual asphalt/patch meshes and drive the real Player at both scooter limits.
// tools/browsertest.sh node tools/scooter3427browser.cjs http://localhost:8427 OUT [before]
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict'),kit=require('./testkit.cjs');
const [url,out,phase]=process.argv.slice(2);
(async()=>{
 const browser=await kit.launch(),errors=[];
 try{
  fs.mkdirSync(out,{recursive:true});
  const ctx=await browser.newContext({viewport:kit.FULL});
  await ctx.route('https://cdn.jsdelivr.net/npm/three@0.170.0/**',r=>r.fulfill({path:path.join(process.env.THREE_DIR||'node_modules/three',r.request().url().split('0.170.0/')[1])}));
  const page=await ctx.newPage();page.on('pageerror',e=>errors.push(e.message));
  await page.goto(url+'/?shot&cloud=&mp=0&test=lazy&time=13&freeze&month=6&weather=clear&at=24.6,-7,180,-20',{waitUntil:'commit'});
  await page.waitForFunction(()=>window.__app?.scooters,null,{timeout:300000});
  await kit.skipNameDialog(page);
  const data=await page.evaluate(async()=>{
   const T=await import('three'),{SITE,STREET_WEAR}=await import('/src/config.js'),a=__app,p=a.player;
   a.renderer.setAnimationLoop(null);a.showOverlay(false);a.step(0);a.scene.updateMatrixWorld(true);
   const patch=a.scene.getObjectByName('street-asphalt-patches'),road=a.scene.getObjectByName('site-asphalt');
   const y=(mesh,x,z)=>new T.Raycaster(new T.Vector3(x,2,z),new T.Vector3(0,-1,0)).intersectObject(mesh,false)[0]?.point.y;
   const heights=[...SITE.street.patches,...STREET_WEAR.patches].map(([x,z,w,d])=>{
    const gap=[];for(const dx of [-.49,0,.49])for(const dz of [-.49,0,.49])gap.push(y(patch,x+dx*w,z+dz*d)-y(road,x+dx*w,z+dz*d));
    return {x,z,road:y(road,x,z),patch:y(patch,x,z),min:Math.min(...gap),max:Math.max(...gap)};
   });
   const sc=a.scooters.scooters[0];sc.ridden=true;sc.pick.visible=false;
   const runs=[];
   function ride(x,z,dx,dz,length,tuned){
    sc.tuned=tuned;
    const yaw=Math.atan2(-dz,dx),speed=sc.motionProfile().speed;
    p.pos.set(x,p.groundAt(x,z,1),z);
    const rest=p.bikeSupport(p.pos,yaw);p.pos.y=rest.y;
    const r=p.riding={bike:sc,yaw,pitch:rest.pitch,speed,airborne:false,groundVy:0,lastStanding:p.pos.clone()};
    p.camera.rotation.y=yaw-Math.PI/2;p.keys.add('KeyW');p.vy=0;p.fall=null;
    const distance=()=>dx*(p.pos.x-x)+dz*(p.pos.z-z);
    let low=speed,air=0;
    for(let i=0;i<240&&distance()<length;i++){
     p.bikeStep(1/60);low=Math.min(low,r.speed);air=Math.max(air,r.clear||0);
     if(!r.speed)break;
    }
    runs.push({x,z,dx,dz,kmh:3.6*speed,length,travel:distance(),minKmh:3.6*low,air});
   }
   for(const tuned of [false,true]){
    ride(24.6,-16,0,1,16,tuned);ride(24.6,0,0,-1,16,tuned);
    ride(26,-16,0,1,16,tuned);ride(26,0,0,-1,16,tuned);
    ride(19,-4,1,0,7.5,tuned);ride(26.5,-4,-1,0,7.5,tuned);
   }
   p.keys.clear();
   return {heights,runs};
  });
  console.log(JSON.stringify(data));fs.writeFileSync(path.join(out,'result.json'),JSON.stringify(data,null,2)+'\n');
  for(const [name,x,z,lookX,lookZ] of [['south',24.6,-7,24.6,-3.6],['north',24.6,-1,24.6,-4.4],['store',21.4,-5.7,25.8,-3.9]]){
   await page.evaluate(([x,z,tx,tz])=>{
    const a=__app,p=a.player,r=p.riding;
    r.yaw=Math.atan2(z-tz,tx-x);r.pitch=0;r.speed=0;
    p.pos.set(x,p.groundAt(x,z,1),z);p.bikePose();
    if(x===21.4){a.camera.position.set(x+.8,p.pos.y+.3,z-.6);a.camera.lookAt(tx,p.groundAt(tx,tz,1)+.2,tz);}
    a.camera.updateMatrixWorld(true);a.testMode.setFull(true);a.testMode.draw();
   },[x,z,lookX,lookZ]);
   await page.screenshot({path:path.join(out,name+'.jpg'),quality:90,timeout:180000});
  }
  assert.deepEqual(errors,[]);
  for(const r of data.runs){
   assert(r.travel>=r.length&&r.minKmh>0.9*r.kmh,JSON.stringify(r));
   if(r.dx)assert(r.air>0,'the kerb still launches a scooter');
  }
  if(phase!=='before')for(const h of data.heights)assert(Math.abs(h.min-.004)<.0001&&Math.abs(h.max-.004)<.0001,JSON.stringify(h));
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
