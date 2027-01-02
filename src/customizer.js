import { addVoiceControls } from './voicecontrols.js';
import { addExtras, replaced, takeBack } from './avatarextrascontrols.js'; // #3470
import { chooseExtra, randomExtras } from './avatarwear.js'; // #3574
import { faceChoices, chooseFace, randomFace, saveMirrorLook, nameGetsOlofLook } from './olofname.js';
import { BUILD } from './version.js';
import { numberField, sliderNumber } from './numberfield.js'; // #3479, #3480
import { wornLook, outerColour } from './avataroutwear.js'; // #2147
import { skirtKind } from './avatarskirt.js'; // #2157
import { AVATAR_HAIRCUTS, haircutOf, haircutName, AVATAR_EDITOR, faceShapeValue, faceOf, SKIN, SKIN_TONES, HAIR, TOPS, PANTS, SHOES, AVATAR_HEIGHT, heightRange, AGE_YEARS, ageRange, ageYears, setYears, isChildLook, setHeight, chooseKind, YOUNG, avatarLook, avatarHeightCm, EYES, AVATAR_SHAPE, avatarShape, AVATAR_BUILD, avatarBuildStep, avatarBuildWidth, AVATAR_GLASSES, AVATAR_HAT, AVATAR_PHONES, AVATAR_NECKLACE, AVATAR_EARRINGS, AVATAR_RING, AVATAR_WRIST, wristValue, AVATAR_CLOTHES, AVATAR_OUTERWEAR, AVATAR_PATTERN, patternOf, outerValue, AVATAR_NOSE_FORMS, noseFormOf, AVATAR_SKIN_VARIATION, skinVarOf, AVATAR_AGE, greyStepOf, ageStepOf, beardCutOf, beardChoiceOf, setBeardChoice, AVATAR_SHOES, shoeModelOf, socksOf, AVATAR_MAKEUP, makeupOf } from './config.js';

// #1220: the brows' colours (config.js HAIR, the hair swatches' names) and a first choice that follows the hair
const BROW_NAMES = ['Mörkbruna', 'Bruna', 'Ljusbruna', 'Guldbruna', 'Blonda', 'Grå', 'Röda', 'Svarta'];
const BEARD_NAMES = ['Mörkbrunt', 'Brunt', 'Ljusbrunt', 'Guldbrunt', 'Blont', 'Grått', 'Rött', 'Svart']; // #3470

/** The E choice every mirror offers (#1110): the avatar editor. */
export const mirrorChoice = () => ({ label: 'byt utseende vid spegeln', run: () => openAvatarCustomizer() });

/** An E target for a whole mirror (#1110): its glass and frame open the avatar editor. Meshes that already have a target
 * of their own keep it (a night light's pick box takes over later, lights.js). */
export function mirrorTarget(object, name, level = 0) {
  const t = { name, kind: 'mirror', verb: 'spegla dig i', pickable: object, object, level,
    options: () => [mirrorChoice()], toggle: () => openAvatarCustomizer() };
  object.traverse((m) => { m.userData.door ??= t; });
  return t;
}

let customizerEl = null;
let previewCanvas = null;
let currentLook = null;
let preview = null;
let previewLoading = null;
let previewFrame = null;
let previewView = 'body';
let chosenView = false; // the player pressed Hela / Närbild: stay there until the next category
let yaw = 0, turned = 0; // degrees; `turned`: before a view with its own side
let undo = [], shownLook = '', lastStep = null, sliding = null; // #3424: earlier looks (JSON), what is shown, and one step per slider pull
let isOpen = false;
let callbacks = {
  getName: null,
  getLook: null,
  setLook: null,
  getDefaultLook: null,
  keepLook: null, // #3401: (look) => look with what the player's name decides put back
  fixedFields: null, // #3401: (look) => Set of fields fixed by the active portrait, or null
  onOpen: null,
  onClose: null,
};

/** Convert 0xRRGGBB integer to #rrggbb string. */
function toHex(num) {
  return '#' + (num || 0).toString(16).padStart(6, '0');
}

