// #3440: a player's look as the options of Foundry's shared person (src/realism-foundry-3d/people.js). Pure, no three.js
// (tools/avatarhuman3440.test.mjs). `gaps` names every choice the release cannot show; such a figure keeps the local builder
// whole, so a player never loses something they chose. The list shrinks as Foundry gets the garments.
import { SKIN_TONES, HAIR, EYES, AVATAR_SHAPE, AVATAR_BUILD, AVATAR_AGE, avatarBuildStep, avatarHeightCm, ageYears, beardCutOf,
  faceOf, greyStepOf, haircutName, isChildLook, makeupOf, noseFormOf, outerValue, patternOf, shoeModelOf, skinVarOf, socksOf, wristValue } from './config.js';
import { outerColour } from './avataroutwear.js';
import { extrasOptions } from './avatarextras.js';
import { topColour } from './avatarwear.js';

// The index in our palettes → Foundry's name. Skin and hair are the same colours; three of our eight irises take the nearest of its five.
const SKINS = ['fair', 'light', 'tan', 'bronze', 'umber', 'porcelain', 'olive', 'golden', 'brown', 'deep'];
const HAIRS = ['espresso', 'brown', 'chestnut', 'honey', 'blond', 'grey', 'auburn', 'black'];
const IRISES = ['brown', 'brown', 'hazel', 'green', 'green', 'blue', 'blue', 'grey'];
const SLIDERS = { headWidth: 'headWidth', headLength: 'headLength', jaw: 'jaw', eyeSize: 'eyeSize', eyeShape: 'eyeOpening', noseSize: 'noseSize', noseWidth: 'noseWidth', ears: 'ears', browThick: 'brows', browY: 'browHeight', neck: 'neck', hairLength: 'hairLength' };
const NOSES = [{}, { noseBridge: 1, noseTip: -.6 }, { noseBridge: -1, noseTip: 1 }, { noseWidth: .5 }]; // straight, convex, upturned, broad. *guess*
const FINGERS = ['thumb', 'index', 'middle', 'ring', 'little'], WEAR = { glasses: ['none', 'round', 'square', 'square', 'aviator'],
  earrings: ['none', 'studs', 'hoops', 'drops', 'pearl-studs'], necklace: ['none', 'chain', 'pearls', 'pendant', 'gold-chain'], phones: ['none', 'over-ear', 'neck'],
  shoes: ['trainers', 'boots', 'leather', 'sandals'], socks: ['none', 'white', 'dark', 'grey'],
  lips: ['none', 'pink', 'red', 'burgundy', 'nude'], eyes: ['none', 'mascara', 'liner', 'mascara-liner'], blush: ['none', 'light', 'strong'],
  hats: ['none', 'cap', 'cap-back', 'knit', 'felt-plain'], bottoms: ['trousers', 'shorts', 'wide', 'skirt', 'dress'],
  bracelet: ['band', 'braided', 'cuff'], watch: ['classic', 'square', 'sport'], metal: ['gold', 'silver', 'copper', 'titanium'] };

const hex = (c) => '#' + (Number(c) & 0xffffff).toString(16).padStart(6, '0');
const step = (look, name) => { const v = look[name]; return Number.isInteger(v) && v >= 0 && v < AVATAR_SHAPE.steps ? (v - AVATAR_SHAPE.mid) / AVATAR_SHAPE.mid : 0; };
const clamp = (v, a, b) => Math.min(b, Math.max(a, v));
const wrist = (v, names) => { const n = wristValue(v); return n ? `${n > 3 ? 'right' : 'left'}-${names[(n - 1) % 3]}` : 'none'; };

