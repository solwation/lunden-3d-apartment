// #743: remote chat bubbles are DOM. The local reflection uses one shared, lazily allocated sprite atlas instead.
// Twelve pre-drawn dot phases fit in 512x96 pixels (192 KiB RGBA, no mipmaps); only UV offsets change during use.
// (#2348: its own module, so tools/unreal-engine/export-mirror-typing.mjs bakes the same atlas for the Unreal mirror.)
import * as THREE from 'three';
import { CHAT } from './config.js';

/** The atlas canvas: CHAT.mirrorTyping.frames "Skriver" bubbles with the three dots' phases, `columns` per row. */
export function mirrorTypingCanvas() {
  const C = CHAT.mirrorTyping, rows = Math.ceil(C.frames / C.columns), canvas = document.createElement('canvas');
  canvas.width = C.frameWidth * C.columns; canvas.height = C.frameHeight * rows;
  const ctx = canvas.getContext('2d');
  ctx.font = `italic 500 ${C.fontPx}px system-ui, sans-serif`;
  const textWidth = ctx.measureText('Skriver').width, dotPitch = C.dotPx + C.gapPx;
  const width = textWidth + C.paddingPx * 2 + dotPitch * 3;
  for (let f = 0; f < C.frames; f++) {
    ctx.save(); ctx.translate((f % C.columns) * C.frameWidth, Math.floor(f / C.columns) * C.frameHeight);
    const x = (C.frameWidth - width) / 2, bottom = C.frameHeight - C.dotPx;
    ctx.fillStyle = '#fff'; ctx.beginPath();
    if (ctx.roundRect) ctx.roundRect(x, C.gapPx, width, bottom - C.gapPx, C.frameHeight / 4);
    else ctx.rect(x, C.gapPx, width, bottom - C.gapPx);
    ctx.fill();
    ctx.beginPath(); ctx.moveTo(C.frameWidth / 2 - C.dotPx, bottom); ctx.lineTo(C.frameWidth / 2, C.frameHeight);
    ctx.lineTo(C.frameWidth / 2 + C.dotPx, bottom); ctx.fill();
    ctx.fillStyle = '#4a5560'; ctx.textBaseline = 'middle'; ctx.fillText('Skriver', x + C.paddingPx, bottom / 2);
    for (let dot = 0; dot < 3; dot++) {
      const phase = (f / C.frames - dot * C.stagger / C.period + 1) % 1;
      const rise = phase < .4 ? phase / .4 : phase < .8 ? (.8 - phase) / .4 : 0;
      const eased = (1 - Math.cos(Math.PI * rise)) / 2;
      ctx.globalAlpha = C.dim + (1 - C.dim) * eased;
      ctx.beginPath(); ctx.arc(x + C.paddingPx + textWidth + dotPitch * (dot + .5), bottom / 2 - C.dotLift * eased, C.dotPx / 2, 0, Math.PI * 2); ctx.fill();
    }
    ctx.restore();
  }
  return canvas;
}

let mirrorTypingAtlas = null;
export function acquireMirrorTyping() {
  if (!mirrorTypingAtlas) {
    const C = CHAT.mirrorTyping, rows = Math.ceil(C.frames / C.columns);
    const map = new THREE.CanvasTexture(mirrorTypingCanvas());
    map.colorSpace = THREE.SRGBColorSpace; map.generateMipmaps = false; map.minFilter = map.magFilter = THREE.LinearFilter;
    map.repeat.set(1 / C.columns, 1 / rows);
    mirrorTypingAtlas = { material: new THREE.SpriteMaterial({ map, transparent: true, depthWrite: false }), users: 0, rows };
  }
  mirrorTypingAtlas.users++;
  return mirrorTypingAtlas;
}

export function releaseMirrorTyping(atlas) {
  if (atlas && --atlas.users === 0) {
    atlas.material.map.dispose(); atlas.material.dispose(); mirrorTypingAtlas = null;
  }
}