/** Draw 2D avatar representation onto the preview canvas. */
export function drawAvatarPreview(canvas, look) {
  if (outerValue(look?.outer)) look = { ...wornLook(look, true), top: outerColour(look) }; // #2147: the picture shows the chosen layer on
  if (!canvas || !look) return;
  const ctx = canvas.getContext('2d');
  const dpr = window.devicePixelRatio || 1;
  const width = 180, height = 280;
  if (canvas.width !== width * dpr || canvas.height !== height * dpr) {
    canvas.width = width * dpr;
    canvas.height = height * dpr;
  }
  ctx.save();
  ctx.scale(dpr, dpr);
  ctx.clearRect(0, 0, width, height);

  // Background mirror frame reflection
  const bg = ctx.createLinearGradient(0, 0, 0, height);
  bg.addColorStop(0, '#1a2632');
  bg.addColorStop(0.5, '#2c3e50');
  bg.addColorStop(1, '#1a2632');
  ctx.fillStyle = bg;
  ctx.beginPath();
  ctx.roundRect(4, 4, width - 8, height - 8, 12);
  ctx.fill();
  ctx.lineWidth = 2;
  ctx.strokeStyle = 'rgba(255, 255, 255, 0.2)';
  ctx.stroke();

  const skin = toHex(look.skin);
  const top = toHex(look.top);
  const pants = toHex(look.pants);
  const shoes = toHex(look.shoes);
  const hair = toHex(look.hair);
  const brows = toHex(HAIR.includes(look.brows) ? look.brows : look.hair); // #1220: own colour, else the hair's
  const beard = toHex(look.beard ?? look.hair); // #3470
  const style = haircutName(look) === 'none' ? -1 : look.style ?? 0; // #3470: shaved; the others are drawn as their digit's own style
  const legs = Number(look.legs) || 0, cut = Number(look.cut) || 0; // #1244: trouser / top models
  const sleeves = cut >= 2 ? 1 : cut === 1 ? 0 : look.sleeves ?? 0;
  const gender = Number(look.gender ?? look.figure) || 0;
  const facial = Number(look.facial ?? look.facialHair) || 0;
  // #1138: the face and head sliders (the middle draws the plain face)
  const sh = (name) => faceShapeValue(look,name);
  const headW = sh('headWidth'), headL = sh('headLength'), jaw = sh('jaw'), eyeS = sh('eyeSize'), eyeO = sh('eyeShape');
  const noseS = sh('noseSize'), noseW = sh('noseWidth'), earS = sh('ears'), browT = sh('browThick'), browY = sh('browY') * 1000;
  const neck = sh('neck'), neckPx = Math.round(neck * 200);
  const hairLen = sh('hairLength'); // #1165 / #1268 (0.45 .. 1.25, mid 1.0)
  const iris = toHex(EYES.includes(look.eyes) ? look.eyes : EYES[0]);

  const cx = width / 2;

  // #1139: the body build widens everything below the head about the middle (a 2D stand-in for the 3D body shape, #2141)
  const bw = avatarBuildWidth(look);
  ctx.save();
  ctx.translate(cx, 0); ctx.scale(bw, 1); ctx.translate(-cx, 0);

  // Shadow under feet
  ctx.fillStyle = 'rgba(0, 0, 0, 0.35)';
  ctx.beginPath();
  ctx.ellipse(cx, 255, 36, 8, 0, 0, Math.PI * 2);
  ctx.fill();

  // Shoes (y: 240 - 254)
  for (const s of [-1, 1]) {
    const sx = cx + s * 14;
    ctx.fillStyle = shoes;
    ctx.beginPath();
    ctx.roundRect(sx - 9, 240, 18, 12, 4);
    ctx.fill();
    // Sole
    ctx.fillStyle = '#e9e6df';
    ctx.fillRect(sx - 9, 250, 18, 3);
  }

  // Pants (legs: y 165 - 240)
  const skirt = skirtKind(legs); // #2157: a skirt (trousers' colour) / dress (the top's) over bare legs
  for (const s of skirt ? [] : [-1, 1]) {
    const lx = cx + s * (gender === 1 ? 12 : 13);
    const lh = legs === 1 ? 32 : 76, lwid = (gender === 1 ? 16 : 18) + (legs === 2 ? 6 : 0);
    if (legs === 1) { ctx.fillStyle = skin; ctx.fillRect(lx - 7, 190, 14, 51); } // #1244 shorts: bare legs below
    ctx.fillStyle = pants;
    ctx.beginPath();
    ctx.roundRect(lx - lwid / 2, 165, lwid, lh, [0, 0, 3, 3]);
    ctx.fill();
  }
  ctx.fillStyle = pants;
  // Hips
  ctx.beginPath();
  const hipW = gender === 1 ? 46 : 48;
  if (skirt) {
    for (const s of [-1, 1]) { ctx.fillStyle = skin; ctx.fillRect(cx + s * (gender === 1 ? 12 : 13) - 7, 180, 14, 61); }
    const hem = skirt === 'dress' ? 214 : 204, flare = 15;
    ctx.fillStyle = skirt === 'dress' ? top : pants;
    ctx.beginPath(); ctx.moveTo(cx - hipW / 2, 150); ctx.lineTo(cx + hipW / 2, 150); ctx.lineTo(cx + hipW / 2 + flare, hem); ctx.lineTo(cx - hipW / 2 - flare, hem); ctx.closePath(); ctx.fill();
  } else {
  ctx.roundRect(cx - hipW / 2, 150, hipW, 22, [4, 4, 0, 0]);
  ctx.fill();
  // Belt
  ctx.fillStyle = '#2a2523';
  ctx.fillRect(cx - (hipW / 2 - 1), 149, hipW - 2, 5);
  }

  // Torso / top (y: 92 - 150)
  ctx.fillStyle = top;
  if (gender === 1) {
    ctx.beginPath();
    ctx.moveTo(cx - 21, 92);
    ctx.lineTo(cx + 21, 92);
    ctx.quadraticCurveTo(cx + 23, 114, cx + 18, 130);
    ctx.lineTo(cx + 22, 150);
    ctx.lineTo(cx - 22, 150);
    ctx.quadraticCurveTo(cx - 18, 130, cx - 23, 114);
    ctx.closePath();
    ctx.fill();
  } else {
    ctx.beginPath();
    ctx.roundRect(cx - 24, 92, 48, 58, 6);
    ctx.fill();
  }

  if (cut >= 2) { // hoodie (#2147: also the jacket and coat): a longer body
    ctx.fillStyle = top;
    ctx.fillRect(cx - 25, 148, 50, 16);
    ctx.fillStyle = 'rgba(0, 0, 0, 0.14)';
    ctx.fillRect(cx - 14, 140, 28, 12);
  }
  // Collar
  ctx.fillStyle = 'rgba(0, 0, 0, 0.15)';
  ctx.beginPath();
  ctx.arc(cx, 93, 11, 0, Math.PI);
  ctx.fill();

  // Neck (y: 78 - 93)
  ctx.fillStyle = skin;
  ctx.fillRect(cx - 7, 78 - neckPx, 14, 16 + neckPx);

  // #1323: necklace (front view) on the neck and chest: a thin chain, pearls, a chain with a pendant, a thick gold chain
  const neckl = Number(look.necklace) || 0;
  if (neckl > 0 && neckl < AVATAR_NECKLACE.names.length) {
    const c = (v) => toHex(v), u = (t, drop) => { // the U-shaped path from the neck's left side, down at the front, to its right side
      const a = Math.PI * t; return [cx - Math.cos(a) * 8, 88 + Math.sin(a) * drop];
    };
    {
      const drop = neckl === 2 ? 11 : neckl === 4 ? 12 : 18, n = neckl === 2 ? 15 : 24;
      if (neckl === 2) {
        ctx.fillStyle = c(AVATAR_NECKLACE.colours.pearl);
        for (let i = 0; i <= n; i++) { const [x, y] = u(i / n, drop); ctx.beginPath(); ctx.arc(x, y, 1.7, 0, Math.PI * 2); ctx.fill(); }
      } else {
        ctx.strokeStyle = c(neckl === 4 ? AVATAR_NECKLACE.colours.gold : AVATAR_NECKLACE.colours.chain); ctx.lineWidth = neckl === 4 ? 2.4 : 1;
        ctx.beginPath();
        for (let i = 0; i <= n; i++) { const [x, y] = u(i / n, drop); if (i) ctx.lineTo(x, y); else ctx.moveTo(x, y); }
        ctx.stroke();
        if (neckl === 3) { const [x, y] = u(0.5, drop); ctx.fillStyle = c(AVATAR_NECKLACE.colours.pendant); ctx.beginPath(); ctx.arc(x, y + 3.5, 3.4, 0, Math.PI * 2); ctx.fill(); }
      }
    }
  }

  // Arms (y: 95 - 190)
  for (const s of [-1, 1]) {
    const ax = cx + s * (gender === 1 ? 27 : 30);
    // Upper arm
    ctx.fillStyle = cut === 1 ? skin : top; // (a tank top leaves the arms bare)
    ctx.beginPath();
    ctx.roundRect(ax - 6, 95, 12, 42, 6);
    ctx.fill();

    // Forearm
    ctx.fillStyle = sleeves ? top : skin;
    ctx.beginPath();
    ctx.roundRect(ax - 5.5, 134, 11, 40, 4);
    ctx.fill();

    // Hand
    ctx.fillStyle = skin;
    ctx.beginPath();
    ctx.arc(ax, 178, 7, 0, Math.PI * 2);
    ctx.fill();
    // #1324: the ring (the avatar's left hand is on the preview's right): a thumb on the body side, the other fingers spread along the hand's lower edge
    const ringAt = Number(look.ring) || 0, fingerK = ringAt > 5 ? ringAt - 6 : ringAt - 1;
    if (ringAt > 0 && ringAt <= 10 && (ringAt <= 5) === (s === 1)) {
      const rx = fingerK === 0 ? ax - s * 6.5 : ax + s * (3.2 - (fingerK - 1) * 2.1), ry = fingerK === 0 ? 177 : 184;
      ctx.fillStyle = toHex(AVATAR_RING.colours[Number(look.metal) > 0 && Number(look.metal) < AVATAR_RING.colours.length ? Number(look.metal) : 0]);
      ctx.fillRect(rx - 1.6, ry - 0.9, 3.2, fingerK === 0 ? 2.4 : 1.8);
    }
    // #1334: bracelet and watch on the wrist (the avatar's left arm is on the preview's right); bracelet lowest, the watch above it with its case on the outer edge
    const metalHex = toHex(AVATAR_RING.colours[Number(look.metal) > 0 && Number(look.metal) < AVATAR_RING.colours.length ? Number(look.metal) : 0]);
    const mine = (v) => { v = wristValue(Number(v)); return v > 0 && (v <= 3) === (s === 1) ? ((v - 1) % 3) + 1 : 0; };
    const bm = mine(look.bracelet), wm = mine(look.watch);
    if (bm) { ctx.fillStyle = metalHex; ctx.fillRect(ax - 5.3, 171.5, 10.6, bm === 3 ? 4 : bm === 2 ? 2.6 : 1.4); if (bm === 2) { ctx.fillStyle = 'rgba(0,0,0,0.25)'; ctx.fillRect(ax - 5.3, 172.4, 10.6, 0.7); } }
    if (wm) {
      ctx.fillStyle = toHex(AVATAR_WRIST.strap[wm - 1]); ctx.fillRect(ax - 5.4, 165, 10.8, wm === 3 ? 5.4 : 4);
      ctx.fillStyle = metalHex; const cw = wm === 3 ? 4.6 : 3.8; ctx.fillRect(ax + s * 3.4 - cw / 2, 165.6, cw, wm === 3 ? 4.4 : wm === 2 ? 4.4 : 3.8);
      ctx.fillStyle = toHex(wm === 1 ? AVATAR_WRIST.face : AVATAR_WRIST.dial); ctx.fillRect(ax + s * 3.4 - cw / 2 + 0.8, 166.4, cw - 1.6, (wm === 3 ? 4.4 : wm === 2 ? 4.4 : 3.8) - 1.6);
    }
  }

  ctx.restore(); // (#1139: the head keeps its own width in the preview)
  ctx.save(); ctx.translate(0, -neckPx); // #1191: head follows neck length in 2D preview

  // Long hair behind shoulders (style === 1)
  if (style === 1) {
    ctx.fillStyle = hair;
    ctx.beginPath();
    ctx.roundRect(cx - 22, 60, 44, 60, 14);
    ctx.fill();
  }

  // Ears
  ctx.fillStyle = skin;
  ctx.beginPath();
  ctx.arc(cx - 18 * headW, 62, 5 * earS, 0, Math.PI * 2);
  ctx.arc(cx + 18 * headW, 62, 5 * earS, 0, Math.PI * 2);
  ctx.fill();

  // Head (centre: cx, 59, r: 18 wide × 20 high; #1138: width, length from the chin, the jaw wider or narrower)
  const rx = 18 * headW, ry = 20 * headL, hy = 79 - ry;
  ctx.fillStyle = skin;
  ctx.beginPath();
  ctx.ellipse(cx, hy, rx, ry, 0, Math.PI, 0);
  ctx.quadraticCurveTo(cx + rx * (0.95 + jaw * 1.5), hy + ry * 0.95, cx, hy + ry);
  ctx.quadraticCurveTo(cx - rx * (0.95 + jaw * 1.5), hy + ry * 0.95, cx - rx, hy);
  ctx.fill();

  // Face: Eyes
  for (const s of [-1, 1]) {
    const ex = cx + s * 7 * headW, ey = 57;
    ctx.fillStyle = '#f2f2ee';
    ctx.beginPath();
    ctx.ellipse(ex, ey, 3.5 * eyeS, 2.5 * eyeS * eyeO, 0, 0, Math.PI * 2);
    ctx.fill();
    ctx.fillStyle = iris;
    ctx.beginPath();
    ctx.arc(ex, ey, 1.9 * eyeS, 0, Math.PI * 2);
    ctx.fill();
    ctx.fillStyle = '#141010';
    ctx.beginPath();
    ctx.arc(ex, ey, 0.9 * eyeS, 0, Math.PI * 2);
    ctx.fill();
    ctx.strokeStyle = brows;
    ctx.lineWidth = 1.5 * browT;
    ctx.beginPath();
    ctx.moveTo(ex - 3.5, 52 - browY);
    ctx.lineTo(ex + 3.5, 52 - browY);
    ctx.stroke();
  }

  // Nose & mouth
  ctx.fillStyle = 'rgba(0, 0, 0, 0.12)';
  ctx.beginPath();
  const noseF = noseFormOf(look); // #2049: broad a little wider, upturned a little higher, convex a little lower
  ctx.ellipse(cx, 60 + 3 * noseS + [0, 0.6, -0.8, 0][noseF], 2 * noseS * noseW * (noseF === 3 ? 1.25 : 1), 2.5 * noseS, 0, 0, Math.PI * 2);
  ctx.fill();
  const mk = makeupOf(look); // #2170: lipstick, blush and eyeliner in the 2D preview
  if (mk.blush) { ctx.fillStyle = toHex(AVATAR_MAKEUP.blush.colour); ctx.globalAlpha = 0.22 + 0.2 * mk.blush; for (const s of [-1, 1]) { ctx.beginPath(); ctx.ellipse(cx + s * 10 * headW, 63, 4.5, 3, 0, 0, Math.PI * 2); ctx.fill(); } ctx.globalAlpha = 1; }
  if (mk.eye >= 2) { ctx.strokeStyle = '#141010'; ctx.lineWidth = 1; for (const s of [-1, 1]) { const ex = cx + s * 7 * headW; ctx.beginPath(); ctx.ellipse(ex, 57, 3.8 * eyeS, 2.7 * eyeS * eyeO, 0, Math.PI * 1.05, Math.PI * 1.95); ctx.stroke(); ctx.beginPath(); ctx.moveTo(ex + s * 3.6 * eyeS, 56.5); ctx.lineTo(ex + s * 5.4 * eyeS, 55.2); ctx.stroke(); } }
  if (mk.eye === 1 || mk.eye === 3) { ctx.strokeStyle = '#141010'; ctx.lineWidth = 0.8; for (const s of [-1, 1]) { const ex = cx + s * 7 * headW; for (let k = -2; k <= 2; k++) { ctx.beginPath(); ctx.moveTo(ex + k * 1.3 * eyeS, 55 - 1.5 * eyeS * eyeO * (1 - Math.abs(k) * 0.2)); ctx.lineTo(ex + k * 1.7 * eyeS + s * 0.5, 52.3 - 0.6 * (2 - Math.abs(k))); ctx.stroke(); } } }
  ctx.fillStyle = mk.lip ? toHex(AVATAR_MAKEUP.lips.colours[mk.lip]) : '#9a5a52';
  ctx.beginPath();
  if (mk.lip) ctx.roundRect(cx - 4.5, 68.2, 9, 3.6, 1.8); else ctx.roundRect(cx - 4, 69, 8, 2, 1);
  ctx.fill();

  if (beardCutOf(look) === 1) { // #2166: stubble: a faint shade and dots over the beard's area
    ctx.fillStyle = beard;
    ctx.globalAlpha = 0.28;
    ctx.beginPath();
    ctx.moveTo(cx - 15, 62);
    ctx.quadraticCurveTo(cx - 15, 75, cx - 8, 79);
    ctx.quadraticCurveTo(cx, 81, cx + 8, 79);
    ctx.quadraticCurveTo(cx + 15, 75, cx + 15, 62);
    ctx.closePath();
    ctx.fill();
    ctx.globalAlpha = 1;
  }
  // Facial hair: 0 none, 1 beard, 2 mustache, 3 beard + mustache
  if (beardCutOf(look) === 3) { // #3470: a goatee
    ctx.fillStyle = beard;
    ctx.beginPath();
    ctx.roundRect(cx - 6, 72, 12, 9, 4);
    ctx.fill();
  } else if (facial === 1 || facial === 3) {
    ctx.fillStyle = beard;
    ctx.beginPath();
    ctx.moveTo(cx - 16, 62);
    ctx.quadraticCurveTo(cx - 16, 75, cx - 8, 80);
    ctx.quadraticCurveTo(cx, 82, cx + 8, 80);
    ctx.quadraticCurveTo(cx + 16, 75, cx + 16, 62);
    ctx.lineTo(cx + 13, 64);
    ctx.quadraticCurveTo(cx + 13, 73, cx + 6, 76);
    ctx.lineTo(cx - 6, 76);
    ctx.quadraticCurveTo(cx - 13, 73, cx - 13, 64);
    ctx.closePath();
    ctx.fill();
    ctx.beginPath();
    ctx.roundRect(cx - 5, 73, 10, 6, 3);
    ctx.fill();
  }

  if (facial === 2 || facial === 3) {
    ctx.fillStyle = beard;
    ctx.beginPath();
    ctx.ellipse(cx - 4, 66.5, 4.5, 2, -0.2, 0, Math.PI * 2);
    ctx.ellipse(cx + 4, 66.5, 4.5, 2, 0.2, 0, Math.PI * 2);
    ctx.fill();
  }

  // Hairstyle on top. #1166: short hair, the bun and the beanie share a cap-shaped path that follows the head
  // outline over the crown, comes down at the temples and has its front hairline above the brows (and their
  // #1138 height/thickness sliders), so the eyes and brows stay visible. Long hair keeps its own crown.
  const browTop = 52 - browY - 0.75 * browT;
  const hairline = Math.min(45, browTop - 1.5);
  const crown = hy - ry, hatOn = Number(look.hat) > 0 && Number(look.hat) < AVATAR_HAT.names.length; // #1321: under headwear the bun / curls on top are left out
  const cap = (pad, front) => {
    const side = 56, r = ry + pad, t = Math.asin(Math.max(-1, Math.min(1, (side - hy) / r)));
    ctx.beginPath();
    ctx.ellipse(cx, hy, rx + pad, r, 0, Math.PI - t, Math.PI * 2 + t);
    ctx.lineTo(cx + rx - 2, side);
    ctx.quadraticCurveTo(cx + rx - 2, front, cx + 8, front);
    ctx.quadraticCurveTo(cx, front + 1.2, cx - 8, front);
    ctx.quadraticCurveTo(cx - rx + 2, front, cx - rx + 2, side);
    ctx.closePath();
    ctx.fill();
  };
  if (style === 0) { // Short, tousled
    ctx.fillStyle = hair;
    cap(1.8, hairline);
    ctx.beginPath();
    if (!hatOn) ctx.ellipse(cx, crown + 1, 13 * headW, 6, 0, 0, Math.PI * 2);
    ctx.fill();
  } else if (style === 1) { // Long hair (crown and front locks falling over shoulders)
    ctx.fillStyle = hair;
    // Hair on top of the head / forehead (keeping brows, eyes, nose, mouth and chin clear)
    ctx.beginPath();
    const lf = Math.min(48, browTop - 1); // the fringe's ends stay above raised brows
    ctx.arc(cx, lf, 19.5, Math.PI, Math.PI * 2);
    ctx.quadraticCurveTo(cx, lf - 3, cx - 19.5, lf);
    ctx.fill();
    // Locks falling past the ears and outside the jawline down onto the shoulders (#1268: scales with hairLength)
    const lockLen = Math.round(66 * hairLen);
    ctx.beginPath();
    ctx.roundRect(cx - 24, 48, 7.5, lockLen, 3);
    ctx.roundRect(cx + 16.5, 48, 7.5, lockLen, 3);
    ctx.fill();
  } else if (style === 2) { // Bun
    ctx.fillStyle = hair;
    cap(1.2, hairline);
    if (!hatOn) {
      ctx.beginPath();
      ctx.arc(cx, crown - 6, 9, 0, Math.PI * 2);
      ctx.fill();
      ctx.fillStyle = top;
      ctx.beginPath();
      ctx.roundRect(cx - 6, crown - 0.5, 12, 4, 2);
      ctx.fill();
    }
  } else if (style === 4) { // #1377: connected waves, matching the 3D locks instead of little circles
    ctx.fillStyle = hair;
    cap(1.8, hairline);
    ctx.strokeStyle = hair;
    ctx.lineWidth = 5;
    ctx.lineCap = 'round';
    for (const side of [-1, 1]) {
      const bottom = hy + ry - 4 + 34 * hairLen;
      ctx.beginPath();
      ctx.moveTo(cx + side * (rx - 1), hairline);
      for (let y = hairline; y <= bottom; y += 2) {
        ctx.lineTo(cx + side * (rx + 1 + 2 * Math.sin((y - hairline) * 0.35)), y);
      }
      ctx.stroke();
    }
    if (!hatOn) {
      ctx.lineWidth = 3;
      for (let i = -2; i <= 2; i++) {
        ctx.beginPath();
        ctx.moveTo(cx + i * 5, crown + 1);
        ctx.bezierCurveTo(cx + i * 5 - 5, crown - 3, cx + i * 5 + 5, hairline - 6, cx + i * 5, hairline);
        ctx.stroke();
      }
    }
    ctx.lineCap = 'butt';
  } else if (style === 3) { // Beanie: a knitted cap with a folded brim, both ending above the brows
    ctx.fillStyle = top;
    cap(2.5, hairline - 1);
    ctx.beginPath(); // the knitted dome sits higher than the crown
    ctx.ellipse(cx, hairline - 3, rx + 2, hairline - crown + 3, 0, Math.PI, 0);
    ctx.fill();
    const bw = rx + 3;
    ctx.beginPath();
    ctx.roundRect(cx - bw, hairline - 7, bw * 2, 7, 3);
    ctx.fill();
    ctx.lineWidth = 1;
    ctx.strokeStyle = 'rgba(0,0,0,0.2)';
    ctx.stroke();
    ctx.beginPath();
    ctx.arc(cx, crown - 7, 5, 0, Math.PI * 2);
    ctx.fill();
  }

  // #1321: headwear over the hair, in the top's colour (front view): a cap (1 peak forwards, 2 backwards: only its band shows), a knitted hat, a brimmed hat
  const hat = Number(look.hat) || 0;
  if (hat > 0 && hat < AVATAR_HAT.names.length) {
    const edge = hat === 3 ? hairline + 4 : Math.min(hairline + 1, hy - 6), dome = (pad, y) => {
      ctx.beginPath();
      ctx.ellipse(cx, hy, rx + pad, ry + pad, 0, Math.PI, 0);
      ctx.lineTo(cx + rx + pad, y); ctx.lineTo(cx - rx - pad, y);
      ctx.closePath();
      ctx.fill();
    };
    const shade = (a) => { ctx.fillStyle = `rgba(0,0,0,${a})`; };
    ctx.fillStyle = top;
    dome(hat === 4 ? 3.5 : 3, edge);
    if (hat === 1 || hat === 2) {
      shade(0.16);
      ctx.beginPath(); ctx.roundRect(cx - rx - 2.2, edge - 3, 2 * (rx + 2.2), 3, 1.5); ctx.fill(); // the band
      if (hat === 1) { shade(0.28); ctx.beginPath(); ctx.ellipse(cx, edge + 1.5, rx + 5, 3.5, 0, 0, Math.PI); ctx.fill(); } // the peak, seen from the front
      else { shade(0.2); ctx.beginPath(); ctx.roundRect(cx - 4, crown - 1, 8, 3, 1.5); ctx.fill(); } // the strap's buckle at the back
    } else if (hat === 3) {
      shade(0.2);
      ctx.beginPath(); ctx.roundRect(cx - rx - 3, edge - 6, 2 * (rx + 3), 7, 3); ctx.fill(); // the cuff
      ctx.fillStyle = top; ctx.beginPath(); ctx.arc(cx, crown - 4, 4.5, 0, Math.PI * 2); ctx.fill(); // the bobble
    } else {
      shade(0.18);
      ctx.beginPath(); ctx.roundRect(cx - rx - 3, edge - 4, 2 * (rx + 3), 4, 1.5); ctx.fill(); // the hatband
      ctx.fillStyle = top; ctx.beginPath(); ctx.ellipse(cx, edge, rx + 14, 4, 0, 0, Math.PI * 2); ctx.fill(); // the brim
      shade(0.22); ctx.beginPath(); ctx.ellipse(cx, edge + 1, rx + 14, 4, 0, 0, Math.PI); ctx.fill();
    }
  }

  // #1325: earrings (front view) on the lobes: studs, hoops, drops (stud, chain and pearl), pearl studs
  const earr = Number(look.earrings) || 0;
  if (earr > 0 && earr < AVATAR_EARRINGS.names.length) {
    const col = AVATAR_EARRINGS.colours, gold = toHex(col.gold), pearl = toHex(col.pearl);
    for (const sx of [-1, 1]) {
      const ex = cx + sx * 18.5 * headW, ly = 62 + 4.6 * earS;
      ctx.fillStyle = earr === 4 ? pearl : gold; ctx.strokeStyle = gold; ctx.lineWidth = 1;
      if (earr === 2) { ctx.beginPath(); ctx.arc(ex, ly + 3.2, 3.2, 0, Math.PI * 2); ctx.stroke(); }
      else {
        ctx.beginPath(); ctx.arc(ex, ly, 1.6, 0, Math.PI * 2); ctx.fill();
        if (earr === 3) { ctx.beginPath(); ctx.moveTo(ex, ly); ctx.lineTo(ex, ly + 4); ctx.stroke(); ctx.fillStyle = pearl; ctx.beginPath(); ctx.ellipse(ex, ly + 5.8, 1.9, 2.3, 0, 0, Math.PI * 2); ctx.fill(); }
      }
    }
  }

  // #1322: headphones (front view) over the hair and the headwear: on the ears a band over the head with a cup at each ear, round the neck a band with the cups on the chest
  const phones = Number(look.phones) || 0;
  if (phones === 1) {
    const dark = '#26282e', rim = '#3c3f47', bx = rx + 5.5, top0 = crown - 5 - (hatOn ? 3 : 0), ey = hy + 3;
    ctx.strokeStyle = dark; ctx.lineWidth = 2.6; ctx.lineCap = 'round';
    ctx.beginPath(); ctx.moveTo(cx - bx, ey); ctx.bezierCurveTo(cx - bx, top0 - 2, cx + bx, top0 - 2, cx + bx, ey); ctx.stroke();
    for (const sx of [-1, 1]) {
      ctx.fillStyle = dark; ctx.beginPath(); ctx.roundRect(cx + sx * (bx + 0.5) - 4.5, ey - 9, 9, 18, 4); ctx.fill();
      ctx.fillStyle = rim; ctx.beginPath(); ctx.roundRect(cx + sx * (bx - 3) - 1.5, ey - 6.5, 3, 13, 1.5); ctx.fill();
    }
  }
  if (phones === 2) { // (they sit on the chest, so the head's neck translation is undone for them)
    ctx.save(); ctx.translate(0, neckPx);
    const dark = '#26282e', rim = '#3c3f47', ny = 96;
    ctx.strokeStyle = dark; ctx.lineWidth = 2.4; ctx.lineCap = 'round';
    ctx.beginPath(); ctx.moveTo(cx - 12, ny + 8); ctx.bezierCurveTo(cx - 14, ny - 8, cx + 14, ny - 8, cx + 12, ny + 8); ctx.stroke();
    for (const sx of [-1, 1]) {
      ctx.fillStyle = dark; ctx.beginPath(); ctx.ellipse(cx + sx * 11, ny + 14, 7, 8, 0, 0, Math.PI * 2); ctx.fill();
      ctx.fillStyle = rim; ctx.beginPath(); ctx.ellipse(cx + sx * 11, ny + 14, 3.8, 4.6, 0, 0, Math.PI * 2); ctx.fill();
    }
    ctx.restore();
  }

  ctx.restore(); // #1191: restore neck translation
  ctx.restore(); // restore dpr scale
}

