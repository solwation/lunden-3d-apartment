// #3574: the clothes' colours and patterns beyond the look's own short lists (src/avatarextras.js): what they are as numbers, and the nearest
// of the look's own, which an older client or the Unreal figure shows instead. Pure, no three.js.
import { AVATAR_PATTERN, PANTS, SHOES, TOPS } from './config.js';
import { extraOf, EXTRAS, setExtra } from './avatarextras.js';
import { clothColours } from './realism-foundry-3d/human-colours.js';

/** A cloth's colour as a number, from its name, `#rrggbb` or a number. */
export const clothHex = (value) => typeof value === 'number' ? value : clothColours[value] ?? (/^#[0-9a-f]{6}$/i.test(value) ? parseInt(value.slice(1), 16) : undefined);
/** The top's colour: the further choice, or the look's own. */
export const topColour = (look) => clothColours[extraOf(look, 'shirt')] ?? look.top;
export const bottomColour = (look) => clothColours[extraOf(look, 'bottomColour')] ?? look.pants;
export const shoeColour = (look) => clothColours[extraOf(look, 'shoes')] ?? look.shoes;

const parts = (c) => [c >> 16 & 255, c >> 8 & 255, c & 255];
/** How unlike two colours are (0 – 765), weighted roughly as the eye does. */
export const colourGap = (a, b) => { const [r, g, l] = parts(a), [R, G, L] = parts(b), m = (r + R) / 512; return Math.sqrt((2 + m) * (r - R) ** 2 + 4 * (g - G) ** 2 + (3 - m) * (l - L) ** 2); };
const nearest = (list, c) => list.reduce((best, x) => colourGap(x, c) < colourGap(best, c) ? x : best);

const OWN = { shirt: ['top', TOPS], bottomColour: ['pants', PANTS], shoes: ['shoes', SHOES] };
// The look's own pattern (AVATAR_PATTERN: 1 stripes, 2 checks, 3 marl, 4 two-tone) nearest each further one.
const LIKE = { pinstripes: 1, 'wide-stripes': 1, 'vertical-stripes': 1, gingham: 2, tartan: 2, houndstooth: 2, herringbone: 3, camouflage: 3, 'colour-block': 4 };

/** Chooses `key` at `index` (null: as usual) in the look, with the nearest of the look's own beneath it. */
export function chooseExtra(look, key, index) {
  look.extras = setExtra(look, key, index);
  const value = extraOf(look, key); if (value === undefined) return look;
  if (OWN[key]) { const [field, list] = OWN[key]; look[field] = nearest(list, clothColours[value]); }
  if (key === 'pattern') look.pattern = Math.min(LIKE[value] ?? 0, AVATAR_PATTERN.names.length - 1);
  return look;
}
/** A few further choices at random, more often the large garments' colours. */
export function randomExtras(look, rnd) {
  look.extras = undefined;
  for (const e of EXTRAS) if (rnd() < (e.often ?? .12)) chooseExtra(look, e.key, Math.min(e.values.length - 1, Math.floor(rnd() * e.values.length)));
  return look;
}
