import * as THREE from 'three';
import { freeCanvasAfterUpload, lowMemory } from './lowmemory.js';
import { curtainRod, laceMaterial, lacePanel } from './foundry-curtain.js'; // #3522
import { LEVELS, SOFFITS, CURTAIN_LIGHT as LIGHT, MATERIAL_LIBRARY } from './config.js';
import { sfx } from './audio.js';
import { materialChoices } from './materialcatalog.js';
import { CurtainDraught } from './curtainwind.js'; // #2198
import { CPU_CANVAS } from './config.js';

const fabricMaps = new Map();
function fabricMap(choice, tile) {
  const key = `${choice.id}:${tile}`;
  if (fabricMaps.has(key)) return fabricMaps.get(key);
  const size = MATERIAL_LIBRARY.pixels, canvas = document.createElement('canvas');
  canvas.width = canvas.height = size;
  const ctx = canvas.getContext('2d'); ctx.fillStyle = choice.color; ctx.fillRect(0, 0, size, size);
  ctx.fillStyle = choice.ink ?? choice.color;
  if (choice.pattern === 'stripe') ctx.fillRect(0, 0, size / 2, size);
  if (choice.pattern === 'check') { ctx.fillRect(0, 0, size / 2, size / 2); ctx.fillRect(size / 2, size / 2, size / 2, size / 2); }
  const texture = new THREE.CanvasTexture(canvas); texture.wrapS = texture.wrapT = THREE.RepeatWrapping;
  texture.colorSpace = THREE.SRGBColorSpace; texture.anisotropy = 4;
  texture.repeat.setScalar(tile / MATERIAL_LIBRARY.curtainTile);
  fabricMaps.set(key, texture); return texture;
}


// Curtains on a ceiling track (#342, CURTAINS in config): Sovrum 1's two teal jungle-print panels. One track under the
// soffit from the west wall to the east; a split (#362): the panels meet at the window's middle and part to either side
// (the west one to its end stop by the west wall, #403; the east one to the track's end). Each panel is one wave-folded mesh
// rebuilt only while it moves: the fold count stays, the spacing shrinks and the folds deepen as it gathers; the print
// (our own canvas, tileable) rides with the cloth. They share the blinds' control strip (#blind-panel, src/blinds.js):
// A / D, ← / → or ◀ ▶ held draw them shut / open, and the blinds' daylight cut and saved state.

/** A seeded random (the same print every visit). */
function rng(seed) {
  let s = seed >>> 0;
  return () => { s = (s * 1664525 + 1013904223) >>> 0; return s / 4294967296; };
}