let before = {}; // #3489: the last height and fields of each kind (chooseKind), so that Vuxen gives the grown-up back
/** A random look (#1140): colours, hairstyle, sleeves, figure, facial hair, eye colour, the face sliders and a height in cm
 * of the figure's kind, child or grown-up (*guess*). Keeps the rest (the old build field, any extra fields) from `base`. */
export function randomAvatarLook(base, rnd = Math.random) {
  const pick = (n) => Math.min(n - 1, Math.floor(rnd() * n));
  const lk = { ...base };
  lk.skin = SKIN_TONES[pick(SKIN_TONES.length)].c; // #2156: all ten tones
  lk.hair = HAIR[pick(HAIR.length)]; lk.top = TOPS[pick(TOPS.length)];
  lk.pants = PANTS[pick(PANTS.length)]; lk.shoes = SHOES[pick(SHOES.length)]; lk.eyes = EYES[pick(EYES.length)];
  lk.style = pick(5); lk.legs = pick(AVATAR_CLOTHES.legs.names.length); lk.cut = pick(AVATAR_CLOTHES.cut.names.length); lk.sleeves = pick(2); lk.gender = pick(2); lk.facial = pick(4);
  for (const name of Object.keys(AVATAR_SHAPE.fields)) lk[name] = pick(AVATAR_SHAPE.steps);
  lk.bodyBuild = pick(AVATAR_BUILD.steps);
  const child = isChildLook(base), [min, max] = heightRange(child), lo = child ? min + 5 : rnd() < 0.15 ? min : AVATAR_HEIGHT.adult, hi = child ? max - 4 : max - 5;
  setHeight(lk, Math.round(lo + rnd() * (hi - lo)), child); // #3489: a child stays a child, a grown-up a grown-up
  lk.brows = rnd() < 0.25 ? HAIR[pick(HAIR.length)] : null; // #1220: mostly brows like the hair
  lk.face = pick(AVATAR_SHAPE.steps);
  if (!lk.olofPortrait && Number.isInteger(lk.faceChoice)) lk.faceChoice = lk.face;
  lk.noseForm = pick(AVATAR_NOSE_FORMS.names.length); // #2049
  lk.haircut = pick(AVATAR_HAIRCUTS[lk.style].length || 1) || undefined; // #3470
  lk.beardCut = pick(4); lk.beard = rnd() < 0.15 ? HAIR[pick(HAIR.length)] : null; // #3470 (a cut only counts with a beard it fits, beardCutOf)
  if (child) Object.assign(lk, YOUNG);
  randomExtras(lk, rnd); // #3470: a few of the further choices
  return lk;
}

