// node tools/sandspadebrowser.cjs BASE OUT [desktop|phone] : #3590 in the real game, on a desktop and a phone: joining a room whose things were saved before
// the sandboxes' toys (cloudflare/life.js itself, run in the page) leaves a spade in every sandbox; take it, dig up a worm, put it back; another
// player's spade is made up for. Needs PLAYWRIGHT_MODULE (testkit.cjs); run with tools/browsertest.sh. Pictures in OUT.
const kit=require('./testkit.cjs'),fs=require('fs');const [base,out,only]=process.argv.slice(2);fs.mkdirSync(out,{recursive:true});
const check=(ok,what,data)=>{console.log(ok?'PASS':'FAIL',what,data===undefined?'':JSON.stringify(data));if(!ok)process.exitCode=1};
(async()=>{const b=await kit.launch();try{for(const kind of only?[only]:['desktop','phone']){const errors=[],phone=kind==='phone';
const ctx=await b.newContext(phone?{viewport:{width:844,height:390},isMobile:true,hasTouch:true}:{viewport:{width:900,height:600}}),page=await ctx.newPage();page.on('pageerror',e=>errors.push(e.message));
await page.goto(`${base}/?time=13&month=7&weather=clear&freeze&cloud=&test=lazy`,{waitUntil:'commit'});await page.waitForFunction(()=>window.__app?.digging&&window.__lifeShare,null,{timeout:200000,polling:250});await kit.skipNameDialog(page);
const ev=(f,...v)=>page.evaluate(f,...v),shot=n=>kit.shot(page,`${out}/${kind}-${n}.jpg`,{frames:1,...(phone?{viewport:{width:844,height:390}}:{})});
await ev(async(phone)=>{const a=__app,S=__lifeShare,I=a.life.items;a.renderer.setAnimationLoop(null);a.touch.enabled=phone;document.body.classList.toggle('touch',phone);a.showOverlay(false);
 const {RoomLife}=await import('/cloudflare/life.js'),{heldItem}=await import('/src/holdable.js'),wait=ms=>new Promise(r=>setTimeout(r,ms));
 let clock=1e6;const me={id:'me',a:{i:'me',s:{p:[0,0,0]}},inbox:[]},other={id:'other',a:{i:'other',s:{p:[0,0,0]}},inbox:[]},peers=[me];
 const room=new RoomLife(null,(w,t)=>w.inbox.push(JSON.parse(t)),()=>peers.map(w=>({ws:w,a:w.a})),()=>clock),sent=[];
 S.connected=()=>true;S.me=()=>'me';S.now=()=>clock/1000;S.send=m=>{sent.push(structuredClone(m));return true};
 window.G={room,peers,other,wait,held:()=>heldItem()?.item?.type??null,
  look(px,pz,tx,ty,tz){a.player.spawn(px,pz,Math.atan2(-(tx-px),-(tz-pz)));const e=a.camera.position;for(let i=0;i<3;i++)a.step(.03);a.camera.rotation.x=Math.atan2(ty-e.y,Math.hypot(tx-e.x,tz-e.z));for(let i=0;i<3;i++)a.step(.03)},
  run(s,d=.05){for(let t=0;t<s;t+=d)a.step(d)},
  rows:()=>['prompt','action','choices'].map(i=>document.getElementById(i)).filter(e=>!e.hidden&&getComputedStyle(e).display!=='none').map(e=>e.innerText.trim()),
  async sync(s=3){for(let i=0;i<s;i++){clock+=1000;for(const m of me.inbox.splice(0))S.receive(m);S.update();for(const m of sent.splice(0))await room.handle(me,me.a,{s:[],x:[],...m},clock)}for(const m of me.inbox.splice(0))S.receive(m)},
  async join(){S.receive({t:'li',k:'reset'});await room.welcome(me,clock);await G.sync()},
  toys:()=>I.all().filter(i=>/^sand/.test(i.type)).map(i=>`${i.type}@${i.place.store??i.place.at}`).sort(),
  spot(){const v=a.life.views.get(I.ofType('sandSpade').find(i=>i.place.store==='sandbox0').id);return v.model.getWorldPosition(new v.model.position.constructor())},
  // an old room: everything of ours but the toys
  async old(){for(const i of I.all())if(!/^sand/.test(i.type)&&i.place.at==='slot')room.state.set(i.id,{e:{id:i.id,type:i.type,place:{...i.place}},h:null,pv:null})}};
 await Promise.all([...a.life.views.values()].map(v=>v.view.ready).filter(Boolean));await G.old();},phone);
const lock=async()=>{if(!phone&&!await ev(()=>!!document.pointerLockElement)){await ev(()=>{document.getElementById('game-canvas').requestPointerLock()});await page.waitForFunction(()=>!!document.pointerLockElement,null,{timeout:15000,polling:100})}};await lock(); // (the desk plays with the mouse locked)
// as a player does it: a tap on the button that shows (Playwright refuses one that something covers), E at the desk
const use=async re=>{if(phone){const c=page.locator('#choices button').filter({hasText:re});await ((await c.count())?c.first():page.locator('#action').filter({hasText:re})).tap({timeout:15000})}else await page.keyboard.press('e');await ev(()=>G.run(.3))};
const view=()=>ev(()=>G.look(-25.9,28.1,-23.6,.1,25.4));
// as it was: the room's things replace ours and nothing is laid out
await ev(async()=>{const S=__lifeShare,f=S.onWelcome;S.onWelcome=null;await G.join();S.onWelcome=f});
check((await ev(()=>G.toys())).length===0,`${kind}: before, an old room has no toys at all`);await view();await shot('before');
await ev(async()=>{await G.join();await Promise.all([...__app.life.views.values()].map(v=>v.view.ready).filter(Boolean));await G.sync()});
const toys=await ev(()=>G.toys());check(toys.length===7&&['sandbox0','sandbox1'].every(s=>toys.includes(`sandSpade@${s}`)),`${kind}: both sandboxes have their toys`,toys);
check(await ev(()=>[...G.room.state.values()].filter(v=>/^sand/.test(v.e.type)).length===7),`${kind}: and the room has them`);await view();await shot('sandbox');
await ev(()=>{const p=G.spot();G.look(p.x,p.z+.55,p.x,p.y+.02,p.z)});console.log(kind,'aim',await ev(()=>G.rows()));await use(/ta /i);
check(await ev(()=>G.held()==='sandSpade'),`${kind}: the spade is taken`);
await ev(()=>G.look(-41,22.3,-41,0,22.9));console.log(kind,'lawn',await ev(()=>G.rows()));
await ev(()=>{__app.digging.rnd=()=>0});await use(/gräv/i);await ev(async()=>{G.run(3);await G.wait(300);await Promise.all([...__app.life.views.values()].map(v=>v.view.ready).filter(Boolean));G.run(.1)});
check(await ev(()=>__app.digging.worms.size===1&&__app.digging.holes.length===1),`${kind}: a worm is dug up`);await ev(()=>{const w=__app.digging.nearest(-41,23,3);G.look(w.x,w.z-.7,w.x,.02,w.z)});await shot('worm');
await ev(()=>{const s=[-24.9,26.6];G.look(-24.9,27.9,...[s[0],.15,s[1]])});console.log(kind,'back',await ev(()=>[G.rows(),__app.focus().focused?.name]));await shot('put-back');
await use(/lägg|ställ/i);await ev(()=>G.sync());
check(await ev(()=>G.held()===null&&G.toys().filter(t=>t==='sandSpade@sandbox0').length===1),`${kind}: the spade is back in the sandbox`,await ev(()=>G.toys()));
// another player takes it and keeps it
const taken=await ev(async()=>{G.peers.push(G.other);const e=[...G.room.state.values()].find(v=>v.e.type==='sandSpade'&&v.e.place.store==='sandbox0').e;
 await G.room.handle(G.other,G.other.a,{n:1,s:[{...e,home:{at:'slot',store:'sandbox0',slot:0},place:{at:'hand'}}],x:[]},2e6);await G.sync();const gone=G.toys();
 for(let i=0;i<90;i++)__app.digging.update(1);await G.sync();return{gone,back:G.toys()}});
check(!taken.gone.includes('sandSpade@sandbox0')&&taken.back.includes('sandSpade@sandbox0'),`${kind}: a spade another player keeps is made up for`);
check(!errors.length,`${kind}: no errors`,errors.slice(0,3));await ctx.close();}
}finally{await b.close()}})().catch(e=>{console.error(e);process.exit(1)});
