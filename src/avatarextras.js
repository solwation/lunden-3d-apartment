// #3470: what Foundry's shared person can show beyond the look code's own fields (src/config.js), as one table: the code's letter, Foundry's
// option, the values, and the editor's label, tab and condition. Pure, no three.js; the Worker reads it through config.js.
//
// A chosen value is `look.extras[key]`, its index in `values`; a missing one leaves the option to the look's own fields. In the look code they
// follow the older extension as `_` and two characters each: the letter and the index in base 36 (`_A3Kb`). In the players' room they travel
// in a field of their own (`ay`), so that older clients read the rest of the look. An unknown letter or value is skipped.
// #3574: only two letters were left, so the later choices take four characters: `z` and the choice's own sign, `I` and the value
// (`zaI3`). A reader that does not know them sees two unknown letters and skips both.
// Never reuse a letter or move a value: saved looks carry them. Add new values last.

const steps = (least, most, n = 8) => Array.from({ length: n + 1 }, (_, i) => Math.round((least + (most - least) * i / n) * 1e4) / 1e4);
const list = (text) => text.split(' ').map((pair) => pair.split(':').map((s) => s.replaceAll('_', ' ')));
const CLOTH = list('white:Vit charcoal:Kolgrå navy:Marinblå blue:Blå teal:Petrol green:Grön sand:Sand ochre:Ockra red:Röd purple:Lila denim:Jeansblå black:Svart dark-green:Mörkgrön wine:Vinröd plum:Plommon orange:Orange brown:Brun grey:Grå light-pink:Ljusrosa dark-pink:Mörkrosa coral:Korall yellow:Gul mint:Mintgrön olive:Olivgrön turquoise:Turkos light-blue:Ljusblå lavender:Lavendel burgundy:Mörkröd cream:Gräddvit khaki:Khaki rust:Rost light-grey:Ljusgrå');
const PRINTS = 'pinstripes:Kritstreck wide-stripes:Breda_ränder vertical-stripes:Stående_ränder gingham:Vichyrutor tartan:Skotskrutor houndstooth:Hundtand herringbone:Fiskben polka-dots:Prickar flowers:Blommor camouflage:Kamouflage';
const PATTERN = list(`stripes:Ränder checks:Rutor marl:Melerat ${PRINTS}`);