/** Pattern generator for themed curtain fabrics. */
function printTexture(theme, ground, ink) {
  const S = 1024, c = document.createElement('canvas');
  c.width = c.height = S;
  const g = c.getContext('2d', CPU_CANVAS);
  g.fillStyle = ground;
  g.fillRect(0, 0, S, S);

  // draw `fn` at (x, y) and its wrapped copies, so the repeat is seamless
  const wrap = (x, y, rad, fn) => {
    for (const dx of [-S, 0, S]) for (const dy of [-S, 0, S]) {
      if (x + dx < -rad || x + dx > S + rad || y + dy < -rad || y + dy > S + rad) continue;
      g.save(); g.translate(x + dx, y + dy); fn(); g.restore();
    }
  };

  if (!theme || theme === 'jungle') {
    const r = rng(342);
    const ink = '#3a2a22', cream = '#eadfc8', brown = '#7a5a48', sage = '#8d9472', olive = '#5f6a4c', pink = '#c99a92', mauve = '#9a7b8c', rose = '#b5847e';
    const leaf = (len, w, fill) => {
      g.beginPath(); g.moveTo(0, 0); g.quadraticCurveTo(w, -len / 2, 0, -len); g.quadraticCurveTo(-w, -len / 2, 0, 0);
      g.fillStyle = fill; g.fill(); g.lineWidth = 2; g.strokeStyle = ink; g.stroke();
      g.beginPath(); g.moveTo(0, -2); g.lineTo(0, -len + 4); g.strokeStyle = cream; g.lineWidth = 1.2; g.stroke();
    };
    const blade = (len, w) => { // a striped snake-plant leaf
      g.beginPath(); g.moveTo(-w, 0); g.quadraticCurveTo(-w * 0.8, -len * 0.6, 0, -len); g.quadraticCurveTo(w * 0.8, -len * 0.6, w, 0); g.closePath();
      g.fillStyle = cream; g.fill(); g.save(); g.clip();
      g.fillStyle = olive;
      for (let y = -6; y > -len; y -= 13) { g.beginPath(); g.moveTo(-w, y); g.lineTo(w, y - 7); g.lineTo(w, y - 12); g.lineTo(-w, y - 5); g.fill(); }
      g.restore(); g.lineWidth = 2; g.strokeStyle = ink; g.stroke();
    };
    const flower = (rad, a, b) => {
      const n = 7 + Math.floor(r() * 4);
      for (const [k, col] of [[1, a], [0.62, b], [0.3, cream]]) {
        for (let i = 0; i < n; i++) {
          g.save(); g.rotate((i / n) * Math.PI * 2 + k);
          g.beginPath(); g.ellipse(0, -rad * k * 0.55, rad * k * 0.32, rad * k * 0.5, 0, 0, Math.PI * 2);
          g.fillStyle = col; g.fill(); g.lineWidth = 1.5; g.strokeStyle = ink; g.stroke(); g.restore();
        }
      }
      g.beginPath(); g.arc(0, 0, rad * 0.12, 0, Math.PI * 2); g.fillStyle = brown; g.fill();
    };
    const zebra = (s) => {
      g.scale(s, s);
      g.fillStyle = '#f1ece0'; g.strokeStyle = ink; g.lineWidth = 2.5;
      for (const lx of [-26, -14, 16, 26]) { g.fillRect(lx - 4, 8, 8, 44); g.strokeRect(lx - 4, 8, 8, 44); }
      g.beginPath(); g.ellipse(0, 0, 38, 20, 0, 0, Math.PI * 2); g.fill(); g.stroke();
      g.beginPath(); g.moveTo(26, -8); g.lineTo(44, -42); g.lineTo(56, -38); g.lineTo(40, -2); g.closePath(); g.fill(); g.stroke(); // neck
      g.beginPath(); g.ellipse(54, -42, 14, 8, 0.5, 0, Math.PI * 2); g.fill(); g.stroke(); // head
      g.fillStyle = ink;
      for (let x = -32; x < 34; x += 8) { g.beginPath(); g.moveTo(x, -19); g.quadraticCurveTo(x + 5, 0, x - 1, 18); g.lineTo(x + 3, 18); g.quadraticCurveTo(x + 8, 0, x + 3, -19); g.fill(); }
      for (let k = 0; k < 4; k++) g.fillRect(30 + k * 4, -30 - k * 6, 9, 3);
      g.beginPath(); g.moveTo(-38, -2); g.lineTo(-50, 14); g.stroke(); // tail
    };
    const bird = (s, body, wing) => {
      g.scale(s, s);
      g.strokeStyle = ink; g.lineWidth = 2;
      g.beginPath(); g.moveTo(-30, 10); g.lineTo(-58, 30); g.lineTo(-52, 16); g.closePath(); g.fillStyle = wing; g.fill(); g.stroke(); // tail
      g.beginPath(); g.ellipse(0, 0, 30, 14, -0.3, 0, Math.PI * 2); g.fillStyle = body; g.fill(); g.stroke();
      g.beginPath(); g.ellipse(26, -14, 10, 9, 0, 0, Math.PI * 2); g.fill(); g.stroke();
      g.beginPath(); g.moveTo(34, -16); g.lineTo(44, -10); g.lineTo(34, -8); g.fillStyle = cream; g.fill(); g.stroke(); // beak
      g.beginPath(); g.moveTo(-6, -4); g.quadraticCurveTo(-20, -40, 8, -30); g.quadraticCurveTo(10, -14, -6, -4); g.fillStyle = wing; g.fill(); g.stroke(); // wing
    };
    for (let i = 0; i < 300; i++) {
      const x = r() * S, y = r() * S, a = r() * Math.PI * 2, len = 36 + r() * 44, col = [sage, brown, olive, '#a59378'][Math.floor(r() * 4)];
      wrap(x, y, 70, () => { g.rotate(a); leaf(len, len * 0.55, col); });
    }
    for (let i = 0; i < 16; i++) {
      const x = r() * S, y = r() * S, a = (r() - 0.5) * 0.6;
      wrap(x, y, 220, () => { g.rotate(a); blade(150 + r() * 60, 15); });
    }
    for (let i = 0; i < 22; i++) {
      const x = r() * S, y = r() * S, rad = 36 + r() * 36, pal = [[pink, rose], [mauve, pink], [cream, pink], [rose, mauve]][i % 4];
      wrap(x, y, rad + 10, () => flower(rad, pal[0], pal[1]));
    }
    const animals = [[180, 250, 'z', 1], [700, 160, 'b', 1], [520, 620, 'z', -1], [140, 820, 'b', -1], [880, 520, 'b', 1], [360, 420, 'b', 1]];
    for (const [x, y, k, flip] of animals) wrap(x, y, 170, () => { g.scale(flip, 1); if (k === 'z') zebra(1.9); else bird(1.6, [brown, '#8a6450', cream][Math.floor(r() * 3)], [rose, olive, brown][Math.floor(r() * 3)]); });
    for (let i = 0; i < 120; i++) {
      const x = r() * S, y = r() * S, a = r() * Math.PI * 2, len = 26 + r() * 24;
      const td = (u, v) => Math.min(Math.abs(u - v), S - Math.abs(u - v));
      if (animals.some(([ax, ay]) => Math.hypot(td(x, ax), td(y, ay)) < 120)) continue;
      wrap(x, y, 50, () => { g.rotate(a); leaf(len, len * 0.5, [sage, '#b8a888', brown][Math.floor(r() * 3)]); });
    }
    for (let i = 0; i < 60; i++) {
      const x = r() * S, y = r() * S;
      wrap(x, y, 8, () => { g.fillStyle = cream; g.beginPath(); for (let k = 0; k < 10; k++) { const rr = k % 2 ? 2 : 5, a = (k / 10) * Math.PI * 2; g.lineTo(Math.cos(a) * rr, Math.sin(a) * rr); } g.fill(); });
    }
  } else if (theme === 'starwars') {
    // Kian & Tuva (Sovrum 2): Star Wars / gaming sci-fi motif on dark navy
    const r = rng(77);
    const cyan = '#00f0ff', lime = '#a3e635', amber = '#fbbf24', slate = '#475569', red = '#ef4444', white = '#f8fafc';
    // Starfield background
    for (let i = 0; i < 200; i++) {
      const x = r() * S, y = r() * S, rad = 1 + r() * 2.5;
      wrap(x, y, rad, () => {
        g.fillStyle = r() > 0.3 ? white : cyan;
        g.beginPath(); g.arc(0, 0, rad, 0, Math.PI * 2); g.fill();
      });
    }
    // Constellation lines
    g.strokeStyle = 'rgba(71, 85, 105, 0.4)';
    g.lineWidth = 1;
    for (let i = 0; i < 18; i++) {
      const x1 = r() * S, y1 = r() * S, x2 = x1 + (r() - 0.5) * 140, y2 = y1 + (r() - 0.5) * 140;
      g.beginPath(); g.moveTo(x1, y1); g.lineTo(x2, y2); g.stroke();
    }
    // Starfighter silhouette (X-wing style)
    const starfighter = (sc, col) => {
      g.scale(sc, sc);
      g.fillStyle = col; g.strokeStyle = white; g.lineWidth = 1.5;
      g.beginPath();
      g.moveTo(0, -32); g.lineTo(8, -10); g.lineTo(36, 12); g.lineTo(36, 20); g.lineTo(12, 16);
      g.lineTo(8, 28); g.lineTo(-8, 28); g.lineTo(-12, 16); g.lineTo(-36, 20); g.lineTo(-36, 12);
      g.lineTo(-8, -10); g.closePath();
      g.fill(); g.stroke();
      g.fillStyle = cyan;
      g.fillRect(-3, -20, 6, 10); // cockpit
    };
    // TIE silhouette
    const tie = (sc, col) => {
      g.scale(sc, sc);
      g.fillStyle = col; g.strokeStyle = white; g.lineWidth = 1.5;
      g.fillRect(-28, -26, 6, 52); // left wing
      g.fillRect(22, -26, 6, 52);  // right wing
      g.beginPath(); g.moveTo(-22, 0); g.lineTo(22, 0); g.stroke(); // struts
      g.beginPath(); g.arc(0, 0, 12, 0, Math.PI * 2); g.fill(); g.stroke(); // pod
      g.fillStyle = red;
      g.beginPath(); g.arc(0, 0, 5, 0, Math.PI * 2); g.fill(); // viewport
    };
    // Retro arcade controller
    const controller = (sc) => {
      g.scale(sc, sc);
      g.fillStyle = '#1e293b'; g.strokeStyle = cyan; g.lineWidth = 2;
      g.beginPath(); g.roundRect(-24, -14, 48, 28, 6); g.fill(); g.stroke();
      // D-pad
      g.fillStyle = slate;
      g.fillRect(-17, -4, 10, 8); g.fillRect(-14, -7, 4, 14);
      // Buttons
      g.fillStyle = lime; g.beginPath(); g.arc(10, -4, 3.5, 0, Math.PI * 2); g.fill();
      g.fillStyle = amber; g.beginPath(); g.arc(16, 2, 3.5, 0, Math.PI * 2); g.fill();
    };
    // Space invaders sprite
    const invader = (sc, col) => {
      g.scale(sc, sc);
      g.fillStyle = col;
      const rows = [
        [2, 8], [3, 7], [2, 3, 4, 5, 6, 7, 8], [1, 2, 4, 5, 6, 8, 9],
        [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10], [0, 2, 3, 4, 5, 6, 7, 8, 10],
        [0, 2, 8, 10], [3, 4, 6, 7]
      ];
      for (let y = 0; y < rows.length; y++) {
        for (const x of rows[y]) g.fillRect((x - 5) * 3, (y - 4) * 3, 3, 3);
      }
    };
    for (let i = 0; i < 8; i++) {
      const x = r() * S, y = r() * S, a = (r() - 0.5) * 0.8;
      wrap(x, y, 50, () => { g.rotate(a); starfighter(1.2, '#334155'); });
    }
    for (let i = 0; i < 8; i++) {
      const x = r() * S, y = r() * S, a = (r() - 0.5) * 0.8;
      wrap(x, y, 40, () => { g.rotate(a); tie(1.1, '#1e293b'); });
    }
    for (let i = 0; i < 10; i++) {
      const x = r() * S, y = r() * S, a = (r() - 0.5) * 0.4;
      wrap(x, y, 35, () => { g.rotate(a); controller(1.2); });
    }
    for (let i = 0; i < 14; i++) {
      const x = r() * S, y = r() * S;
      const col = [cyan, lime, amber][i % 3];
      wrap(x, y, 25, () => invader(1.3, col));
    }
  } else if (theme === 'kpop') {
    // Walter (Sovrum 4): K-pop & dark violet/lilac theme
    const r = rng(280);
    const lilac = '#c084fc', neonPurple = '#a855f7', pink = '#f472b6', white = '#f8fafc', cyan = '#38bdf8';
    // Korean finger heart
    const fingerHeart = (sc) => {
      g.scale(sc, sc);
      g.fillStyle = '#fbcfe8'; g.strokeStyle = lilac; g.lineWidth = 1.8;
      // Hand silhouette
      g.beginPath();
      g.roundRect(-10, -5, 20, 28, 5); g.fill(); g.stroke();
      // Crossed thumb and index
      g.beginPath();
      g.moveTo(-6, -5); g.lineTo(-2, -18); g.lineTo(4, -18); g.lineTo(8, -5);
      g.stroke();
      // Mini heart on top
      g.fillStyle = pink;
      g.beginPath();
      g.moveTo(0, -22);
      g.bezierCurveTo(-6, -30, -12, -22, 0, -14);
      g.bezierCurveTo(12, -22, 6, -30, 0, -22);
      g.fill();
    };
    // Lilac lightning bolt
    const bolt = (sc, col) => {
      g.scale(sc, sc);
      g.fillStyle = col; g.strokeStyle = white; g.lineWidth = 1.2;
      g.beginPath();
      g.moveTo(2, -24); g.lineTo(-12, -2); g.lineTo(-2, -2); g.lineTo(-6, 24);
      g.lineTo(12, 0); g.lineTo(2, 0); g.closePath();
      g.fill(); g.stroke();
    };
    // Cassette tape / mini player
    const cassette = (sc) => {
      g.scale(sc, sc);
      g.fillStyle = '#2e1065'; g.strokeStyle = lilac; g.lineWidth = 2;
      g.beginPath(); g.roundRect(-22, -14, 44, 28, 4); g.fill(); g.stroke();
      g.fillStyle = '#1e1b4b'; g.fillRect(-14, -8, 28, 16);
      g.fillStyle = lilac;
      g.beginPath(); g.arc(-6, 0, 4, 0, Math.PI * 2); g.fill();
      g.beginPath(); g.arc(6, 0, 4, 0, Math.PI * 2); g.fill();
    };
    // Music note
    const note = (sc, col) => {
      g.scale(sc, sc);
      g.fillStyle = col;
      g.beginPath();
      g.ellipse(-6, 8, 5, 4, -0.2, 0, Math.PI * 2); g.fill();
      g.ellipse(8, 5, 5, 4, -0.2, 0, Math.PI * 2); g.fill();
      g.fillRect(-2, -10, 2, 18); g.fillRect(12, -13, 2, 18);
      g.fillRect(-2, -14, 16, 4);
    };
    // Sparkle star
    const sparkle = (sc, col) => {
      g.scale(sc, sc);
      g.fillStyle = col;
      g.beginPath();
      for (let k = 0; k < 8; k++) {
        const rr = k % 2 ? 2.5 : 8, a = (k / 8) * Math.PI * 2;
        g.lineTo(Math.cos(a) * rr, Math.sin(a) * rr);
      }
      g.closePath(); g.fill();
    };
    for (let i = 0; i < 10; i++) {
      const x = r() * S, y = r() * S;
      wrap(x, y, 40, () => fingerHeart(1.1));
    }
    for (let i = 0; i < 12; i++) {
      const x = r() * S, y = r() * S, a = (r() - 0.5) * 0.6;
      wrap(x, y, 35, () => { g.rotate(a); bolt(1.0, [lilac, pink, cyan][i % 3]); });
    }
    for (let i = 0; i < 8; i++) {
      const x = r() * S, y = r() * S, a = (r() - 0.5) * 0.3;
      wrap(x, y, 35, () => { g.rotate(a); cassette(1.1); });
    }
    for (let i = 0; i < 18; i++) {
      const x = r() * S, y = r() * S, a = (r() - 0.5) * 0.5;
      wrap(x, y, 25, () => { g.rotate(a); note(1.1, [lilac, white, pink][i % 3]); });
    }
    for (let i = 0; i < 50; i++) {
      const x = r() * S, y = r() * S;
      wrap(x, y, 12, () => sparkle(1 + r() * 0.8, [white, lilac, cyan][i % 3]));
    }
  } else if (theme === 'linen_kitchen') {
    // Kök / matplats (L0 North): Scandinavian warm oat woven linen with botanical olive/sage sprigs
    const r = rng(289);
    // Subtle cross-weave linen texture
    g.strokeStyle = 'rgba(215, 205, 190, 0.35)';
    g.lineWidth = 1;
    for (let y = 0; y < S; y += 4) { g.beginPath(); g.moveTo(0, y); g.lineTo(S, y); g.stroke(); }
    for (let x = 0; x < S; x += 4) { g.beginPath(); g.moveTo(x, 0); g.lineTo(x, S); g.stroke(); }

    const olive = '#556b2f', sage = '#78866b', brown = '#8b7355', gold = '#c8b273';
    // Olive/herb sprig
    const herbSprig = (len, col) => {
      g.strokeStyle = brown; g.lineWidth = 1.5;
      g.beginPath(); g.moveTo(0, 0); g.quadraticCurveTo(8, -len / 2, 0, -len); g.stroke();
      for (let y = 8; y < len; y += 12) {
        for (const dir of [-1, 1]) {
          g.save(); g.translate(dir * 2, -y); g.rotate(dir * 0.5);
          g.fillStyle = col; g.strokeStyle = '#3e4a28'; g.lineWidth = 1;
          g.beginPath(); g.ellipse(dir * 8, 0, 7, 3, dir * 0.3, 0, Math.PI * 2);
          g.fill(); g.stroke();
          g.restore();
        }
      }
    };
    // Wheat / barley ear
    const wheat = (len) => {
      g.strokeStyle = brown; g.lineWidth = 1.2;
      g.beginPath(); g.moveTo(0, 0); g.lineTo(0, -len); g.stroke();
      g.fillStyle = gold;
      for (let y = len * 0.3; y < len; y += 8) {
        for (const dir of [-1, 1]) {
          g.save(); g.translate(dir * 2, -y);
          g.beginPath(); g.ellipse(dir * 4, -3, 5, 2.5, dir * 0.6, 0, Math.PI * 2); g.fill();
          g.beginPath(); g.moveTo(dir * 4, -5); g.lineTo(dir * 8, -12); g.stroke(); // awn
          g.restore();
        }
      }
    };
    for (let i = 0; i < 28; i++) {
      const x = r() * S, y = r() * S, a = r() * Math.PI * 2;
      wrap(x, y, 40, () => { g.rotate(a); herbSprig(36 + r() * 20, [olive, sage][i % 2]); });
    }
    for (let i = 0; i < 20; i++) {
      const x = r() * S, y = r() * S, a = r() * Math.PI * 2;
      wrap(x, y, 40, () => { g.rotate(a); wheat(38 + r() * 16); });
    }
  } else if (theme === 'ikea_leaves') {
    // #566: redraw the broad, crowded organic lobes in IMG_0571, without baking
    // the photograph's warm light, window or folds into the cloth. Each cluster
    // repeats identically across tile boundaries. Colours/physical scale live in CURTAINS.
    g.fillStyle = ink;
    const lobe = (angle, length, width, bend) => {
      g.save(); g.rotate(angle);
      g.beginPath(); g.moveTo(0, 0);
      g.bezierCurveTo(-width * .9, -length * .12, -width, -length * .76, bend, -length);
      g.bezierCurveTo(width * .85, -length * 1.08, width * 1.05, -length * .24, 0, 0);
      g.fill(); g.restore();
    };
    const clusters = [[248, 240, -.24, 1], [772, 260, .55, -1],
      [236, 774, .38, -1], [762, 752, -.10, 1]];
    for (const [x, y, turn, flip] of clusters) {
      wrap(x, y, 350, () => {
        g.rotate(turn); g.scale(flip, 1);
        lobe(-.20, 283, 158, -25);
        lobe(1.40, 270, 166, 28);
        lobe(3.10, 285, 150, -30);
        lobe(4.66, 267, 159, 20);
      });
    }
    // Separate leaves nest in the larger gaps, leaving the small angular white
    // openings seen in the reference rather than a regular grid of flowers.
    for (const [x, y, turn, length, width] of [[500, 510, -1.1, 180, 85],
      [510, 8, .4, 175, 83], [8, 500, 2.1, 170, 80], [0, 0, -1, 175, 80]]) {
      wrap(x, y, 260, () => lobe(turn, length, width, 15));
    }
    // Fine crossed threads keep both the white ground and solid ink textile-like.
    g.lineWidth = 1;
    g.strokeStyle = 'rgba(255,255,255,.045)';
    for (let y = 0; y < S; y += 3) { g.beginPath(); g.moveTo(0, y); g.lineTo(S, y); g.stroke(); }
    g.strokeStyle = 'rgba(25,45,31,.045)';
    for (let x = 0; x < S; x += 3) { g.beginPath(); g.moveTo(x, 0); g.lineTo(x, S); g.stroke(); }
  } else if (theme === 'linen_living') {
    // Vardagsrum (L0 South): Scandinavian minimalist Jacquard weave with geometric arches and wavy contour lines
    const r = rng(55);
    // Subtle fabric grain
    g.strokeStyle = 'rgba(200, 190, 175, 0.3)';
    g.lineWidth = 1;
    for (let y = 0; y < S; y += 5) { g.beginPath(); g.moveTo(0, y); g.lineTo(S, y); g.stroke(); }
    for (let x = 0; x < S; x += 5) { g.beginPath(); g.moveTo(x, 0); g.lineTo(x, S); g.stroke(); }

    const ochre = '#e2ad46', terra = '#ce7152', taupe = '#344b2d', softWhite = '#e6e1d6';
    // Modern abstract arch
    const arch = (w, h, col) => {
      g.strokeStyle = col; g.lineWidth = 3;
      g.beginPath();
      g.moveTo(-w / 2, h / 2); g.lineTo(-w / 2, 0);
      g.arc(0, 0, w / 2, Math.PI, 0, false);
      g.lineTo(w / 2, h / 2);
      g.stroke();
    };
    // Wavy contour line
    const waveLine = (len, amp, col) => {
      g.strokeStyle = col; g.lineWidth = 2;
      g.beginPath();
      for (let x = 0; x <= len; x += 6) {
        const y = Math.sin((x / len) * Math.PI * 4) * amp;
        if (x === 0) g.moveTo(x - len / 2, y); else g.lineTo(x - len / 2, y);
      }
      g.stroke();
    };
    // Minimalist discs
    const disc = (rad, fill) => {
      g.fillStyle = fill;
      g.beginPath(); g.arc(0, 0, rad, 0, Math.PI * 2); g.fill();
    };

    for (let i = 0; i < 22; i++) {
      const x = r() * S, y = r() * S, a = (r() - 0.5) * 0.4;
      const col = [ochre, terra, taupe][i % 3];
      wrap(x, y, 45, () => { g.rotate(a); arch(40 + r() * 20, 50 + r() * 20, col); });
    }
    for (let i = 0; i < 18; i++) {
      const x = r() * S, y = r() * S, a = r() * Math.PI * 2;
      const col = [softWhite, taupe, ochre][i % 3];
      wrap(x, y, 60, () => { g.rotate(a); waveLine(90 + r() * 30, 8 + r() * 6, col); });
    }
    for (let i = 0; i < 20; i++) {
      const x = r() * S, y = r() * S;
      const col = [terra, ochre, taupe, softWhite][i % 4];
      wrap(x, y, 20, () => disc(10 + r() * 12, col));
    }
  }

  const tex = new THREE.CanvasTexture(c);
  tex.wrapS = tex.wrapT = THREE.RepeatWrapping;
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.anisotropy = 4;
  return tex;
}

