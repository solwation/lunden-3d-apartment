import { LEVELS } from './config.js';
import { playerLocalStorage as localStorage } from './playerprofiles.js';
import { isCopy, sourceId } from './piececopy.js';
import { pictureOf } from './pieceproxy.js';

// Förrådet's own view (#3481, #3545): the whole screen, a picture and a name for every piece of furniture in the home. Those put away
// come first; those that stand out are marked. Pieces that look the same share a card, with how many there are. From here a piece is
// put out, copied or (a copy that is put away) thrown away.
const HIDE = 'lunden.storage.hidePlaced', PLACE = ['x', 'z', 'y', 'rot', 'level', 'walls', 'onRug', 'room', 'mediaId', 'name', 'copy'];

/** Two pieces with the same look are of one kind: what they are built from, and the choices made for them. */
export function kindOf(piece, state) {
  const { item } = piece, one = piece.part || piece.holdable || piece.pendant || item.type === 'mirror';
  const look = one ? sourceId(piece.id) : JSON.stringify(Object.entries(item).filter(([k]) => !PLACE.includes(k)).sort());
  const choices = Object.entries(state.materials?.[piece.id] ?? {}).filter(([, c]) => c.choice !== 'original').map(([k, c]) => [k, c.choice]).sort();
  return `${piece.name}|${look}|${JSON.stringify(choices)}`;
}

export class StorageView {
  /** el: #storage-view; rearrange; pick / copy / discard(piece): what the buttons do; close(). */
  constructor({ el, renderer, rearrange, pick, copy, discard, close }) {
    Object.assign(this, { el, renderer, rearrange, pick, copy, discard, pictures: new Map(), waiting: [], run: 0 });
    this.grid = el.querySelector('.storage-grid'); this.empty = el.querySelector('.storage-empty'); this.count = el.querySelector('.storage-count'); this.toggle = el.querySelector('.storage-toggle');
    this.hide = localStorage.getItem(HIDE) === '1';
    this.toggle.addEventListener('click', () => { this.hide = !this.hide; try { localStorage.setItem(HIDE, this.hide ? '1' : '0'); } catch { /* ignore */ } this.render(); });
    el.querySelector('.dialog-close').addEventListener('click', () => close());
    this.seen = new IntersectionObserver((entries) => { // a picture is made when its card comes into view
      for (const { target, isIntersecting } of entries) if (isIntersecting) { this.seen.unobserve(target); this.waiting.push(target); }
      this.draw();
    }, { root: this.grid, rootMargin: '300px' });
  }
  get open() { return !this.el.hidden; }
  show(on) {
    this.el.hidden = !on; this.run++;
    if (on) { this.grid.scrollTop = 0; this.render(); (this.grid.querySelector('button') ?? this.el.querySelector('.dialog-close')).focus({ preventScroll: true }); }
    else { this.seen.disconnect(); this.waiting.length = 0; this.grid.replaceChildren(); this.pictures.clear(); } // (a hundred pictures are some memory)
  }
  /** What came of a press that leaves it open. */
  tell(text) { if (this.open) this.count.textContent = text; }
  /** Something changed while it was open. */
  refresh() { if (this.open) this.render(); }
  /** [{ key, pieces, stored }], put away first (the last one first), then by name. */
  kinds() {
    const { rearrange: R } = this, stored = R.storedPieces(), kinds = new Map();
    for (const p of [...stored, ...R.pieces.filter((q) => !q.stored && !q.object.userData.seasonHidden).sort((a, b) => a.name.localeCompare(b.name, 'sv'))]) {
      const key = kindOf(p, R.state), kind = kinds.get(key) ?? { key, pieces: [], stored: [] };
      kind.pieces.push(p); if (p.stored) kind.stored.push(p); kinds.set(key, kind);
    }
    return [...kinds.values()];
  }
  render() {
    const { rearrange: R } = this, all = this.kinds(), stored = R.storedPieces().length, kinds = this.hide ? all.filter((k) => k.stored.length) : all;
    const total = all.reduce((n, k) => n + k.pieces.length, 0), focus = this.grid.contains(document.activeElement) && [document.activeElement.closest('[data-kind]')?.dataset.kind, document.activeElement.className];
    this.empty.hidden = kinds.length > 0;
    this.count.textContent = `${stored} i Förrådet, ${total - stored} utplacerade.`;
    this.toggle.textContent = this.hide ? 'Visa utplacerade' : 'Dölj utplacerade'; this.toggle.setAttribute('aria-pressed', String(this.hide));
    this.seen.disconnect(); this.waiting.length = 0;
    this.grid.replaceChildren(...kinds.map((k) => this.card(k)));
    if (focus?.[0]) ([...this.grid.children].find((c) => c.dataset.kind === focus[0]) ?? this.grid).querySelector(`.${focus[1].split(' ')[0]}, button`)?.focus({ preventScroll: true });
  }
  card({ key, pieces, stored }) {
    const make = (tag, className, text) => { const e = document.createElement(tag); if (className) e.className = className; if (text) e.textContent = text; return e; };
    const card = make('article'), frame = make('span', 'storage-picture'), [first] = pieces, out = pieces.length - stored.length, name = first.name[0].toUpperCase() + first.name.slice(1);
    card.dataset.kind = key; card.piece = first; card.frame = frame; card.classList.toggle('out', !stored.length);
    const floors = [...new Set(pieces.map((p) => p.stored && p.item.stored ? 'Valfri våning' : LEVELS[p.level].name))].join(', ');
    const state = make('span', 'storage-state'); if (out) state.append(make('i', '', 'Utplacerad'));
    card.append(state, frame, make('b', '', name), make('small', '', pieces.length > 1 ? `${pieces.length} st, ${out} utplacerade` : floors));
    const button = (className, text, label, run) => { const b = make('button', className, text); b.type = 'button'; b.setAttribute('aria-label', `${label} ${first.name}`); b.addEventListener('click', () => run(b)); card.append(b); return b; };
    if (stored.length) { button('storage-take', 'Ställ ut', 'Ställ ut', () => this.pick(stored[0])).dataset.piece = stored[0].id; frame.addEventListener('click', () => this.pick(stored[0])); }
    if (this.rearrange.copyable(first)) button('storage-copy', 'Skapa kopia', 'Skapa en kopia av', () => this.copy(first));
    const spare = stored.find((p) => isCopy(p.id));
    if (spare) {
      let sure = 0;
      button('storage-remove', 'Ta bort', 'Ta bort en kopia av', (b) => {
        if (performance.now() - sure < 5000) { this.discard(spare); return; }
        sure = performance.now(); b.textContent = 'Säker? Tryck igen'; setTimeout(() => { if (b.isConnected && performance.now() - sure >= 4900) b.textContent = 'Ta bort'; }, 5000);
      });
    }
    const had = this.pictures.get(key);
    if (had) frame.prepend(had); else this.seen.observe(card);
    return card;
  }
  /** One picture a frame, so the view opens and scrolls at once. */
  draw() {
    if (this.drawing) return;
    const next = () => {
      const card = this.waiting.shift();
      this.drawing = !!card;
      if (!card) return;
      if (card.isConnected) {
        const canvas = pictureOf(this.renderer, card.piece, 192);
        canvas.setAttribute('aria-hidden', 'true'); this.pictures.set(card.dataset.kind, canvas); card.frame.prepend(canvas);
      }
      requestAnimationFrame(next);
    };
    this.drawing = true; requestAnimationFrame(next);
  }
}
