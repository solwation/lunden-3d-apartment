// #3407: only the pause button top right; statistics, sound and furniture work from Paus > Inställningar, on desktop and phone.
//   PLAYWRIGHT_MODULE=... CHROME_PATH=... node tools/settingsrowstest.cjs http://localhost:8000/ OUT_PREFIX   (real clicks and taps; the 3D loop stops meanwhile)
const {chromium}=require(process.env.PLAYWRIGHT_MODULE||'playwright');const [,,base,out]=process.argv;let bad=0;
const ck=(c,m)=>{console.log((c?'PASS ':'FAIL ')+m);if(!c)bad++};
(async()=>{const b=await chromium.launch({executablePath:process.env.CHROME_PATH||undefined,headless:true,args:['--use-angle=d3d11','--ignore-gpu-blocklist','--mute-audio']});
for(const phone of[false,true]){const n=phone?'mobil':'dator';
const c=await b.newContext(phone?{viewport:{width:852,height:393},deviceScaleFactor:2,isMobile:true,hasTouch:true}:{viewport:{width:1280,height:720}});const p=await c.newPage();
p.on('console',m=>{if(m.type()==='error')console.log('ERR',m.text().slice(0,300))});p.on('pageerror',e=>ck(false,n+' pageerror '+e.message));
await p.goto(base+'?cloud=&time=12&month=6&day=20'+(phone?'&phone':''),{waitUntil:'commit'});
await p.evaluate(()=>new Promise(r=>{const i=setInterval(()=>{const x=[...document.querySelectorAll('button')].find(b=>b.textContent.trim()==='Spela online');if(x&&x.getClientRects().length)x.click();if(window.__app?.warm){clearInterval(i);r()}},300)}));console.log(n,'laddad');
await p.waitForTimeout(2500);await p.evaluate(()=>{const r=__app.renderer;r.setPixelRatio(.5);r.setSize(innerWidth,innerHeight,false);r.setPixelRatio=()=>{}});p.setDefaultTimeout(60000);await p.evaluate(()=>{document.getElementById('player-skip')?.click();document.getElementById('install').hidden=true;document.documentElement.requestFullscreen=undefined});
const press=s=>phone?p.tap(s,{timeout:40000}):p.click(s,{timeout:40000});
if(phone)await p.evaluate(()=>document.getElementById('start-touch').click());else await p.evaluate(()=>{__app.showOverlay(true);__app.showOverlay(false)});
await p.waitForTimeout(1500);
const top=await p.evaluate(()=>[...document.querySelectorAll('#hud-right button')].filter(x=>x.getClientRects().length).map(x=>x.id));ck(top.join()==='pause',n+': bara pausknappen uppe till höger ('+top+')');
await p.screenshot({path:out+'-'+n+'-spel.png'});
await p.evaluate(()=>__app.renderer.setAnimationLoop(null));await press('#pause');await press('#menu-settings');await p.waitForTimeout(300);await p.screenshot({path:out+'-'+n+'-installningar.png'});
const txt=s=>p.textContent(s+' b');
await press('#mute');ck(await txt('#mute')==='Ljud: AV'&&await p.getAttribute('#mute','aria-pressed')==='false',n+': ljudet stängs av');await press('#mute');ck(await txt('#mute')==='Ljud: PÅ',n+': ljudet slås på');
await press('#furniture-btn');ck(await txt('#furniture-btn')==='Möbler och prylar: AV'&&!await p.evaluate(()=>__app.world.furnitureOn),n+': möblerna av');
await press('#furniture-btn');ck(await txt('#furniture-btn')==='Möbler och prylar: PÅ'&&await p.evaluate(()=>__app.world.furnitureOn),n+': möblerna på');
await press('#stats-btn');await p.waitForTimeout(300);ck(await p.isVisible('#stats'),n+': statistiken öppnas');await p.screenshot({path:out+'-'+n+'-statistik.png'});
const hit=await p.evaluate(()=>{const r=document.getElementById('stats-close').getBoundingClientRect();return !!document.elementFromPoint(r.x+r.width/2,r.y+r.height/2)?.closest('#stats')});ck(hit,n+': statistiken ligger överst');
if(phone)await press('#stats-close');else{for(let i=0;i<3;i++)await p.keyboard.press('Tab');ck(await p.evaluate(()=>!!document.activeElement.closest('#stats')),n+': Tab stannar i statistiken');await p.keyboard.press('Escape')}
await p.waitForTimeout(200);ck(!await p.isVisible('#stats')&&await p.isVisible('#settings-dialog')&&await p.evaluate(()=>document.activeElement.id)==='stats-btn',n+': tillbaka i inställningarna på samma rad');
if(phone)await press('#settings-close');else await p.keyboard.press('Escape');await p.waitForTimeout(200);ck(!await p.isVisible('#settings-dialog')&&await p.isVisible('#overlay'),n+': tillbaka i pausmenyn');
if(phone){await p.evaluate(()=>document.getElementById('start-touch').click());await p.waitForTimeout(500);ck(!await p.isVisible('#overlay')&&await p.isVisible('#pause')&&await p.evaluate(()=>__app.touch?.enabled!==false),n+': tillbaka i spelet')}
else{await p.keyboard.press('t').catch(()=>{});}
await c.close()}
console.log(bad?'FAILED '+bad:'ALL PASS');await b.close();process.exit(bad?1:0)})().catch(e=>{console.log('FAIL',e.message.slice(0,500));process.exit(1)});