const lerp = (a, b, t) => a + (b - a) * t;
const ROWS = 5, SEG = 4; // rows of vertices down the drop; segments per wave fold

/** One panel: a wave-folded sheet from x a..b at the rail's z, `fabric` m of cloth in `n` folds; xa..xb = its reach. */
class Panel {
  constructor(spec, zc, fabric, mat, y0, y1, xa, xb) {
    Object.assign(this, { zc, fabric, y0, y1, amp: spec.amp });
    this.n = Math.max(6, Math.round(fabric / 0.105));
    const cols = this.n * SEG + 1;
    this.cols = cols;
    const g = new THREE.BufferGeometry();
    const pos = new Float32Array(cols * ROWS * 3), uv = new Float32Array(cols * ROWS * 2), idx = [];
    for (let j = 0; j < ROWS; j++) for (let i = 0; i < cols; i++) {
      const k = j * cols + i;
      uv[k * 2] = (i / (cols - 1)) * fabric / spec.tile; // the print gathers with the cloth
      uv[k * 2 + 1] = lerp(y0, y1, j / (ROWS - 1)) / spec.tile;
      if (i < cols - 1 && j < ROWS - 1) idx.push(k, k + 1, k + cols, k + 1, k + cols + 1, k + cols);
    }
    g.setIndex(idx);
    g.setAttribute('position', new THREE.BufferAttribute(pos, 3).setUsage(THREE.DynamicDrawUsage));
    g.setAttribute('normal', new THREE.BufferAttribute(new Float32Array(cols * ROWS * 3), 3).setUsage(THREE.DynamicDrawUsage));
    g.setAttribute('uv', new THREE.BufferAttribute(uv, 2));
    // fixed bounds over the whole track: culling, raycasts and the detail culler need no recompute
    g.boundingBox = new THREE.Box3(new THREE.Vector3(xa - 0.05, y0, zc - 0.05), new THREE.Vector3(xb + 0.05, y1, zc + 0.05));
    g.boundingSphere = g.boundingBox.getBoundingSphere(new THREE.Sphere());
    this.mesh = new THREE.Mesh(g, mat);
    this.mesh.castShadow = this.mesh.receiveShadow = true;
  }

