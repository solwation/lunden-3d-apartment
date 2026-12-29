import { seasonalOlofLook } from './olof.js';
import { decodeAvatarLook, newPlayerLook, AVATAR_SHAPE } from './config.js';

// #2218: a player whose name contains "Olof" starts every session looking like Olof in the car (olofLook, #1156/#2146).
//
// Name rule (the issue's *guess*, kept): a case-insensitive SUBSTRING match, so "Olof", "olof", "Olof W" and also
// "Olofsson" / "Wolof" count. Whitespace is irrelevant to a substring and diacritics are not folded ("Ólof" does not match).
const OLOF_NAME = /olof/i;
export const nameGetsOlofLook = (name) => typeof name === 'string' && OLOF_NAME.test(name);

/**
 * The look a session starts with. An Olof name wins over the saved look (the saved one is left in storage untouched, so
 * a name without "Olof" later, or never opening the mirror, loses nothing); anyone else gets the saved look, or the
 * seeded default. Called once at start; mirror edits do not go through it, so changed clothes hold for the rest of the
 * session (and are then saved as ever, replaced by Olof's look again at the next start).
 */
export function sessionStartLook(name, savedCode, seed = name, month) {
  return nameGetsOlofLook(name) ? seasonalOlofLook(month) : savedCode ? decodeAvatarLook(savedCode, seed) : newPlayerLook(seed);
}

// #3401: what the portrait (src/olofportrait.js) shows or must match (the hands' skin, the figure). These always stay
// Olof's for an Olof name; height, build, neck, clothes and accessories remain the player's choice.
const OLOF_FIXED = new Set(['skin', 'skinSeed', 'freckles', 'marks', 'blotch', 'hair', 'style', 'brows', 'eyes', 'age', 'beard', 'facial', 'beardCut',
  'gender', 'face', 'noseForm', 'lipstick', 'eyeMakeup', 'blush', ...Object.keys(AVATAR_SHAPE.fields).filter(key => key !== 'neck')]);

/** The look fields the mirror may not change for this name (null = all are free). */
export const fixedLookFields = (name) => nameGetsOlofLook(name) ? OLOF_FIXED : null;

/** An Olof name keeps Olof's face whatever was edited; any other look is returned as it is. */
export function keepOlofFace(name, look) {
  if (!nameGetsOlofLook(name)) return look;
  const olof = seasonalOlofLook(), kept = { ...look, olofPortrait: true };
  for (const key of OLOF_FIXED) { if (olof[key] === undefined) delete kept[key]; else kept[key] = olof[key]; }
  return kept;
}

/** The mirror's reset: the whole Olof for an Olof name, else the name's seeded look. */
export const resetLook = (name, month) => nameGetsOlofLook(name) ? seasonalOlofLook(month) : newPlayerLook(name || 'anon');
