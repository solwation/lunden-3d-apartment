import * as THREE from 'three';
import { boundsOf, solidMeshes, studioCopies } from './pieceproxy.js';
import { materialChoices, choiceGroup } from './materialcatalog.js';
import { drawFabric } from './fabricpattern.js';
import { shownFields } from './piececonfig.js';

// Konfigurera (#3484): the whole screen for one piece of furniture. The piece itself large and turnable, its options beside it.
// The options come from the piece: the form Foundry describes (piececonfig.js) and the materials of its surfaces.
const V = THREE.Vector3, FOV = 26, make = (tag, props = {}, ...children) => { const e = Object.assign(document.createElement(tag), props); e.append(...children); return e; };

const swatches = new Map();
function swatch(choice) {
  if (!swatches.has(choice.id)) { const c = document.createElement('canvas'), n = c.width = c.height = 52; drawFabric(c.getContext('2d'), choice, n); swatches.set(choice.id, c.toDataURL()); }
  return swatches.get(choice.id);
}

export class ConfigureView {
  /** el: #configure-view; rearrange: the saved layout; close(byKey): done or cancelled; move(): put it somewhere else with its new shape. */
  constructor({ el, renderer, rearrange, close, move }) {
    Object.assign(this, { el, renderer, rearrange, close, move });
    const find = (name) => el.querySelector(`.configure-${name}`);
    this.title = el.querySelector('h1'); this.fields = find('fields'); this.status = find('status'); this.canvas = el.querySelector('canvas'); this.stage = find('stage');
    [this.doneButton, this.cancelButton, this.resetButton, this.moveButton] = ['done', 'cancel', 'reset', 'move'].map(find);
    this.doneButton.addEventListener('click', () => this.done());
    this.cancelButton.addEventListener('click', () => close());
    this.resetButton.addEventListener('click', () => this.reset());
    this.moveButton.addEventListener('click', () => { this.flush(); move(); });
    this.scene = new THREE.Scene(); this.scene.background = new THREE.Color(0xe7e2d8);
    this.group = new THREE.Group(); this.camera = new THREE.PerspectiveCamera(FOV, 1, 0.05, 80);
    const sun = new THREE.DirectionalLight(0xfff4e4, 1.6); sun.position.set(-2, 4, 5);
    this.scene.add(new THREE.HemisphereLight(0xffffff, 0xb8ada0, 1.35), sun, this.group);
    this.own = [];
    this.turning();
  }
  get open() { return !this.el.hidden; }
  show(piece) {
    this.el.hidden = !piece; this.piece = piece; this.clear();
    if (!piece) return;
    const form = this.form = piece.object.userData.variant?.form;
    this.values = form?.decode(this.rearrange.configChoice('variant'));
    this.title.textContent = `Konfigurera ${piece.name}`; this.said = '';
    this.yaw = piece.picture ? 0.15 : 0.5; this.pitch = piece.item.type === 'rug' ? 1 : piece.picture ? 0.08 : 0.38; this.zoom = 1;
    this.surface = piece.object.userData.materialSurfaces?.[0]?.id;
    this.build(); this.touched(); this.doneButton.focus({ preventScroll: true });
  }