/** Update active button indicators in the panel. */
function updateActiveSwatches() {
  if (!customizerEl || !currentLook) return;
  const groups = [
    { type: 'kind', value: isChildLook(currentLook) ? 0 : 1 }, // #3489
    { type: 'gender', value: Number(currentLook.gender ?? currentLook.figure) || 0 },
    { type: 'facial', value: beardChoiceOf(currentLook) }, // #2166: 4 stubble, 5 short beard, 6 goatee
    { type: 'skin', value: currentLook.skin, list: SKIN_TONES.map((t) => t.c) }, // #2156
    { type: 'top', value: currentLook.top, list: TOPS },
    { type: 'sleeves', value: currentLook.sleeves },
    { type: 'pants', value: currentLook.pants, list: PANTS },
    { type: 'shoes', value: currentLook.shoes, list: SHOES },
    { type: 'shoeModel', value: shoeModelOf(currentLook) }, { type: 'socks', value: socksOf(currentLook) }, // #2169
    { type: 'style', value: currentLook.style }, { type: 'haircut', value: 10 * currentLook.style + haircutOf(currentLook) }, // #3470
    { type: 'legs', value: Number(currentLook.legs) || 0 }, // #1244
    { type: 'cut', value: Number(currentLook.cut) || 0 },
    { type: 'pattern', value: patternOf(currentLook) }, // #2168
    { type: 'outer', value: outerValue(currentLook.outer) }, // #2147
    { type: 'outerMode', value: currentLook.outerMode === 1 ? 1 : 0 },
    { type: 'hair', value: currentLook.hair, list: HAIR },
  ];
  groups.push({ type: 'glasses', value: Number(currentLook.glasses) || 0 }); // #1165
  groups.push({ type: 'earrings', value: Number(currentLook.earrings) || 0 }); // #1325
  groups.push({ type: 'hat', value: Number(currentLook.hat) || 0 }); // #1321
  groups.push({ type: 'phones', value: Number(currentLook.phones) || 0 }); // #1322
  groups.push({ type: 'necklace', value: Number(currentLook.necklace) || 0 }); // #1323
  const mk = makeupOf(currentLook); // #2170
  groups.push({ type: 'lipstick', value: mk.lip }, { type: 'eyeMakeup', value: mk.eye }, { type: 'blush', value: mk.blush });
  groups.push({ type: 'ring', value: Number(currentLook.ring) || 0 }); // #1324
  groups.push({ type: 'metal', value: Number(currentLook.metal) || 0 });
  groups.push({ type: 'bracelet', value: wristValue(currentLook.bracelet) }, { type: 'watch', value: wristValue(currentLook.watch) }); // #1334
  groups.push({ type: 'brows', value: HAIR.includes(currentLook.brows) ? HAIR.indexOf(currentLook.brows) : -1 }); // #1220 (-1: like the hair)
  groups.push({ type: 'beard', value: HAIR.includes(currentLook.beard) ? HAIR.indexOf(currentLook.beard) : -1 }); // #3470
  groups.push({ type: 'noseForm', value: noseFormOf(currentLook) }); // #2049
  const sv = skinVarOf(currentLook); // #2111
  groups.push({ type: 'freckles', value: sv.freckles }, { type: 'marks', value: sv.marks }, { type: 'blotch', value: sv.blotch });
  groups.push({ type: 'eyes', value: EYES.includes(currentLook.eyes) ? currentLook.eyes : EYES[0], list: EYES });
  const selected = currentLook.olofPortrait ? 9 : faceOf(currentLook);
  const radio = customizerEl.querySelector(`#avatar-faces input[value="${selected}"]`);
  if (radio) radio.checked = true;
  for (const name of Object.keys(AVATAR_SHAPE.fields)) { // #1138: the face sliders
    const input = customizerEl.querySelector(`input[data-shape="${name}"]`);
    if (input) input.value = String(Number.isInteger(currentLook[name]) ? currentLook[name] : AVATAR_SHAPE.mid);
  }
  for (const g of groups) {
    for (const select of customizerEl.querySelectorAll(`select[data-type="${g.type}"]`)) select.value = String(g.value);
    const btns = customizerEl.querySelectorAll(`button[data-type="${g.type}"]`);
    const other = replaced(currentLook, g.type); // #3470: a further choice stands over it
    for (const b of btns) {
      const idx = Number(b.dataset.index);
      const isSel = !other && (g.list ? (g.list[idx] === g.value) : (idx === g.value));
      b.classList.toggle('sel', isSel);
      b.setAttribute('aria-pressed', isSel ? 'true' : 'false');
    }
  }
}

/** #3480: every slider of the figure has a number beside it (numberfield.js); what shows their values again. The preview's Vrid turns the
 * picture, not the figure, and has none. */
let numbers = [];
function addNumbers() {
  numbers = [...customizerEl.querySelectorAll('.customizer-controls input[type="range"]')].map((slider) => {
    const cm = slider.id === 'avatar-height', heading = slider.closest('.customizer-slider')?.querySelector('span') ?? slider.parentElement.querySelector('h3');
    if (!slider.closest('.customizer-slider')) { const row = document.createElement('div'); row.className = 'customizer-number-row'; slider.replaceWith(row); row.append(slider); }
    return sliderNumber(slider, { label: heading.firstChild.textContent.trim(), ...(slider.dataset.unit && { unit: slider.dataset.unit, spoken: slider.dataset.unit === 'st' ? 'halvtoner' : 'procent' }), ...(cm && { unit: 'cm', spoken: 'centimeter' }) });
  });
}

/** The height slider (#1136) shows the look's height in cm (the seed's own until one is chosen). */
function updateHeightSlider() {
  const input = customizerEl?.querySelector('#avatar-height');
  if (!input) return;
  [input.min, input.max] = heightRange(isChildLook(currentLook)); input.value = avatarHeightCm(currentLook); // #3489: a child's or a grown-up's
}

/** #3479: the age in years, within the limits of a child or a grown-up. */
let ageField = null;
function updateAgeField() {
  const years = ageYears(currentLook); ageField?.show(years, ...ageRange(isChildLook(currentLook)));
  const note = customizerEl?.querySelector('#avatar-age-note'); if (note) note.hidden = years > AGE_YEARS.young;
}

