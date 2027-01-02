// What can be configured on a piece of furniture (#3484): Foundry's own description of the model (foundry-parameters.js)
// minus what the flat leaves out. A shape is saved as one string in the shared layout, as the `variant` choice of the
// piece. No Three and no DOM: the Worker validates with the same code.
import { FURNITURE, LANDSKRONA as L } from './config.js';
import { FOUNDRY_PARAMETERS } from './foundry-parameters.js';
import { sourceId } from './piececopy.js';

// Swedish names. An option Foundry adds later shows its own name until it gets one here.
const NAMES = {
  width: 'Bredd', depth: 'Djup', seats: 'Sittplatser', chaise: 'Schäslong', chaiseWidth: 'Schäslongens bredd', chaiseDepth: 'Schäslongens längd', legs: 'Ben',
  seam: 'Sömmar', form: 'Säng', computer: 'Dator', lamp: 'Lampa', books: 'Böcker', headphones: 'Hörlurar',
};
const VALUES = {
  auto: 'Automatiskt', piped: 'Med passpoal', stitched: 'Utan passpoal', left: 'Vänster', right: 'Höger', none: 'Ingen', oak: 'Ek', walnut: 'Valnöt', black: 'Svart',
  bunk: 'Våningssäng', loft: 'Loftsäng', laptop: 'Bärbar', desktop: 'Stationär', table: 'Bordslampa', stack: 'Boktrave', stand: 'På stativ',
};
const HELP = { chaise: 'Vänster och höger sett från den som sitter i soffan.' };
/** Own names where the shared one reads badly for one option. */
const VALUES_OF = { books: { none: 'Inga' }, headphones: { none: 'Inga' } };

/** One field of the form from one Foundry parameter. `limits` narrows a number, `defaults` holds the flat's own start. */
function field(key, p, { limits = {}, defaults = {} } = {}) {
  const at = { key, label: NAMES[key] ?? key, help: HELP[key], default: defaults[key] ?? p.default, when: p.when };
  if (p.enum) return { ...at, choices: p.enum.map((value) => ({ value, label: VALUES_OF[key]?.[value] ?? VALUES[value] ?? String(value) })) };
  const [min, max] = limits[key] ?? [p.min, p.max];
  return { ...at, min: Math.max(min, p.min), max: Math.min(max, p.max), step: 0.01 };
}
const applies = (f, values) => !f.when || Object.entries(f.when).every(([key, allowed]) => allowed.includes(values[key]));

/** A form saved as `chaise=left;width=2.6`: only what differs from the default, in Foundry's order. */
function form(recipe, { leave = [], fixed = {}, limits, defaults, problem = () => '' }) {
  const fields = Object.entries(FOUNDRY_PARAMETERS[recipe]).filter(([key]) => !leave.includes(key) && !(key in fixed)).map(([key, p]) => field(key, p, { limits, defaults }));
  const start = Object.fromEntries(fields.map((f) => [f.key, f.default]));
  return {
    fields, fixed, problem: (values) => problem({ ...values, ...fixed }),
    decode(choice) {
      const values = { ...start };
      if (choice !== 'original') for (const pair of String(choice).split(';')) {
        const [key, raw] = pair.split('='), f = fields.find((x) => x.key === key);
        if (!f || raw === undefined) continue;
        if (f.choices) { const c = f.choices.find((x) => String(x.value) === raw); if (c) values[key] = c.value; }
        else if (/^\d+(\.\d+)?$/.test(raw)) values[key] = Math.min(f.max, Math.max(f.min, +raw));
      }
      return values;
    },
    encode(values) {
      const said = fields.filter((f) => applies(f, values) && values[f.key] !== undefined && values[f.key] !== f.default)
        .map((f) => [f.key, f.choices ? values[f.key] : +values[f.key].toFixed(2), f.default]).filter(([, v, d]) => v !== d);
      return said.length ? said.map(([key, v]) => `${key}=${v}`).join(';') : 'original';
    },
  };
}

/** Narrow seats look wrong and the figures overlap; Foundry itself stops at 0.44 m. */
function seatWidth({ width, seats, chaise = 'none', chaiseWidth = L.chaiseWidth }) {
  const inner = chaise === 'none' ? width - 2 * L.armWidth : width - chaiseWidth - L.armWidth;
  const n = seats === 'auto' ? Math.max(1, Math.min(4, Math.round(inner / 0.9))) : seats;
  return inner / n < 0.5 ? 'Sittplatserna blir för smala. Välj färre platser eller en bredare soffa.' : '';
}

