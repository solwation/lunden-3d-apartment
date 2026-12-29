// #3396. Run with tools/browsertest.sh against the local origin.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const kit = require('./testkit.cjs');
const [, , origin, out, mode] = process.argv;
if (require.main===module) fs.mkdirSync(out,{recursive:true});
const results = {};
async function benchmark(page,enabled) {
  return page.evaluate(async enabled=>{
    const {avatarLook} = await import('/src/config.js');
    const {T,renderer,scene,camera} = H;
    const people = Array.from({length:8},(_,i)=>({...avatarLook('3396-'+i),gender:i%2,age:i,bodyBuild:i,
      height:180,style:0,facial:0,hat:0,glasses:0}));
    H.setLooks(people);
    renderer.setSize(640,216);
    Object.assign(camera,{left:-2,right:2,top:.675,bottom:-.675});
    camera.position.set(0,1.35,3);
    camera.lookAt(0,1.35,0);
    camera.updateProjectionMatrix();
    H.avatars.forEach((a,i)=>{a.object.position.x=(i-3.5)*.49;});
    const gl = renderer.getContext(), pixel = new Uint8Array(4);
    function frame() {
      renderer.render(scene,camera);
      // Wait for completed work, not just issuing the commands.
      gl.readPixels(320,108,1,1,gl.RGBA,gl.UNSIGNED_BYTE,pixel);
    }
    frame();
    await Promise.all(H.avatars.map(a=>a.portraitPending));
    if (H.avatars.some(a=>!!a.portrait!==enabled)) throw Error('Wrong portrait active');
    for(let i=0;i<4;i++) frame();
    const samples = [];
    for(let i=0;i<16;i++){
      const start = performance.now();
      frame();
      samples.push(+(performance.now()-start).toFixed(2));
    }
    const sorted=samples.slice().sort((a,b)=>a-b);
    const head = H.avatars[0].portrait;
    const headTriangles = head ? head.root.children.reduce((sum,m)=>sum+m.geometry.index.count/3,0) : 0;
    const downloads=performance.getEntriesByType('resource').filter(e=>/avatar-head-.*bin|avatarhead(skin)?\.js|avatar-skin-.*webp|fflate\.module/.test(e.name))
      .map(e=>[new URL(e.name).pathname,e.encodedBodySize]);
    return {triangles:renderer.info.render.triangles,calls:renderer.info.render.calls,
      headTriangles,downloads,medianMs:(sorted[7]+sorted[8])/2,samples,frame:'640x216, eight figures, WebGL readback',gpu:gl.getParameter(gl.getExtension('WEBGL_debug_renderer_info').UNMASKED_RENDERER_WEBGL)};
  },enabled);
}

async function expressions(page,out,tier) {
  const result = await page.evaluate(async()=>{
    const {updatePortrait} = await import('/src/olofportrait.js');
    const people = H.avatars;
    const [,blink,gaze,speech,smile,kiss,tilt] = people;
    const {root,originalIndex,bodyIndex} = blink.portrait;
    const origin = root.getWorldPosition(new H.T.Vector3());
    origin.z += 1;
    const ray = new H.T.Raycaster(origin,new H.T.Vector3(0,0,-1));
    const hits = ()=>ray.intersectObject(blink.mesh,false).map(h=>h.face.a);
    const before = hits();
    blink.setSuit(true);
    const skull = before.some(i=>blink.mesh.geometry.attributes.rifleSkull.getX(i));
    const suit = !root.visible && blink.mesh.geometry.index===originalIndex && JSON.stringify(before)===JSON.stringify(hits());
    blink.setSuit(false);
    const neutral = tilt.portrait.root.getWorldQuaternion(new H.T.Quaternion());
    blink.material.userData.u.uBlink.value=1;
    gaze.material.userData.u.uGaze.value.set(.004,.002);
    speech.material.userData.u.uMouth.value=1;
    smile.greetingSmile=1;
    kiss.material.userData.u.uKiss.value=1;
    tilt.bones.head.rotation.z=.14;
    people.forEach(a=>updatePortrait(a));
    H.draw('front',false,.32);
    const weight = (a,k)=>a.portrait.face.morphTargetInfluences[a.portrait.face.morphTargetDictionary[k]];
    return {
      skull, suit, restored:root.visible && blink.mesh.geometry.index===bodyIndex,
      olof:people[0].portrait.face.name==='OlofFace',
      blink:!blink.portrait.eyes[0].visible&&weight(blink,'blink')===1,
      gaze:gaze.portrait.eyes[0].rotation.y>0&&gaze.portrait.eyes[1].rotation.x<0,
      speech:weight(speech,'speech')===1&&weight(kiss,'speech')===0,
      smile:weight(smile,'smile')===1,
      kiss:weight(kiss,'kiss')===1,
      tilt:neutral.angleTo(tilt.portrait.root.getWorldQuaternion(new H.T.Quaternion()))>.1
    };
  });
  assert.ok(Object.values(result).every(Boolean),JSON.stringify(result));
  await page.screenshot({path:out+'/'+tier+'-expression.png'});
  return result;
}


