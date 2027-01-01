// #3470: the editor's fields for Foundry's further choices (src/avatarextras.js), in the tabs that are already there. A field shows only
// while its condition holds. Choosing one of the older fields (`REPLACES`) takes back the further choice that stood over it.
import { EXTRAS, extraApplies, extraOf, setExtra } from './avatarextras.js';
import { isChildLook, PANTS, patternOf, SHOES, TOPS } from './config.js';
import { clothField, moreSwatches } from './avatarclothpicker.js'; // #3574
import { clothHex } from './avatarwear.js';
import { humanRecipe } from './avatarhumanlook.js';
import { outerColour } from './avataroutwear.js';

export const REPLACES = { gender: ['figure'], noseForm: ['noseBridge', 'noseTip'], marks: ['moles'], blotch: ['blotches'], shoeModel: ['shoeStyle'],
  cut: ['top'], sleeves: ['top'], hat: ['hat'], top: ['shirt'], pants: ['bottomColour'], shoes: ['shoes'], pattern: ['pattern'], socks: ['socks'] };
const USUAL = { tieColour: 'navy', jacketColour: 'navy', scarfColour: 'red' }; // (a garment's colour until one is chosen)
// #3574: these colours stand beside the look's own in the same row.
const ROWS = { shirt: ['top', TOPS], bottomColour: ['pants', PANTS], shoes: ['shoes', SHOES] };
// Where each field sits: at the end of the section with this older field, or (`title`) in a section of its own after it.
const PLACES = [
  { after: '#avatar-build', title: 'Figur och muskler', keys: 'figure muscle' }, { after: '[data-skin-var-section] select', title: 'Mer om näsa och hud', keys: 'noseBridge noseTip complexion pores moles blotches' },
  { after: '[data-type=cut]', keys: 'shirt pattern shirtAccent outerColour outerPattern outerAccent' },
  { after: '[data-type=cut]', title: 'Skjorta, kavaj och halsduk', keys: 'top sleeves tie tieColour tiePattern tieAccent jacket jacketColour jacketPattern jacketAccent lapelColour waistcoat waistcoatPattern waistcoatAccent waistcoatBack waistcoatLapels pocketSquare pocketSquareColour lapelFlower scarf scarfColour scarfPattern scarfAccent apron apronPattern apronAccent apronLength' },
  { after: '[data-type=legs]', keys: 'bottomColour trouserPattern trouserAccent skirtPattern skirtAccent tucked braces bracesColour tights tightsPattern tightsAccent tightsSheerness' }, { after: '[data-type=shoeModel]', keys: 'shoes shoePattern shoeAccent socks sockPattern sockAccent shoeStyle heelRise shoeSize' },
  { after: '[data-type=hat]', keys: 'hat hatColour hatPattern hatAccent hatSize partyPattern' }, { after: '[data-type=glasses]', keys: 'glassesColour lenses' }, { after: '[data-type=phones]', keys: 'headphonesColour' },
  { after: '[data-type=watch]', keys: 'watchStrap watchDial' }, { after: '[data-type=watch]', title: 'Naglar', keys: 'nails nailLength' }, { after: '[data-beard-colour] button', keys: 'beard moustacheColour' },
];
const VIEWS = { body: 'body', face: 'face', hair: 'face', clothes: 'bust', accessories: 'face', shoeStyle: 'feet', heelRise: 'feet', shoeSize: 'feet', tights: 'body', tightsSheerness: 'body',
  ...Object.fromEntries('bottomColour trouserPattern trouserAccent skirtAccent tightsPattern tightsAccent apron apronPattern apronAccent outerColour outerPattern outerAccent'.split(' ').map((key) => [key, 'body'])),
  ...Object.fromEntries('shoes shoePattern shoeAccent socks sockPattern sockAccent'.split(' ').map((key) => [key, 'feet'])),
  skirtPattern: 'body', tucked: 'body', braces: 'body', nails: 'handL', nailLength: 'handL' };
// What Foundry cannot show yet, in the player's words (the names are src/avatarhumanlook.js `gaps`).
const GAPS = { 'tall teenager': 'ungdomar över 185 cm', palette: 'den här hårfärgen' };
const make = (name, props = {}, ...children) => { const e = Object.assign(document.createElement(name), props); e.append(...children); return e; };

/** Takes back the further choices that `type`, just chosen, replaces. */
export function takeBack(look, type) { for (const key of REPLACES[type] ?? []) if (look.extras) look.extras = setExtra(look, key, null); }

/** Does a further choice stand over the older field `type`? */
export const replaced = (look, type) => (REPLACES[type] ?? []).some((key) => key !== 'figure' && extraOf(look, key) !== undefined);