// `child`: the values a child can wear, when not all.
// key, letter, tab, label, choices [[value, name]] or a slider's values, and { adult, when(v, look), off: the name for "not chosen", start(look): the slider's place until then }
const choice = (key, tag, tab, label, choices, more = {}) => ({ key, tag, tab, label, values: choices.map(([v]) => v), names: choices.map(([, n]) => n), off: 'Som vanligt', ...more });
const slider = (key, tag, tab, label, values, more = {}) => ({ key, tag, tab, label, values, slider: true, start: () => (values.length - 1) / 2, ...more });
/** A garment's colour, its pattern and the pattern's second colour: shown as swatches and small pictures (src/avatarextrascontrols.js). */
const colour = (key, tag, label, more = {}) => choice(key, tag, more.tab ?? 'clothes', label, CLOTH, { colour: true, ...more });
const pattern = (key, tag, label, base, more = {}, values = PATTERN) => choice(key, tag, more.tab ?? 'clothes', label, values, { off: 'Enfärgad', pattern: base, ...more });
const second = (key, tag, label, base, more = {}) => colour(key, tag, label, { off: 'Automatisk', accent: base, ...more });
const none = { off: 'Nej' }, collar = (v) => v('top') === 'polo' || v('top') === 'button-up', trousers = (v, look) => !(look.legs > 2);
const lapels = (v) => v('jacket') === 'blazer', vest = (v) => lapels(v) || v('top') === 'button-up', whole = (v) => !!v('waistcoat') && !lapels(v) && vest(v), hat = (v, look) => !!v('hat') || look.hat > 0 || look.style === 3;
const bareLegs = (v, look) => (look.legs === 1 || look.legs > 2) && !v('tights'), sock = (v, look) => bareLegs(v, look) && (look.socks > 0 || !!v('socks'));
const trainers = (v, look) => !v('shoeStyle') && !(look.shoeModel > 0), cloth = (v, look) => hat(v, look) && (!v('hat') || v('hat') === 'felt' || v('hat') === 'tuft'), outer = (v, look) => look.outer > 0;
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
  choice('tieColour', 'P', 'clothes', 'Slipsens färg', CLOTH, { colour: true, off: 'Marinblå', adult: true, when: (v) => collar(v) && !!v('tie') }),
  choice('tiePattern', 'Q', 'clothes', 'Slipsens mönster', list(`stripes:Ränder dots:Prickar ${PRINTS}`), { pattern: 'tieColour', off: 'Enfärgad', adult: true, when: (v) => collar(v) && !!v('tie') }),
  choice('scarf', 'R', 'clothes', 'Halsduk', [['loop', 'Ja']], { ...none, adult: true }),
  choice('scarfColour', 'S', 'clothes', 'Halsdukens färg', CLOTH, { colour: true, off: 'Röd', adult: true, when: (v) => !!v('scarf') }),
  choice('scarfPattern', 'T', 'clothes', 'Halsdukens mönster', list(`stripes:Ränder checks:Rutor ${PRINTS}`), { pattern: 'scarfColour', off: 'Enfärgad', adult: true, when: (v) => !!v('scarf') }),
  choice('jacket', 'U', 'clothes', 'Kavaj', [['blazer', 'Ja']], none),
  choice('jacketColour', 'V', 'clothes', 'Kavajens färg', CLOTH, { colour: true, off: 'Marinblå', when: lapels }),
  choice('jacketPattern', 'W', 'clothes', 'Kavajens mönster', PATTERN, { pattern: 'jacketColour', off: 'Enfärgad', when: lapels }),
  choice('waistcoat', 'X', 'clothes', 'Väst', CLOTH, { colour: true, ...none, when: vest }),
  choice('pocketSquare', 'Y', 'clothes', 'Näsduk i fickan', list('folded:Vikt peaked:Spetsig'), { ...none, adult: true, when: lapels }),
  choice('pocketSquareColour', 'Z', 'clothes', 'Näsdukens färg', CLOTH, { colour: true, off: 'Vit', adult: true, when: (v) => lapels(v) && !!v('pocketSquare') }),
  choice('lapelFlower', 'a', 'clothes', 'Blomma i kavajen', list('red:Röd white:Vit ochre:Ockra purple:Lila'), { ...none, adult: true, when: lapels }),
  choice('skirtPattern', 'b', 'clothes', 'Kjolens mönster', PATTERN, { pattern: 'skirt', off: 'Enfärgad', when: (v, look) => look.legs === 3 }),
  choice('tights', 'c', 'clothes', 'Strumpbyxor', CLOTH, { colour: true, off: 'Inga', adult: true, when: (v, look) => look.legs > 2 }),
  slider('tightsSheerness', 'd', 'clothes', 'Strumpbyxor, täta till tunna', steps(0, 1), { adult: true, when: (v, look) => look.legs > 2 && !!v('tights') }),
  choice('shoeStyle', 'e', 'clothes', 'Andra skor', list('classic:Klassiska plain:Loafers heels:Klackskor'), { adult: true }),
  slider('heelRise', 'f', 'clothes', 'Klackens höjd', steps(.018, .042), { adult: true, start: () => 6, when: (v) => v('shoeStyle') === 'heels' }),
  slider('shoeSize', 'g', 'clothes', 'Skornas storlek', steps(.92, 1.08)),
  choice('hat', 'h', 'accessories', 'Annan huvudbonad', list('felt:Filthatt_med_fjäder tuft:Filthatt_med_tofs party:Partyhatt foil:Blank_partyhatt santa:Tomteluva')),
  choice('hatColour', 'i', 'accessories', 'Huvudbonadens färg', CLOTH, { colour: true, off: 'Som tröjan', when: hat }),
  slider('hatSize', 'j', 'accessories', 'Huvudbonadens storlek', steps(.85, 1.15), { when: hat }),
  choice('partyPattern', 'k', 'accessories', 'Partyhattens mönster', list('spiral:Spiral stars:Stjärnor gores:Tårtbitar confetti:Konfetti zigzag:Sicksack'), { off: 'Prickar', when: (v) => v('hat') === 'party' }),
  choice('glassesColour', 'l', 'accessories', 'Bågarnas färg', list('tortoise:Sköldpadd navy:Marinblå burgundy:Vinröd crystal:Genomskinlig gold:Guld silver:Silver'), { off: 'Svart', when: (v, look) => look.glasses > 0 }),
  choice('lenses', 'm', 'accessories', 'Glas', list('clear:Klara dark:Mörka'), { when: (v, look) => look.glasses > 0 }),
  choice('headphonesColour', 'n', 'accessories', 'Hörlurarnas färg', list('white:Vit silver:Silver navy:Marinblå red:Röd'), { off: 'Svart', when: (v, look) => look.phones > 0 }),
  choice('moustacheColour', 'o', 'hair', 'Mustaschens färg', list('black:Svart espresso:Mörkbrun brown:Brun chestnut:Kastanj auburn:Rödbrun honey:Mörkblond blond:Blond grey:Grå white:Vit'), { off: 'Som skägget', adult: true, when: (v, look) => look.facial > 1 && !(look.beardCut > 0) }),
  choice('watchStrap', 'p', 'accessories', 'Klockans armband', CLOTH, { colour: true, when: (v, look) => look.watch > 0 }),
  choice('watchDial', 'q', 'accessories', 'Klockans urtavla', CLOTH, { colour: true, when: (v, look) => look.watch > 0 }),
  choice('nails', 'r', 'accessories', 'Nagellack', CLOTH, { colour: true, off: 'Inget', adult: true }),
  choice('nailLength', 's', 'accessories', 'Naglarnas längd', [['long', 'Långa']], { off: 'Korta', adult: true }),
  choice('beard', 't', 'hair', 'Mustaschens form', list('trimmed-moustache:Ansad pencil:Smal handlebar:Uppåtvriden'), { off: 'Vanlig', adult: true, when: (v, look) => (Number(look.facial ?? look.facialHair) || 0) === 2 }),
  choice('lapelColour', 'u', 'clothes', 'Slagens färg', CLOTH, { colour: true, off: 'Som kavajen', when: lapels }),
  choice('waistcoatBack', 'v', 'clothes', 'Västens rygg', CLOTH, { colour: true, off: 'Som västen', when: whole }),
  choice('waistcoatLapels', 'w', 'clothes', 'Väst med slag', [['yes', 'Ja']], { ...none, when: whole }),
  choice('apron', 'x', 'clothes', 'Förkläde', CLOTH, { colour: true, ...none, adult: true, when: (v) => !lapels(v) }),
  choice('apronLength', 'y', 'clothes', 'Förklädets längd', [['short', 'Kort']], { off: 'Långt', adult: true, when: (v) => !lapels(v) && !!v('apron') }),
  // #3574. `shirt`, `bottomColour` and `shoes` stand over the look's own colours, `pattern` over its own pattern, `socks` over its own socks.
  colour('shirt', 'z0', 'Tröjans färg', { often: .5 }),
  pattern('pattern', 'z1', 'Mönster', 'shirt', { often: .3 }, list(`${PRINTS} colour-block:Färgfält`)),
  second('shirtAccent', 'z2', 'Tröjans andra färg', 'pattern', { when: (v, look) => !!v('pattern') || look.pattern > 0 }),
  colour('bottomColour', 'z3', 'Byxornas eller kjolens färg', { often: .5, when: (v, look) => look.legs !== 4 }),
  pattern('trouserPattern', 'z4', 'Byxornas mönster', 'trousers', { when: trousers }),
  second('trouserAccent', 'z5', 'Byxornas andra färg', 'trouserPattern', { when: (v, look) => trousers(v, look) && !!v('trouserPattern') }),
  second('skirtAccent', 'z6', 'Kjolens andra färg', 'skirtPattern', { when: (v, look) => look.legs === 3 && !!v('skirtPattern') }),
  second('tieAccent', 'z7', 'Slipsens andra färg', 'tiePattern', { adult: true, when: (v) => collar(v) && !!v('tie') && !!v('tiePattern') }),
  second('scarfAccent', 'z8', 'Halsdukens andra färg', 'scarfPattern', { adult: true, when: (v) => !!v('scarf') && !!v('scarfPattern') }),
  second('jacketAccent', 'z9', 'Kavajens andra färg', 'jacketPattern', { when: (v) => lapels(v) && !!v('jacketPattern') }),
  pattern('waistcoatPattern', 'za', 'Västens mönster', 'waistcoat', { when: (v) => vest(v) && !!v('waistcoat') }),
  second('waistcoatAccent', 'zb', 'Västens andra färg', 'waistcoatPattern', { when: (v) => vest(v) && !!v('waistcoat') && !!v('waistcoatPattern') }),
  pattern('apronPattern', 'zc', 'Förklädets mönster', 'apron', { adult: true, when: (v) => !lapels(v) && !!v('apron') }),
  second('apronAccent', 'zd', 'Förklädets andra färg', 'apronPattern', { adult: true, when: (v) => !lapels(v) && !!v('apron') && !!v('apronPattern') }),
  pattern('tightsPattern', 'ze', 'Strumpbyxornas mönster', 'tights', { adult: true, when: (v, look) => look.legs > 2 && !!v('tights') }),
  second('tightsAccent', 'zf', 'Strumpbyxornas andra färg', 'tightsPattern', { adult: true, when: (v, look) => look.legs > 2 && !!v('tights') && !!v('tightsPattern') }),
  colour('socks', 'zg', 'Strumpornas färg', { off: 'Som ovan', when: bareLegs }),
  pattern('sockPattern', 'zh', 'Strumpornas mönster', 'socks', { when: sock }),
  second('sockAccent', 'zi', 'Strumpornas andra färg', 'sockPattern', { when: (v, look) => sock(v, look) && !!v('sockPattern') }),
  colour('shoes', 'zj', 'Skornas färg', { often: .5 }),
  pattern('shoePattern', 'zk', 'Skornas mönster', 'shoes', { when: trainers }),
  second('shoeAccent', 'zl', 'Skornas andra färg', 'shoePattern', { when: (v, look) => trainers(v, look) && !!v('shoePattern') }),
  pattern('hatPattern', 'zm', 'Huvudbonadens mönster', 'hatColour', { tab: 'accessories', when: cloth }),
  second('hatAccent', 'zn', 'Huvudbonadens andra färg', 'hatPattern', { tab: 'accessories', when: (v, look) => cloth(v, look) && !!v('hatPattern') }),
  colour('outerColour', 'zo', 'Ytterplaggets färg', { off: 'Efter tröjan', when: outer }),
  pattern('outerPattern', 'zp', 'Ytterplaggets mönster', 'outerColour', { when: outer }),
  second('outerAccent', 'zq', 'Ytterplaggets andra färg', 'outerPattern', { when: (v, look) => outer(v, look) && !!v('outerPattern') }),
];
const BY_KEY = new Map(EXTRAS.map((e) => [e.key, e])), BY_TAG = new Map(EXTRAS.map((e) => [e.tag, e]));
/** The most characters they take in the code, without the `_` (all of them at once: 210). */
export const EXTRAS_MAX = 220;
const FORM = /^(?:[A-Za-z][0-9a-z])+$/;
/** Well-formed extras (the Worker's check too: letters and values are the clients' business). */
export const extrasValid = (v) => typeof v === 'string' && v.length <= EXTRAS_MAX && FORM.test(v);

