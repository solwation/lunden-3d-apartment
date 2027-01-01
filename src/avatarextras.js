// #3470: what Foundry's shared person can show beyond the look code's own fields (src/config.js), as one table: the code's letter, Foundry's
// option, the values, and the editor's label, tab and condition. Pure, no three.js; the Worker reads it through config.js.
//
// A chosen value is `look.extras[key]`, its index in `values`; a missing one leaves the option to the look's own fields. In the look code they
// follow the older extension as `_` and two characters each: the letter and the index in base 36 (`_A3Kb`). In the players' room they travel
// in a field of their own (`ay`), so that older clients read the rest of the look. An unknown letter or value is skipped.
// Never reuse a letter or move a value: saved looks carry them. Add new values last.

const steps = (least, most, n = 8) => Array.from({ length: n + 1 }, (_, i) => Math.round((least + (most - least) * i / n) * 1e4) / 1e4);
const list = (text) => text.split(' ').map((pair) => pair.split(':').map((s) => s.replaceAll('_', ' ')));
const CLOTH = list('white:Vit charcoal:Kolgrå navy:Marinblå blue:Blå teal:Petrol green:Grön sand:Sand ochre:Ockra red:Röd purple:Lila denim:Jeansblå black:Svart dark-green:Mörkgrön wine:Vinröd plum:Plommon orange:Orange brown:Brun grey:Grå');
const PATTERN = list('stripes:Ränder checks:Rutor marl:Melerat');

