// node tools/hedgehogbrowser.cjs BASE OUT [phone] : #3572 in the real game: a spade from the sandbox, where one may dig, a worm, a hedgehog
// that eats it at night and curls up when somebody walks at it. Needs PLAYWRIGHT_MODULE and CHROME_PATH (testkit.cjs). Pictures in OUT.
const kit=require('./testkit.cjs'),fs=require('fs');const [base,out,phone]=process.argv.slice(2);fs.mkdirSync(out,{recursive:true});
const check=(ok,what)=>{console.log(ok?'PASS':'FAIL',what);if(!ok)process.exitCode=1};
(async()=>{const b=await kit.launch(),errors=[];try{const ctx=await b.newContext(phone?{viewport:{width:390,height:700},isMobile:true,hasTouch:true}:{viewport:{width:900,height:600}}),page=await ctx.newPage();page.on('pageerror',e=>errors.push(e.message));page.on('console',m=>{if(['error','warning'].includes(m.type())&&!/favicon|ERR_|WebGL|GPU/.test(m.text()))errors.push(m.text().slice(0,200))});
await page.goto(`${base}/?time=13&month=7&weather=clear&freeze&cloud=&test=lazy`,{waitUntil:'commit'});await page.waitForFunction(()=>window.__app?.hedgehogs&&window.__app?.digging,null,{timeout:200000,polling:250});await kit.skipNameDialog(page);
const ev=(f,...v)=>page.evaluate(f,...v),shot=n=>kit.shot(page,`${out}/${n}.png`,{frames:1});
console.log('boot',JSON.stringify(await ev(async()=>{const a=__app;a.renderer.setAnimationLoop(null);a.showOverlay(false);a.touch.enabled=true;
 const wait=ms=>new Promise(r=>setTimeout(r,ms));
 window.HI=(await import('/src/holdable.js')).heldItem;window.G={wait,look(px,pz,tx,ty,tz){a.player.spawn(px,pz,Math.atan2(-(tx-px),-(tz-pz)));const e=a.camera.position;for(let i=0;i<3;i++)a.step(.03);a.camera.rotation.x=Math.atan2(ty-e.y,Math.hypot(tx-e.x,tz-e.z));for(let i=0;i<3;i++)a.step(.03);},
  prompt:()=>{const f=e=>e&&!e.hidden&&getComputedStyle(e).display!=='none'?e.innerText:null;return{prompt:f(document.getElementById('prompt')),act:f(document.getElementById('action')),rows:[...document.querySelectorAll('button')].filter(e=>/gräv|lägg|ta /i.test(e.innerText)&&e.offsetParent).map(e=>e.innerText.trim())}},
  run(s,d=.05){for(let t=0;t<s;t+=d)a.step(d)},use(){const b=[...document.querySelectorAll('button')].filter(e=>/gräv|ta /i.test(e.innerText)&&e.offsetParent)[0]??document.getElementById('action');b.click()},key(c){for(const t of['keydown','keyup'])dispatchEvent(new KeyboardEvent(t,{code:c,key:c,bubbles:true}));}};
 await Promise.all([...a.life.views.values()].map(v=>v.view.ready).filter(Boolean));
 return {toys:a.life.items.all().filter(i=>/^sand|worm/.test(i.type)).map(i=>[i.id,i.place.store,i.place.slot]),err:0};})));
await ev(()=>{G.look(-24,29,-23.9,.1,25.9)});await shot('sandbox');
await ev(()=>{const a=__app,v=a.life.views.get(a.life.items.ofType('sandSpade')[0].id),p=v.model.getWorldPosition(new v.model.position.constructor());G.look(p.x,p.z+.55,p.x,p.y+.02,p.z)});
console.log('aim toy',JSON.stringify(await ev(()=>G.prompt())));await shot('aim-spade');
await ev(()=>{G.use();G.run(.3)});console.log('held',await ev(()=>HI()?.item?.type));
check(await ev(()=>HI()?.item?.type==='sandSpade'),'the spade from the sandbox is in the hand');
await ev(()=>{G.look(-35,23,-35,0,22.5)});console.log('gravel',JSON.stringify(await ev(()=>G.prompt())));
await ev(()=>{G.look(-30,18.6,-30.1,0,18)});console.log('path',JSON.stringify(await ev(()=>G.prompt())));
check(await ev(()=>G.prompt().rows.some(r=>/Plattorna/.test(r))),'slabs are too hard, and it says so');
await ev(()=>{G.look(-41,22.3,-41,0,22.9)});console.log('lawn',JSON.stringify(await ev(()=>G.prompt())));await shot('aim-lawn');
check(await ev(()=>G.prompt().rows[0]==='Gräva efter mask'),'a lawn can be dug');
await ev(()=>{__app.digging.rnd=()=>0;G.use();G.run(.5)});await shot('digging');
await ev(async()=>{G.run(2.4);await G.wait(400);G.run(.2)});console.log('dug',JSON.stringify(await ev(()=>({holes:__app.digging.holes.length,worms:__app.digging.worms.size,near:__app.digging.nearest(-41,23,3),stats:__app.stats.wormsDug,p:G.prompt()}))));
check(await ev(()=>__app.digging.holes.length===1&&__app.digging.worms.size===1&&__app.stats.wormsDug===1),'a hole, a worm and a point');
await ev(async()=>{await Promise.all([...__app.life.views.values()].map(v=>v.view.ready).filter(Boolean));const w=__app.digging.nearest(-41,23,3);G.look(w.x,w.z-.5,w.x,.02,w.z)});console.log('aim worm',JSON.stringify(await ev(()=>G.prompt())));await shot('hole-worm');
await ev(()=>{G.use();G.run(.3)});console.log('worm held',await ev(()=>[HI()?.item?.type,JSON.stringify(__app.life.carried().map(i=>i.type))]));await ev(()=>{G.look(-41,22,-41,1.2,26);G.run(.2)});await shot('worm-hand');
check(await ev(()=>HI()?.item?.type==='earthworm'&&__app.life.carried().some(i=>i.type==='sandSpade')),'the worm in the hand, the spade in a pocket');
console.log('saved',JSON.stringify(await ev(()=>{const r=__app.life.serialize();return{x:r.x?.digs,items:JSON.stringify(r).match(/"earthworm#[^}]*/)?.[0]}})));
// evening
console.log('night',JSON.stringify(await ev(async()=>{const a=__app,H=a.hedgehogs;a.day.hour=22.6;let clk=Date.now()/1000;const o=a.step;a.step=d=>{clk+=d;return o(d)};H.now=()=>clk;a.day.update(0);G.look(-41,24,-41,0,26);for(let i=0;i<400&&!H.hearts;i++){a.step(.02);await G.wait(20)}return{day:a.day.daylight,st:H.state()}})));
check(await ev(()=>__app.hedgehogs.state().every(h=>h.st==='round')),'at night all three are out');
await ev(()=>{const a=__app,H=a.hedgehogs,b=H.animals[0].brain;G.run(1);const d=1.7;G.look(b.x+d*.7,b.z+d*.7,b.x,.08,b.z);a.player.crouch=true;G.run(4);const e=a.camera.position;a.camera.rotation.y=Math.atan2(-(b.x-e.x),-(b.z-e.z));a.camera.rotation.x=Math.atan2(.08-e.y,Math.hypot(b.x-e.x,b.z-e.z));G.run(.1)});
console.log('near',JSON.stringify(await ev(()=>__app.hedgehogs.state()[0])));await shot('hedgehog');
console.log('feed',JSON.stringify(await ev(()=>{const a=__app,H=a.hedgehogs,b=H.animals[0].brain,v=HI();const x=b.x+.6,z=b.z+.5;const T=v.model.position.constructor;v.placeAt(new T(x,a.digging.ground(x,z)+.005,z),.5);const log=[];let bite=0;for(let i=0;i<260;i++){a.step(.05);if(log.at(-1)!==b.st)log.push(b.st);if(b.st==='eat'&&b.t>1.3){bite=1;break}}const e=a.camera.position;a.camera.rotation.y=Math.atan2(-(b.x-e.x),-(b.z-e.z));a.camera.rotation.x=Math.atan2(.05-e.y,Math.hypot(b.x-e.x,b.z-e.z));a.step(.001);return{log,bite,worm:H.animals[0].worm.visible,left:a.digging.worms.size}})));await shot('eating');
console.log('after',JSON.stringify(await ev(()=>{G.run(3);const a=__app;return{fed:a.stats.hedgehogFeeds,st:a.hedgehogs.state()[0].st,best:!!a.bestiary?.rows?.hedgehog}})));
check(await ev(()=>__app.stats.hedgehogFeeds===1&&!__app.digging.worms.size),'it ate the worm from the grass');
const scare=await ev(()=>{const a=__app,b=a.hedgehogs.animals[0].brain,log=[];a.player.crouch=false;for(let i=0;i<70;i++){const p=a.player.pos,d=Math.hypot(b.x-p.x,b.z-p.z);if(d>.9){p.x+=(b.x-p.x)/d*.06;p.z+=(b.z-p.z)/d*.06}a.step(.05);if(log.at(-1)!==b.st)log.push(b.st)}const e=a.camera.position;a.camera.rotation.y=Math.atan2(-(b.x-e.x),-(b.z-e.z));a.camera.rotation.x=Math.atan2(.05-e.y,Math.hypot(b.x-e.x,b.z-e.z));a.step(.01);return log});check(scare.includes('ball'),`walked at it curls up (${scare})`);await shot('ball');
const bad=[...new Set(errors)].filter(e=>!/non-indexed|404/.test(e));check(!bad.length,`no errors ${bad.slice(0,4)}`);
}finally{await b.close()}})().catch(e=>{console.error(e);process.exit(1)});