// The bunk becomes a loft bed with a desk (#3461). Its saved form is older than this file: loft-<computer>-<1 lamp, 2 books, 4 headphones>.
const loftKeys = ['computer', 'lamp', 'books', 'headphones'], flagKeys = loftKeys.slice(1);
const loftOn = Object.fromEntries(flagKeys.map((key) => [key, FOUNDRY_PARAMETERS.loftBed[key].enum.find((v) => v !== 'none')]));
const bunk = {
  fields: [{ key: 'form', label: NAMES.form, default: 'bunk', choices: ['bunk', 'loft'].map((value) => ({ value, label: VALUES[value] })) },
    ...loftKeys.map((key) => ({ ...field(key, FOUNDRY_PARAMETERS.loftBed[key]), when: { form: ['loft'] } }))],
  fixed: {}, problem: () => '',
  decode(choice) {
    const [, computer, flags] = /^loft-(none|desktop|laptop)-([0-7])$/.exec(choice) ?? [];
    return { form: computer ? 'loft' : 'bunk', computer: computer ?? 'none', ...Object.fromEntries(flagKeys.map((key, i) => [key, flags & 1 << i ? loftOn[key] : 'none'])) };
  },
  encode: (v) => (v.form === 'loft' ? `loft-${v.computer}-${flagKeys.reduce((n, key, i) => n | (v[key] === 'none' ? 0 : 1 << i), 0)}` : 'original'),
};

// The fabric is the material library's (its saved choices are older); `detail` is a rendering choice, not the player's.
// Olof's desk (#1569): straight, or a triangle that fits into a corner. Its two saved words are older than this file.
const desk = {
  fields: [{ key: 'form', label: 'Skrivbord', default: 'original', choices: [{ value: 'original', label: 'Rakt' }, { value: 'corner', label: 'Hörn' }] }],
  fixed: {}, problem: () => '',
  decode: (choice) => ({ form: choice === 'corner' ? 'corner' : 'original' }), encode: (v) => v.form,
};

// The daybed's pillow end (#3523), seen from someone sitting on it. 'original' = right, as its builder makes it.
const daybed = {
  fields: [{ key: 'head', label: 'Huvudkudde', default: 'right', help: 'Höger och vänster sett från den som sitter på dagbädden.', choices: ['left', 'right'].map((value) => ({ value, label: VALUES[value] })) }],
  fixed: {}, problem: () => '',
  decode: (choice) => ({ head: choice === 'left' ? 'left' : 'right' }), encode: (v) => (v.head === 'left' ? 'left' : 'original'),
};

const FORMS = {
  sofa: form('sofa', { leave: ['fabric', 'detail'], limits: { width: [2, 3.4], depth: [0.8, 1] }, defaults: { width: L.sofaWidth, depth: L.depth }, problem: seatWidth }),
  armchair: form('sofa', { leave: ['fabric', 'detail', 'chaiseWidth', 'chaiseDepth'], fixed: { chaise: 'none', seats: 1 }, limits: { width: [0.8, 1.2], depth: [0.8, 1] }, defaults: { width: L.chairWidth, depth: L.depth } }),
  bunk,
  tillydesk: desk,
  daybed,
};

const serials = new Map(), byId = new Map();
for (const it of FURNITURE) { // the same ids as furniture.js gives the pieces
  const base = `f-${it.type}-${it.level}-${it.x}-${it.z}`, n = serials.get(base) ?? 0; serials.set(base, n + 1);
  if (FORMS[it.type]) byId.set(`${base}-${n}-0`, FORMS[it.type]);
}
export const CONFIG_IDS = [...byId.keys()];
/** The form of the piece with this id: { fields, fixed, decode(choice), encode(values), problem(values) }, or undefined. */
export const configForm = (id) => byId.get(sourceId(id));
export const configOf = (type) => FORMS[type];
/** The fields that mean something with these values (no length of a chaise that is not there). */
export const shownFields = (f, values) => f.fields.filter((x) => applies(x, values));
/** Is this exactly the string the form would save? */
export function validConfig(id, choice) {
  const f = configForm(id);
  if (!f || typeof choice !== 'string' || choice.length > 200) return false;
  const values = f.decode(choice);
  return f.encode(values) === choice && !f.problem(values);
}