// `child`: the values a child can wear, when not all.
// key, letter, tab, label, choices [[value, name]] or a slider's values, and { adult, when(v, look), off: the name for "not chosen", start(look): the slider's place until then }
const choice = (key, tag, tab, label, choices, more = {}) => ({ key, tag, tab, label, values: choices.map(([v]) => v), names: choices.map(([, n]) => n), off: 'Som vanligt', ...more });
const slider = (key, tag, tab, label, values, more = {}) => ({ key, tag, tab, label, values, slider: true, start: () => (values.length - 1) / 2, ...more });
const none = { off: 'Nej' }, collar = (v) => v('top') === 'polo' || v('top') === 'button-up', trousers = (v, look) => !(look.legs > 2);
const lapels = (v) => v('jacket') === 'blazer', vest = (v) => lapels(v) || v('top') === 'button-up', whole = (v) => !!v('waistcoat') && !lapels(v) && vest(v), hat = (v, look) => !!v('hat') || look.hat > 0 || look.style === 3;
export const EXTRAS = [
  slider('figure', 'A', 'body', 'Figur, kvinna till man', steps(0, 1), { adult: true, start: (look) => Number(look.gender ?? look.figure) === 1 ? 0 : 8 }),
  slider('muscle', 'B', 'body', 'Muskler', steps(-1, 1), { adult: true }),
  slider('noseBridge', 'C', 'face', 'Näsrygg', steps(-1, 1)),
  slider('noseTip', 'D', 'face', 'Nästipp', steps(-1, 1)),
  choice('complexion', 'E', 'face', 'Hudtyp', list('freckled:Fräknig mottled:Flammig mature:Mogen lined:Fårad speckled:Prickig even:Jämn rugged:Grov weathered:Väderbiten sunny:Solbränd'), { adult: true, off: 'Egen' }),
  slider('pores', 'F', 'face', 'Porer', steps(0, 1)),
  slider('moles', 'G', 'face', 'Mängd födelsemärken', steps(0, 12, 12), { start: (look) => look.marks ? 7 : 1 }),
  slider('blotches', 'H', 'face', 'Rodnad', steps(0, 1), { start: (look) => look.blotch ? 7 : 2 }),
  choice('top', 'J', 'clothes', 'Annan tröja', list('polo:Piké button-up:Skjorta roll-neck:Polotröja christmas-jumper:Jultröja'), { child: ['button-up'] }),
  choice('sleeves', 'K', 'clothes', 'Skjortans ärmar', list('elbow:Till_armbågen long:Långa'), { off: 'Uppkavlade', when: (v) => v('top') === 'button-up' }),
  choice('tucked', 'L', 'clothes', 'Tröjan instoppad', [['yes', 'Ja']], { ...none, adult: true, when: trousers }),
  choice('braces', 'M', 'clothes', 'Hängslen', [['leather', 'Läder']], { ...none, adult: true, when: trousers }),
  choice('bracesColour', 'N', 'clothes', 'Hängslenas färg', list('tan:Ljusbruna black:Svarta oxblood:Oxblod'), { off: 'Bruna', adult: true, when: (v, look) => trousers(v, look) && !!v('braces') }),
  choice('tie', 'O', 'clothes', 'Slips', list('long:Slips bow:Fluga'), { ...none, adult: true, when: collar }),
  choice('tieColour', 'P', 'clothes', 'Slipsens färg', CLOTH, { off: 'Marinblå', adult: true, when: (v) => collar(v) && !!v('tie') }),
  choice('tiePattern', 'Q', 'clothes', 'Slipsens mönster', list('stripes:Ränder dots:Prickar'), { off: 'Enfärgad', adult: true, when: (v) => collar(v) && !!v('tie') }),
  choice('scarf', 'R', 'clothes', 'Halsduk', [['loop', 'Ja']], { ...none, adult: true }),
  choice('scarfColour', 'S', 'clothes', 'Halsdukens färg', CLOTH, { off: 'Röd', adult: true, when: (v) => !!v('scarf') }),
  choice('scarfPattern', 'T', 'clothes', 'Halsdukens mönster', list('stripes:Ränder checks:Rutor'), { off: 'Enfärgad', adult: true, when: (v) => !!v('scarf') }),
  choice('jacket', 'U', 'clothes', 'Kavaj', [['blazer', 'Ja']], none),
  choice('jacketColour', 'V', 'clothes', 'Kavajens färg', CLOTH, { off: 'Marinblå', when: lapels }),
  choice('jacketPattern', 'W', 'clothes', 'Kavajens mönster', PATTERN, { off: 'Enfärgad', when: lapels }),
  choice('waistcoat', 'X', 'clothes', 'Väst', CLOTH, { ...none, when: vest }),
  choice('pocketSquare', 'Y', 'clothes', 'Näsduk i fickan', list('folded:Vikt peaked:Spetsig'), { ...none, adult: true, when: lapels }),
  choice('pocketSquareColour', 'Z', 'clothes', 'Näsdukens färg', CLOTH, { off: 'Vit', adult: true, when: (v) => lapels(v) && !!v('pocketSquare') }),
  choice('lapelFlower', 'a', 'clothes', 'Blomma i kavajen', list('red:Röd white:Vit ochre:Ockra purple:Lila'), { ...none, adult: true, when: lapels }),
  choice('skirtPattern', 'b', 'clothes', 'Kjolens mönster', PATTERN, { off: 'Enfärgad', when: (v, look) => look.legs === 3 }),
  choice('tights', 'c', 'clothes', 'Strumpbyxor', CLOTH, { off: 'Inga', adult: true, when: (v, look) => look.legs > 2 }),
  slider('tightsSheerness', 'd', 'clothes', 'Strumpbyxor, täta till tunna', steps(0, 1), { adult: true, when: (v, look) => look.legs > 2 && !!v('tights') }),
  choice('shoeStyle', 'e', 'clothes', 'Andra skor', list('classic:Klassiska plain:Loafers heels:Klackskor'), { adult: true }),
  slider('heelRise', 'f', 'clothes', 'Klackens höjd', steps(.018, .042), { adult: true, start: () => 6, when: (v) => v('shoeStyle') === 'heels' }),
  slider('shoeSize', 'g', 'clothes', 'Skornas storlek', steps(.92, 1.08)),
  choice('hat', 'h', 'accessories', 'Annan huvudbonad', list('felt:Filthatt_med_fjäder tuft:Filthatt_med_tofs party:Partyhatt foil:Blank_partyhatt santa:Tomteluva')),
  choice('hatColour', 'i', 'accessories', 'Huvudbonadens färg', CLOTH, { off: 'Som tröjan', when: hat }),
  slider('hatSize', 'j', 'accessories', 'Huvudbonadens storlek', steps(.85, 1.15), { when: hat }),
  choice('partyPattern', 'k', 'accessories', 'Partyhattens mönster', list('spiral:Spiral stars:Stjärnor gores:Tårtbitar confetti:Konfetti zigzag:Sicksack'), { off: 'Prickar', when: (v) => v('hat') === 'party' }),
  choice('glassesColour', 'l', 'accessories', 'Bågarnas färg', list('tortoise:Sköldpadd navy:Marinblå burgundy:Vinröd crystal:Genomskinlig gold:Guld silver:Silver'), { off: 'Svart', when: (v, look) => look.glasses > 0 }),
  choice('lenses', 'm', 'accessories', 'Glas', list('clear:Klara dark:Mörka'), { when: (v, look) => look.glasses > 0 }),
  choice('headphonesColour', 'n', 'accessories', 'Hörlurarnas färg', list('white:Vit silver:Silver navy:Marinblå red:Röd'), { off: 'Svart', when: (v, look) => look.phones > 0 }),
  choice('moustacheColour', 'o', 'hair', 'Mustaschens färg', list('black:Svart espresso:Mörkbrun brown:Brun chestnut:Kastanj auburn:Rödbrun honey:Mörkblond blond:Blond grey:Grå white:Vit'), { off: 'Som skägget', adult: true, when: (v, look) => look.facial > 1 && !(look.beardCut > 0) }),
  choice('watchStrap', 'p', 'accessories', 'Klockans armband', CLOTH, { when: (v, look) => look.watch > 0 }),
  choice('watchDial', 'q', 'accessories', 'Klockans urtavla', CLOTH, { when: (v, look) => look.watch > 0 }),
  choice('nails', 'r', 'accessories', 'Nagellack', CLOTH, { off: 'Inget', adult: true }),
  choice('nailLength', 's', 'accessories', 'Naglarnas längd', [['long', 'Långa']], { off: 'Korta', adult: true }),
  choice('beard', 't', 'hair', 'Mustaschens form', list('trimmed-moustache:Ansad pencil:Smal handlebar:Uppåtvriden'), { off: 'Vanlig', adult: true, when: (v, look) => (Number(look.facial ?? look.facialHair) || 0) === 2 }),
  choice('lapelColour', 'u', 'clothes', 'Slagens färg', CLOTH, { off: 'Som kavajen', when: lapels }),
  choice('waistcoatBack', 'v', 'clothes', 'Västens rygg', CLOTH, { off: 'Som västen', when: whole }),
  choice('waistcoatLapels', 'w', 'clothes', 'Väst med slag', [['yes', 'Ja']], { ...none, when: whole }),
  choice('apron', 'x', 'clothes', 'Förkläde', CLOTH, { ...none, adult: true, when: (v) => !lapels(v) }),
  choice('apronLength', 'y', 'clothes', 'Förklädets längd', [['short', 'Kort']], { off: 'Långt', adult: true, when: (v) => !lapels(v) && !!v('apron') }),
];
const BY_KEY = new Map(EXTRAS.map((e) => [e.key, e])), BY_TAG = new Map(EXTRAS.map((e) => [e.tag, e]));
/** The most characters they take in the code, without the `_`. */
export const EXTRAS_MAX = 100;
const FORM = /^(?:[A-Za-z][0-9a-z])+$/;
/** Well-formed extras (the Worker's check too: letters and values are the clients' business). */
export const extrasValid = (v) => typeof v === 'string' && v.length <= EXTRAS_MAX && FORM.test(v);