module.exports = { benchmark };
if (require.main===module) (async()=>{
  const browser = await kit.launch();
  try {
    for (const tier of ['desktop','phone']) {
      const suffix = tier==='phone'?'&lowmem':'';
      const url = origin+'/tools/verify-avatar-head.html?test'+suffix;
      const stats = results[tier] = {};
      if (!mode) {
        const baseline = await browser.newPage();
        await baseline.goto(url);
        await baseline.waitForFunction(()=>window.__ready);
        stats.before = await benchmark(baseline,false);
        assert.equal(stats.before.downloads.some(([url])=>url.includes('avatar-head-')||url.includes('avatarhead.js')),false);
        await baseline.close();
      }
      const page = await browser.newPage({viewport:{width:1680,height:370}});
      const requests = [], errors = [];
      page.on('request',req=>{ if (/avatar-head-.*bin/.test(req.url())) requests.push(req.url()); });
      page.on('pageerror',err=>{errors.push(err.message);console.error(err);});
      page.on('console',msg=>{ if (['warning','error'].includes(msg.type())) console.log(msg.text().slice(0,250)); });
      await page.goto(url+'&heads');
      await page.waitForFunction(()=>window.__ready);
      await page.evaluate(async()=>{
        const { sessionStartLook } = await import('/src/olofname.js');
        const base = {...H.looks[0], skin:0xc39178, hair:0x493326, neck:4, cut:0};
        const people = [
          {gender:0,age:0,bodyBuild:4},
          {gender:1,age:0,bodyBuild:4},
          {gender:0,age:9,bodyBuild:0,jaw:1,noseSize:7,noseForm:1,eyes:0x668875},
          {gender:1,age:6,bodyBuild:8,headWidth:6,headLength:2,eyeShape:2,noseWidth:5},
          {gender:0,age:3,bodyBuild:8,jaw:7,headWidth:6,noseSize:3,noseWidth:7,ears:7},
          {gender:1,age:2,bodyBuild:1,headLength:7,eyeShape:7,eyeSize:6,noseForm:2,noseSize:1},
        ];
        H.examples = [sessionStartLook('Olof W',null,'Olof W',1), ...people.map(p=>({...base,...p}))];
        H.renderer.setSize(1680,370);
        H.setLooks(H.examples);
        H.draw('front',false,.32);
      });
      await page.waitForFunction(()=>H.avatars.every(a=>a.portrait),null,{timeout:90000});
      for (const angle of ['front','profile','quarter']) {
        await page.evaluate(angle=>H.draw(angle,false,angle==='profile' ? .425 : .32),angle);
        await page.screenshot({path:out+'/'+tier+'-'+angle+'.png'});
      }
      stats.expressions = await expressions(page,out,tier);
      if (!mode) {
        stats.after = await benchmark(page,true);
        assert.ok(stats.after.headTriangles<=(tier==='phone'?6609:22304));
      }
      assert.equal(requests.length,1);
      assert.ok(requests[0].includes('avatar-head-'+tier+'.bin'));
      assert.deepEqual(errors,[]);
      console.log(tier,stats);
      fs.writeFileSync(out+'/result.json',JSON.stringify(results,null,2)+'\n');
      await page.close();
      if(mode==='quick') break;
    }
  } finally { await browser.close(); }
})().catch(err=>{console.error(err);process.exitCode=1;});
