import * as THREE from 'three';
import { CinemaPlayer } from './cinemaplayer.js';
import { CinemaSurface } from './cinemasurface.js';
import { COMPUTER_MEDIA as C, SCREEN_SHARE, computerViewer, nearComputer } from './config.js';
import { BlocksGame } from './blocks.js';
import { drawBlocks, drawComputerMenu, drawArcadeCard } from './arcadeview.js';
import { portraitThumb } from './playerportraits.js';
import { SCREEN_CODECS, ScreenFeed, cleanScreenRelay, frameDue } from './screenshare.js';

// #1577: single-player games run only in the controlling client while its panel is open; `board` names the top list.
// #2241: the onlookers in the computer's room see the same picture via src/screenshare.js:
// the controller sends compact snapshots, they draw them with the same `draw` on their monitor canvas.
const ARCADE={
  blocks:{title:'Klossar',board:'klossar',make:()=>new BlocksGame(),draw:drawBlocks,about:'Vrid och flytta bitarna så att hela rader försvinner. Varje nivå går lite fortare.',
    help:'← → flyttar, ↑ vrider, ↓ släpper snabbare och mellanslag släpper ner. Esc / E lämnar datorn.',
    keys:{ArrowLeft:'left',KeyA:'left',ArrowRight:'right',KeyD:'right',ArrowUp:'rotate',KeyW:'rotate',ArrowDown:'soft',KeyS:'soft',Space:'hard'},
    pad:[['left','←','Flytta vänster'],['rotate','↻','Vrid'],['right','→','Flytta höger'],['soft','↓','Snabbare ner'],['hard','⤓','Släpp ner']]},
};
export class ComputerHub {
  constructor({canvas,targets,template,onClose,onOpen,endpoint,onNotice,boards=null,lowMemory=false}) {
    this.lowMemory=lowMemory;this.frameSeq=Math.floor(Date.now()/250);this.frustum=new THREE.Frustum();this.viewProjection=new THREE.Matrix4();this.screenStats={sent:0,sentBytes:0,got:0,gotBytes:0}; // #2241 (frame numbers from the clock: a reloaded controller never falls behind its old ones at ≤ 4 a second)
    this.boards=boards;this.sessions=new Map();this.onOpen=onOpen;this.onNotice=onNotice;this.offMaterial=new THREE.MeshBasicMaterial({color:C.offColor,toneMapped:false});
    for(const target of targets.filter(t=>t.mediaId&&C.stations.some(s=>s.id===t.mediaId))) {
      const info=C.stations.find(s=>s.id===target.mediaId),el=template.cloneNode(true);
      el.id=`computer-${info.id}`;el.removeAttribute('open');el.classList.add('computer-player');
      const title=el.querySelector('h2');title.id=`computer-title-${info.id}`;title.textContent=info.name;el.setAttribute('aria-labelledby',title.id);
      const input=el.querySelector('input');input.id=`computer-search-${info.id}`;el.querySelector('label').htmlFor=input.id;
      const movie=document.createElement('section');movie.className='computer-movie';
      movie.append(el.querySelector('form'),el.querySelector('.cinema-video'),el.lastElementChild);
      const nav=document.createElement('nav');nav.className='cinema-row computer-apps';nav.setAttribute('aria-label','Välj på datorn');
      const arcade=document.createElement('section');arcade.className='computer-game computer-arcade';arcade.hidden=true;
      arcade.innerHTML='<h3></h3><p class="computer-about"></p><p class="computer-help"></p><p class="computer-score" aria-live="polite"></p><div class="cinema-row"><button type="button" data-arcade="start">Starta</button></div><h4 class="computer-top-title">Topplista</h4><ol class="computer-top"></ol>';
      const pad=arcade.querySelector('[data-arcade=start]').parentElement;
      for(const [action,text,label]of ARCADE.blocks.pad){
        const b=document.createElement('button');b.type='button';b.dataset.pad=action;b.textContent=text;b.setAttribute('aria-label',label);pad.append(b);
        b.addEventListener('click',()=>this.arcadeInput(session,action));
      }
      el.append(nav,movie,arcade);document.body.append(el);
      const player=new CinemaPlayer(el,onClose,endpoint,{id:info.id,label:info.name,place:'datorskärmen'});
      // No film search before the player chooses the YouTube app.
      const search=player.search.bind(player);player.search=(...args)=>player.state?.app==='youtube'?search(...args):undefined;
      const poster=document.createElement('canvas');poster.width=C.screenWidth;poster.height=Math.round(poster.width*target.mesh.geometry.parameters.height/target.mesh.geometry.parameters.width);
      const texture=new THREE.CanvasTexture(poster);texture.colorSpace=THREE.SRGBColorSpace;
      const material=new THREE.MeshBasicMaterial({map:texture,toneMapped:false});
      player.surface=new CinemaSurface(canvas,target.mesh,`computer-world-${info.id}`);player.surface.poster=material;
      const session={info,target,player,poster,texture,material,nav,movie,arcade,arcadeTitle:arcade.querySelector('h3'),arcadeHelp:arcade.querySelector('.computer-help'),arcadeScore:arcade.querySelector('.computer-score'),arcadeStart:arcade.querySelector('[data-arcade=start]'),arcadeTop:arcade.querySelector('.computer-top'),arcadeTopTitle:arcade.querySelector('.computer-top-title'),run:null,available:false,feed:new ScreenFeed()};
      this.sessions.set(info.id,session);
      for(const [app,label]of [['menu','Startsida'],['youtube','YouTube'],['blocks','Spel · Klossar']]) {
        const button=document.createElement('button');button.type='button';button.dataset.app=app;button.textContent=label;nav.append(button);
        button.addEventListener('click',()=>{if(!player.owns)return;this.arcadeEnd(session);player.command('app',{app});});
      }
      const claim=document.createElement('button');claim.type='button';claim.textContent='Ta kontroll';claim.dataset.computerClaim='';nav.after(claim);session.claim=claim;
      claim.addEventListener('click',()=>{player.wantsControl=true;player.awaitingPresence=!player.state;player.command('claim');});
      const off=document.createElement('button');off.type='button';off.textContent='Stäng av datorn';off.dataset.computerPower='';claim.after(off);off.addEventListener('click',()=>this.requestPower(session,false));
      const controls=player.controls.bind(player);player.controls=()=>{controls();this.controls(session);};
      const close=player.close.bind(player);player.close=(reason)=>{this.arcadeEnd(session);this.worldMode(session,false);close(reason);};
      const receive=player.receive.bind(player);player.receive=m=>{receive(m);if(m.k==='no'&&session.pendingPower!==undefined)this.onNotice?.(player.status.textContent);session.pendingPower=undefined;this.syncPower(session);this.controls(session);if(m.k==='state'&&player.state?.app!=='youtube')player.status.textContent=player.owns?'Du styr datorn. Välj YouTube eller Klossar.':player.state?.owner?`${player.state.name} använder datorn.`:'Datorn är ledig.';};
      session.arcadeStart.addEventListener('click',()=>this.arcadeStart(session));
      this.controls(session);drawComputerMenu(poster,info,'menu','');texture.needsUpdate=true;this.syncPower(session);
    }
    for(const type of ['keydown','keyup'])window.addEventListener(type,e=>{
      const s=this.worldSession;if(!s)return;
      if(e.code==='Tab'){
        e.preventDefault();e.stopImmediatePropagation();
        const buttons=[...s.player.el.querySelectorAll('button')].filter(b=>!b.disabled&&b.getClientRects().length);
        const i=buttons.indexOf(document.activeElement),next=(i+(e.shiftKey?-1:1)+buttons.length)%buttons.length;buttons[next]?.focus();return;
      }
      if(e.target.closest?.('button')&&e.code==='Enter')return;
      e.preventDefault();e.stopImmediatePropagation();
      if(type==='keyup')return;
      this.arcadeKey(s,e.code,e.repeat);
      if(e.code==='Escape'||e.code==='KeyE'){s.player.close('Escape');return;}
    },true);
    for(const type of ['pointerdown','pointermove','pointerup','pointercancel','touchstart','touchmove','touchend','mousedown','mouseup','click','contextmenu','wheel'])window.addEventListener(type,e=>{
      const s=this.worldSession;if(!s||s.player.el.contains(e.target))return;
      e.preventDefault();e.stopImmediatePropagation();
    },{capture:true,passive:false});
  }
  worldMode(s,on) {
    if(!!s.inWorld===on)return;
    s.inWorld=on;s.player.el.classList.toggle('computer-world-controls',on);
    s.player.el.querySelector('[data-cinema=close]').textContent=on?'Lämna datorn':'Tillbaka till rummet';
    if(on){this.worldSession=s;s.player.el.close();s.player.el.show();s.arcadeStart.focus();}
    else {
      if(this.worldSession===s)this.worldSession=null;
      if(s.view){s.view.camera.position.copy(s.view.position);s.view.camera.quaternion.copy(s.view.quaternion);s.view.camera.updateMatrixWorld(true);s.view=null;}
    }
  }
  frameScreen(s,camera) {
    if(!s.view)s.view={camera,position:camera.position.clone(),quaternion:camera.quaternion.clone()};
    const mesh=s.target.mesh;mesh.updateWorldMatrix(true,false);
    const center=mesh.getWorldPosition(new THREE.Vector3()),scale=mesh.getWorldScale(new THREE.Vector3()),g=mesh.geometry.parameters;
    const halfFov=Math.tan(THREE.MathUtils.degToRad(camera.fov/2));
    const distance=Math.max(g.height*scale.y/C.viewHeight,g.width*scale.x/(camera.aspect*C.viewWidth))/(2*halfFov);
    const normal=new THREE.Vector3(0,0,1).transformDirection(mesh.matrixWorld);
    const up=new THREE.Vector3(0,1,0).transformDirection(mesh.matrixWorld);
    const aim=center.clone().addScaledVector(up,-distance*halfFov*C.viewLift);
    camera.position.copy(aim).addScaledVector(normal,distance);camera.lookAt(aim);camera.updateMatrixWorld(true);
  }
  connect(net){this.net=net;for(const [id,{player}]of this.sessions)player.net={ready:net.ready,id:net.id,send:m=>net.send({...m,screen:id})};}
  get open(){return [...this.sessions.values()].some(s=>s.player.open);}
  get watching(){const now=performance.now();return [...this.sessions.values()].some(s=>s.player.inside&&(s.player.open||s.player.state?.video||s.feed.current(now,s.player.state?.owner,s.player.state?.app)));} // (#2241: watching someone play counts)
  receive(m){const s=this.sessions.get(m.screen);if(!s)return false;
    if(m.k==='state'&&!['menu','youtube','blocks'].includes(m.s?.app))return false;
    s.player.receive(m);return true;}
  /** #2241: a relayed picture of another player's game on one of our computers: only from its current owner and app, never while we control it. */
  receiveScreen(m){
    const c=cleanScreenRelay(m),s=c&&this.sessions.get(c.screen),p=s?.player;
    if(!s||!p.inside||p.owns||p.state?.owner!==c.i||p.state?.app!==c.app||!s.feed.accept(c,performance.now()))return false;
    this.screenStats.got++;this.screenStats.gotBytes+=JSON.stringify(m).length;return true;
  }
  /** #2241: the controller's side: while someone else is in this computer's room, a snapshot when the picture changed (≤ SCREEN_SHARE.hz,
   * lowMemoryHz on phones) or every keyMs; nothing while nobody watches. Only the newest waits in the shared socket budget. */
  shareFrame(s,game,now){
    const app=s.player.state?.app,codec=SCREEN_CODECS[app];
    if(!codec||!this.net?.screen||!this.net.ready())return;
    if(!this.net.watchers?.(s.info.id)){s.shared=null;return;}
    const hz=this.lowMemory?SCREEN_SHARE.lowMemoryHz:SCREEN_SHARE.hz;if(s.shared&&now-s.shared.at<1000/hz)return; // (no encoding between slots)
    const f=codec.encode(game);
    if(!frameDue(s.shared,f,now,hz))return;
    const m={t:'scr',screen:s.info.id,app,n:++this.frameSeq,f};
    if(this.net.screen(m)){s.shared={f,at:now};this.screenStats.sent++;this.screenStats.sentBytes+=JSON.stringify(m).length;}
  }
  /** #2241: is the monitor inside the camera's view (an onlooker's picture is only drawn then)? The frustum is built once per update. */
  inView(mesh,camera,now){
    if(!camera)return true;
    if(this.frustumAt!==now){this.frustumAt=now;camera.updateMatrixWorld();this.viewProjection.multiplyMatrices(camera.projectionMatrix,camera.matrixWorldInverse);this.frustum.setFromProjectionMatrix(this.viewProjection);}
    return this.frustum.intersectsObject(mesh);
  }
  controls(s){
    const p=s.player,app=p.state?.app??'menu';
    const wasWorld=s.inWorld;
    this.worldMode(s,app==='blocks'&&p.open&&p.owns);
    if(wasWorld&&!s.inWorld&&p.open){p.el.close();p.el.showModal();}
    s.movie.hidden=app!=='youtube';
    if(app==='youtube'&&s.lastApp!==app&&p.owns&&p.open&&p.searchEndpoint)p.search('animerad kortfilm',true);
    const entered=s.lastApp!==app;s.lastApp=app;
    this.arcadeControls(s,app,entered);
    for(const b of s.nav.children){b.disabled=!p.owns;b.setAttribute('aria-pressed',String(b.dataset.app===app));}
    if(s.claim){s.claim.hidden=p.owns;s.claim.disabled=!p.connected||!!p.state?.owner;}
    const off=p.el.querySelector('[data-computer-power]');if(off)off.disabled=!p.connected||!s.target.isOpen||!!p.state?.owner&&!p.owns;
  }
  /** The running (or just finished) single-player game of this computer's current app, if this client plays it. */
  arcadeGame(s){const app=s.player.state?.app;return app==='blocks'&&s.run?.app===app?s.run.game:null;}
  arcadeControls(s,app,entered){
    const p=s.player;s.arcade.hidden=app!=='blocks';if(s.arcade.hidden)return;
    const def=ARCADE.blocks,board=def.board;
    if(entered){
      s.arcadeTitle.textContent=def.title;s.arcade.querySelector('.computer-about').textContent=def.about;s.arcadeHelp.textContent=def.help;
      if(p.inside)this.loadTop(s,board);
    }
    if(p.owns&&s.run?.app!==app)s.run={app,game:def.make(),sent:true}; // the start screen with the top list
    const g=this.arcadeGame(s),running=!!g?.running&&p.owns;
    s.arcadeStart.disabled=!p.owns||running;s.arcadeStart.textContent=g?.over?'Spela igen':'Starta';
    for(const b of s.arcade.querySelectorAll('[data-pad]'))b.disabled=!running;
    s.arcadeScore.textContent=running?`${g.score} poäng`:g?.over?`Slut: ${g.score} poäng.`:p.owns?'Starta en omgång med knappen eller mellanslag.':p.state?.owner?`${p.state.name} spelar.`:'';
    s.shownScore=g?.score;
    this.renderTop(s.arcadeTop,s.arcadeTopTitle,board);
  }
  arcadeStart(s){
    const app=s.player.state?.app,def=ARCADE[app],old=this.arcadeGame(s);if(app!=='blocks'||!s.player.owns||old?.running)return;
    const run=s.run={app,game:def.make(),sent:false};run.game.start();s.stepAt=performance.now();this.controls(s);
  }
  /** Ends a running round (leaving, switching app, power off) and sends a finished round's result once. */
  arcadeEnd(s){
    const r=s.run;if(!r)return;const g=r.game;
    if(g.running){g.running=false;g.over=true;}
    else if(r.sent||!g.over)return;
    if(!r.sent){
      r.sent=true;
      const board=ARCADE[r.app].board,result=g.result();
      if(result.score>0)this.boards?.submit(board,result).then(()=>this.controls(s));
    }
    this.controls(s);
  }
  arcadeInput(s,action){
    const g=this.arcadeGame(s);if(!g?.running||!s.player.owns)return;
    ({left:()=>g.move(-1),right:()=>g.move(1),rotate:()=>g.rotate(1),soft:()=>g.down(true),hard:()=>g.hard()})[action]?.();
  }
  arcadeKey(s,code,repeat){
    const app=s.player.state?.app,def=ARCADE[app],g=this.arcadeGame(s);if(app!=='blocks')return;
    if(code==='Space'&&!g?.running){if(!repeat)this.arcadeStart(s);return;}
    const action=def.keys[code];if(!action||repeat&&(action==='rotate'||action==='hard'))return;
    this.arcadeInput(s,action);
  }
  loadTop(s,board){this.boards?.refresh(board).then(()=>this.controls(s));}
  renderTop(list,title,board){
    if(!list||!this.boards)return;
    const key=`${this.boards.version}:${board}:${this.boards.global(board)}`;if(list.dataset.key===key)return;list.dataset.key=key;
    const top=this.boards.top(board);const heading=this.boards.global(board)?'Topplista':'Dina bästa omgångar (lokalt)';
    title.textContent=heading;
    list.replaceChildren(...(top.length?top:[null]).map(r=>{const li=document.createElement('li');if(!r){li.textContent='Inga resultat än';return li;}
      if(r.me)li.className='me';li.append(portraitThumb(r.avatar,18),document.createTextNode(`${r.name||'Anonym'}: ${r.score}`));return li;})); // #1585: avatar thumbnail, name as text
  }
  requestPower(s,on) {
    if(s.pendingPower!==undefined)return false;
    if(!s.player.connected){this.onNotice?.('Datorn väntar på anslutning. Försök igen.');return false;}
    if(!on)this.arcadeEnd(s);
    const sent=s.player.command('power',{on});if(sent)s.pendingPower=on;return sent;
  }
  syncPower(s) {
    const on=s.player.inside&&s.player.state?.power===true;
    s.target.media?.(on);
    if(s.target.kind==='laptop')s.target.laptop.set(on);else if(!!s.target.isOpen!==on)s.target.toggle();
    if(!on){this.arcadeEnd(s);s.player.close('button');s.target.mesh.material=this.offMaterial;}
    else s.target.mesh.material=s.player.surface.active?s.player.surface.aperture:s.material;
  }
  power(target) {
    const s=[...this.sessions.values()].find(s=>s.target===target||target.laptop&&s.target.laptop===target.laptop);
    if(!s?.enabled||!nearComputer(s.info.id,this.position))return false;
    this.requestPower(s,!s.target.isOpen);return true;
  }
  show(target) {
    const s=this.sessions.get(target.mediaId);if(!s?.enabled||!nearComputer(s.info.id,this.position))return false;
    if(!s.target.isOpen){this.requestPower(s,true);return true;}
    if(!s.player.inside)return true;
    if(s.player.activate())return true;
    this.close();this.onOpen();s.player.show();return true;
  }
  close(reason='button'){for(const s of this.sessions.values())if(s.player.open)s.player.close(reason);}
  update(visitor,camera,renderer,available,furniture=true) {
    this.position=[visitor.pos.x,visitor.pos.y,visitor.pos.z];const now=performance.now();
    for(const [id,s]of this.sessions){
      s.enabled=available&&(s.info.clubhouse||furniture)&&computerViewer(id,this.position);
      const inside=s.enabled,p=s.player;
      const changed=inside!==s.available;
      p.update(inside,camera,renderer);
      if(changed||s.connected!==p.connected){s.available=inside;s.connected=p.connected;this.syncPower(s);}
      if(s.inWorld&&(!p.connected||!p.owns||!inside||!nearComputer(id,this.position)))p.close('exit');
      if(s.inWorld)this.frameScreen(s,camera);
      const arcade=this.arcadeGame(s);
      if(arcade?.running){if(inside&&p.open&&p.owns&&nearComputer(id,this.position))arcade.step(now-(s.stepAt??now));s.stepAt=now;if(p.open&&s.shownScore!==arcade.score){s.shownScore=arcade.score;s.arcadeScore.textContent=`${arcade.score} poäng`;}}
      if(s.run&&s.run.game.over&&!s.run.sent)this.arcadeEnd(s);
      if(arcade&&inside&&p.owns&&s.target.isOpen)this.shareFrame(s,arcade,now); // #2241
      if(!inside&&s.feed.data)s.feed.clear(); // (an onlooker who leaves stops; the room stops sending too)
      if(!inside||!s.target.isOpen)continue;
      if(now-(s.renderAt??0)>=C.renderMs){
        s.renderAt=now;let live=false;
        if(p.state?.app==='blocks'){
          const def=ARCADE.blocks;
          // The player's own game is redrawn while it runs; start/end screens and others' "spelar" card only on change.
          // #2241: an onlooker draws the controller's newest snapshot with the same function, once per new snapshot and only while the
          // monitor is in view (phones at most lowMemoryHz); without a fresh one (none yet, or staleMs passed) the card.
          const own=p.owns&&arcade,remote=!own&&s.feed.current(now,p.state.owner,p.state.app),key=own?`own:${p.state.app}:${arcade.over}:${this.boards?.version}`:`card:${p.state.app}:${p.state.name}:${this.boards?.version}`;
          live=!!(own&&arcade.running);
          if(remote){
            if(s.feedDrawn!==s.feed.version&&now-(s.feedAt??-Infinity)>=(this.lowMemory?1000/SCREEN_SHARE.lowMemoryHz:0)&&this.inView(s.target.mesh,camera,now)){
              def.draw(s.poster,SCREEN_CODECS[p.state.app].view(remote),s.info.color,this.boards?.top(def.board)??[],p.state.name);s.feedDrawn=s.feed.version;s.feedAt=now;s.menuKey=`feed:${s.feed.version}`;
            }
          }else if(live||s.menuKey!==key){if(own)def.draw(s.poster,arcade,s.info.color,this.boards?.top(def.board)??[],this.boards?.name());else drawArcadeCard(s.poster,def.title,p.state.owner?p.state.name:'',this.boards?.top(def.board)??[],s.info.color);s.menuKey=key;}
        }else if(!p.state?.video&&s.menuKey!==`${p.state?.q}`){drawComputerMenu(s.poster,s.info,p.state?.app,p.state?.name);s.menuKey=`${p.state?.q}`;}
        if(live||s.drawnMenu!==s.menuKey){s.texture.needsUpdate=true;s.drawnMenu=s.menuKey;}
      }
    }
  }
}