  // --- the options
  build() {
    const form = this.form;
    this.controls = new Map(); this.fields.replaceChildren();
    for (const [name, list] of form ? [['Form', form.fields.filter((f) => f.choices)], ['Mått', form.fields.filter((f) => !f.choices)]] : []) {
      if (list.length) this.fields.append(make('fieldset', {}, make('legend', { textContent: name }), ...list.map((f) => this.control(f))));
    }
    this.materials = make('fieldset', { className: 'configure-materials' }); this.fields.append(this.materials);
  }
  control(f) {
    const id = `configure-${f.key}`, row = make('div', { className: 'configure-row' }), name = make('span', { id, textContent: f.label });
    row.dataset.field = f.key;
    if (f.choices) {
      const buttons = f.choices.map((c) => { const b = make('button', { type: 'button', textContent: c.label }); b.dataset.value = c.value; b.addEventListener('click', () => this.set(f, c.value)); return b; });
      const group = make('div', { className: 'configure-choices', role: 'group' }, ...buttons); group.setAttribute('aria-labelledby', id);
      row.append(name, group);
      this.controls.set(f.key, { row, sync: (v) => { for (const [i, b] of buttons.entries()) b.setAttribute('aria-pressed', String(f.choices[i].value === v)); } });
    } else { // metres in Foundry, centimetres here; drag or type
      const range = make('input', { type: 'range' }), number = make('input', { type: 'number', inputMode: 'numeric' }), cm = (v) => Math.round(v * 100);
      for (const input of [range, number]) { Object.assign(input, { min: cm(f.min), max: cm(f.max), step: 1 }); input.setAttribute('aria-labelledby', id); }
      range.addEventListener('input', () => { number.value = range.value; this.set(f, range.value / 100); });
      number.addEventListener('change', () => { const v = Math.min(f.max, Math.max(f.min, (parseFloat(number.value) || cm(this.values[f.key])) / 100)); this.set(f, v); number.value = range.value = cm(v); });
      row.append(name, make('div', { className: 'configure-number' }, range, number, make('span', { textContent: 'cm' })));
      this.controls.set(f.key, { row, sync: (v) => { range.value = cm(v); if (document.activeElement !== number) number.value = cm(v); } });
    }
    if (f.help) row.append(make('small', { textContent: f.help }));
    return row;
  }
  set(f, value) {
    if (this.rearrange.saving) return;
    this.values = { ...this.values, [f.key]: value }; this.said = ''; this.waiting = true; this.syncFields();
  }
  /** A slider can ask for many shapes a second: the last one is built with the next picture. */
  flush() {
    if (!this.waiting) return;
    this.waiting = false;
    this.problem = this.form.problem(this.values);
    if (!this.problem) this.rearrange.configure('variant', this.form.encode(this.values));
    this.touched();
  }
  syncFields() {
    if (this.form) { const there = new Set(shownFields(this.form, this.values).map((f) => f.key)); for (const [key, c] of this.controls) { c.row.hidden = !there.has(key); c.sync(this.values[key]); } }
  }
  syncMaterials() {
    const surfaces = this.piece.object.userData.materialSurfaces ?? [], now = surfaces.find((s) => s.id === this.surface) ?? surfaces[0];
    this.materials.hidden = !now;
    if (!now) return;
    this.surface = now.id;
    const list = materialChoices(now.category ?? 'matta', this.piece.id), chosen = this.rearrange.configChoice(now.id), drawn = `${surfaces.map((s) => s.id)}|${now.id}`;
    if (this.drawn !== drawn) {
      this.drawn = drawn;
      const select = make('select', { disabled: surfaces.length < 2 }, ...surfaces.map((s) => make('option', { value: s.id, textContent: s.name, selected: s === now })));
      select.addEventListener('change', () => { this.surface = select.value; this.syncMaterials(); });
      this.swatches = list.map((c) => {
        const patch = make('span'); patch.setAttribute('aria-hidden', 'true');
        patch.style.background = c.image ? `url(${c.image}) center / cover` : c.pattern ? `url(${swatch(c)}) 0 0/${c.pattern === 'rainbow' ? 26 : 13}px` : c.color ?? 'linear-gradient(135deg,#fff 45%,#b9b1a2 45% 55%,#fff 55%)';
        const b = make('button', { type: 'button' }, patch, c.name); b.dataset.material = c.id;
        b.addEventListener('click', () => { this.flush(); if (this.rearrange.configure(this.surface, c.id)) { this.said = ''; this.touched(); } });
        return b;
      });
      this.materials.replaceChildren(make('legend', { textContent: 'Material' }), ...(surfaces.length > 1 ? [make('label', { className: 'configure-row' }, make('span', { textContent: 'Del' }), select)] : []), ...[...new Set(list.map(choiceGroup))].flatMap((group) => [ // (#3561: some fifty of them, under three headings)
        ...(group ? [make('h3', { textContent: group })] : []), make('div', { className: 'configure-swatches' }, ...this.swatches.filter((b, i) => choiceGroup(list[i]) === group))]));
    }
    for (const b of this.swatches) b.setAttribute('aria-pressed', String(b.dataset.material === chosen));
  }
  /** Something changed on the piece: new picture, new state of every control. */
  touched() {
    this.copy(); this.syncFields(); this.syncMaterials(); this.say();
  }
  say(text) {
    if (text !== undefined) this.said = text;
    const saving = this.rearrange.saving, blocked = this.rearrange.config && !this.problem ? this.rearrange.configProblem() : null, why = this.problem || blocked?.text;
    this.status.textContent = saving ? 'Sparar …' : why || this.said || (this.rearrange.config && this.rearrange.configNote()) || '';
    this.doneButton.disabled = saving || !!why; this.moveButton.hidden = saving || !blocked?.move; this.doneButton.hidden = !this.moveButton.hidden;
    this.resetButton.disabled = this.cancelButton.disabled = saving;
  }
  reset() {
    this.values = this.form?.decode('original'); this.waiting = false; this.problem = '';
    if (this.form) this.rearrange.configure('variant', 'original');
    for (const s of this.piece.object.userData.materialSurfaces ?? []) this.rearrange.configure(s.id, 'original');
    this.said = 'Så här ser den ut från början. Tryck på Klar för att spara.'; this.touched();
  }
  async done() {
    this.flush();
    if (this.doneButton.disabled) return;
    const saved = this.rearrange.confirmConfig(); this.say();
    if (await saved || !this.rearrange.config) this.close(); else { this.said = this.rearrange.message; this.say(); }
  }