/** #3469: the grey hair slider, separate from the age. */
const GREY_WORDS = ['Inget', 'Lite', 'Vid tinningarna', 'Gråsprängt', 'Gråsprängt', 'Gråsprängt', 'Ganska grått', 'Ganska grått', 'Mest grått', 'Grått', 'Gråvitt'];
function updateGreySlider() {
  const input = customizerEl?.querySelector('#avatar-grey'), out = customizerEl?.querySelector('#avatar-grey-value');
  if (!input) return;
  const k = greyStepOf(currentLook);
  input.value = String(k);
  if (out) out.textContent = GREY_WORDS[k] ?? '';
}

/** The body-build slider (#1139) shows the look's step (the seed's own until one is chosen) and a word for it. */
const BUILD_WORDS = ['Mycket smal', 'Smal', 'Smal', 'Ganska smal', 'Medel', 'Ganska kraftig', 'Kraftig', 'Kraftig', 'Mycket kraftig'];
function updateBuildSlider() {
  const input = customizerEl?.querySelector('#avatar-build'), out = customizerEl?.querySelector('#avatar-build-value');
  if (!input) return;
  const k = avatarBuildStep(currentLook);
  input.max = String(AVATAR_BUILD.steps - 1); input.value = String(k);
  if (out) out.textContent = BUILD_WORDS[k] ?? '';
}

/** Refresh the preview canvas and apply current look live. */
function applyAndRefresh() {
  if (!currentLook) return;
  currentLook = callbacks.keepLook?.(currentLook) ?? currentLook;
  remember();
  refreshPreview();
  updateActiveSwatches();
  updateHeightSlider();
  updateBuildSlider();
  updateAgeField(); // #3479
  updateGreySlider(); // #3469
  voicePanel?.show(currentLook, callbacks.getName?.());
  for (const show of numbers) show(); // #3480
  showExtras?.(currentLook, !!callbacks.fixedFields?.(currentLook)); // #3470
  customizerEl.classList.toggle('child-look', isChildLook(currentLook)); // #3489: no grey hair or beard for a child
  customizerEl.querySelector('[data-group="sleeves"]').hidden = Number(currentLook.cut) > 0;
  const beardColour = customizerEl.querySelector('[data-beard-colour]'); if (beardColour) beardColour.hidden = !beardChoiceOf(currentLook); // #3470
  const modeGroup = customizerEl.querySelector('[data-group="outerMode"]'); if (modeGroup) modeGroup.hidden = !outerValue(currentLook.outer); // #2147
  callbacks.setLook?.(currentLook);
}

let voicePanel;
let showExtras = null; // #3470

/** #3424: keep the look before this change. A slider pulled once is one step, however many values it passed. */
function remember() {
  const now = JSON.stringify(currentLook);
  if (now !== shownLook) {
    if (shownLook && !(sliding && sliding === lastStep)) { undo.push(shownLook); if (undo.length > AVATAR_EDITOR.undo) undo.shift(); }
    lastStep = sliding;
    shownLook = now;
  }
  const button = customizerEl.querySelector('#avatar-undo-btn');
  if (!undo.length && document.activeElement === button) customizerEl.querySelector('[data-category][aria-selected="true"]').focus(); // a disabled button drops the focus
  button.disabled = !undo.length;
}

function undoLook() {
  if (!undo.length) return;
  shownLook = undo.pop(); lastStep = null;
  currentLook = JSON.parse(shownLook);
  applyAndRefresh();
  showFreeControls();
}

/** #3424: show what a changed field is about, unless the player has chosen a view. */
function focusOn(type) {
  if (chosenView || !type) return;
  const F = AVATAR_EDITOR.focus, tab = customizerEl.querySelector('[data-category][aria-selected="true"]')?.dataset.category;
  let view = F.face.includes(type) ? 'face' : F.bust.includes(type) ? 'bust' : F.feet.includes(type) ? 'feet' : AVATAR_EDITOR.tabs[tab] ?? 'body';
  if (F.hand.includes(type)) { // rings 1–5 and wrist models 1–3 sit on the left, the rest on the right
    const worn = type === 'metal' ? ['ring', 'watch', 'bracelet'].find((k) => Number(currentLook[k]) > 0) : type, v = Number(currentLook[worn]) || 0;
    if (!v) return;
    view = v <= (worn === 'ring' ? 5 : 3) ? 'handL' : 'handR';
  }
  setView(view);
}

/** Load the 3D renderer only for an open editor, coalescing slider input to one frame. */
function refreshPreview() {
  if (!isOpen) return;
  if (!preview) {
    if (previewLoading) return;
    const status = customizerEl.querySelector('#avatar-preview-status');
    status.textContent = 'Laddar förhandsvisning…';
    previewLoading = import(BUILD === 'dev' ? './avatarpreview.js' : `./avatarpreview.js?v=${encodeURIComponent(BUILD)}`).then(({ AvatarPreview }) => {
      if (!isOpen) return;
      preview = new AvatarPreview(previewCanvas);
      sizePreview();
      status.textContent = '';
      refreshPreview();
    }).catch(() => { status.textContent = 'Förhandsvisningen kunde inte visas. Stäng och försök igen.'; })
      .finally(() => { previewLoading = null; });
    return;
  }
  cancelAnimationFrame(previewFrame);
  previewFrame = requestAnimationFrame(() => {
    if (!isOpen || !preview) return;
    preview.show(currentLook, { view: previewView, yaw: yaw * Math.PI / 180, glide: !globalThis.matchMedia?.('(prefers-reduced-motion: reduce)').matches });
  });
}

/** The picture is as large as its place on the screen. */
function sizePreview() {
  const box = previewCanvas.parentElement.getBoundingClientRect();
  if (preview && box.width > 0 && box.height > 0) preview.resize(box.width, box.height);
}

function turnTo(degrees) {
  yaw = ((degrees + 180) % 360 + 360) % 360 - 180;
  customizerEl.querySelector('#avatar-turn').value = String(Math.round(yaw));
  refreshPreview();
}

/** #3424: drag across the figure to turn it. */
function dragToTurn() {
  let at = null;
  previewCanvas.addEventListener('pointerdown', (e) => {
    if (at || (e.pointerType === 'mouse' && e.button !== 0)) return;
    at = { id: e.pointerId, x: e.clientX, yaw };
    try { previewCanvas.setPointerCapture(e.pointerId); } catch { /* the pointer is already gone */ }
    previewCanvas.classList.add('turning');
  });
  previewCanvas.addEventListener('pointermove', (e) => {
    if (at?.id === e.pointerId) turnTo(at.yaw + (e.clientX - at.x) / previewCanvas.clientWidth * 360 * AVATAR_EDITOR.turn);
  });
  const end = (e) => { if (at?.id === e.pointerId) { at = null; previewCanvas.classList.remove('turning'); } };
  for (const name of ['pointerup', 'pointercancel', 'lostpointercapture']) previewCanvas.addEventListener(name, end);
}

