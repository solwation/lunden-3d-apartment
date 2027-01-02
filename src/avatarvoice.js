// #3588. The stable order here belongs to saved looks, independently of catalogue order.
// Never reuse a slot. The empty slot follows the player's name, gender and age.
import { voiceRecipe, voiceSettings } from './realism-foundry-3d/voice-shape.js';
import { voices } from './realism-foundry-3d/voices.js';
import { isChildLook, ageYears } from './config.js';
import { accountKey } from './accountkey.js';

const slots = ['', 'sv-f1', 'sv-f2', 'sv-f3', 'sv-f4', 'sv-m1', 'sv-m2', 'sv-m3', 'sv-m4', 'sv-m5', 'sv-host'];
const names = ['Automatisk', 'Ljus och sjungande', 'Ljus och varm', 'Klar och livlig', 'Mjuk och lågmäld',
  'Glad och klangfull', 'Varm och lugn', 'Lugn och tydlig', 'Rask och ledig', 'Stamgästen', 'Värden'];
export const speakers = slots.map((id, i) => ({ id, name: names[i] }));

// A slider step is also one digit of the packed number. All six defaults are exact steps.
// 17 × 10 × 11⁴ combinations per voice, room for 24 slots in five base-36 digits.
const axes = [
  ['pitch', 'Tonhöjd', 16], ['size', 'Storlek', 9], ['pace', 'Tempo', 10],
  ['warmth', 'Värme', 10], ['strength', 'Styrka', 10], ['room', 'Rum', 10],
];
export const voiceControls = axes.map(([key, label, count]) => {
  const { min, max, default: initial } = voiceSettings[key];
  return { key, label, min, max, initial, count, step: +((max - min) / count).toFixed(4) };
});

export function encodeVoice(id, settings = {}) {
  const recipe = voiceRecipe(settings);
  let packed = slots.indexOf(id), changed = !!id;
  if (packed < 0) throw new RangeError('Unknown voice');
  for (const { key, min, step, count, initial } of voiceControls) {
    const digit = Math.round((recipe[key] - min) / step);
    packed = packed * (count + 1) + digit;
    changed ||= digit !== Math.round((initial - min) / step);
  }
  return changed ? packed.toString(36).padStart(5, '0') : '';
}

export function decodeVoice(code) {
  const fallback = () => ({ id: '', settings: voiceRecipe() });
  if (typeof code !== 'string' || !/^[0-9a-z]{5}$/.test(code)) return fallback();
  let packed = parseInt(code, 36);
  const settings = {};
  for (let i = voiceControls.length - 1; i >= 0; i--) {
    const { key, count, min, step } = voiceControls[i], radix = count + 1;
    settings[key] = +(min + packed % radix * step).toFixed(4);
    packed = Math.floor(packed / radix);
  }
  return packed < slots.length ? { id: slots[packed], settings } : fallback();
}

/** Stable on another machine and for a listener. An unavailable child's recording uses the existing speech fallback. */
export function voiceFor(look, name = '') {
  const { id, settings } = decodeVoice(look?.voice);
  const key = accountKey(name);
  if (id || key === 'olof' || look?.olofPortrait) return { id: id || 'sv-m5', settings };
  if (!look || isChildLook(look)) return { id: '', settings };
  let n = 0;
  for (const ch of key) n = (n * 31 + ch.codePointAt(0)) >>> 0;
  const group = Number(look.gender ?? look.figure) === 1 ? 'f' : 'm';
  // Choose between adjacent guest voices, from the brighter to the more measured ones.
  const age = ageYears(look), first = age < 35 ? 1 : age < 55 ? 2 : 3;
  return { id: 'sv-' + group + (first + n % 2), settings };
}

export function voiceLine(id, line) {
  const take = voices.find(v => v.id === id)?.takes.find(t => t.id === line);
  return take && new URL('./realism-foundry-3d/' + take.file, import.meta.url).href;
}

// The caption may address another player. Only the fixed sentence is meant for a synthesizer.
export function spokenLine(text, take) {
  switch (take) {
    case 'hi': return 'Hej!';
    case 'hug': return 'Kram på dig!';
    case 'kiss': return 'Puss på dig!';
    case 'cheers': return text.startsWith('Skål, ') ? 'Skål!' : text;
    default: return text;
  }
}
