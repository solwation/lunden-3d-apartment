// #3574: the avatar editor's choices of colour and pattern. A field shows what is chosen now; pressed, it opens its swatches or small
// pictures below, and closes the one that was open. The patterns are Foundry's own cloth, drawn in the garment's colours.
import { AVATAR_PATTERN } from './config.js';
import { colourGap, clothHex } from './avatarwear.js';
import { clothPicture } from './avatarhuman.js';

const make = (name, props = {}, ...children) => { const e = Object.assign(document.createElement(name), props); e.append(...children); return e; };
const css = (c) => '#' + c.toString(16).padStart(6, '0');
/** The look's own patterns in Foundry's names, in AVATAR_PATTERN's order. */
export const OWN_PATTERNS = ['plain', 'stripes', 'checks', 'marl', 'two-tone'];
const TILE = { marl: 46, stripes: 22 }, pictures = new Map(); // (one repeat on the screen, in px; the others 34)

/** Paints `element` with a cloth. The colour shows at once, the pattern when Foundry's code is there. */
function paint(element, pattern, colour, accent) {
  const key = `${pattern} ${colour} ${accent}`;
  if (element.dataset.cloth === key) return;
  element.dataset.cloth = key; element.style.background = css(colour);
  if (pattern === 'plain') return;
  if (!pictures.has(key)) pictures.set(key, clothPicture(pattern === 'two-tone' ? 'stripes' : pattern, colour, accent).then(({ width, data }) => {
    const canvas = make('canvas', { width, height: width }), ctx = canvas.getContext('2d'), image = ctx.createImageData(width, width);
    for (let y = 0; y < width; y++) image.data.set(data.subarray(4 * width * (width - 1 - y), 4 * width * (width - y)), 4 * width * y); // (its first row is the lowest)
    ctx.putImageData(image, 0, 0);
    const at = (y) => `rgb(${[...data.subarray(4 * width * y, 4 * width * y + 3)].join()})`, low = at(1), high = at(width - 2);
    if (pattern === 'two-tone') return `linear-gradient(90deg, ${low} 27%, ${high} 27% 73%, ${low} 73%)`; // the sleeves in the second colour
    if (pattern === 'colour-block') return `linear-gradient(${high} 34%, ${low} 34% 62%, ${high} 62%)`; // a band over the chest
    return `url(${canvas.toDataURL()}) center / ${TILE[pattern] ?? 34}px`;
  }));
  pictures.get(key).then((background) => { if (element.dataset.cloth === key) element.style.background = background; }, () => pictures.delete(key));
}

let open = null; // the field whose choices are showing
const show = (field, on) => { field.root.classList.toggle('open', on); field.head.setAttribute('aria-expanded', String(on)); field.list.hidden = !on; if (on) { if (open && open !== field) show(open, false); open = field; } else if (open === field) open = null; };

/** One choice as a round swatch or a square picture. */
function option({ text, colour, pattern }) {
  const button = make('button', { type: 'button', title: text, className: pattern ? 'cloth' : colour === undefined ? 'plain' : '' });
  button.setAttribute('aria-label', text);
  if (colour !== undefined) button.style.background = css(colour); else if (!pattern) button.textContent = text;
  return button;
}
const mark = (button, on) => { button.classList.toggle('sel', on); button.setAttribute('aria-pressed', String(on)); };

/**
 * A field for one of src/avatarextras.js's colours or patterns. `choose(index)`: null for "as usual". `own(n)`, for the top's pattern only: the
 * look's own patterns come first and are chosen by number. Returns { root, field (root), update(index, { colour, accent, ownIndex, child }) }.
 */
export function clothField(e, choose, own) {
  const id = `avatar-extra-${e.key}`, swatch = make('i'), name = make('b'), head = make('button', { type: 'button', className: 'cloth-head', id }, make('span', { textContent: e.label }), swatch, name);
  const firsts = own ? AVATAR_PATTERN.names.map((text, n) => ({ text, pattern: OWN_PATTERNS[n], pick: () => own(n) }))
    : [{ text: e.off, pattern: e.pattern && 'plain', pick: () => choose(null) }];
  const choices = [...firsts, ...e.values.map((value, i) => ({ text: e.names[i], ...(e.pattern ? { pattern: value } : { colour: clothHex(value) }), pick: () => choose(i) }))];
  const buttons = choices.map(option), list = make('div', { className: 'swatches', hidden: true, id: `${id}-list` }, ...buttons);
  list.setAttribute('role', 'group'); list.setAttribute('aria-label', e.label);
  head.setAttribute('aria-expanded', 'false'); head.setAttribute('aria-controls', list.id); head.dataset.extra = e.key;
  buttons.forEach((b, i) => b.addEventListener('click', choices[i].pick));
  const root = make('div', { className: 'customizer-cloth' }, head, list), field = { root, head, list };
  head.addEventListener('click', () => { show(field, list.hidden); field.draw(); });
  let now = {};
  field.draw = () => {
    const { colour, accent, chosen } = now, c = choices[chosen];
    if (e.pattern) { paint(swatch, c.pattern, colour, accent); if (!list.hidden) buttons.forEach((b, i) => paint(b, choices[i].pattern, colour, accent)); }
    else { swatch.style.background = c.colour === undefined ? '' : css(c.colour); swatch.classList.toggle('none', c.colour === undefined); }
  };
  field.update = (index, { colour, accent, ownIndex = 0 } = {}) => {
    now = { colour: colour ?? 0x80848a, accent, chosen: index === undefined ? ownIndex : firsts.length + index };
    name.textContent = choices[now.chosen].text; buttons.forEach((b, i) => mark(b, i === now.chosen)); field.draw();
  };
  field.close = () => show(field, false);
  return field;
}

/** The further colours after the look's own in `row`, those that are not already there. Returns update(index). */
export function moreSwatches(e, row, ownColours, choose) {
  const buttons = e.values.map((value, i) => {
    const colour = clothHex(value), button = option({ text: `${e.names[i]} (${e.label.toLowerCase()})`, colour });
    button.dataset.extra = e.key; button.dataset.value = String(i);
    button.hidden = ownColours.some((c) => colourGap(c, colour) < 34);
    button.addEventListener('click', () => choose(i)); row.append(button); return button;
  });
  return (index) => buttons.forEach((b, i) => { mark(b, i === index); if (i === index) b.hidden = false; });
}