/** Keep every existing control, but expose one task at a time. */
function organizeControls() {
  const controls = customizerEl.querySelector('.customizer-controls');
  if (controls.querySelector('[data-panel]')) return;
  const sections = [...controls.children];
  const categories = [['body', 'Kropp'], ['hair', 'Hår'], ['face', 'Ansikte'], ['clothes', 'Kläder'], ['accessories', 'Tillbehör']];
  const tabs = document.createElement('div');
  tabs.className = 'customizer-tabs';
  tabs.setAttribute('role', 'tablist');
  tabs.setAttribute('aria-label', 'Utseende');
  customizerEl.querySelector('.customizer-body').before(tabs);
  const panels = new Map();
  const selectCategory = (key) => {
    if (key !== 'voice') voicePanel?.stop();
    for (const tab of tabs.children) {
      const active = tab.dataset.category === key;
      tab.setAttribute('aria-selected', String(active));
      tab.tabIndex = active ? 0 : -1;
    }
    for (const [id, panel] of panels) panel.hidden = id !== key;
    controls.scrollTop = 0;
    chosenView = false;
    setView(key === 'voice' ? 'face' : AVATAR_EDITOR.tabs[key]);
  };
  // The appearance categories above are also exported to the Windows mirror. Voice is a separate audio panel (#3588).
  for (const [key, title] of [...categories, ['voice', 'Röst']]) {
    const tab = document.createElement('button');
    tab.textContent = title; tab.dataset.category = key; tab.id = `avatar-tab-${key}`;
    tab.setAttribute('role', 'tab'); tab.setAttribute('aria-controls', `avatar-panel-${key}`);
    tab.addEventListener('click', () => selectCategory(key));
    tabs.append(tab);
    const panel = document.createElement('div');
    panel.dataset.panel = key; panel.id = `avatar-panel-${key}`;
    panel.setAttribute('role', 'tabpanel'); panel.setAttribute('aria-labelledby', tab.id);
    controls.append(panel); panels.set(key, panel);
  }
  tabs.addEventListener('keydown', (e) => {
    if (!['ArrowLeft', 'ArrowRight', 'Home', 'End'].includes(e.key)) return;
    e.preventDefault();
    const all = [...tabs.children].filter(tab => !tab.hidden), at = all.indexOf(document.activeElement);
    const next = e.key === 'Home' ? 0 : e.key === 'End' ? all.length - 1 : (at + (e.key === 'ArrowRight' ? 1 : -1) + all.length) % all.length;
    selectCategory(all[next].dataset.category); all[next].focus();
  });
  for (const section of sections) {
    const type = section.querySelector('[data-type]')?.dataset.type;
    const shape = section.querySelector('[data-shape]')?.dataset.shape;
    const key = section.querySelector('#avatar-height, #avatar-build') || ['kind', 'gender', 'skin'].includes(type) ? 'body'
      : ['style', 'facial'].includes(type) || shape === 'hairLength' ? 'hair'
      : ['top', 'pants', 'shoes', 'shoeModel', 'socks', 'legs'].includes(type) ? 'clothes'
      : section.hasAttribute('data-face-section') ? 'face' : 'accessories';
    panels.get(key).append(section);
  }
  { // #3479: the age in years, right below Barn or Vuxen, which sets its limits
    const section = document.createElement('section'); section.className = 'customizer-section customizer-age';
    const h = document.createElement('h3'); h.textContent = 'Ålder';
    ageField = numberField({ id: 'avatar-age', label: 'Ålder', unit: 'år', less: 'Ett år yngre', more: 'Ett år äldre',
      set: (years) => { if (currentLook) { setYears(currentLook, years); applyAndRefresh(); } } });
    const note = document.createElement('p'); note.id = 'avatar-age-note'; note.textContent = `Ansiktet ser likadant ut till och med ${AGE_YEARS.young} år.`;
    ageField.input.setAttribute('aria-describedby', note.id);
    section.append(h, ageField.root, note); panels.get('body').querySelector('[data-kind-section]').after(section);
  }
  // Hårlängd belongs beside the hairstyle; glasses belong with the other accessories.
  const hairSection = panels.get('hair').querySelector('[data-face-section]');
  hairSection.querySelector('h3').remove(); // the slider carries its own name
  const glasses = document.createElement('section'); glasses.className = 'customizer-section';
  const h = document.createElement('h3'); h.textContent = 'Glasögon'; glasses.append(h, hairSection.querySelector('.btn-group'));
  panels.get('accessories').prepend(glasses);
  panels.get('hair').querySelector('h3').textContent = 'Frisyr och färg';
  { // #3470: the hairstyles grown on the figure's own head, by length
    const last = panels.get('hair').querySelector('[data-group="style"]');
    AVATAR_HAIRCUTS.forEach((cuts, style) => {
      if (!cuts.length) return;
      const group = document.createElement('div'); group.className = 'btn-group'; group.dataset.group = 'haircut'; group.setAttribute('role', 'group');
      group.setAttribute('aria-label', ['Kort hår', 'Långt hår', 'Uppsatt hår', '', 'Lockigt hår'][style]);
      cuts.forEach(([, label], i) => { const b = document.createElement('button'); b.dataset.type = 'haircut'; b.dataset.index = String(10 * style + i); b.textContent = label; group.append(b); });
      last.before(group);
    });
    const beard = document.createElement('div'); beard.dataset.beardColour = ''; beard.append(...hairColours('beard', BEARD_NAMES, 'skägg')); // only with a beard to colour
    panels.get('hair').querySelector('[data-group="facial"]').after(beard);
    last.setAttribute('aria-label', 'Huvudbonad med hår'); // the knitted cap, the one choice left in the page's own group
  }
  const hint = document.createElement('p'); hint.className = 'customizer-hint';
  hint.textContent = 'Dra på figuren för att se håret från sidan och bakifrån.';
  { // #3469: how much of the hair, beard and brows is grey, whatever the age and the hair colour
    const label = document.createElement('label'); label.className = 'customizer-slider'; label.dataset.adultOnly = '';
    const span = document.createElement('span'); span.textContent = 'Grått hår';
    const out = document.createElement('output'); out.id = 'avatar-grey-value'; out.htmlFor = 'avatar-grey';
    out.style.cssText = 'display:block;font-size:12px;color:#9ecfff';
    const input = document.createElement('input'); input.type = 'range'; input.id = 'avatar-grey'; input.min = '0'; input.max = String(AVATAR_AGE.steps - 1); input.step = '1'; input.value = '0';
    input.setAttribute('aria-label', 'Grått hår, inget till gråvitt');
    input.addEventListener('input', () => {
      const v = Number(input.value);
      if (!currentLook || !Number.isInteger(v) || v < 0 || v >= AVATAR_AGE.steps) return;
      currentLook.grey = v;
      applyAndRefresh(); focusOn('hair');
    });
    span.append(out); label.append(span, input); hairSection.append(label);
  }
  hairSection.append(hint);
  // Compact, labelled native selects replace long accessory button lists, retaining every value.
  for (const section of panels.get('accessories').children) {
    const types = new Set([...section.querySelectorAll('button[data-type]')].map(b => b.dataset.type));
    for (const type of types) {
      const buttons = [...section.querySelectorAll(`button[data-type="${type}"]`)];
      const label = document.createElement('label'); label.className = 'customizer-select';
      const name = { metal: 'Metall', ring: 'Finger', bracelet: 'Armband', watch: 'Klocka' }[type] || section.querySelector('h3').textContent;
      const span = document.createElement('span'); span.textContent = name;
      const select = document.createElement('select'); select.dataset.type = type;
      for (const b of buttons) {
        const option = document.createElement('option'); option.value = b.dataset.index;
        option.textContent = b.title || b.textContent; select.append(option);
      }
      select.addEventListener('change', () => { currentLook[type] = Number(select.value); takeBack(currentLook, type); applyAndRefresh(); focusOn(type); });
      label.append(span, select); section.append(label);
    }
    for (const child of [...section.children]) if (!child.matches(types.size > 1 ? 'h3, .customizer-select' : '.customizer-select')) child.remove(); // a lone list carries its own name
  }
  voicePanel = addVoiceControls(panels.get('voice'), {
    preview: () => preview,
    change(code) {
      if (code) currentLook.voice = code; else delete currentLook.voice;
      remember();
      voicePanel.show(currentLook, callbacks.getName?.());
      for (const show of numbers) show();
      // The mesh does not change. Send the new look on close, without rebuilding it for each slider tick.
    },
  });
  showExtras = addExtras(panels, (key, index, view) => { // #3470
    if (!currentLook) return;
    chooseExtra(currentLook, key, index); applyAndRefresh(); if (view && !chosenView) setView(view);
  });
  customizerEl.querySelectorAll('[data-preview-view]').forEach(b => b.addEventListener('click', () => { chosenView = true; setView(b.dataset.previewView); }));
  customizerEl.querySelector('#avatar-turn').addEventListener('input', (e) => turnTo(Number(e.target.value)));
  dragToTurn();
  if (globalThis.ResizeObserver) new ResizeObserver(sizePreview).observe(previewCanvas.parentElement);
  selectCategory('body');
}

// #3421: a name can change between visits. Rebuild only on opening so arrow keys keep focus.
function populateFaces() {
  const group = customizerEl.querySelector('#avatar-faces');
  group.replaceChildren();
  faceChoices(callbacks.getName?.()).forEach((face, index) => {
    const label = document.createElement('label');
    const radio = document.createElement('input');
    radio.type = 'radio';
    radio.name = 'avatar-face';
    radio.value = String(index);
    radio.addEventListener('change', () => {
      currentLook = chooseFace(callbacks.getName?.(), currentLook, index);
      applyAndRefresh();
      showFreeControls();
    });
    label.append(radio, face);
    group.append(label);
  });
}

/** #3401: hide only the fields fixed by an active portrait, keeping the face picker available. */
function showFreeControls() {
  const fixed = callbacks.fixedFields?.(currentLook) ?? null;
  const fieldOf = (el) => el.id === 'avatar-age' ? 'age' : el.id === 'avatar-grey' ? 'grey' : el.id === 'avatar-skin-seed' ? 'skinSeed' : el.dataset.shape ?? el.dataset.type;
  for (const panel of customizerEl.querySelectorAll('[data-panel]')) {
    let any = false;
    for (const section of panel.children) {
      if (section.dataset.extras) continue; // #3470: showExtras has them
      const inputs = [...section.querySelectorAll('[data-type], [data-shape], #avatar-age, #avatar-grey, #avatar-skin-seed')];
      for (const input of inputs) if (input.dataset.shape) input.closest('label').hidden = !!fixed?.has(input.dataset.shape);
      section.hidden = !!fixed && inputs.length > 0 && inputs.every(el => fixed.has(fieldOf(el)));
      any ||= !section.hidden;
    }
    const tab = customizerEl.querySelector(`[data-category="${panel.dataset.panel}"]`);
    tab.hidden = !any;
    if (!any && !panel.hidden) customizerEl.querySelector('[data-category="body"]').click();
  }
  customizerEl.querySelector('.customizer-sub').textContent = fixed ? 'Byt ansiktsform för att ändra hår och hud' : 'Välj en del och se ändringen direkt';
  customizerEl.querySelector('#avatar-reset-btn').textContent = nameGetsOlofLook(callbacks.getName?.()) ? 'Återställ till Olof' : 'Återställ';
}

function setView(view) {
  const side = AVATAR_EDITOR.views[view].yaw, was = AVATAR_EDITOR.views[previewView].yaw;
  if (view !== previewView && (side !== undefined || was !== undefined)) { // a hand is only seen from its own side; turn back afterwards
    if (was === undefined) turned = yaw;
    yaw = side ?? (yaw === was ? turned : yaw);
    customizerEl.querySelector('#avatar-turn').value = String(Math.round(yaw));
  }
  previewView = view;
  customizerEl.querySelectorAll('[data-preview-view]').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.previewView === view)));
  refreshPreview();
}

/** Open the customizer dialog. */
export function openAvatarCustomizer() {
  if (isOpen) return;
  isOpen = true;
  if (!customizerEl) initCustomizerDOM();

  const look = callbacks.getLook?.() ?? avatarLook('anon');
  currentLook = { ...look };
  before = {}; // #3489
  undo = []; shownLook = ''; lastStep = null; sliding = null;

  populateFaces();
  customizerEl.hidden = false;
  document.body?.classList?.add('avatar-customizer-open');
  applyAndRefresh();
  showFreeControls();
  callbacks.onOpen?.();

  const firstBtn = customizerEl.querySelector('[data-category][aria-selected="true"]');
  firstBtn?.focus();
}

/** Close the customizer dialog and save look. */
export function closeAvatarCustomizer(byKey = 'close') {
  if (!isOpen) return;
  isOpen = false;
  if (customizerEl) customizerEl.hidden = true;
  cancelAnimationFrame(previewFrame);
  voicePanel?.stop();
  preview?.dispose();
  preview = null;
  document.body?.classList?.remove('avatar-customizer-open');

  if (currentLook) {
    try {
      saveMirrorLook(callbacks.getName?.(), currentLook);
    } catch {}
    callbacks.setLook?.(currentLook);
  }
  callbacks.onClose?.(byKey);
}

/** Is the customizer currently open? */
export function isAvatarCustomizerOpen() {
  return isOpen;
}

