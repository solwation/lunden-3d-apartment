import { BLOCKS } from './config.js';
import { SHAPES, COLORS } from './blocks.js';
import { drawPortraitThumb } from './playerportraits.js';

// #1577: Klossar drawn on the computer's existing monitor canvas (no extra meshes or draw calls).
// Names are always canvas text. `top` is [{name, score, avatar?, me?}] from src/gameboards.js; #1585 draws each row's
// avatar thumbnail (cached per look code) before the name.
const ANON='Anonym';

/** A compact top list box; returns nothing. */
export function drawTopList(c,x,y,w,h,top,title='Topplista',me='') {
  c.save();c.fillStyle='rgba(8,14,26,.82)';c.fillRect(x,y,w,h);c.strokeStyle='#3b4f6b';c.lineWidth=1;c.strokeRect(x+.5,y+.5,w-1,h-1);
  const line=h/11.6; // room for ten rows under the title
  c.textBaseline='middle';c.fillStyle='#e9f1ff';c.font=`bold ${line*.78}px system-ui`;c.textAlign='center';c.fillText(title,x+w/2,y+line*.75);
  c.font=`${line*.68}px system-ui`;
  if(!top?.length){c.fillStyle='#9fb0c8';c.fillText('Inga resultat än',x+w/2,y+line*2);}
  (top??[]).slice(0,10).forEach((r,i)=>{
    const ty=y+line*(1.75+i),face=line*.86,nx=x+w*.04+face+line*.25;c.fillStyle=(r.me??(me&&r.name===me))?'#ffe28a':'#c9d6ea';
    drawPortraitThumb(c,r.avatar,x+w*.04,ty-face/2,face);
    const score=String(r.score),room=x+w*.88-nx-c.measureText(score).width;let name=`${i+1}. ${String(r.name||ANON)}`;while(name.length>4&&c.measureText(name).width>room)name=name.slice(0,-2)+'…';
    c.textAlign='left';c.fillText(name,nx,ty);
    c.textAlign='right';c.fillText(String(r.score),x+w*.94,ty);
  });
  c.restore();
}

function overlay(c,w,h,title,lines,top,me,color) {
  c.fillStyle='rgba(5,9,18,.72)';c.fillRect(0,0,w,h);
  c.fillStyle=color;c.textAlign='center';c.textBaseline='middle';c.font=`bold ${h/10}px system-ui`;c.fillText(title,w*.3,h*.2);
  c.fillStyle='#e9f1ff';c.font=`${h/18}px system-ui`;lines.forEach((t,i)=>c.fillText(t,w*.3,h*(.38+i*.11)));
  drawTopList(c,w*.58,h*.08,w*.38,h*.84,top,'Topplista',me);
}

export function drawBlocks(canvas,game,theme,top,me) {
  const c=canvas.getContext('2d'),w=canvas.width,h=canvas.height,{cols,rows}=BLOCKS;
  c.fillStyle='#0a1220';c.fillRect(0,0,w,h);
  const cell=Math.floor(h*.92/rows),bw=cell*cols,bh=cell*rows,ox=Math.round(w*.36-bw/2),oy=Math.round((h-bh)/2);
  c.fillStyle='#111c2e';c.fillRect(ox,oy,bw,bh);c.strokeStyle=theme;c.lineWidth=2;c.strokeRect(ox-1,oy-1,bw+2,bh+2);
  const block=(x,y,color,alpha=1)=>{c.globalAlpha=alpha;c.fillStyle=color;c.fillRect(ox+x*cell+1,oy+y*cell+1,cell-2,cell-2);c.globalAlpha=1;};
  game.board.forEach((row,y)=>row.forEach((t,x)=>{if(t)block(x,y,COLORS[t]);}));
  const p=game.piece;
  if(p){const gy=game.ghost();for(const [x,y]of p.cells)if(gy+y>=0)block(p.x+x,gy+y,COLORS[p.type],.25);for(const [x,y]of p.cells)if(p.y+y>=0)block(p.x+x,p.y+y,COLORS[p.type]);}
  const sx=ox+bw+w*.05;c.textAlign='left';c.textBaseline='top';c.fillStyle='#9fb0c8';c.font=`${h/18}px system-ui`;
  c.fillText('Nästa',sx,oy);
  const n=game.next;if(n)for(const [x,y]of SHAPES[n]){c.fillStyle=COLORS[n];c.fillRect(sx+x*cell*.8,oy+h/12+y*cell*.8,cell*.8-2,cell*.8-2);}
  c.fillStyle='#e9f1ff';c.font=`bold ${h/14}px system-ui`;
  [['Poäng',game.score],['Rader',game.lines],['Nivå',game.level]].forEach(([k,v],i)=>{c.fillStyle='#9fb0c8';c.font=`${h/20}px system-ui`;c.fillText(k,sx,oy+h*(.3+i*.2));c.fillStyle='#e9f1ff';c.font=`bold ${h/13}px system-ui`;c.fillText(String(v),sx,oy+h*(.36+i*.2));});
  if(!game.running)overlay(c,w,h,'KLOSSAR',game.over?[`Slut! ${game.score} poäng`,'Mellanslag: spela igen']:['Starta med mellanslag','Pilar: flytta och vrid'],top,me,theme);
}

/** What other visitors see while someone else plays, and the idle card: the game name, who plays and the top list. */
export function drawArcadeCard(canvas,title,owner,top,theme) {
  const c=canvas.getContext('2d'),w=canvas.width,h=canvas.height;
  c.fillStyle='#101622';c.fillRect(0,0,w,h);c.fillStyle=theme;c.fillRect(0,0,w,h*.025);
  const cx=w*.3;
  c.textAlign='center';c.textBaseline='middle';c.font=`bold ${h/10}px system-ui`;c.fillText(title.toUpperCase(),cx,h*.4);
  c.fillStyle='#c0ccdd';c.font=`${h/18}px system-ui`;c.fillText(owner?`${owner} spelar …`:'Ledig',cx,h*.56);
  drawTopList(c,w*.58,h*.08,w*.38,h*.84,top);
}

export function drawComputerMenu(canvas,info,app,owner) {
  const c=canvas.getContext('2d'),w=canvas.width,h=canvas.height;c.fillStyle='#101622';c.fillRect(0,0,w,h);
  c.fillStyle=info.color;c.fillRect(0,0,w,h*.025);c.textAlign='center';c.font=`bold ${h/9}px system-ui`;c.fillText(info.name,w/2,h*.25);
  // #2241: the chosen app's tile is outlined, so the controller and the onlookers see the same menu; while its controller has YouTube open without
  // a film the line says a film is being chosen (never the search text, which stays in the controller's own dialog).
  for(const [title,x,color,on]of [['YouTube',.27,'#e96d77',app==='youtube'],['Klossar',.73,info.color,false]]){c.fillStyle='#253245';c.fillRect(w*(x-.2),h*.36,w*.4,h*.3);if(on){c.strokeStyle=color;c.lineWidth=Math.max(2,h/60);c.strokeRect(w*(x-.2),h*.36,w*.4,h*.3);}c.fillStyle=color;c.font=`bold ${h/9}px system-ui`;c.fillText(title,w*x,h*.55);}
  c.fillStyle='#c0ccdd';c.font=`${h/18}px system-ui`;c.fillText(app==='youtube'&&owner?`${owner} väljer en film …`:owner?`${owner} styr datorn`:'E / tryck på skärmen för att välja',w/2,h*.84);
}
