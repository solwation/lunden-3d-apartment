// #2766. Render the real canopy at the living-room camera in isolation.
// Use the original player and parasol coordinates, no level or game lighting.
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const {chromium} = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const [url, out] = process.argv.slice(2);
const read = file => JSON.parse(fs.readFileSync(file, 'utf8'));
const camera = read('unreal/Lunden/Tests/views.json').views.find(v => v.id === 'living-room');
const shots = read('docs/verification/3096/parasol-2766/shots.json').shots;
const native = read('docs/verification/2544/rendered-3/images/capture.json').shots;
async function main() {
  const browser = await chromium.launch({executablePath:process.env.CHROME_PATH, args:['--no-sandbox','--use-angle=swiftshader','--enable-unsafe-swiftshader']});
  try {
    const page = await browser.newPage({viewport:{width:640,height:360}});
    const errors = [];
    page.on('pageerror', e => errors.push(e.message));
    await page.route('**/probe.html', route => route.fulfill({contentType:'text/html', body:
      '<script type="importmap">{"imports":{"three":"/three/build/three.module.js","three/addons/":"/three/examples/jsm/"}}</script>'}));
    await page.route('**/three/**', route => route.fulfill({contentType:'text/javascript',
      path:path.join(process.env.THREE_DIR,new URL(route.request().url()).pathname.slice(7))}));
    await page.goto(url + '/probe.html');
    const result = await page.evaluate(async ({camera,shots})=>{
      const T = await import('three');
      const {Patio,parasol,parasolProfiles,updateParasols} = await import('/src/patio.js');
      const {FURNITURE} = await import('/src/config.js');
      const {sunDirection,dayOfYear} = await import('/src/daycycle.js');
      const {settlePatioParasol} = await import('/tools/unreal-engine/capture-patio.mjs');
      const patio = new Patio(), item = FURNITURE.find(o => o.type === 'parasol'), model = parasol(item);
      model.position.set(item.x,0,item.z);
      model.rotation.y = T.MathUtils.degToRad(item.rot);
      const scene = new T.Scene(), eye = new T.PerspectiveCamera(72,640/360,0.02,100);
      scene.background = new T.Color(0x52667c);
      const key = new T.DirectionalLight(0xfffaf3,2);
      key.position.set(1,2,-1);
      scene.add(model, key, new T.HemisphereLight(0xffffff,0xe8edfa,1.9));
      eye.position.set(camera.x,1.62,camera.z);
      eye.rotation.set(T.MathUtils.degToRad(camera.pitchDeg),T.MathUtils.degToRad(camera.yawDeg),0,'YXZ');
      const renderer = new T.WebGLRenderer({antialias:true});
      renderer.setSize(640,360);
      const frames = [];
      function capture(name,day) {
        renderer.render(scene,eye);
        if (renderer.getContext().isContextLost()) throw Error('lost WebGL context');
        const [{canopy,open}] = parasolProfiles(), {x,y,z} = canopy.scale;
        frames.push({name,open,sunHeight:day.sunDir.y,overcast:day.overcast,manual:patio.saveState(),
          nativeAxes:[x,z,y],roll:T.MathUtils.radToDeg(canopy.rotation.x),png:renderer.domElement.toDataURL().split(',')[1]});
      }
      for (const shot of shots) {
        if (shot.weather !== 'clear') throw Error('clear shots only');
        const day = {month:shot.date[1],sunDir:sunDirection(shot.hour,dayOfYear(...shot.date)),overcast:0};
        for(const dt of [0,0]) updateParasols(day,dt,false);
        if (shot.name === 'summer') {
          updateParasols(day,1/60,false);
          capture('summer-before',day);
        }
        settlePatioParasol(patio,day);
        capture(shot.name,day);
      }
      renderer.dispose();
      return frames;
    },{camera,shots});
    assert.deepEqual(errors,[]);
    assert.deepEqual(result.map(r=>r.open),[0,1/120,1,0]);
    fs.mkdirSync(out,{recursive:true});
    for (const row of result) {
      const i = shots.findIndex(s=>s.name===row.name);
      if (i>=0) {
        const {actual,inputs} = native[i].parasol;
        assert.deepEqual(shots[i].date,native[i].date);
        assert.equal(shots[i].hour,native[i].hour);
        assert.equal(row.open,actual.controller.ParasolOpen);
        assert.equal(row.manual,null);
        assert.equal(actual.controller.ParasolManual,false);
        assert.equal(row.overcast,inputs.overcast);
        assert.ok(Math.abs(row.sunHeight-inputs.sunHeight)<1e-6);
        assert.ok(row.nativeAxes.every((v,k)=>Math.abs(v-actual.relativeScale[k])<1e-6));
        assert.ok(Math.abs(row.roll-actual.relativeRotationRollPitchYaw[0])<1e-6);
      }
      fs.writeFileSync(path.join(out,row.name+'.png'),Buffer.from(row.png,'base64'));
      delete row.png;
    }
    fs.writeFileSync(path.join(out,'isolated.json'),JSON.stringify({camera,frames:result},null,2)+'\n');
  } finally { await browser.close(); }
}
main().catch(e=>{console.error(e);process.exitCode=1;});
