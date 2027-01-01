import { LEVELS } from './config.js';
import { pictureOf } from './pieceproxy.js';

// Förrådet's own view (#3481): the whole screen, a picture and a name for everything put away. A press takes it out.
export class StorageView {
  /** el: #storage-view; pieces(): the list; pick(piece); close(). */
  constructor({ el, renderer, pieces, pick, close }) {
    Object.assign(this, { el, renderer, pieces, pick, pictures: new Map(), run: 0 });
    this.grid = el.querySelector('.storage-grid'); this.empty = el.querySelector('.storage-empty'); this.count = el.querySelector('.storage-count');
    el.querySelector('.dialog-close').addEventListener('click', () => close());
  }
  get open() { return !this.el.hidden; }
  show(on) {
    this.el.hidden = !on; this.run++;
    if (on) { this.render(); (this.grid.querySelector('button') ?? this.el.querySelector('.dialog-close')).focus({ preventScroll: true }); }
  }
  render() {
    const pieces = this.pieces(), run = this.run;
    this.empty.hidden = pieces.length > 0;
    this.count.textContent = pieces.length ? `${pieces.length} ${pieces.length === 1 ? 'sak' : 'saker'}. Tryck på den du vill ställa ut.` : '';
    const waiting = [];
    this.grid.replaceChildren(...pieces.map((p) => {
      const b = document.createElement('button'), frame = document.createElement('span'), name = document.createElement('b'), where = document.createElement('small');
      b.type = 'button'; b.dataset.piece = p.id; frame.className = 'storage-picture'; name.textContent = p.name[0].toUpperCase() + p.name.slice(1); where.textContent = p.item.stored ? 'Valfri våning' : LEVELS[p.level].name;
      b.append(frame, name, where); b.addEventListener('click', () => this.pick(p));
      const had = this.pictures.get(p.id);
      if (had?.revision === p.revision) frame.append(had.canvas); else waiting.push([p, frame]);
      return b;
    }));
    const next = () => { // a picture a frame, so the view opens at once
      if (run !== this.run || !waiting.length) return;
      const [p, frame] = waiting.shift(), canvas = pictureOf(this.renderer, p);
      canvas.setAttribute('aria-hidden', 'true'); this.pictures.set(p.id, { revision: p.revision, canvas }); frame.append(canvas);
      requestAnimationFrame(next);
    };
    requestAnimationFrame(next);
  }
}