  /** Lay the cloth between x a and b. */
  build(a, b) {
    this.a = a; this.b = b;
    const { n, cols, zc, y0, y1 } = this;
    const s = (b - a) / n, L = this.fabric / n; // fold spacing, cloth per fold
    const A = Math.min(this.amp, Math.sqrt(Math.max(0, (L / 2) ** 2 - (s / 2) ** 2)) / 2); // deeper as it gathers
    const p = this.mesh.geometry.attributes.position.array;
    for (let j = 0; j < ROWS; j++) {
      const v = j / (ROWS - 1), y = lerp(y0, y1, v);
      const aj = A * (1.12 - 0.12 * v); // a touch fuller at the hem
      for (let i = 0; i < cols; i++) {
        const k = (j * cols + i) * 3, ph = (i / SEG) * Math.PI * 2;
        p[k] = a + (b - a) * (i / (cols - 1));
        p[k + 1] = y;
        p[k + 2] = zc + aj * Math.sin(ph);
      }
    }
    this.mesh.geometry.attributes.position.needsUpdate = true;
    this.mesh.geometry.computeVertexNormals();
  }
}

/** One panel of Foundry's lace (#3522) on this curtain's rod, with Panel's interface. `hold` = the side it is pushed to (−1 west, 1 east). */
class LacePanel {
  constructor(spec, mat, y0, y1, xa, xb, hold) {
    Object.assign(this, { y0, zc: spec.z, sweep: spec.lace.sweep, full: xb - xa });
    const { mesh, lay } = lacePanel(mat, { cloth: spec.lace.cloth, height: y1 - y0, hold, seed: hold > 0 ? 1 : 4, detail: 'low' });
    this.mesh = mesh; this.lay = lay;
    mesh.castShadow = mesh.receiveShadow = true;
    const g = mesh.geometry;
    g.attributes.position.setUsage(THREE.DynamicDrawUsage);
    g.setAttribute('normal', new THREE.BufferAttribute(new Float32Array(g.attributes.position.array.length), 3).setUsage(THREE.DynamicDrawUsage));
    this.box = new THREE.Box3(new THREE.Vector3(xa - 0.05, y0, spec.z - 0.05), new THREE.Vector3(xb + 0.05, y1, spec.z + 0.05));
    this.sphere = this.box.getBoundingSphere(new THREE.Sphere());
  }

