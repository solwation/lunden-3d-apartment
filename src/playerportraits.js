import { drawAvatarPreview } from './customizer.js';
import { BUILD } from './version.js';
import { playerLook, sessionStartLook } from './olofname.js';
import { decodeAvatarLook, avatarCodeValid } from './config.js';
import { EXTRAS_MAX } from './avatarextras.js';

// A single on-demand renderer serves all cards. The 2D preview stays
// available during loading and on devices where another context is denied.
const CARDS = new Map(), CARD_LIMIT = 48;
let preview, release, queue = Promise.resolve();
function card(key,look,closeup=false) {
  if(typeof WebGL2RenderingContext==='undefined')return;
  if(CARDS.has(key))return CARDS.get(key);
  const pending=queue=queue.then(async()=>{
    if(!CARDS.has(key))return;
    if(!preview) {
      const {AvatarPreview}=await import(BUILD==='dev'?'./avatarpreview.js':`./avatarpreview.js?v=${encodeURIComponent(BUILD)}`);
      preview=new AvatarPreview(document.createElement('canvas'));
    }
    clearTimeout(release);
    const ok=await preview.draw(look,{closeup,card:true});
    if(!ok)return;
    const c=document.createElement('canvas');
    c.width=closeup?96:108;
    c.height=closeup?96:168;
    const source=preview.canvas;
    const h=closeup?source.height*.60:source.height,w=h*c.width/c.height;
    c.getContext('2d').drawImage(source,(source.width-w)/2,(source.height-h)/2,w,h,0,0,c.width,c.height);
    return c;
  }).catch(()=>undefined).finally(()=>{
    release=setTimeout(()=>{preview?.dispose();preview=null;},3000);
  });
  CARDS.set(key,pending);
  if(CARDS.size>CARD_LIMIT)CARDS.delete(CARDS.keys().next().value);
  return pending;
}

/** Reuse the avatar editor's preview; redraw only when appearance or seed changes. */
export function drawPlayerPortrait(canvas, code, name = '') {
  if (!canvas) return;
  const key = JSON.stringify([code || '', name]);
  if (canvas.dataset.avatar === key) return;
  const look = code ? playerLook(name, code) : sessionStartLook(name,null,name);
  drawAvatarPreview(canvas,look);
  canvas.dataset.avatar = key;
  const finish=()=>card(key,look)?.then(image=>{
    if(!image||canvas.dataset.avatar!==key)return;
    canvas.getContext('2d').drawImage(image,0,0,canvas.width,canvas.height);
    canvas.dataset.rendered=key;
  });
  // Mirror edits can produce several new codes per second while the menu
  // is closed. Only request the final badge when the player opens it.
  if(canvas.id==='player-avatar' && typeof IntersectionObserver!=='undefined'){
    canvas.pendingBadge?.disconnect();
    canvas.pendingBadge=new IntersectionObserver((entries,observer)=>{
      if(!entries.some(entry=>entry.isIntersecting))return;
      observer.disconnect();
      if(canvas.dataset.avatar===key)finish();
    });
    canvas.pendingBadge.observe(canvas);
  } else finish();
}

export function renderPlayingNow(container, list) {
  if (!container) return;
  const players = list?.players?.length ? list.players : (list?.names ?? []).map(name => ({ name, score: 0 }));
  container.hidden = !players.length;
  const target = container.querySelector('#menu-presence-list');
  if (!target) return;
  target.replaceChildren();
  for (const player of players) {
    const row = document.createElement('div'); row.className = 'online-player';
    const portrait = document.createElement('canvas'); portrait.className = 'player-portrait'; portrait.setAttribute('aria-hidden', 'true');
    drawPlayerPortrait(portrait, player.avatar, player.name === 'Anonym' ? '' : player.name);
    const label = document.createElement('span'); label.textContent = `${player.name || 'Anonym'} (${Number(player.score) | 0}p)`;
    row.append(portrait, label); target.append(row);
  }
}

// #1585: small head-and-shoulders thumbnails for the top lists. Each look code is drawn once with the customizer's
// Canvas2D fallback, then refreshed from the cached close-up when ready.
// A row without a (valid) look gets a neutral silhouette, never a seeded stranger's face or a broken image.
const THUMBS = new Map(), THUMB_CACHE = 48;
const CROP = { x: 40, y: 10, s: 100 }; // in the 180 × 280 preview: the head (centre ≈ 90, 59) with a little shoulder
const LOOK = /^([0-9]+)((?:[a-z][0-9]{1,3})*)(?:_[A-Za-z0-9]+)?$/; // #3470: the further choices last
function thumbSource(code) {
  const m = typeof code === 'string' && code.length <= 73 + EXTRAS_MAX ? LOOK.exec(code) : null;
  if (!m || !avatarCodeValid(m[1]) || typeof document === 'undefined') return null;
  let c = THUMBS.get(code);
  if (c) { THUMBS.delete(code); THUMBS.set(code, c); return c; } // most recently used last
  c = document.createElement('canvas');
  const look=decodeAvatarLook(code,'');
  drawAvatarPreview(c,look);
  card(code,look,true)?.then(image=>{
    if(!image)return;
    const k=c.width/180;
    c.getContext('2d').drawImage(image,CROP.x*k,CROP.y*k,CROP.s*k,CROP.s*k);
  });
  THUMBS.set(code, c);
  if (THUMBS.size > THUMB_CACHE) THUMBS.delete(THUMBS.keys().next().value);
  return c;
}

/** Draw a row's thumbnail into a 2D context at (x, y), `size` square; the neutral silhouette without a look. */
export function drawPortraitThumb(ctx, code, x, y, size) {
  const src = thumbSource(code);
  ctx.save();
  ctx.beginPath(); if (ctx.roundRect) ctx.roundRect(x, y, size, size, size * 0.2); else ctx.rect(x, y, size, size); ctx.clip();
  if (src) {
    const k = src.width / 180;
    ctx.drawImage(src, CROP.x * k, CROP.y * k, CROP.s * k, CROP.s * k, x, y, size, size);
  } else {
    ctx.fillStyle = '#3a4a5c'; ctx.fillRect(x, y, size, size);
    ctx.fillStyle = '#8a9bb0';
    ctx.beginPath(); ctx.arc(x + size / 2, y + size * 0.4, size * 0.2, 0, Math.PI * 2); ctx.fill();
    ctx.beginPath(); ctx.ellipse(x + size / 2, y + size * 1.02, size * 0.36, size * 0.34, 0, Math.PI, 0); ctx.fill();
  }
  ctx.restore();
}

/** A small canvas element with a row's thumbnail (DOM top lists); `px` CSS pixels square. */
export function portraitThumb(code, px = 22) {
  const c = document.createElement('canvas'), dpr = Math.min(2, globalThis.devicePixelRatio || 1);
  c.className = 'lb-face'; c.setAttribute('aria-hidden', 'true');
  c.width = c.height = Math.round(px * dpr);
  const draw=()=>drawPortraitThumb(c.getContext('2d'), code, 0, 0, c.width);
  draw();
  CARDS.get(code)?.then(draw);
  return c;
}
