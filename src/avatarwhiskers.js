// #3470, #3518: the beard and brows the player has chosen, on the shared head (src/avatarhead.js). Foundry grows them hair by hair from
// the face's own triangles (hair.js `growBristles`), colours them and shades the skin under them. This file holds only the choice and the wiring.
import { AVATAR_AGE, AVATAR_SHAPE, beardCutOf, faceShapeValue, greyStepOf } from './config.js';
import { growBristles } from './realism-foundry-3d/hair.js';
import { lowMemory } from './lowmemory.js';

/** Foundry's name for a look's beard. Stubble is drawn in the skin (src/avatarbeard.js). */
export function beardStyleOf(look) {
  const cut = beardCutOf(look), facial = Number(look?.facial ?? look?.facialHair) || 0;
  return ['', 'none', 'short', 'goatee'][cut] || (['none', 'full-no-moustache', 'moustache', 'full'][facial] ?? 'none');
}

/** A face slider as Foundry counts it, −1 … 1 about the middle. */
function slider(look, key) {
  const { min, max, zero = 1 } = AVATAR_SHAPE.fields[key], v = faceShapeValue(look, key) - zero;
  return v / (v < 0 ? zero - min : max - zero);
}

/** Foundry's strands of the beard, or of the brows, which it grows last: plain arrays for a larger mesh. `moves`: where each expression takes them. */
function strands({ geometry, regions }, brows) {
  const { position, normal, color } = geometry.attributes, each = position.count / regions.length, first = regions.indexOf('eyebrow');
  const split = (first < 0 ? regions.length : first) * each, [from, to] = brows ? [split, position.count] : [0, split], of = (a) => a.array.slice(3 * from, 3 * to);
  return { position: of(position), normal: of(normal), color: of(color), index: Array.from(geometry.index.array).filter((i) => i >= from && i < to).map((i) => i - from),
    moves: Object.fromEntries(geometry.morphAttributes.position.map((a) => [a.name, of(a)])) };
}

/** The look's beard and brows on `skin`, whose expressions they follow. `head`: the shared head's template `rest` with its eyes and mouth (`eyeX`, `seam` in mm),
 * where the hairs are placed, so every face gets the same ones. `beard`: another than the look's own. → { beard, brows } and `shade`, what the skin's colours are multiplied by.
 * A phone gets Foundry's bundles of eight hairs in the beard, but every hair of the brows: they are few, and bundled they thin out. */
export function growWhiskers(look, skin, head, beard = beardStyleOf(look)) {
  const grow = (style, detail) => growBristles(style, { ...head, skin, grid: true, detail,
    figure: Number(look.gender ?? look.figure) === 1 ? 0 : 1, brows: slider(look, 'browThick'), browHeight: slider(look, 'browY'),
    skinColour: look.skin, colour: look.beard ?? look.hair, eyebrowColour: look.brows ?? look.hair, grey: greyStepOf(look) / (AVATAR_AGE.steps - 1) });
  const grown = grow(beard, lowMemory && beard !== 'none' ? 'low' : 'high'), fine = lowMemory && beard !== 'none' ? grow('none', 'high') : grown;
  return { beard: strands(grown), brows: strands(fine, true), shade: grown.shade };
}