/** Build the DOM for the customizer dialog. */
function initCustomizerDOM() {
  customizerEl = document.getElementById('avatar-customizer');
  if (!customizerEl) return;

  previewCanvas = customizerEl.querySelector('#avatar-preview-canvas');
  addFaceSections(customizerEl.querySelector('.customizer-controls'));
  addAccessorySection(customizerEl.querySelector('.customizer-controls')); // #1321
  addNecklaceSection(customizerEl.querySelector('.customizer-controls')); // #1323
  addMakeupSection(customizerEl.querySelector('.customizer-controls')); // #2170
  addRingSection(customizerEl.querySelector('.customizer-controls')); // #1324
  addWristSection(customizerEl.querySelector('.customizer-controls')); // #1334
  addSkinVarSection(customizerEl.querySelector('.customizer-controls')); // #2111
  organizeControls();
  addNumbers(); // #3480

  // #3424: before the fields' own handlers: which slider is being pulled (one undo step), until it is let go
  customizerEl.addEventListener('input', (e) => { sliding = e.target.type === 'range' ? e.target : null; }, true);
  customizerEl.addEventListener('change', () => { sliding = lastStep = null; });
  customizerEl.addEventListener('input', (e) => { if (e.target.dataset.shape) focusOn(e.target.dataset.shape); });

  // Handle swatches and style clicks
  customizerEl.addEventListener('click', (e) => {
    const btn = e.target.closest('button');
    if (!btn) return;
    const type = btn.dataset.type;
    const idx = Number(btn.dataset.index);
    takeBack(currentLook, type); // #3470

    if (type === 'gender') {
      currentLook.gender = idx;
      applyAndRefresh();
    } else if (type === 'kind') { // #3489
      chooseKind(currentLook, idx === 0, before);
      applyAndRefresh();
    } else if (type === 'facial') {
      setBeardChoice(currentLook, idx); // #2166
      applyAndRefresh();
    } else if (type === 'skin' && SKIN_TONES[idx] !== undefined) {
      currentLook.skin = SKIN_TONES[idx].c; // #2156
      applyAndRefresh();
    } else if (type === 'top' && TOPS[idx] !== undefined) {
      currentLook.top = TOPS[idx];
      applyAndRefresh();
    } else if (type === 'sleeves') {
      currentLook.sleeves = idx;
      applyAndRefresh();
    } else if (type === 'pants' && PANTS[idx] !== undefined) {
      currentLook.pants = PANTS[idx];
      applyAndRefresh();
    } else if (type === 'shoes' && SHOES[idx] !== undefined) {
      currentLook.shoes = SHOES[idx];
      applyAndRefresh();
    } else if (type === 'shoeModel' && AVATAR_SHOES.models[idx] !== undefined) { // #2169
      currentLook.shoeModel = idx;
      applyAndRefresh();
    } else if (type === 'socks' && AVATAR_SHOES.socks[idx] !== undefined) {
      currentLook.socks = idx;
      applyAndRefresh();
    } else if (type === 'legs' && AVATAR_CLOTHES.legs.names[idx] !== undefined) { // #1244
      currentLook.legs = idx;
      applyAndRefresh();
    } else if (type === 'cut' && AVATAR_CLOTHES.cut.names[idx] !== undefined) {
      currentLook.cut = idx;
      applyAndRefresh();
    } else if (type === 'pattern' && AVATAR_PATTERN.names[idx] !== undefined) { // #2168
      currentLook.pattern = idx;
      applyAndRefresh();
    } else if (type === 'outer' && AVATAR_OUTERWEAR.names[idx] !== undefined) { // #2147
      currentLook.outer = idx;
      applyAndRefresh();
    } else if (type === 'outerMode' && AVATAR_OUTERWEAR.modes[idx] !== undefined) {
      currentLook.outerMode = idx;
      applyAndRefresh();
    } else if (type === 'style') {
      currentLook.style = idx; delete currentLook.haircut;
      applyAndRefresh();
    } else if (type === 'haircut' && AVATAR_HAIRCUTS[Math.floor(idx / 10)]?.[idx % 10]) { // #3470
      currentLook.style = Math.floor(idx / 10); currentLook.haircut = idx % 10 || undefined;
      applyAndRefresh();
    } else if (type === 'glasses' && AVATAR_GLASSES.names[idx] !== undefined) { // #1165
      currentLook.glasses = idx;
      applyAndRefresh();
    } else if (type === 'hat' && AVATAR_HAT.names[idx] !== undefined) { // #1321
      currentLook.hat = idx;
      applyAndRefresh();
    } else if (type === 'phones' && AVATAR_PHONES.names[idx] !== undefined) { // #1322
      currentLook.phones = idx;
      applyAndRefresh();
    } else if (type === 'earrings' && AVATAR_EARRINGS.names[idx] !== undefined) { // #1325
      currentLook.earrings = idx;
      applyAndRefresh();
    } else if (type === 'lipstick' && AVATAR_MAKEUP.lips.names[idx] !== undefined) { // #2170
      currentLook.lipstick = idx;
      applyAndRefresh();
    } else if (type === 'eyeMakeup' && AVATAR_MAKEUP.eyes.names[idx] !== undefined) {
      currentLook.eyeMakeup = idx;
      applyAndRefresh();
    } else if (type === 'blush' && AVATAR_MAKEUP.blush.names[idx] !== undefined) {
      currentLook.blush = idx;
      applyAndRefresh();
    } else if (type === 'necklace' && AVATAR_NECKLACE.names[idx] !== undefined) { // #1323
      currentLook.necklace = idx;
      applyAndRefresh();
    } else if (type === 'ring' && idx >= 0 && idx <= 10) { // #1324
      currentLook.ring = idx;
      applyAndRefresh();
    } else if ((type === 'bracelet' || type === 'watch') && idx >= 0 && idx <= 6) { // #1334
      currentLook[type] = idx;
      applyAndRefresh();
    } else if (type === 'metal' && AVATAR_RING.metals[idx] !== undefined) {
      currentLook.metal = idx;
      applyAndRefresh();
    } else if (type === 'noseForm' && AVATAR_NOSE_FORMS.names[idx] !== undefined) { // #2049
      currentLook.noseForm = idx;
      applyAndRefresh();
    } else if (type === 'eyes' && EYES[idx] !== undefined) {
      currentLook.eyes = EYES[idx];
      applyAndRefresh();
    } else if ((type === 'brows' || type === 'beard') && (idx === -1 || HAIR[idx] !== undefined)) { // #1220, #3470: -1 = like the hair
      currentLook[type] = idx === -1 ? null : HAIR[idx];
      applyAndRefresh();
    } else if (type === 'hair' && HAIR[idx] !== undefined) {
      currentLook.hair = HAIR[idx];
      applyAndRefresh();
    } else if (btn.id === 'avatar-undo-btn') {
      undoLook();
    } else if (btn.id === 'avatar-reset-btn') {
      const def = callbacks.getDefaultLook?.() ?? avatarLook('anon');
      currentLook = { ...def };
      applyAndRefresh();
      showFreeControls();
    } else if (btn.id === 'avatar-face-random') {
      currentLook = randomFace(callbacks.getName?.(), currentLook);
      applyAndRefresh();
      showFreeControls();
    } else if (btn.id === 'avatar-random-btn') {
      currentLook = randomAvatarLook(currentLook);
      applyAndRefresh();
    } else if (btn.id === 'avatar-save-btn' || btn.id === 'avatar-close-btn') {
      closeAvatarCustomizer('button');
    }
    if (isOpen) focusOn(type);
  });

  // The height slider (#1136): a chosen height in whole cm; the live avatar and eye height follow while dragging
  customizerEl.querySelector('#avatar-height')?.addEventListener('input', (e) => {
    const cm = Math.round(Number(e.target.value));
    if (!currentLook) return;
    const child = isChildLook(currentLook), [lo, hi] = heightRange(child);
    if (!(cm >= lo && cm <= hi)) return;
    setHeight(currentLook, cm, child);
    applyAndRefresh();
  });

  // #1139: the body-build slider, slim … heavy
  customizerEl.querySelector('#avatar-build')?.addEventListener('input', (e) => {
    const v = Number(e.target.value);
    if (!currentLook || !Number.isInteger(v) || v < 0 || v >= AVATAR_BUILD.steps) return;
    currentLook.bodyBuild = v;
    applyAndRefresh();
  });

  // #1138: the face sliders change the look as they move
  customizerEl.addEventListener('input', (e) => {
    const name = e.target?.dataset?.shape;
    if (!name || !AVATAR_SHAPE.fields[name] || !currentLook) return;
    const v = Number(e.target.value);
    if (!Number.isInteger(v) || v < 0 || v >= AVATAR_SHAPE.steps) return;
    currentLook[name] = v;
    applyAndRefresh();
  });

  // Keyboard navigation inside customizer
  window.addEventListener('keydown', (e) => {
    if (!isOpen) return;
    if (e.code === 'KeyE' || e.code === 'Escape') {
      e.preventDefault();
      e.stopImmediatePropagation();
      closeAvatarCustomizer(e.code);
    } else if (e.code === 'KeyZ' && (e.ctrlKey || e.metaKey) && !e.shiftKey) {
      e.preventDefault();
      e.stopImmediatePropagation();
      undoLook();
    }
  }, true);
}

/** #1220, #3470: a colour like the hair, or one of the hair colours. */
function hairColours(type, names, noun) {
  const row = document.createElement('div'), same = document.createElement('button'), sw = document.createElement('div');
  row.className = 'btn-group';
  Object.assign(same.dataset, { type, index: '-1' });
  same.textContent = 'Som håret'; if (type === 'beard') same.setAttribute('aria-label', 'Skägg som håret');
  row.append(same);
  sw.className = 'swatches';
  sw.dataset.group = type;
  HAIR.forEach((c, i) => {
    const b = document.createElement('button');
    Object.assign(b.dataset, { type, index: String(i) });
    b.style.background = toHex(c);
    b.setAttribute('aria-label', `${names[i] ?? 'Färg ' + (i + 1)} ${noun}`);
    sw.append(b);
  });
  return [row, sw];
}

/** #1138: the face sections (eye colour, eyes, head, nose and ears, brows), built from config.js EYES / AVATAR_SHAPE after the
 * figure's sections: swatches for the eye colour, a 0 … steps − 1 slider per field (the middle is the plain face). */