const has = (e, i) => Number.isInteger(i) && i >= 0 && i < e.values.length;
/** The chosen value of `key`, or undefined. */
export function extraOf(look, key) { const e = BY_KEY.get(key), i = look?.extras?.[key]; return e && has(e, i) ? e.values[i] : undefined; }
/** Is the choice offered for this look, and does it count? One that lost its condition is kept in the look but not shown. */
export function extraApplies(e, look, child) { return !(child && e.adult) && (!e.when || e.when((key) => extraOf(look, key), look)); }

/** look.extras → `A3Kb`, in the table's order; '' when nothing is chosen. */
export const encodeExtras = (look) => look?.extras ? EXTRAS.filter((e) => has(e, look.extras[e.key])).map((e) => e.tag + look.extras[e.key].toString(36)).join('') : '';
/** `A3Kb` → { key: index }, or null for a missing or malformed one. */
export function decodeExtras(text) {
  if (!extrasValid(text)) return null;
  const out = {};
  for (const [, tag, v] of text.matchAll(/(.)(.)/g)) { const e = BY_TAG.get(tag), i = parseInt(v, 36); if (e && has(e, i)) out[e.key] = i; }
  return Object.keys(out).length ? out : null;
}
/** A new extras object with `key` at index `i`, or left to the look's own fields (null); undefined when none is left. */
export function setExtra(look, key, i) {
  const next = { ...look.extras }; if (i === null) delete next[key]; else next[key] = i;
  return Object.keys(next).length ? next : undefined;
}
/** Foundry's options from the extras that count. */
export function extrasOptions(look, child) {
  const out = {}; if (!look?.extras) return out;
  for (const e of EXTRAS) { const v = extraOf(look, e.key); if (v !== undefined && extraApplies(e, look, child) && !(child && e.child && !e.child.includes(v))) out[e.key] = v; }
  return out;
}