  build(a, b) {
    this.a = a; this.b = b;
    const g = this.mesh.geometry;
    this.lay(a, b, this.sweep * (1 - Math.min(1, (b - a) / this.full) ** 3)); // falls straighter the further it is drawn
    // the other curtains lie in world axes too (the draught reads y), with fixed bounds over the whole reach
    const p = g.attributes.position.array;
    for (let i = 0; i < p.length; i += 3) { p[i + 1] += this.y0; p[i + 2] += this.zc; }
    g.boundingBox.copy(this.box); g.boundingSphere.copy(this.sphere); // (`lay` measures them in the panel's own axes)
  }
}

export class Curtain {
  /** spec: a CURTAINS entry; `statics` gets the track (baked with the fittings). */
  constructor(spec, id, statics) {
    const out = spec.out ?? (spec.facade === 'south' ? 1 : -1);
    Object.assign(this, { spec, id, kind: 'curtain', name: spec.name ?? 'gardinerna', verb: 'dra i', level: spec.level, room: null, t: 0, moved: false, dark: false, out });
    this.x0 = spec.glass[0]; this.x1 = spec.glass[1]; this.z = spec.z; // the room lookup (Blinds.init)
    this.speed = spec.speed;
    const fl = LEVELS[spec.level].floor;
    const y0 = fl + spec.drop, y1 = fl + spec.top;
    const lace = spec.lace;
    if (!lace) this.tex = freeCanvasAfterUpload(printTexture(spec.theme, spec.colors.ground, spec.colors.ink)); // drawn once (#628)
    if (lace) {
      this.mat = laceMaterial({ cloth: lace.cloth, colour: lace.colour, detail: lowMemory ? 'low' : 'high' });
      this.tex = this.mat.emissiveMap = this.mat.map;
    } else this.mat = new THREE.MeshStandardMaterial({ map: this.tex, emissiveMap: this.tex, emissive: 0x000000, roughness: LIGHT.roughness, side: THREE.DoubleSide, opacity: LIGHT.opacity, transparent: true, depthWrite: true, forceSinglePass: true });
    // One depth-tested pass avoids double blending of two-sided cloth. Gathered folds keep their density.
    // Three's default shadow depth material stays solid, so see-through does not create sharp sun pinholes.
    // Blinds.update sends the transmitted share through the room's existing diffuse fill instead.
    this.daylightCut = spec.dim ?? 1-LIGHT.diffuseTransmission;
    // Each cloth panel has a closed span and parks at one end of that span. Ordinary pairs retain their ids.
    const spans = spec.panels ?? [{ id: 'west', from: spec.stop, to: spec.meet, park: 'left' },
      { id: 'east', from: spec.meet, to: spec.east, park: 'right' }];
    this.ends = {};
    this.panels = [];
    this.object = new THREE.Group();
    this.travel = 0;
    for (const { id: key, from, to, park } of spans) {
      const fabric = spec.fullness * (to - from), stack = spec.stack * fabric;
      const open = park === 'left' ? [from, from + stack] : [to - stack, to];
      this.ends[key] = { open, shut: [from, to] };
      this.travel = Math.max(this.travel, Math.abs(open[0] - from), Math.abs(open[1] - to));
      const panel = this[key] = lace ? new LacePanel(spec, this.mat, y0, y1, from, to, park === 'left' ? -1 : 1)
        : new Panel(spec, spec.z, fabric, this.mat, y0, y1, from, to);
      panel.id = key;
      this.panels.push(panel);
      this.object.add(panel.mesh);
      panel.mesh.userData.door = this;
    }
    if (!spec.panels) this.travel = this.ends.east.open[0] - spec.meet;
    this.pickable = this.object;
    this.reach = new THREE.Box3(new THREE.Vector3(Math.min(...spans.map((s) => s.from)), y0, spec.z), new THREE.Vector3(Math.max(...spans.map((s) => s.to)), y1, spec.z)).expandByScalar(0.08); // where a finger takes hold (#3549)
    // the track: a slim white rail on the soffit's underside from the west wall + a mounting strip, the west and east end stops
    const trackMat = new THREE.MeshStandardMaterial({ color: spec.colors.track, roughness: 0.4, metalness: 0.1 });
    const sof = SOFFITS.find((o) => o.level === spec.level && spec.z > o.z0 && spec.z < o.z1 && spec.meet > o.x0 && spec.meet < o.x1);
    const yc = fl + (sof?.height ?? LEVELS[spec.level].ceiling); // the soffit's underside (RH 2.4) or ceiling
    const box = (x0, x1, ya, yb, z0, z1) => { const m = new THREE.Mesh(new THREE.BoxGeometry(x1 - x0, yb - ya, z1 - z0), trackMat); m.position.set((x0 + x1) / 2, (ya + yb) / 2, (z0 + z1) / 2); return m; };
    const [tx0, tx1] = spec.rail ?? [spec.west, spec.east + 0.02];
    if (lace) { // Foundry's rod, hung from the soffit at both ends
      const rod = curtainRod({ width: tx1 - tx0, rod: lace.rod, detail: lowMemory ? 'low' : 'high' });
      rod.position.set((tx0 + tx1) / 2, y1 - 0.0165, spec.z);
      statics.add(rod);
      for (const x of [tx0 + 0.036, tx1 - 0.036]) statics.add(box(x - 0.004, x + 0.004, rod.position.y, yc, spec.z - 0.008, spec.z + 0.008));
    } else {
      statics.add(box(tx0, tx1, yc - 0.018, yc, spec.z - 0.012, spec.z + 0.012));
      statics.add(box(tx0, tx1, yc - 0.004, yc, spec.z - 0.02, spec.z + 0.02));
      statics.add(box(spec.stop - 0.012, spec.stop, yc - 0.03, yc - 0.018, spec.z - 0.01, spec.z + 0.01)); // west end stop
      statics.add(box(spec.east, spec.east + 0.012, yc - 0.03, yc - 0.018, spec.z - 0.01, spec.z + 0.01)); // east end stop
    }
    this.yTop = y1;
    this.built = -1;
    this.sound = 0;
    this.set(spec.initial ?? 0);
    this.draught = new CurtainDraught(this, y1, y1 - y0); // #2198: billows in an open window's draught (cloth + shadow, uniforms only)
    if (lace) Object.assign(this.draught.depth, { map: this.mat.map, alphaTest: lace.shadow }); // the sun draws the roses, not the net
    // #997: only cloth panels join the library; rail, geometry and legacy blind ID stay intact.
    const original = this.mat, variants = new Map([['original', original]]);
    const surface = { id: 'textile', name: 'Gardinernas tyg', category: 'gardin', choice: 'original', original,
      apply: id => {
        const choice = materialChoices('gardin').find(c => c.id === id);
        if (!choice) return false;
        if (!variants.has(id)) {
          const mat = original.clone();
          if (lace) mat.color.set(choice.color); // another colour of the same lace
          else mat.map = mat.emissiveMap = fabricMap(choice, spec.tile);
          this.draught.patch(mat); variants.set(id, mat);
        }
        const mat = variants.get(id); mat.emissive.copy(this.mat.emissive);
        this.mat = mat; this.tex = mat.map; surface.choice = id;
        for (const panel of this.panels) { panel.mesh.material = mat; surface.prepare?.(panel.mesh); }
        return true;
      }
    };
    this.object.userData.materialSurfaces = [surface];
  }