  // --- the piece
  clear() {
    for (const m of [...this.group.children]) { this.group.remove(m); if (m.isInstancedMesh) m.dispose(); }
    for (const m of this.own) m.dispose();
    this.own = []; this.waiting = false; this.problem = ''; this.drawn = null;
  }
  copy() {
    for (const m of [...this.group.children]) { this.group.remove(m); if (m.isInstancedMesh) m.dispose(); }
    for (const m of this.own) m.dispose();
    const meshes = solidMeshes(this.piece.object), b = this.bounds = boundsOf(meshes), size = b.getSize(new V());
    this.own = studioCopies(meshes, this.group, (m, common) => new THREE.MeshStandardMaterial({ ...common, normalMap: m.normalMap ?? null, bumpMap: m.bumpMap ?? null, bumpScale: m.bumpScale ?? 1, roughness: m.roughness ?? 0.8, metalness: Math.min(0.4, m.metalness ?? 0) }));
    this.middle = b.getCenter(new V()); this.across = Math.hypot(size.x, size.z) / 2; this.tall = size.y / 2; this.dirty = true;
  }
  turning() {
    const c = this.canvas, held = new Map(); let apart = 0;
    const limit = () => { this.pitch = Math.min(1.45, Math.max(-0.2, this.pitch)); this.zoom = Math.min(3, Math.max(0.7, this.zoom)); this.dirty = true; };
    c.addEventListener('pointerdown', (e) => { held.set(e.pointerId, e); c.setPointerCapture(e.pointerId); apart = 0; });
    c.addEventListener('pointermove', (e) => {
      const was = held.get(e.pointerId); if (!was) return;
      held.set(e.pointerId, e);
      if (held.size === 1) { this.yaw -= (e.clientX - was.clientX) * 0.009; this.pitch += (e.clientY - was.clientY) * 0.007; }
      else { const [p, q] = [...held.values()], d = Math.hypot(p.clientX - q.clientX, p.clientY - q.clientY); if (apart) this.zoom *= d / apart; apart = d; }
      limit();
    });
    for (const end of ['pointerup', 'pointercancel']) c.addEventListener(end, (e) => { held.delete(e.pointerId); apart = 0; });
    c.addEventListener('wheel', (e) => { e.preventDefault(); this.zoom *= Math.exp(-e.deltaY * 0.0012); limit(); }, { passive: false });
    this.key = (e) => { // from main.js, which owns the keyboard while the view is open
      const [turn, tilt] = { ArrowLeft: [-0.15, 0], ArrowRight: [0.15, 0], ArrowUp: [0, 0.1], ArrowDown: [0, -0.1] }[e.code] ?? [];
      if (document.activeElement !== c || turn === undefined) return;
      e.preventDefault(); this.yaw += turn; this.pitch += tilt; limit();
    };
  }
  /** One frame of the game loop while the view is open: the game's own renderer draws the piece, the picture is copied here.
   * Twice the size of the page's pixels, whatever resolution the game runs in: in tiles as large as its canvas. */
  draw() {
    this.flush();
    const { canvas, stage, renderer, camera } = this, full = renderer.domElement;
    const w = stage.clientWidth * 2, h = stage.clientHeight * 2;
    if (!w || !h || (!this.dirty && canvas.width === w && canvas.height === h)) return;
    this.dirty = false;
    if (canvas.width !== w || canvas.height !== h) { canvas.width = w; canvas.height = h; }
    camera.aspect = w / h;
    const t = Math.tan(THREE.MathUtils.degToRad(FOV / 2)), { across, tall, pitch, yaw } = this;
    const away = Math.max(across / (t * camera.aspect), (tall * Math.cos(pitch) + across * Math.abs(Math.sin(pitch))) / t) * 1.06 + across * 0.75;
    const at = new V(Math.sin(yaw) * Math.cos(pitch), Math.sin(pitch), Math.cos(yaw) * Math.cos(pitch));
    camera.position.copy(this.middle).addScaledVector(at, Math.max(0.2, away / this.zoom)); camera.lookAt(this.middle);
    camera.near = Math.max(0.02, away * 0.02); camera.far = away * 4; camera.updateProjectionMatrix();
    const pr = renderer.getPixelRatio(), before = renderer.getViewport(new THREE.Vector4()), ctx = canvas.getContext('2d');
    try {
      for (let y = 0; y < h; y += full.height) for (let x = 0; x < w; x += full.width) {
        const tw = Math.min(full.width, w - x), th = Math.min(full.height, h - y);
        camera.setViewOffset(w, h, x, y, tw, th);
        renderer.setViewport(0, 0, tw / pr, th / pr); renderer.render(this.scene, camera);
        ctx.drawImage(full, 0, full.height - th, tw, th, x, y, tw, th); // (same frame: the drawing buffer is still there)
      }
    } finally { renderer.setViewport(before); }
  }
}