const FACE_SECTIONS = [
  ['Ögon', ['eyeSize', 'eyeShape'], true],
  ['Huvudform', ['headWidth', 'headLength', 'jaw', 'neck']],
  ['Näsa & öron', ['noseSize', 'noseWidth', 'ears'], false, false, false, true], // #2049: the nose's shape variant
  ['Ögonbryn', ['browThick', 'browY'], false, false, true], // #1220: their colour
  ['Hår och glasögon', ['hairLength'], false, true], // #1165
];
const EYE_NAMES = ['Bruna', 'Mörkbruna', 'Hasselbruna', 'Gröna', 'Gröngrå', 'Blå', 'Ljusblå', 'Grå'];
function addFaceSections(controls) {
  if (!controls || controls.querySelector?.('[data-shape="eyeSize"]')) return;
  for (const [title, fields, eyes, glasses, brows, noseForm] of FACE_SECTIONS) {
    const sec = document.createElement('section');
    sec.className = 'customizer-section';
    sec.dataset.faceSection = '';
    const h = document.createElement('h3');
    h.textContent = title;
    sec.append(h);
    if (eyes) {
      const sw = document.createElement('div');
      sw.className = 'swatches';
      sw.dataset.group = 'eyes';
      EYES.forEach((c, i) => {
        const b = document.createElement('button');
        Object.assign(b.dataset, { type: 'eyes', index: String(i) });
        b.style.background = toHex(c);
        b.setAttribute('aria-label', `${EYE_NAMES[i] ?? 'Färg ' + (i + 1)} ögon`);
        sw.append(b);
      });
      sec.append(sw);
    }
    if (brows) sec.append(...hairColours('brows', BROW_NAMES, 'ögonbryn')); // #1220
    if (glasses) { // #1165: none / round / square frames
      const row = document.createElement('div');
      row.className = 'btn-group';
      AVATAR_GLASSES.names.forEach((n, i) => {
        const b = document.createElement('button');
        Object.assign(b.dataset, { type: 'glasses', index: String(i) });
        b.textContent = i < 3 ? `${n} glasögon` : n;
        row.append(b);
      });
      sec.append(row);
    }
    if (noseForm) { // #2049: straight / convex / upturned / broad
      const row = document.createElement('div');
      row.className = 'btn-group';
      row.setAttribute('aria-label', AVATAR_NOSE_FORMS.label);
      AVATAR_NOSE_FORMS.names.forEach((n, i) => {
        const b = document.createElement('button');
        Object.assign(b.dataset, { type: 'noseForm', index: String(i) });
        b.textContent = `${n}${i === 2 ? '' : ' näsa'}`;
        row.append(b);
      });
      sec.append(row);
    }
    for (const name of fields) {
      const label = document.createElement('label');
      label.className = 'customizer-slider';
      const span = document.createElement('span');
      span.textContent = AVATAR_SHAPE.fields[name].label;
      const input = document.createElement('input');
      Object.assign(input, { type: 'range', min: '0', max: String(AVATAR_SHAPE.steps - 1), step: '1', value: String(AVATAR_SHAPE.mid) });
      input.dataset.shape = name; input.id = `avatar-shape-${name}`; input.setAttribute('aria-label', span.textContent);
      label.append(span, input);
      sec.append(label);
    }
    controls.append(sec);
  }
}

/** #2111: optional skin variation in the face panel: freckles (an amount), a few birthmarks, a slightly uneven tone, and a new placement.
 * The placement's seed is drawn once when a first feature is chosen and kept with the look, so other players see the same spots. */
const SKIN_VAR_CHOICES = [['freckles', 'Fräknar', ['Inga', 'Lite', 'Måttligt', 'Mycket']], ['marks', 'Födelsemärken', ['Inga', 'Några']], ['blotch', 'Hudton', ['Jämn', 'Lätt ojämn']]];
function addSkinVarSection(controls) {
  if (!controls || controls.querySelector?.('[data-skin-var-section]')) return;
  const sec = document.createElement('section');
  sec.className = 'customizer-section';
  sec.dataset.faceSection = ''; sec.dataset.skinVarSection = '';
  const h = document.createElement('h3'); h.textContent = 'Hud'; sec.append(h);
  for (const [type, title, names] of SKIN_VAR_CHOICES) {
    const label = document.createElement('label'); label.className = 'customizer-select';
    const span = document.createElement('span'); span.textContent = title;
    const select = document.createElement('select'); select.dataset.type = type;
    names.forEach((n, i) => { const o = document.createElement('option'); o.value = String(i); o.textContent = n; select.append(o); });
    select.addEventListener('change', () => {
      if (!currentLook) return;
      currentLook[type] = Number(select.value); takeBack(currentLook, type);
      if (!Number.isInteger(currentLook.skinSeed)) currentLook.skinSeed = Math.floor(Math.random() * AVATAR_SKIN_VARIATION.seeds);
      applyAndRefresh();
    });
    label.append(span, select); sec.append(label);
  }
  const again = document.createElement('button');
  again.type = 'button'; again.id = 'avatar-skin-seed'; again.textContent = 'Ny placering';
  again.addEventListener('click', () => {
    if (!currentLook) return;
    currentLook.skinSeed = (skinVarOf(currentLook).skinSeed + 1) % AVATAR_SKIN_VARIATION.seeds;
    applyAndRefresh();
  });
  const row = document.createElement('div'); row.className = 'btn-group'; row.append(again); sec.append(row);
  controls.append(sec);
}

/** #1321 (#1318): an accessory section per kind (headwear, #1322 headphones; necklaces and rings follow in #1323, #1324, each its own section). */
function addAccessorySection(controls) {
  if (!controls || controls.querySelector?.('[data-accessory-section]')) return;
  const kinds = [['hat', 'Huvudbonad', AVATAR_HAT, 'Ingen huvudbonad'], ['phones', 'Hörlurar', AVATAR_PHONES, 'Inga hörlurar'], ['earrings', 'Örhängen', AVATAR_EARRINGS, 'Inga örhängen']];
  for (const [type, title, cfg, none] of kinds) {
    const sec = document.createElement('section');
    sec.className = 'customizer-section';
    sec.dataset.accessorySection = type;
    const h = document.createElement('h3');
    h.textContent = title;
    sec.append(h);
    const row = document.createElement('div');
    row.className = 'btn-group';
    cfg.names.forEach((n, i) => {
      const b = document.createElement('button');
      Object.assign(b.dataset, { type, index: String(i) });
      b.textContent = i ? n : none;
      row.append(b);
    });
    sec.append(row);
    controls.append(sec);
  }
}

/** #2170: the makeup sections (lip colour, eye makeup, blush), each with its own "none" first. */
function addMakeupSection(controls) {
  if (!controls || controls.querySelector?.('[data-makeup-section]')) return;
  const kinds = [['lipstick', 'Läppfärg', AVATAR_MAKEUP.lips.names, 'Ingen läppfärg'], ['eyeMakeup', 'Ögonsmink', AVATAR_MAKEUP.eyes.names, 'Inget ögonsmink'], ['blush', 'Rouge', AVATAR_MAKEUP.blush.names, 'Inget rouge']];
  for (const [type, title, names, none] of kinds) {
    const sec = document.createElement('section');
    sec.className = 'customizer-section';
    sec.dataset.makeupSection = type; sec.dataset.adultOnly = '';
    const h = document.createElement('h3');
    h.textContent = title;
    sec.append(h);
    const row = document.createElement('div');
    row.className = 'btn-group';
    names.forEach((n, i) => {
      const b = document.createElement('button');
      Object.assign(b.dataset, { type, index: String(i) });
      b.textContent = i ? n : none;
      row.append(b);
    });
    sec.append(row);
    controls.append(sec);
  }
}

/** #1323 (#1318): the necklace section (none, thin chain, pearls, pendant, thick gold chain). */
function addNecklaceSection(controls) {
  if (!controls || controls.querySelector?.('[data-necklace-section]')) return;
  const sec = document.createElement('section');
  sec.className = 'customizer-section';
  sec.dataset.necklaceSection = '';
  const h = document.createElement('h3');
  h.textContent = 'Halsband';
  sec.append(h);
  const row = document.createElement('div');
  row.className = 'btn-group';
  AVATAR_NECKLACE.names.forEach((n, i) => {
    const b = document.createElement('button');
    Object.assign(b.dataset, { type: 'necklace', index: String(i) });
    b.textContent = i ? n : 'Inget halsband';
    row.append(b);
  });
  sec.append(row);
  controls.append(sec);
}

/** #1324 (#1318): the ring section: no ring or one of ten fingers (left / right hand, thumb … little finger), and its metal. */
function addRingSection(controls) {
  if (!controls || controls.querySelector?.('[data-ring-section]')) return;
  const sec = document.createElement('section');
  sec.className = 'customizer-section';
  sec.dataset.ringSection = '';
  const h = document.createElement('h3');
  h.textContent = 'Ring';
  sec.append(h);
  const mk = (type, i, text, title) => {
    const b = document.createElement('button');
    Object.assign(b.dataset, { type, index: String(i) });
    b.textContent = text;
    if (title) b.title = title;
    return b;
  };
  const none = document.createElement('div');
  none.className = 'btn-group';
  none.append(mk('ring', 0, 'Ingen ring'));
  sec.append(none);
  AVATAR_RING.sides.forEach((side, si) => {
    const row = document.createElement('div');
    row.className = 'btn-group';
    const lab = document.createElement('div');
    lab.textContent = side;
    lab.style.cssText = 'font-size:0.8em;opacity:0.75;margin:6px 0 2px';
    sec.append(lab);
    AVATAR_RING.fingers.forEach((f, k) => row.append(mk('ring', 1 + si * 5 + k, f, `${side}: ${f.toLowerCase()}`)));
    sec.append(row);
  });
  const metals = document.createElement('div');
  metals.className = 'btn-group';
  AVATAR_RING.metals.forEach((m, i) => metals.append(mk('metal', i, m)));
  sec.append(metals);
  controls.append(sec);
}

/** #1334 (#1318, #1325): the bracelet and watch section: none or one of three models on the left / right wrist each, and the metal (shared with the ring). */
function addWristSection(controls) {
  if (!controls || controls.querySelector?.('[data-wrist-section]')) return;
  const sec = document.createElement('section');
  sec.className = 'customizer-section';
  sec.dataset.wristSection = '';
  const h = document.createElement('h3');
  h.textContent = 'Armband och klocka';
  sec.append(h);
  const mk = (type, i, text, title) => {
    const b = document.createElement('button');
    Object.assign(b.dataset, { type, index: String(i) });
    b.textContent = text;
    if (title) b.title = title;
    return b;
  };
  const kinds = [['bracelet', AVATAR_WRIST.bracelets, 'Inget armband'], ['watch', AVATAR_WRIST.watches, 'Ingen klocka']];
  for (const [type, names, none] of kinds) {
    const noneRow = document.createElement('div');
    noneRow.className = 'btn-group';
    noneRow.append(mk(type, 0, none));
    sec.append(noneRow);
    AVATAR_WRIST.sides.forEach((side, si) => {
      const lab = document.createElement('div');
      lab.textContent = `${type === 'bracelet' ? 'Armband' : 'Klocka'}, ${side.toLowerCase()}`;
      lab.style.cssText = 'font-size:0.8em;opacity:0.75;margin:6px 0 2px';
      sec.append(lab);
      const row = document.createElement('div');
      row.className = 'btn-group';
      for (let m = 1; m < names.length; m++) row.append(mk(type, si * 3 + m, names[m], `${side}: ${names[m].toLowerCase()}`));
      sec.append(row);
    });
  }
  const lab = document.createElement('div');
  lab.textContent = 'Metall (även ringen)';
  lab.style.cssText = 'font-size:0.8em;opacity:0.75;margin:6px 0 2px';
  sec.append(lab);
  const metals = document.createElement('div');
  metals.className = 'btn-group';
  AVATAR_RING.metals.forEach((m, i) => metals.append(mk('metal', i, m)));
  sec.append(metals);
  controls.append(sec);
}

/** Configure customizer integration. */
export function setupAvatarCustomizer(cbs) {
  Object.assign(callbacks, cbs);
  initCustomizerDOM();
}
