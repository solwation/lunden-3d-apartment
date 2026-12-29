// #3397. Same eight-character scene and frame protocol as #3396.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const kit = require('./testkit.cjs');
const {benchmark} = require('./avatarheads3396.cjs');
const [,,origin,out,mode] = process.argv;
const results = {};
fs.mkdirSync(out,{recursive:true});

async function portraits(page,tier) {
  const tiles = await page.evaluate(async()=>{
    const {sessionStartLook}=await import('/src/olofname.js');
    const {skinDetail}=await import('/src/avatarheadskin.js');
    H.base = {...H.looks[0],skin:0xc39178,hair:0x493326,neck:4,cut:0,age:0,bodyBuild:4};
    const examples = [1,0].flatMap(gender=>[0,2,6,9].map((age,i)=>({
      ...H.base,gender,age,bodyBuild:[4,6,3,5][i]
    })));
    H.setLooks([sessionStartLook('Olof W',null,'Olof W',1),...examples]);
    H.renderer.setSize(2250,370);
    H.draw('front',false,.32);
    return examples.map(look=>skinDetail(look).tile);
  });
  assert.deepEqual(tiles,[0,1,2,3,4,5,6,7]);
  const ready = ()=>page.waitForFunction(()=>H.avatars.every(a=>a.portrait),null,{timeout:90000});
  const shot = async (label,angle='front',zoom=.32)=>{
    await page.evaluate(([angle,zoom])=>H.draw(angle,false,zoom),[angle,zoom]);
    const clip=await page.locator('canvas').boundingBox();
    await page.screenshot({path:out+'/'+tier+'-'+label+'.png',clip});
  };
  await ready();
  assert.ok(await page.evaluate(()=>{
    const [olof,person]=H.avatars;
    const shared=person.material.userData.u.uSharedHead;
    person.setSuit(true);
    const hidden=shared.value===0 && !person.portrait.root.visible;
    person.setSuit(false);
    return hidden && shared.value===1 && person.portrait.root.visible &&
      olof.portrait.face.name==='OlofFace' && olof.material.userData.u.uSharedHead.value===0;
  }));
  await shot('day');
  await shot('profile','profile',.42);
  await shot('back','backq',.40);
  await page.evaluate(()=>{
    H.light = H.scene.children.filter(c=>c.isLight).map(l=>[l,l.intensity]);
    H.light.forEach(([l])=>{l.intensity*=.17;});
    const lamp = new H.T.PointLight(0xffcb95,4,4);
    lamp.position.set(-.6,2.1,1);
    H.scene.add(lamp);
    H.lamp = lamp;
  });
  await shot('lamp');
  const tones = await page.evaluate(async()=>{
    H.lamp.removeFromParent();
    H.light.forEach(([l,k])=>{l.intensity=k;});
    const {SKIN_TONES}=await import('/src/config.js');
    H.renderer.setSize(900,410);
    H.setLooks([5,2,9].map(i=>({...H.base,skin:SKIN_TONES[i].c,age:3})));
    H.draw('front',false,.33);
    return H.avatars.map(a=>a.look.skin);
  });
  await ready();
  await shot('tones','front',.33);
  await shot('side','quarter',.34);
  await page.evaluate(()=>{
    H.renderer.setSize(1750,370);
    H.setLooks([{}, {freckles:3,marks:1,blotch:1,skinSeed:5},
      {eyeMakeup:3,lipstick:2,blush:2}, {beardCut:1}, {age:10}, {}, {}].map(extra=>({...H.base,...extra})));
    H.draw('front',false,.32);
  });
  await ready();
  const checks=await page.evaluate(()=>{
    const people=H.avatars;
    const u=people.map(a=>a.material.userData.u);
    u[5].uWet.value=1;
    const a=people[6],sun=new H.T.Vector3(2,5,4).normalize();
    a.setSun(sun,1);
    a.updateSelfShadow(1);
    // Put the existing forearm shadow capsule across this face in the test only.
    const point = a.portrait.root.getWorldPosition(new H.T.Vector3()).add(new H.T.Vector3(0,0,.09)).addScaledVector(sun,.3);
    const v=u[6];
    v.uSelfK.value=1;
    v.uSelfSun.value.copy(sun);
    v.uSelfA.value[4].set(point.x-.18,point.y,point.z,.075);
    v.uSelfB.value[4].copy(point).x+=.18;
    return {
      neck:people.every(p=>p.material.userData.u.uSharedHead.value===1),
      spots:u[1].uSkinVar.value.x>1 && u[0].uSkinVar.value.x===0,
      makeup:u[2].uBlush.value.w>0 && u[2].uMake.value.y>0,
      stubble:u[3].uStubble.value===1,
      wrinkles:u[4].uAge.value.x>0,
      wet:u[5].uWet.value===1,
      shadow:v.uSelfK.value===1
    };
  });
  assert.ok(Object.values(checks).every(Boolean),JSON.stringify(checks));
  await shot('options');
  return {tiles,tones,checks};
}

(async()=>{
  const browser=await kit.launch();
  try {
    for (const tier of ['desktop','phone']) {
      const page=await browser.newPage({viewport:{width:2250,height:370}});
      const requests=[], errors=[];
      page.on('request',req=>{if (/avatar-skin-.*webp/.test(req.url())) requests.push(req.url());});
      page.on('pageerror',err=>{errors.push(err.message);console.error(err);});
      page.on('console',msg=>{
        if (msg.type()==='error' && !msg.text().includes('404')) errors.push(msg.text().slice(0,600));
        if(msg.type()==='warning') console.log(msg.text().slice(0,400));
      });
      await page.goto(origin+'/tools/verify-avatar-head.html?heads'+(tier==='phone'?'&lowmem':''));
      await page.waitForFunction(()=>window.__ready,null,{timeout:90000});
      const stats=results[tier]=await portraits(page,tier);
      if(!mode) stats.after=await benchmark(page,true);
      assert.equal(requests.length,1);
      assert.ok(requests[0].includes('avatar-skin-'+tier+'.webp'));
      assert.deepEqual(errors,[]);
      console.log(tier,stats);
      fs.writeFileSync(out+'/result.json',JSON.stringify(results,null,2)+'\n');
      await page.close();
      if(mode==='quick') break;
    }
  } finally {await browser.close();}
})().catch(err=>{console.error(err);process.exitCode=1;});
