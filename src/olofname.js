import { playerLocalStorage as localStorage } from './playerprofiles.js';
import { seasonalOlofLook } from './olof.js';
import { decodeAvatarLook, encodeAvatarLook, faceOf, newPlayerLook, AVATAR_SHAPE } from './config.js';

// #2218: a player whose name contains "Olof" defaults to Olof in the car (olofLook, #1156/#2146).
//
// Name rule (the issue's *guess*, kept): a case-insensitive SUBSTRING match, so "Olof", "olof", "Olof W" and also
// "Olofsson" / "Wolof" count. Whitespace is irrelevant to a substring and diacritics are not folded ("Ólof" does not match).
const OLOF_NAME = /olof/i;
export const nameGetsOlofLook = (name) => typeof name === 'string' && OLOF_NAME.test(name);

// #3421: indices match FACE_STEPS and the Unreal mirror. The portrait uses
// the existing s9 wire marker, never an extra regular face index.
const FACES = Object.freeze(['Neutral', 'Smalt', 'Brett', 'Markerad käke', 'Spetsig haka', 'Kantigt', 'Avlångt', 'Kort', 'Hjärtformat']);
const WITH_PORTRAIT = Object.freeze([...FACES, 'Olof']);
export const faceChoices = name => nameGetsOlofLook(name) ? WITH_PORTRAIT : FACES;

export function chooseFace(name, look, index) {
  if (!Number.isInteger(index) || index < 0 || index >= faceChoices(name).length) return keepOlofFace(name, look);
  const next = { ...look, faceChoice: index };
  if (index === FACES.length) return keepOlofFace(name, next);
  if (look.olofPortrait) {
    // The driver's custom colours are outside the ordinary avatar palette.
    // Use the same colours now as after saving and on other players' screens.
    const palette = decodeAvatarLook(encodeAvatarLook(look), name);
    next.skin = palette.skin;
    next.hair = palette.hair;
    delete next.beard;
  }
  delete next.olofPortrait;
  next.face = index;
  return next;
}

export function randomFace(name, look, rnd = Math.random) {
  const count = faceChoices(name).length;
  const current = look.olofPortrait && nameGetsOlofLook(name) ? FACES.length : faceOf(look);
  const draw = Math.floor(rnd() * (count - 1));
  return chooseFace(name, look, draw < current ? draw : draw + 1);
}

// Keep the shared legacy save intact. Only an explicit choice by the same
// Olof player overrides the seasonal default. Ignore stale metadata after
// another save, a name change or a failed write.
const MIRROR_CHOICE = 'lunden.avatar.faceChoice';
export function saveMirrorLook(name, look) {
  const code = encodeAvatarLook(look);
  localStorage.setItem('lunden.avatar', code);
  if (nameGetsOlofLook(name) && !look.olofPortrait && Number.isInteger(look.faceChoice)) {
    localStorage.setItem(MIRROR_CHOICE, JSON.stringify({ name, code }));
  } else localStorage.removeItem(MIRROR_CHOICE);
}

export function hasMirrorChoice(name, code, stored) {
  try {
    const choice = JSON.parse(stored);
    return !!code && choice?.name === name && choice?.code === code;
  } catch { return false; }
}

export function sessionStartLook(name, savedCode, seed = name, month) {
  if (!nameGetsOlofLook(name)) return savedCode ? playerLook(name, savedCode, seed) : newPlayerLook(seed);
  if (savedCode) {
    try {
      if (hasMirrorChoice(name, savedCode, localStorage.getItem(MIRROR_CHOICE))) {
        const saved = decodeAvatarLook(savedCode, seed);
        return chooseFace(name, saved, faceOf(saved));
      }
    } catch { /* storage blocked or corrupt */ }
  }
  // Clothes follow the season, but a voice is a lasting choice, also with the default portrait (#3588).
  const voice = savedCode && decodeAvatarLook(savedCode, seed).voice;
  if (voice) return { ...seasonalOlofLook(month), voice };
  return seasonalOlofLook(month); // Also the default used by Windows (build_save.py start_look, #3604).
}

// A peer's regular face remains regular even if their name contains Olof.
export function playerLook(name, code, seed = name) {
  const look = decodeAvatarLook(code, seed);
  return look.olofPortrait ? keepOlofFace(name, look) : look;
}

// #3401: what the portrait (src/olofportrait.js) shows or must match (the hands' skin, the figure). These stay
// Olof's while the portrait is active; height, build, neck, clothes and accessories remain the player's choice.
const OLOF_FIXED = new Set(['skin', 'skinSeed', 'freckles', 'marks', 'blotch', 'hair', 'style', 'haircut', 'brows', 'eyes', 'age', 'years', 'grey', 'beard', 'facial', 'beardCut',
  'gender', 'face', 'noseForm', 'lipstick', 'eyeMakeup', 'blush', ...Object.keys(AVATAR_SHAPE.fields).filter(key => key !== 'neck')]);

/** The look fields the mirror may not change for this name (null = all are free). */
export const fixedLookFields = (name, look) => nameGetsOlofLook(name) &&
  !(Number.isInteger(look?.faceChoice) && look.faceChoice >= 0 && look.faceChoice < FACES.length) ? OLOF_FIXED : null;

/** Keep portrait fields fixed only while wearing the portrait. */
export function keepOlofFace(name, look) {
  if (!fixedLookFields(name, look)) {
    if (!look.olofPortrait) return look;
    const free = { ...look };
    delete free.olofPortrait;
    return free;
  }
  const olof = seasonalOlofLook(), kept = { ...look, olofPortrait: true };
  for (const key of OLOF_FIXED) { if (olof[key] === undefined) delete kept[key]; else kept[key] = olof[key]; }
  return kept;
}

/** The mirror's reset: the whole Olof for an Olof name, else the name's seeded look. */
export const resetLook = (name, month) => nameGetsOlofLook(name) ? seasonalOlofLook(month) : newPlayerLook(name || 'anon');
