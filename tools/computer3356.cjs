// #3356: two isolated browsers using the real panel and monitor texture. Only the room transport is local.
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const {chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright');
const [url,out]=process.argv.slice(2);
(async()=>{
 const browser=await chromium.launch({executablePath:process.env.CHROME_PATH}),errors=[];
 try{
  fs.mkdirSync(out,{recursive:true});
  async function client(id){
   const p=await browser.newPage({viewport:{width:1080,height:760},hasTouch:true});
   p.on('pageerror',e=>errors.push(e.message));
   await p.route('**/src/bootstrap.js*',r=>r.fulfill({contentType:'text/javascript',body:''}));
   await p.route('https://cdn.jsdelivr.net/npm/three@0.170.0/**',r=>r.fulfill({path:path.join(__dirname,'../node_modules/three',r.request().url().split('0.170.0/')[1])}));
   await p.goto(url,{waitUntil:'domcontentloaded'});
   await p.evaluate(async id=>{
    const T=await import('three'),{ComputerHub}=await import('/src/computerhub.js'),{GameBoards}=await import('/src/gameboards.js');
    const {LEVELS}=await import('/src/config.js'),{playerLocalStorage:store}=await import('/src/playerprofiles.js');
    const boards=new GameBoards({name:()=>'Spelprov'});
    const template=document.querySelector('#cinema-player'),canvas=document.createElement('canvas');
    document.body.replaceChildren(template,canvas);
    const target={kind:'pc',mediaId:'pc-home',mesh:new T.Mesh(new T.PlaneGeometry(.65,.38)),isOpen:false,toggle(){this.isOpen=!this.isOpen;}};
    const hub=new ComputerHub({canvas,targets:[target],template,boards,onOpen(){},onClose(){}});
    const s=hub.sessions.get(target.mediaId),sent=[],frames=[];
    hub.connect({ready:()=>true,id:()=>id,send:m=>!!sent.push(m),screen:m=>!!frames.push(m),watchers:()=>true});
    const pos=new T.Vector3(s.info.x,LEVELS[s.info.level].floor,s.info.z),camera=new T.PerspectiveCamera();
    const update=()=>hub.update({pos},camera,null,true);
    const state=(q,app,owner='a',power=true)=>hub.receive({screen:target.mediaId,k:'state',now:Date.now(),s:{q,power,app,owner,name:'Spelprov',video:'',position:0,playing:false,at:Date.now()}});
    window.probe={hub,target,s,boards,sent,frames,update,state,store};
    update();state(1,'menu',null,false);
    if(id==='a')hub.show(target);
    state(2,'menu',null);
    if(id==='a')hub.show(target);
    state(3,'menu');
   },id);
   return p;
  }
  const a=await client('a'),b=await client('b');
  const dialog=a.locator('#computer-pc-home');
  assert.deepEqual(await a.evaluate(()=>probe.sent.slice(-2).map(m=>m.k)),['power','claim']);
  assert.deepEqual(await dialog.locator('[data-app]').evaluateAll(nodes=>nodes.map(n=>n.dataset.app)),['menu','youtube','blocks']);
  await dialog.screenshot({path:path.join(out,'meny.png')});
  async function choose(app,q){
   await dialog.locator('[data-app='+app+']').click();
   assert.equal(await a.evaluate(()=>probe.sent.at(-1).app),app);
   for(const p of [a,b])await p.evaluate(([q,app])=>probe.state(q,app),[q,app]);
  }
  await choose('youtube',4);
  assert(await dialog.locator('form').isVisible());
  await choose('menu',5);
  assert(!await dialog.locator('form').isVisible());
  await choose('blocks',6);
  for(const p of [a,b])assert(await p.evaluate(()=>['nes','snake','meteors'].every(app=>!probe.state(100,app)&&probe.s.player.state.app==='blocks')));
  assert(await b.evaluate(()=>probe.s.arcadeStart.disabled&&!probe.s.inWorld&&!probe.s.run));
  await a.keyboard.press('Space');
  const x=await a.evaluate(()=>probe.s.run.game.piece.x);
  await a.keyboard.press('ArrowLeft');
  assert.equal(await a.evaluate(()=>probe.s.run.game.piece.x),x-1);
  await a.keyboard.press('ArrowUp');
  await dialog.locator('[data-pad=hard]').tap();
  await a.keyboard.press('ArrowRight');
  await a.keyboard.press('Space');
  const score=await a.evaluate(()=>probe.s.run.game.score);
  assert(score>0);
  await a.waitForTimeout(70);
  const frame=await a.evaluate(()=>{probe.update();return probe.frames.at(-1);});
  assert.equal(frame.app,'blocks');
  assert(await b.evaluate(frame=>probe.hub.receiveScreen({...frame,i:'a'}),frame));
  await b.evaluate(()=>probe.update());
  assert.equal(await b.evaluate(()=>probe.s.feed.data.score),score);
  async function image(p,name){
   const data=await p.evaluate(()=>probe.s.target.mesh.material.map.image.toDataURL());
   fs.writeFileSync(path.join(out,name+'.png'),Buffer.from(data.split(',')[1],'base64'));return data;
  }
  assert(await image(a,'klossar')===await image(b,'askadare'));
  await dialog.screenshot({path:path.join(out,'kontroller.png')});
  const kept=await a.evaluate(async()=>{
   const {store,boards}=probe,key='lunden.gameBest.meteoriter',old='[{"score":120}]';
   store.setItem(key,old);await boards.submit('meteoriter',{score:99});
   return store.getItem(key)===old;
  });
  assert(kept);
  for(let i=0;i<30&&await a.evaluate(()=>probe.s.run.game.running);i++)await a.keyboard.press('Space');
  await a.waitForTimeout(80);await a.evaluate(()=>probe.update());
  const top=await a.evaluate(()=>probe.boards.top('klossar'));
  assert.equal(top.length,1);assert(top[0].score>=score);
  await a.waitForTimeout(80);await a.evaluate(()=>probe.update());
  await image(a,'poang');
  await a.keyboard.press('Escape');
  assert(await a.evaluate(()=>!probe.hub.open&&!probe.hub.worldSession));
  assert.deepEqual(errors,[]);
  console.log('PASS menu, YouTube panel, Klossar keys/touch, owner and observer, legacy rejection, scores and Escape',{score,top});
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
