// A number to type, alone beside a slider (#3480) or with a button for less and one for more (#3479). The value is taken on Enter, on leaving the field and by the buttons; what lies
// outside the limits becomes the nearest allowed, and what is no number leaves the value as it was. No DOM at import time.
export const inRange = (text, min, max) => { const s = String(text).trim().replace(',', '.'), n = Math.round(Number(s)); return s && Number.isFinite(n) ? Math.min(max, Math.max(min, n)) : null; };

/** { root, input, show(value, min, max) }. `less` / `more`: the buttons' names for a screen reader, none without them; `spoken`: the unit said
 * instead of the one shown; `set(value)` on a new value. */
export function numberField({ id, label, unit, spoken = unit, less, more, set }) {
  const root = document.createElement('div'); root.className = 'number-field';
  const input = document.createElement('input'); input.type = 'number'; input.inputMode = 'numeric'; input.step = '1'; input.id = id;
  input.setAttribute('aria-label', `${label}, ${spoken}`);
  let now = null;
  const take = (text) => { const v = inRange(text, Number(input.min), Number(input.max)); if (v !== null && v !== now) set(v); else input.value = String(now); };
  const button = (text, name, by) => { const b = document.createElement('button'); b.type = 'button'; b.textContent = text; b.setAttribute('aria-label', name); b.addEventListener('click', () => take(now + by)); return b; };
  const down = button('−', less, -1), up = button('+', more, 1), after = document.createElement('span'); after.textContent = unit; after.setAttribute('aria-hidden', 'true');
  input.addEventListener('change', () => take(input.value));
  input.addEventListener('keydown', (e) => { if (e.key === 'Enter') { e.preventDefault(); e.stopPropagation(); take(input.value); } });
  input.addEventListener('focus', () => input.select());
  root.append(...(less ? [down, input, after, up] : unit ? [input, after] : [input]));
  return { root, input, show(value, min, max) { now = value; input.min = String(min); input.max = String(max); input.value = String(value); down.disabled = value <= min; up.disabled = value >= max; } };
}

/** #3480: a slider's place as the number shown beside it, and the slider's step nearest to a typed number. A slider with a unit of its own shows
 * its value; one without goes from 0 to 100 whatever its steps are. */
export const shownOf = (value, min, max, unit) => unit ? value : Math.round((value - min) / (max - min) * 100);
export const stepOf = (shown, min, max, unit) => unit ? shown : min + Math.round(shown / 100 * (max - min));

/** #3480: a number field beside the range input `slider`; returns what shows the slider's value again. A typed value goes through the slider's own
 * `input` and `change`, so it is checked, drawn and undone as one pull of the slider. */
export function sliderNumber(slider, { label, unit = '', spoken = unit || 'från 0 till 100' }) {
  const limits = () => [Number(slider.min), Number(slider.max)];
  const field = numberField({ id: `${slider.id}-number`, label, unit, spoken, set(v) {
    const value = stepOf(v, ...limits(), unit);
    if (value !== Number(slider.value)) { slider.value = String(value); for (const type of ['input', 'change']) slider.dispatchEvent(new Event(type, { bubbles: true })); }
    show();
  } });
  const show = () => { const [lo, hi] = limits(); field.show(shownOf(Number(slider.value), lo, hi, unit), ...(unit ? [lo, hi] : [0, 100])); };
  slider.after(field.root); show();
  return show;
}
