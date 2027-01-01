// A number to type, with a button for less and one for more (#3479). The value is taken on Enter, on leaving the field and by the buttons; what lies
// outside the limits becomes the nearest allowed, and what is no number leaves the value as it was. No DOM at import time.
export const inRange = (text, min, max) => { const s = String(text).trim().replace(',', '.'), n = Math.round(Number(s)); return s && Number.isFinite(n) ? Math.min(max, Math.max(min, n)) : null; };

/** { root, input, show(value, min, max) }. `less` / `more`: the buttons' names for a screen reader; `set(value)` on a new value. */
export function numberField({ id, label, unit, less, more, set }) {
  const root = document.createElement('div'); root.className = 'number-field';
  const input = document.createElement('input'); input.type = 'number'; input.inputMode = 'numeric'; input.step = '1'; input.id = id;
  input.setAttribute('aria-label', `${label}, ${unit}`);
  let now = null;
  const take = (text) => { const v = inRange(text, Number(input.min), Number(input.max)); if (v !== null && v !== now) set(v); else input.value = String(now); };
  const button = (text, name, by) => { const b = document.createElement('button'); b.type = 'button'; b.textContent = text; b.setAttribute('aria-label', name); b.addEventListener('click', () => take(now + by)); return b; };
  const down = button('−', less, -1), up = button('+', more, 1), after = document.createElement('span'); after.textContent = unit; after.setAttribute('aria-hidden', 'true');
  input.addEventListener('change', () => take(input.value));
  input.addEventListener('keydown', (e) => { if (e.key === 'Enter') { e.preventDefault(); e.stopPropagation(); take(input.value); } });
  input.addEventListener('focus', () => input.select());
  root.append(down, input, after, up);
  return { root, input, show(value, min, max) { now = value; input.min = String(min); input.max = String(max); input.value = String(value); down.disabled = value <= min; up.disabled = value >= max; } };
}