const has = (e, i) => Number.isInteger(i) && i >= 0 && i < e.values.length;
/** The chosen value of `key`, or undefined. */
export function extraOf(look, key) { const e = BY_KEY.get(key), i = look?.extras?.[key]; return e && has(e, i) ? e.values[i] : undefined; }
/** Is the choice offered for this look, and does it count? One that lost its condition is kept in the look but not shown. */
export function extraApplies(e, look, child) { return !(child && e.adult) && (!e.when || e.when((key) => extraOf(look, key), look)); }

const sign = (e) => e.tag.length > 1 ? e.tag + 'I' : e.tag;
/** look.extras → `A3KbzaI3`, in the table's order; '' when nothing is chosen. */
export const encodeExtras = (look) => look?.extras ? EXTRAS.filter((e) => has(e, look.extras[e.key])).map((e) => sign(e) + look.extras[e.key].toString(36)).join('') : '';
/** `A3KbzaI3` → { key: index }, or null for a missing or malformed one. */
export function decodeExtras(text) {
  if (!extrasValid(text)) return null;
  const out = {}; let later = '';
  for (const [, letter, v] of text.matchAll(/(.)(.)/g)) {
    if (letter === 'z') { later = letter + v; continue; }
    const e = BY_TAG.get(letter === 'I' ? later : letter), i = parseInt(v, 36); if (e && has(e, i)) out[e.key] = i;
    later = '';
  }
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