/** `look` (already with its outer layer on, src/avataroutwear.js wornLook) → { kind: 'human' | 'child', options, gaps: [names] }. */
export function humanRecipe(look) {
  const portrait = !!look.olofPortrait, child = !portrait && isChildLook(look), gaps = [], gap = (name, on) => { if (on) gaps.push(name); };
  const cut = look.cut | 0, legs = look.legs | 0, jacket = cut <= 2 ? 'none' : outerValue(look.outer) === 1 ? 'zip' : 'coat', metres = avatarHeightCm(look) / 100;
  // `portrait`: Olof's own head (src/olofportrait.js) goes on the person's body, so no hair or beard of Foundry's.
  const skin = portrait ? 'olive' : SKINS[SKIN_TONES.findIndex((t) => t.c === look.skin)], hair = portrait ? 'brown' : HAIRS[HAIR.indexOf(look.hair)], brows = portrait || look.brows == null ? 'followHair' : HAIRS[HAIR.indexOf(look.brows)];
  const facial = Number(look.facial ?? look.facialHair) || 0, beardCut = beardCutOf(look), pattern = patternOf(look), v = skinVarOf(look);
  gap('palette', !skin || !hair || !brows);
  const extras = extrasOptions(look, child); // #3470
  const { bottomColour, outerPattern, outerAccent } = extras; // #3574: ours, not Foundry's own names
  for (const key of ['bottomColour', 'outerColour', 'outerPattern', 'outerAccent']) delete extras[key];
  if (bottomColour) extras.trousers = extras.skirt = bottomColour;
  if (jacket !== 'none') { // the outer layer goes over a blazer
    for (const key of ['jacket', 'jacketColour', 'jacketPattern', 'jacketAccent', 'lapelColour', 'waistcoat', 'waistcoatBack', 'waistcoatLapels', 'waistcoatPattern', 'waistcoatAccent']) delete extras[key];
    Object.assign(extras, outerPattern && { jacketPattern: outerPattern }, outerAccent && { jacketAccent: outerAccent });
  }
  const hat = extras.hat ?? (look.style === 3 && !(look.hat > 0) ? 'knit' : WEAR.hats[look.hat | 0] ?? 'none'), phones = WEAR.phones[look.phones | 0] ?? 'none';
  const covered = jacket !== 'none' || extras.jacket; // a long sleeve hides the wrists
  const options = {
    height: metres, age: ageYears(look), weight: (avatarBuildStep(look) - AVATAR_BUILD.mid) / AVATAR_BUILD.mid,
    skin, hair: haircutName(look) ?? (look.style === 3 ? 'short' : 'none'), hairColour: hair, eyebrowColour: brows, eyes: IRISES[Math.max(0, EYES.indexOf(look.eyes))],
    shirt: hex(look.top), trousers: hex(look.pants), shoes: hex(look.shoes), pattern: ['plain', 'stripes', 'checks', 'marl', 'two-tone'][pattern] ?? 'plain',
    bottom: WEAR.bottoms[legs] ?? 'trousers', skirt: hex(look.pants), glasses: WEAR.glasses[look.glasses | 0] ?? 'none', lenses: look.glasses >= 3 ? 'dark' : 'clear',
    jacket, jacketColour: jacket === 'none' ? 'navy' : hex(outerColour(look)),
    top: cut === 1 ? 'tank-top' : cut === 2 ? 'hoodie' : look.sleeves && cut === 0 ? 'long-sleeve' : 't-shirt',
    hat, hatColour: hex(topColour(look)), headphones: hat !== 'none' && phones !== 'none' ? 'neck' : phones, // (in the top's colour; the band does not fit over it)
    shoeStyle: WEAR.shoes[shoeModelOf(look)], socks: legs === 0 || legs === 2 || extras.tights ? 'none' : WEAR.socks[socksOf(look)], // (hidden under trousers and tights)
    earrings: WEAR.earrings[look.earrings | 0] ?? 'none', necklace: WEAR.necklace[look.necklace | 0] ?? 'none',
    ring: look.ring > 0 && look.ring <= 10 ? `${look.ring > 5 ? 'right' : 'left'}-${FINGERS[(look.ring - 1) % 5]}` : 'none',
    bracelet: covered ? 'none' : wrist(look.bracelet, WEAR.bracelet), watch: covered ? 'none' : wrist(look.watch, WEAR.watch),
    metal: WEAR.metal[look.metal | 0] ?? WEAR.metal[0],
    seed: 1 + 97 * v.skinSeed + 11 * faceOf(look), freckles: v.freckles / 3, moles: v.marks ? 7 : child ? 0 : 1, blotches: v.blotch ? .9 : .3,
  };
  for (const [ours, theirs] of Object.entries(SLIDERS)) options[theirs] = step(look, ours);
  for (const [name, value] of Object.entries(NOSES[noseFormOf(look)])) options[name] = clamp((options[name] ?? 0) + value, -1, 1);
  if (child) {
    gap('tall teenager', metres > 1.85);
    options.age = clamp(options.age, 4, 14); // 3 and 15 – 17 take the nearest
    options.height = clamp(metres, 1, 1.85);
    return { kind: 'child', options: Object.assign(options, extras), gaps };
  }
  const paint = makeupOf(look);
  Object.assign(options, {
    lipstick: WEAR.lips[paint.lip], eyeMakeup: WEAR.eyes[paint.eye], blush: WEAR.blush[paint.blush], // (grown-ups only)
    height: clamp(metres, 1.45, 2.1), age: clamp(options.age, 25, 90), figure: Number(look.gender ?? look.figure) === 1 ? 0 : 1,
    grey: greyStepOf(look) / (AVATAR_AGE.steps - 1),
    beard: beardCut === 3 ? 'goatee' : !facial ? 'none' : facial === 2 ? 'moustache' : beardCut === 1 ? 'stubble' : beardCut === 2 ? 'short' : facial === 1 ? 'full-no-moustache' : 'full',
  });
  if (portrait) { const { hat, hatColour: colour, hatSize, partyPattern } = { ...options, ...extras }; return { kind: 'human', options: { ...options, ...extras, hair: 'none', beard: 'none', hat: 'none' }, gaps, portrait, ...hat !== 'none' && { hat: { hat, colour, hatSize, partyPattern } } }; } // (the hat is fitted on his own head and hair, #3565)
  const beard = look.beard == null ? 'followHair' : HAIRS[HAIR.indexOf(look.beard)];
  if (options.beard !== 'none') { gap('palette', !beard); options.beardColour = options.moustacheColour = beard; }
  return { kind: 'human', options: Object.assign(options, extras), gaps };
}