/** Builds the fields into `panels` (tab → element). `change(key, index, view)` is called with index null for "as usual". Returns refresh(look, fixed). */
export function addExtras(panels, change) {
  const rows = [], sections = [], find = (selector) => { for (const panel of panels.values()) { const e = panel.querySelector(selector); if (e) return e; } };
  for (const { after, title, keys } of PLACES) {
    const old = find(after).closest('.customizer-section'), section = title ? make('section', { className: 'customizer-section' }, make('h3', { textContent: title })) : old;
    const mine = keys.split(' ').map((key) => EXTRAS.find((e) => e.key === key)), labels = [];
    for (const e of mine) {
      const choose = (i) => change(e.key, i, VIEWS[e.key] ?? (e.key.startsWith('watch') ? null : VIEWS[e.tab]));
      if (ROWS[e.key]) { const [type, own] = ROWS[e.key]; rows.push({ e, swatches: moreSwatches(e, find(`.swatches[data-group=${type}]`), own, choose) }); continue; }
      if (e.colour || e.pattern) { // #3574
        const own = e.key === 'pattern' && find('[data-group=pattern]'), field = clothField(e, choose, own && ((n) => own.querySelector(`[data-index="${n}"]`).click()));
        if (own) own.hidden = true; // (its buttons still do the work)
        rows.push({ e, cloth: field, label: field.root }); labels.push(field.root); continue;
      }
      const view = VIEWS[e.key] ?? (e.key.startsWith('watch') ? null : VIEWS[e.tab]);
      const field = make(e.slider ? 'input' : 'select', { id: `avatar-extra-${e.key}` }), label = make('label', { className: e.slider ? 'customizer-slider' : 'customizer-select' }, make('span', { textContent: e.label }), field);
      field.dataset.extra = e.key;
      if (e.slider) { Object.assign(field, { type: 'range', min: '0', max: String(e.values.length - 1), step: '1' }); field.setAttribute('aria-label', e.label); }
      else field.append(make('option', { value: '', textContent: e.off }), ...e.names.map((text, i) => make('option', { value: String(i), textContent: text })));
      field.addEventListener(e.slider ? 'input' : 'change', () => { const i = field.value === '' ? null : Number(field.value); if (i === null || (Number.isInteger(i) && e.values[i] !== undefined)) change(e.key, i, view); });
      rows.push({ e, field, label }); labels.push(label);
    }
    const note = make('p', { className: 'customizer-hint', hidden: true }); note.setAttribute('role', 'status'); labels.push(note);
    if (after.includes('beard')) find('[data-beard-colour]').after(...labels); else section.append(...labels);
    if (title) { section.dataset.extras = ''; old.after(section); }
    sections.push({ section: title && section, note, mine });
  }
  return (look, fixed) => {
    const child = isChildLook(look), recipe = humanRecipe(look), missing = Object.keys(look.extras ?? {}).length ? recipe.gaps.map((g) => GAPS[g] ?? g) : [];
    const worn = (name) => clothHex(recipe.options[name]), value = (key) => clothHex(extraOf(look, key));
    for (const { e, field, label, cloth, swatches } of rows) {
      const i = look.extras?.[e.key];
      if (swatches) { swatches(i); continue; }
      label.hidden = fixed || !extraApplies(e, look, child);
      if (cloth) {
        if (label.hidden) { cloth.close(); continue; }
        cloth.update(i, e.pattern && { colour: e.key === 'outerPattern' ? outerColour(look) : value(e.pattern) ?? clothHex(USUAL[e.pattern]) ?? worn(e.pattern), accent: value(EXTRAS.find((x) => x.accent === e.key)?.key), ownIndex: e.key === 'pattern' ? patternOf(look) : 0 });
        continue;
      }
      if (e.slider) field.value = String(i ?? e.start(look));
      else {
        if (e.child) [...field.options].forEach((o) => { o.hidden = o.disabled = child && o.value !== '' && !e.child.includes(e.values[o.value]); });
        field.value = i === undefined || (child && e.child && !e.child.includes(e.values[i])) ? '' : String(i);
      }
    }
    for (const { section, note, mine } of sections) {
      const own = mine.some((e) => look.extras?.[e.key] !== undefined && extraApplies(e, look, child));
      note.hidden = fixed || !missing.length || !own; note.textContent = note.hidden ? '' : `Valen här syns inte än tillsammans med ${missing.join(', ')}.`;
      if (section) section.hidden = fixed || !rows.some(({ e, label }) => label && mine.includes(e) && !label.hidden);
    }
  };
}