  /** The glass left free between the two leading edges. */
  freeGlass(wb, ea) {
    const [g0, g1] = this.spec.glass;
    return Math.max(0, Math.min(ea, g1) - Math.max(wb, g0));
  }

  /** How much of the glass is covered, 0 (open: the parked west stack's sliver does not count) … 1 (shut). */
  get cover() {
    const [g0, g1] = this.spec.glass;
    const covered = (spans) => spans.reduce((sum, [a, b]) => sum + Math.max(0, Math.min(b, g1) - Math.max(a, g0)), 0);
    const parked = covered(Object.values(this.ends).map((e) => e.open));
    const now = covered(this.panels.map((p) => [p.a, p.b]));
    return Math.min(1, Math.max(0, (now - parked) / Math.max(0.001, g1 - g0 - parked)));
  }
  get isOpen() { return this.t > 0.01; }

  /** A finger takes hold at world point `p` (#3549): the nearest leading edge goes with it, the others as far along their way.
   *  Returns how far the curtain is drawn when the finger is at `q`. */
  pull(p) {
    const from = this.t, edges = this.panels.flatMap((panel) => {
      const { open, shut } = this.ends[panel.id];
      return [0, 1].filter((i) => Math.abs(shut[i] - open[i]) > 0.01).map((i) => ({ way: shut[i] - open[i], off: Math.abs(lerp(open[i], shut[i], from) - p.x) }));
    }).sort((a, b) => a.off - b.off);
    return (q) => from + (q.x - p.x) / edges[0].way;
  }

  /** 0 open (parked at both sides) … 1 drawn shut (meeting in the middle). */
  set(t) {
    this.t = Math.min(1, Math.max(0, t));
    if (Math.abs(this.t - this.built) < 1e-5) return;
    this.built = this.t;
    for (const panel of this.panels) {
      const e = this.ends[panel.id];
      panel.build(lerp(e.open[0], e.shut[0], this.t), lerp(e.open[1], e.shut[1], this.t));
    }
  }

  /** While it moves (Blinds.update): a soft runner rattle now and then. */
  step(dt) {
    this.sound -= dt;
    if (this.sound > 0) return;
    this.sound = 0.42;
    sfx.slide(new THREE.Vector3(this.panels.at(-1).a, this.yTop, this.spec.z), { dur: 0.4, wardrobe: true });
  }

  /** The cotton lets a little daylight through (teal), warm from a lit room at night. */
  glow(day, lit) {
    const g = this.spec.glow, e = this.mat.emissive;
    e.setHex(this.spec.colors.glow).multiplyScalar(day * g.day * LIGHT.backlightGain);
    if (lit) e.add(tmp.setHex(this.spec.colors.warm).multiplyScalar(g.lamp * LIGHT.warmGain));
  }
}
const tmp = new THREE.Color();
